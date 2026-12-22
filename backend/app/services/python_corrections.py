"""Conservative source edits for a single reported Python defect. Never run user code."""
import ast
import builtins
import re
from difflib import SequenceMatcher


PATTERNS = {
    "ZeroDivisionError": r"zero\s*division|(?:divi(?:de[ds]?|ding|sion)|modulo)\s+by\s+(?:zero|0)\b|zero divisor",
    "IndexError": r"index\s*error|index out of (?:range|bounds)|invalid index",
    "KeyError": r"key\s*error|missing (?:dictionary |dict )?key|key not found",
    "AttributeError": r"attribute\s*error|has no attribute|null[ -]?(?:reference|pointer)|nonetype",
    "TypeError": r"type\s*error|unsupported operand type|can only concatenate",
    "ValueError": r"value\s*error|invalid literal for int|could not convert string to float",
    "NameError": r"name\s*error|name .+ is not defined|undefined variable",
    "Off-by-one": r"off[ -]by[ -]one",
}


def _proposal(code, defect, reason, validation):
    compile(code, "<proposal>", "exec", dont_inherit=True)
    return dict(corrected_code=code, defect_type=defect, explanation=reason,
                changes=[reason], validation_steps=validation)


def _replace(source, node, replacement):
    # Python AST column offsets are UTF-8 bytes, not character indices.
    lines = source.encode().splitlines(keepends=True)
    start, end = node.lineno - 1, node.end_lineno - 1
    lines[start:end + 1] = [lines[start][:node.col_offset] + replacement.encode()
                            + lines[end][node.end_col_offset:]]
    return b"".join(lines).decode()


def _fallback(payload):
    # Only emit literals. A request for custom logic must go through the provider.
    for key in ("expected_behavior", "description", "title"):
        text = (payload.get(key) or "").strip()
        if not text:
            continue
        if key == "expected_behavior" and re.fullmatch(r"None|null|zero|-?\d+(?:\.\d+)?|true|false", text, re.I):
            text = "return " + text
        if re.search(r"\b(?:should|must|please) (?:re-?raise|throw|raise|skip|retry|clamp|exit)\b", text, re.I):
            return None
        match = re.search(
            r"""\b(return|use|default to|fall back to|print|display|show)\s+(?:(?:the |a )?(?:message|value)\s+)?"""
            r"""("[^"\n]*"|'[^'\n]*'|-?\d+(?:\.\d+)?\b|None\b|null\b|true\b|false\b|zero\b|"""
            r"""(?:an? )?empty (?:list|string|dict(?:ionary)?)\b|\[\]|\{\})""", text, re.I)
        if match:
            if re.search(r"(?:do not|never|shouldn't)\s*$", text[:match.start()], re.I):
                return None
            action, value = match.groups()
            value = re.sub(r"^an? ", "", value, flags=re.I)
            aliases = {"none": "None", "null": "None", "true": "True", "false": "False",
                       "zero": "0", "empty string": "''", "empty list": "[]",
                       "empty dictionary": "{}", "empty dict": "{}"}
            literal = repr(ast.literal_eval(aliases.get(value.lower(), value)))
            return literal, action.lower() in ("print", "display", "show")
        if re.search(r"\b(?:return|print|display|show|default to)\s+", text, re.I):
            if re.search(r"\b(?:a |an )?(?:friendly |clear |meaningful |helpful |error )*message\b", text, re.I):
                return "'Invalid input'", bool(re.search(r"\b(print|display|show)\b", text, re.I))
            return None
        if re.search(r"\b(?:clamp|retry|skip|first element|last element|first item|last item)\b", text, re.I):
            return None
    return "None", False


def _syntax(source, error):
    if error.msg != "expected ':'" or not error.lineno:
        return None
    lines = source.splitlines(keepends=True)
    line = lines[error.lineno - 1]
    at = error.offset - 1
    lines[error.lineno - 1] = line[:at] + ":" + line[at:]
    return _proposal("".join(lines), "SyntaxError", f"Inserted the missing colon on line {error.lineno}.",
                     ["Compile the module.", "Exercise the repaired block."])


def _name_fix(source, tree, context, line):
    match = re.search(r"""name ['"](\w+)['"] is not defined""", context)
    edits = []
    for scope in ast.walk(tree):
        if not isinstance(scope, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        names = set()
        if not isinstance(scope, ast.Module):
            names.update(a.arg for a in (*scope.args.posonlyargs, *scope.args.args, *scope.args.kwonlyargs))
        for stmt in scope.body:
            if isinstance(stmt, (ast.Return, ast.Expr, ast.Assign)):
                for node in ast.walk(stmt.value):
                    if not isinstance(node, ast.Name) or not isinstance(node.ctx, ast.Load):
                        continue
                    if node.id in names or hasattr(builtins, node.id) or (line and node.lineno != line):
                        continue
                    if match and node.id != match[1]:
                        continue
                    close = [n for n in names if SequenceMatcher(None, node.id, n).ratio() >= .74]
                    if len(close) == 1:
                        edits.append((node, close[0]))
            if isinstance(stmt, ast.Assign):
                names.update(target.id for target in stmt.targets if isinstance(target, ast.Name))
    if len(edits) != 1:
        return None
    node, name = edits[0]
    return _proposal(_replace(source, node, name), "NameError",
                     f"Changed {node.id} to the in-scope name {name} on line {node.lineno}.",
                     [f"Verify {name} is the intended value.", "Exercise the previously failing path."])


def _loop_fix(source, tree, line, context):
    matches = []
    for loop in ast.walk(tree):
        if not isinstance(loop, ast.For) or not isinstance(loop.target, ast.Name):
            continue
        call = loop.iter
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name) or call.func.id != "range":
            continue
        if len(call.args) not in (1, 2):
            continue
        stop = call.args[-1]
        if not (isinstance(stop, ast.BinOp) and isinstance(stop.right, ast.Constant) and stop.right.value == 1):
            continue
        length = stop.left
        if not _length(length):
            continue
        if not isinstance(stop.op, ast.Add) and not (isinstance(stop.op, ast.Sub)
                and re.search(r"include.*last|skip.*last|miss.*last", context, re.I)):
            continue
        name = length.args[0].id
        if any(isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == name
               and isinstance(n.slice, ast.Name) and n.slice.id == loop.target.id
               and (not line or line in (n.lineno, loop.lineno)) for n in ast.walk(loop)):
            matches.append((stop, length, name))
    if len(matches) != 1:
        return None
    stop, length, name = matches[0]
    return _proposal(_replace(source, stop, ast.get_source_segment(source, length)), "Off-by-one",
                     f"Use len({name}) as the exclusive range limit on line {stop.lineno}.",
                     ["Check empty and single-element inputs.", "Confirm the last valid index is visited once."])


def _length(node):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len"
            and len(node.args) == 1 and isinstance(node.args[0], ast.Name) and not node.keywords)


def _simple(node):
    return isinstance(node, (ast.Name, ast.Constant)) or (
        isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant))


def _matches(expr, defect):
    if defect == "ZeroDivisionError":
        return (isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Div, ast.FloorDiv, ast.Mod))
                and not (isinstance(expr.left, ast.Constant) and isinstance(expr.left.value, (str, bytes)))
                and (isinstance(expr.right, ast.Name) or _length(expr.right)))
    if defect in ("IndexError", "KeyError"):
        if not isinstance(expr, ast.Subscript) or not _simple(expr.slice):
            return False
        if defect == "IndexError":
            return (isinstance(expr.value, (ast.Name, ast.List, ast.Tuple))
                    and (isinstance(expr.slice, ast.Name) or isinstance(ast.literal_eval(expr.slice), int)))
        return isinstance(expr.value, (ast.Name, ast.Dict))
    if defect == "AttributeError":
        return (isinstance(expr, ast.Attribute) and isinstance(expr.value, ast.Name)
                or isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute)
                and isinstance(expr.func.value, ast.Name) and all(_simple(a) for a in expr.args) and not expr.keywords)
    if defect == "TypeError" and isinstance(expr, ast.Subscript):
        return isinstance(expr.value, ast.Name) and _simple(expr.slice)
    if defect == "TypeError" and isinstance(expr, ast.BinOp):
        return _simple(expr.left) and _simple(expr.right)
    if defect in ("ValueError", "TypeError"):
        return (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)
                and (expr.func.id in ("int", "float") or (defect == "TypeError" and expr.func.id == "len"))
                and len(expr.args) == 1 and _simple(expr.args[0]))
    return False


def _repair(source, tree, defect, payload):
    line = payload.get("line_number")
    candidates = []
    already_handled = {
        stmt for block in ast.walk(tree) if isinstance(block, ast.Try)
        if any(h.type is None or isinstance(h.type, ast.Name) and h.type.id in (defect, "Exception")
               for h in block.handlers)
        for stmt in block.body
    }
    for stmt in ast.walk(tree):
        if stmt in already_handled or not isinstance(stmt, (ast.Return, ast.Assign, ast.AnnAssign, ast.Expr)):
            continue
        if line and not stmt.lineno <= line <= stmt.end_lineno:
            continue
        expr = stmt.value
        printing = (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)
                    and expr.func.id == "print" and len(expr.args) == 1 and not expr.keywords)
        if printing:
            expr = expr.args[0]
        if _matches(expr, defect):
            candidates.append((stmt, expr, printing))
    if len(candidates) != 1:
        return None
    stmt, expr, printing = candidates[0]
    intent = payload.get("expected_behavior") or payload.get("description") or ""
    if (defect == "TypeError" and isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add)
            and re.search(r"concatenat|convert .*to (?:a )?str|as (?:a )?string", intent, re.I)):
        for literal, other in ((expr.left, expr.right), (expr.right, expr.left)):
            if isinstance(literal, ast.Constant) and isinstance(literal.value, str) and isinstance(other, ast.Name):
                return _proposal(_replace(source, other, f"str({other.id})"), defect,
                                 f"Convert {other.id} to text before concatenation on line {expr.lineno}.",
                                 ["Check string and numeric inputs against the expected text."])
    fallback = _fallback(payload)
    if fallback is None:
        return None
    value, show = fallback
    original = ast.get_source_segment(source, expr)
    boundary = defect
    if defect == "ZeroDivisionError":
        divisor = ast.get_source_segment(source, expr.right)
        boundary = f"{divisor} == 0"
        guard = f"{divisor} != 0"
    elif defect == "IndexError" and isinstance(expr.value, ast.Name):
        index = ast.get_source_segment(source, expr.slice)
        seq = expr.value.id
        boundary = f"an out-of-range index into {seq}"
        guard = f"-len({seq}) <= {index} < len({seq})"
    else:
        guard = None
    if guard and not (show and not printing):
        code = _replace(source, expr, f"({original} if {guard} else {value})")
    else:
        # Catch only the reported exception, around one simple statement.
        line_text = source.splitlines()[stmt.lineno - 1]
        if stmt.lineno != stmt.end_lineno or line_text.encode()[stmt.end_col_offset:].strip().startswith(b";"):
            return None
        if isinstance(stmt, ast.Return):
            action = f"return {value}"
        elif printing or isinstance(stmt, ast.Expr):
            action = f"print({value})"
        elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            action = f"{stmt.targets[0].id} = {value}"
        else:
            return None
        prefix = line_text.encode()[:stmt.col_offset].decode()
        indent = prefix[:len(prefix) - len(prefix.lstrip())]
        unit = "\t" if "\t" in indent else "    "
        nl = "\r\n" if "\r\n" in source else "\n"
        start = ""
        if prefix.strip():
            if not prefix.rstrip().endswith(":"):
                return None
            indent += unit
            start = nl + indent
        body = nl + indent + unit
        if show and not printing and not isinstance(stmt, ast.Expr):
            action = f"print({value})" + body + action.removesuffix(value) + "None"
        replacement = f"{start}try:{body}{ast.get_source_segment(source, stmt)}{nl}{indent}except {defect}:{body}{action}"
        code = _replace(source, stmt, replacement)
    return _proposal(code, defect, f"Handle {boundary} on line {stmt.lineno} with a fallback of {value}.",
                     [f"Test {boundary} and verify {value} without an uncaught exception.",
                      "Confirm valid inputs still produce the original output."])


def propose_python(source, payload):
    if not source.strip():
        return None
    try:
        try:
            tree = ast.parse(source)
        except SyntaxError as error:
            return _syntax(source, error)
        context = " ".join(payload.get(k) or "" for k in
                           ("error_message", "stack_trace", "title", "description", "expected_behavior"))
        # Prefer an explicit exception in the error over incidental words in the report.
        error = payload.get("error_message") or ""
        defect = next((kind for kind in PATTERNS if error.lower().startswith(kind.lower())), None)
        if not defect:
            defect = next((kind for kind, pattern in PATTERNS.items() if re.search(pattern, context, re.I)), None)
        line = payload.get("line_number")
        if defect == "NameError":
            return _name_fix(source, tree, context, line)
        if defect in ("IndexError", "Off-by-one"):
            loop = _loop_fix(source, tree, line, context)
            if loop or defect == "Off-by-one":
                return loop
        return _repair(source, tree, defect, payload) if defect else None
    except (ValueError, TypeError, SyntaxError, RecursionError, OverflowError):
        return None
