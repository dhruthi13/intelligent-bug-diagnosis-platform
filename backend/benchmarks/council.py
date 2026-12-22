"""Run from backend with python -m benchmarks.council. Only uses synthetic local requests."""
import asyncio
import json
import time

from app.services.evaluation_service import EvaluationService, validate_patch
from app.services.llm_provider_service import LlmProviderAdapter, LlmProviderManager

CASES = [
 ("Ratio", "Keep normal division. Return 0 if divisor is zero. Return None if either argument is None, even when divisor is zero. Examples: ratio(6, 2) == 3; ratio(4, 0) == 0; ratio(None, 0) == None.",
 "def ratio(n, d):\n    return n / d\n","ZeroDivisionError", [([9,2],4.5),([1,0],0),([None,0],None),([0,None],None),([-6,-3],2),([None,3],None)]),
 ("Lookup", "Return the item, supporting valid negative indices. Return None for out-of-bounds indices in either direction, an empty list or a None list. Examples: pick([4], -1) == 4; pick([4], -2) == None; pick(None, 0) == None.",
 "def pick(items, i):\n    return items[i]\n","IndexError", [([[2,3],0],2),([[2,3],-2],2),([[2,3],-3],None),([[0],1],None),([[],0],None),([None,2],None)]),
 ("Price", "Keep zero and positive prices. Return -1 for a missing key, a None dictionary or a None price. Do not change the helper. Examples: price({'cost': 0}) == 0; price({}) == -1; price({'cost': None}) == -1.",
 "def price(row):\n    return row['cost']\n\ndef helper():\n    return 17\n","KeyError", [([{'cost':7}],7),([{'cost':0}],0),([{}],-1),([None],-1),([{'cost':None}],-1),([{'other':1}],-1)])
]


async def score(title, patch):
    """Score delivered code against six checks, some overlapping the prompt examples."""
    _, _, source, _, cases = next(row for row in CASES if row[0] == title)
    name = source.split("(")[0].split()[-1]
    examples = "; ".join(f"{name}({', '.join(map(repr, args))}) == {expected!r}"
                         for args, expected in cases)
    report = await validate_patch(dict(language="Python", original_code=source, description=examples), patch)
    if report.pop("merged_patch", patch).rstrip() != patch.rstrip():
        return {"preservation": "incomplete source", "tests": "not_run"}
    return report


async def main():
    manager = LlmProviderManager()
    adapter = LlmProviderAdapter(manager)
    service = EvaluationService(adapter)
    for model in ("llama3.2:3b", "qwen2.5-coder:7b"):
        manager.configure(dict(provider="ollama", base_url="http://127.0.0.1:11434", model=model))
        warm = await adapter.test_connection("ollama", timeout=120)
        if warm["status"] != "connected":
            raise RuntimeError(warm["message"])
        for title, description, code, error, _ in CASES:
            context = dict(title=title, description=description, language="Python", original_code=code,
                           error_message=error, stack_trace="", affected_file="", line_number=None)
            start = time.perf_counter()
            result = await service.evaluate(["ollama"], context, timeout=180)
            elapsed = round(time.perf_counter() - start, 3)
            card = result["scorecards"][0]
            validation = await score(title, card["proposed_code_patch"])
            print(json.dumps(dict(model=model, title=title, elapsed=elapsed,
                                  validation=validation, card=card)), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
