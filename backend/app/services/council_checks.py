"""Isolated checks for literal examples. No exec, imports from proposals or model-supplied tests."""
import ast
import json
import operator
import re
import sys


class Unsupported(Exception):
    pass


def require(condition):
    if not condition:
        raise Unsupported


def examples(text):
    """Accept only explicit name(literal, ...) == literal examples from the report."""
    for part in re.split(r"[;\n]", text[:16000]):
        if len(part) > 1200 or "==" not in part:
            continue
        match = re.search(r"\b(\w+\(.*\)\s*==\s*.+)", part.strip().rstrip("."))
        if not match or len(match[1]) > 1024:
            continue
        try:
            test = ast.parse(match[1], mode="eval").body
            if (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq)
                    and isinstance(test.left, ast.Call) and isinstance(test.left.func, ast.Name)
                    and not test.left.keywords):
                yield (test.left.func.id, [ast.literal_eval(a) for a in test.left.args],
                       ast.literal_eval(test.comparators[0]))
        except (SyntaxError, ValueError, TypeError, RecursionError):
            continue


COMPARE = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Is: operator.is_,
           ast.IsNot: operator.is_not, ast.Gt: operator.gt, ast.Lt: operator.lt,
           ast.GtE: operator.ge, ast.LtE: operator.le}
MATH = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}


def expression(node, env):
    """Interpret only bounded expressions on built-in literals in a disposable worker."""
    ev = lambda n: expression(n, env)
    if isinstance(node, ast.Name):
        require(node.id in env)
        return env[node.id]
    if isinstance(node, (ast.Constant, ast.List, ast.Tuple, ast.Dict)):
        return ast.literal_eval(node)
    if isinstance(node, ast.IfExp):
        return ev(node.body if ev(node.test) else node.orelse)
    if isinstance(node, ast.UnaryOp):
        value = ev(node.operand)
        if isinstance(node.op, ast.Not):
            return not value
        if isinstance(node.op, ast.USub):
            return -value
        raise Unsupported
    if isinstance(node, ast.BoolOp):
        for item in node.values:
            result = ev(item)
            if bool(result) == isinstance(node.op, ast.Or):
                break
        return result
    if isinstance(node, ast.Compare):
        left = ev(node.left)
        for op, item in zip(node.ops, node.comparators):
            right = ev(item)
            if isinstance(op, (ast.In, ast.NotIn)):
                ok = (left in right) == isinstance(op, ast.In)
            else:
                require(type(op) in COMPARE)
                ok = COMPARE[type(op)](left, right)
            if not ok:
                return False
            left = right
        return True
    if isinstance(node, ast.BinOp) and type(node.op) in MATH:
        left, right = ev(node.left), ev(node.right)
        require(all(type(v) in (float, int) for v in (left, right)))
        result = MATH[type(node.op)](left, right)
        require(type(result) != int or result.bit_length() <= 1024)
        return result
    if isinstance(node, ast.Subscript):
        return ev(node.value)[ev(node.slice)]
    if isinstance(node, ast.Call) and not node.keywords:
        if isinstance(node.func, ast.Name) and node.func.id == "len" and len(node.args) == 1:
            require("len" not in env)
            return len(ev(node.args[0]))
        if isinstance(node.func, ast.Attribute) and node.func.attr == "get":
            data = ev(node.func.value)
            require(type(data) is dict)
            return data.get(*(ev(arg) for arg in node.args))
    raise Unsupported


def run_case(fn, args):
    params = fn.args
    require(not (fn.decorator_list or params.vararg or params.kwarg or params.kwonlyargs))
    names = [a.arg for a in params.posonlyargs + params.args]
    require(len(names) == len(args))
    env = dict(zip(names, args))
    return statements(fn.body, env)[1]


def statements(body, env):
    for stmt in body:
        if isinstance(stmt, ast.If):
            branch = stmt.body if expression(stmt.test, env) else stmt.orelse
            returned, value = statements(branch, env)
            if returned:
                return True, value
        elif isinstance(stmt, ast.Return):
            return True, expression(stmt.value, env) if stmt.value else None
        elif isinstance(stmt, ast.Try):
            require(not stmt.finalbody and not stmt.orelse)
            try:
                returned, value = statements(stmt.body, env)
            except (IndexError, KeyError, TypeError, ZeroDivisionError, ValueError) as exc:
                for handler in stmt.handlers:
                    require(not handler.name and isinstance(handler.type, ast.Name))
                    if handler.type.id == type(exc).__name__:
                        returned, value = statements(handler.body, env)
                        break
                else:
                    raise
            if returned:
                return True, value
        elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            env[stmt.targets[0].id] = expression(stmt.value, env)
        elif not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant)):
            raise Unsupported
    return False, None


def restore_functions(source, before, patch, tree, tested):
    """Merge complete replacement functions only when their targets are unambiguous."""
    if not tested or not all(isinstance(n, ast.FunctionDef) for n in before.body + tree.body):
        return patch
    original = {fn.name: fn for fn in before.body}
    proposed = {fn.name: fn for fn in tree.body}
    if (len(original) != len(before.body) or len(proposed) != len(tree.body)
            or not tested <= proposed.keys() <= original.keys()):
        return patch
    lines = source.splitlines(keepends=True)
    for name, fn in reversed(list(original.items())):
        if name not in tested:
            continue
        new = proposed[name]
        if fn.decorator_list or new.decorator_list or ast.dump(fn.args) != ast.dump(new.args):
            return patch
        start, end = fn.lineno - 1, fn.end_lineno - 1
        suffix = lines[end].encode()[fn.end_col_offset:].decode()
        lines[start:end+1] = [ast.get_source_segment(patch, new) + suffix]
    return "".join(lines)


def validate(source, patch, description):
    try:
        compile(patch, "<correction>", "exec", dont_inherit=True)
        tree = ast.parse(patch)
    except (SyntaxError, ValueError, OverflowError, RecursionError):
        return {"syntax": "failed", "tests": "not_run"}
    report = {"syntax": "passed", "tests": "not_run"}
    try:
        before = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return report

    cases = list(examples(description))
    tested = {name for name, _, _ in cases}
    merged = restore_functions(source, before, patch, tree, tested)
    if merged != patch:
        compile(merged, "<merged>", "exec", dont_inherit=True)
        tree = ast.parse(merged)
        report["merged_patch"] = merged

    def declarations(module):
        return [(type(n), n.name, ast.dump(n.args) if hasattr(n, "args") else None)
                for n in ast.walk(module) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]

    if declarations(before) != declarations(tree) or ast.dump(before) == ast.dump(tree):
        return dict(report, preservation="failed")
    report["preservation"] = "signatures_preserved"
    if not all(isinstance(n, ast.FunctionDef) for n in tree.body):
        return report
    functions = {fn.name: fn for fn in tree.body}
    if not cases or len(cases) > 20 or len(functions) != len(tree.body):
        return report
    for fn in before.body:
        if isinstance(fn, ast.FunctionDef) and fn.name not in tested and tested.intersection(functions):
            if ast.dump(fn) != ast.dump(functions[fn.name]):
                return dict(report, preservation="failed")
    failed, skipped = [], 0
    for number, (name, args, expected) in enumerate(cases, 1):
        if name not in functions:
            skipped += 1
            continue
        try:
            actual = run_case(functions[name], args)
            if actual != expected or isinstance(actual, bool) != isinstance(expected, bool):
                failed.append(number)
        except Unsupported:
            skipped += 1
        except (ArithmeticError, LookupError, TypeError, ValueError, AttributeError):
            failed.append(number)
    return dict(report, tests="failed" if failed else "not_run" if skipped else "passed",
                passed=len(cases) - skipped - len(failed), skipped=skipped, failed=failed)


if __name__ == "__main__":
    try:
        print(json.dumps(validate(**json.load(sys.stdin))))
    except Exception:
        print(json.dumps({"syntax": "unknown", "tests": "not_run"}))
