import asyncio
import json

from app.services.evaluation_service import EvaluationService, validate_patch
from app.services.llm_provider_service import LlmProviderAdapter


SOURCE = "def pick(items, i):\n    return items[i]\n"
GOOD = "def pick(items, i):\n    return items[i] if items and -len(items) <= i < len(items) else None\n"
BAD = GOOD.replace("-len(items)", "0")
CONTEXT = dict(language="Python", original_code=SOURCE,
               description="Keep valid negative indices. pick([4], -1) == 4; pick([], 0) == None")


def check(patch, **kwargs):
    return asyncio.run(validate_patch({**CONTEXT, **kwargs}, patch))


def test_python_checks_are_separate_and_preserve_helpers():
    assert check("def pick(:")["syntax"] == "failed"
    assert check(GOOD.replace("pick", "fetch"))["preservation"] == "failed"
    assert check(BAD)["failed"] == [1]
    helper = "\n# unchanged\ndef helper():\n    return 3\n"
    result = check(GOOD, original_code=SOURCE + helper)
    assert result["merged_patch"] == GOOD + helper
    assert result["tests"] == "passed" and result["passed"] == 2


def test_no_arbitrary_execution_or_unearned_pass(tmp_path):
    marker = tmp_path / "marker"
    proposal = f"def pick(items, i):\n    return open({str(marker)!r}, 'w')"
    assert check(proposal)["tests"] == "not_run"
    assert not marker.exists()
    assert check(GOOD, description="Try normal inputs")["tests"] == "not_run"
    assert check(GOOD, language="unknown")["syntax"] == "not_checked"


class Adapter(LlmProviderAdapter):
    def __init__(self, *patches):
        self.patches = iter(patches)
        self.calls = []

    async def complete(self, provider, prompt, **kwargs):
        self.calls.append((provider, prompt, kwargs))
        patch = next(self.patches)
        response = dict(patch=patch, confidence=1, cause="Missing bounds check", fix="Check bounds")
        return dict(status="success", text=json.dumps(response), response_time_ms=7, output_tokens=10)


def test_single_targeted_repair_and_metrics():
    adapter = Adapter(BAD, GOOD)
    result = asyncio.run(EvaluationService(adapter).evaluate(["ollama", "OLLAMA"], CONTEXT))
    card, = result["scorecards"]
    assert len(adapter.calls) == 2
    assert "i < -len(items) or i >= len(items)" in adapter.calls[0][1]
    assert "Must pass: pick([4], -1)" in adapter.calls[1][1]
    assert card["confidence_score"] is None
    assert card["validation"]["tests"] == "passed"
    assert card["proposed_code_patch"] == GOOD
    assert card["response_time_ms"] == 14 and card["output_tokens"] == 20


def test_high_confidence_cannot_override_failed_examples():
    result = asyncio.run(EvaluationService(Adapter(BAD, BAD)).evaluate(["ollama"], CONTEXT))
    assert result["consensus"]["status"] == "no_successful_responses"
    assert result["scorecards"][0]["proposed_code_patch"] == ""


def test_debate_reuses_last_round_without_requesting_consensus():
    adapter = Adapter(GOOD, GOOD)
    result = asyncio.run(EvaluationService(adapter).debate(["ollama", "ollama"], CONTEXT, 2))
    assert len(adapter.calls) == 2
    assert "prior_round_findings" in adapter.calls[-1][1]
    card, = result["final_evaluation"]["scorecards"]
    assert card["confidence_source"] == "model"
    assert card["validation"]["passed"] == 2
    assert card["proposed_code_patch"] == result["rounds"][-1]["findings"][0]["finding"]["patch"]


def test_empty_list_is_distinct_from_none():
    wrong = GOOD.replace("else None", "else []")
    assert check(wrong)["failed"] == [2]
    assert check(GOOD)["tests"] == "passed"


def test_explicit_empty_list_rule_becomes_a_check_without_changing_original_request():
    context = dict(CONTEXT, description="Return None for an empty list.")
    adapter = Adapter(GOOD.replace("else None", "else []"), GOOD)
    result = asyncio.run(EvaluationService(adapter).evaluate(["ollama"], context))
    assert "pick([], 0) == None" in adapter.calls[0][1]
    assert result["context"]["description"] == "Return None for an empty list."
    assert result["scorecards"][0]["validation"]["passed"] == 1
    assert result["scorecards"][0]["validation"]["repair_attempted"]

