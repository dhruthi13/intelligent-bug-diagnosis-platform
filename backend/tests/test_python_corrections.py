import asyncio
import json
import subprocess
import sys
from unittest.mock import AsyncMock

import pytest

from app.services.code_fix_service import CodeFixService


def run_fixture(tmp_path, code, checks):
    # Only run these fixed, reviewed examples. Never execute submitted or remote code.
    compile(code, "<fixture>", "exec")
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code + "\n" + checks],
                            cwd=tmp_path, capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("error,body,expected,checks", [
    ("ZeroDivisionError", "return x / y", "Return 0 if the denominator is zero",
     "assert f(12,0)==0 and f(12,-3)==-4"),
    ("ZeroDivisionError", "return x / y", "Handle gracefully",
     "assert f(3,0) is None and f(4,2)==2"),
    ("IndexError", "return x[y]", "Return -1 if out of bounds",
     "assert f([],0)==-1 and f([5],1)==-1 and f([5],-1)==5 and f([5],-2)==-1"),
    ("KeyError", "return x[y]", "Return 'missing' when absent",
     "assert f({},'k')=='missing' and f({'k':False},'k') is False"),
    ("AttributeError", "return x.name", "Return 'guest'",
     "assert f(object(),0)=='guest' and f(type('A',(),{'name':'Ada'})(),0)=='Ada'"),
    ("Null reference", "return x.upper()", "Return an empty string",
     "assert f(None,0)=='' and f('test',0)=='TEST'"),
    ("TypeError", "return x+y", "Return None for incompatible types",
     "assert f(1,'b') is None and f(2,3)==5"),
    ("TypeError", "return 'age: ' + x", "Convert x to a string",
     "assert f(21,0)=='age: 21' and f('21',0)=='age: 21'"),
    ("ValueError", "return int(x)", "Return 0",
     "assert f('bad',0)==0 and f('12',0)==12"),
    ("NameError: name 'totla' is not defined", "total = x + y\n    return totla", "",
     "assert f(1,2)==3"),
    ("Off-by-one", "out = []\n    for i in range(len(x)+1):\n        out.append(x[i])\n    return out", "",
     "assert f([],0)==[] and f([1,2],0)==[1,2]"),
])
def test_behavior(tmp_path, error, body, expected, checks):
    unrelated = "\n\n# untouched\ndef other():\n    return 17\n"
    source = "def f(x,y):\n    " + body + unrelated
    result = CodeFixService().generate(dict(language="Python", original_code=source, error_message=error,
                                            expected_behavior=expected, description="Handle gracefully"))
    assert result["status"] == "completed"
    code = result["corrected_code"]
    assert code.startswith("def f(x,y):") and code.endswith(unrelated)
    run_fixture(tmp_path, code, checks + "\nassert other()==17")


def test_syntax_and_print(tmp_path):
    service = CodeFixService()
    syntax = service.generate(dict(language="Python", original_code="def greet(name)\n    return name"))
    run_fixture(tmp_path, syntax["corrected_code"], "assert greet('Jo') == 'Jo'")
    result = service.generate(dict(language="Python", original_code="items = [1, 2]\nprint(items[3])\nprint('done')",
                                   error_message="IndexError", description="Print 'out of bounds'"))
    assert run_fixture(tmp_path, result["corrected_code"], "") == "out of bounds\ndone\n"


def test_preset_and_override(tmp_path):
    service = CodeFixService()
    request = dict(language="Python", preset_id="python-div-zero")
    run_fixture(tmp_path, service.generate(request)["corrected_code"], "assert average([]) is None and average([2,4])==3")
    result = service.generate(dict(**request, description="Return -1", expected_behavior="Return 0"))
    run_fixture(tmp_path, result["corrected_code"], "assert average([])==0 and average([2,4])==3")


@pytest.mark.parametrize("error,source", [
    ("IndexError", "return items[0] + items[1]"),
    ("TypeError", "return unsupported(x)"),
    ("NameError", "return missing"),
    ("SyntaxError", "return x +"),
    ("IndexError", "return lookup['name']"),
])
def test_unknown_fails_closed(error, source):
    result = CodeFixService().generate(dict(language="Python", original_code="def f():\n    " + source,
                                            error_message=error))
    assert result["status"] == "insufficient_evidence"
    assert not result["corrected_code"] and not result["unified_diff"]


def test_provider_fallback(monkeypatch):
    from app.main import app, generate_code_fix
    from app.schemas.bug import CodeFixGenerateRequest

    monkeypatch.setattr(app.state, "rag_service", None)
    monkeypatch.setattr(app.state.llm_provider_manager, "status", lambda: {"ollama": {"available": True}})
    adapter = AsyncMock()
    monkeypatch.setattr(app.state.llm_provider_adapter, "complete", adapter)
    source = "def first(xs):\n    return xs.pop(0)"
    fixed = "def first(xs):\n    return xs.pop(0) if xs else None"

    def generate(code=source, provider="ollama"):
        payload = CodeFixGenerateRequest(language="Python", original_code=code, provider=provider,
                                         expected_behavior="Return None", error_message="IndexError", line_number=2)
        return asyncio.run(generate_code_fix(payload, user=None))

    assert generate(provider=None)["status"] == "insufficient_evidence"
    assert generate(provider="disabled")["status"] == "insufficient_evidence"
    assert generate("def first(xs):\n    return xs[0]")["status"] == "completed"
    adapter.assert_not_awaited()
    adapter.return_value = {"status":"success", "text":json.dumps({"corrected_code": fixed})}
    result = generate()
    assert result["corrected_code"] == fixed and result["provider"] == "ollama"
    assert "Expected behavior=Return None" in adapter.call_args.args[1]
    for bad in ("invalid", "[]", '{"corrected_code":"return 1"}', '{"corrected_code":"def other(): pass"}'):
        adapter.return_value = {"status":"success", "text":bad}
        assert generate()["status"] == "insufficient_evidence"
    adapter.side_effect = TimeoutError()
    assert generate()["status"] == "insufficient_evidence"
