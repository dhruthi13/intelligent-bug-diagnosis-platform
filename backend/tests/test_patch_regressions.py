import pytest

from app.agents.agent_orchestrator import AgentOrchestrator
from app.agents.duplicate_detection_agent import DuplicateDetectionAgent
from app.agents.triage_agent import TriageAgent
from benchmarks.remediation import CASES


@pytest.mark.parametrize("title,log,expected", [
    ("Incorrect toolbar spacing", "", "low"),
    ("Wrong invoice total and cosmetic alignment", "", "medium"),
    ("", "SIGABRT (core dumped)", "high"),
    ("Cosmetic alignment", "Segmentation fault", "high"),
    ("Data loss", "SIGSEGV", "critical"),
])
def test_impact(title, log, expected):
    result = TriageAgent().analyze(dict(title=title, error_logs=log))
    assert result["severity"] == expected


def test_duplicate_requires_distinct_evidence():
    agent = DuplicateDetectionAgent()
    report = dict(title="Null pointer parsing WidgetFactory configuration", component="Parser")
    match = dict(title="NPE parsing WidgetFactory configuration", bug_id="a", similarity_score=.72)
    assert agent.analyze(report, [match])["is_duplicate"]
    assert not agent.analyze(report, [match], likely_duplicate_threshold=.9)["is_duplicate"]
    assert not agent.analyze(report, [match, dict(match, bug_id="b", similarity_score=.69)])["is_duplicate"]
    assert not agent.analyze(report, [dict(match, metadata={"component": "Editor"})])["is_duplicate"]
    assert not agent.analyze(dict(title="Export zipped tenant billing records"),
                             [dict(match, title="Import zipped tenant billing records")])["is_duplicate"]
    assert not agent.analyze(dict(title="Request fails with 0 rows"),
                             [dict(match, title="Request fails with timeout")])["matching_bugs"]


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_patch_guidance_without_history(case):
    title, contract, _, _, cause, terms, validation = case
    result = AgentOrchestrator().run(dict(title=title, description=title, expected_behavior=contract))
    assert not result["agent_failures"]
    assert cause in result["root_cause_analysis"]["root_cause_hypotheses"][0]["hypothesis"].lower()
    action = result["remediation"]["recommendations"][0]
    assert all(term in action["recommendation_description"].lower() for term in terms)
    assert validation in " ".join(action["validation_steps"]).lower()
    assert contract in action["implementation_guidance"]
    assert not action["supporting_historical_bugs"]
