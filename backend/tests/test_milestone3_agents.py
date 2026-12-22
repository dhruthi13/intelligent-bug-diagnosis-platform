import uuid
from fastapi.testclient import TestClient

from app.agents.agent_orchestrator import AgentOrchestrator
from app.agents.duplicate_detection_agent import DuplicateDetectionAgent
from app.agents.remediation_agent import RemediationAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.main import app


client = TestClient(app)


def _auth_headers():
    uname = f"m3_{uuid.uuid4().hex[:8]}"
    res = client.post("/api/auth/register", json={
        "username": uname,
        "email": f"{uname}@example.local",
        "password": "correct-horse-battery",
    })
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.cookies['bugsense_session']}"}


def historical(score=0.82, bug_id="HIST-100"):
    return [{
        "bug_id": bug_id,
        "title": "Database pool exhausted after retry loop",
        "description": "Repeated retries exhausted available database connections.",
        "resolution": "Bound retries and release connections in a finally block.",
        "similarity_score": score,
        "metadata": {"component": "Database"},
    }]


def test_root_cause_known_historical_evidence():
    result = RootCauseAgent().analyze(
        {
            "title": "Database timeout",
            "description": "Repeated retries exhaust the database pool.",
            "error_logs": "TimeoutError: pool exhausted",
        },
        historical(),
        triage={"affected_component": "Database"},
        log_analysis={"exception_type": "TimeoutError", "error_message": "pool exhausted"},
    )
    assert result["status"] in {"completed", "partial"}
    assert result["root_cause_hypotheses"]
    assert result["historical_bug_ids"] == ["HIST-100"]


def test_root_cause_insufficient_and_missing_stack():
    result = RootCauseAgent().analyze(
        {"title": "Minor problem", "description": "Something unusual happened.", "stack_trace": ""},
        [],
    )
    assert result["status"] == "insufficient_evidence"
    assert result["root_cause_hypotheses"] == []


def test_duplicate_likely_related_and_unrelated():
    agent = DuplicateDetectionAgent()
    likely = agent.analyze({"bug_id": "NEW-1"}, historical(0.91))
    related = agent.analyze({"bug_id": "NEW-2"}, historical(0.62))
    unrelated = agent.analyze({"bug_id": "NEW-3"}, historical(0.20))
    assert likely["duplicate_status"] == "Likely Duplicate"
    assert likely["is_duplicate"] is True
    assert related["duplicate_status"] == "Related Issue"
    assert unrelated["duplicate_status"] == "New / No Significant Match"


def test_duplicate_threshold_is_configurable():
    result = DuplicateDetectionAgent().analyze(
        {"bug_id": "NEW-4"},
        historical(0.70),
        likely_duplicate_threshold=0.60,
        related_issue_threshold=0.50,
    )
    assert result["duplicate_status"] == "Likely Duplicate"


def test_duplicate_multiple_matches_and_no_matches():
    matches = historical(0.88, "HIST-1") + historical(0.58, "HIST-2")
    result = DuplicateDetectionAgent().analyze({"bug_id": "NEW-5"}, matches)
    assert len(result["matching_bugs"]) == 2
    empty = DuplicateDetectionAgent().analyze({"bug_id": "NEW-6"}, [])
    assert empty["matching_bugs"] == []
    assert empty["duplicate_status"] == "New / No Significant Match"


def test_remediation_uses_historical_and_root_cause():
    result = RemediationAgent().analyze(
        {"title": "Pool timeout", "description": "The database pool is exhausted."},
        historical(),
        root_cause={"historical_bug_ids": ["HIST-100"]},
        log_analysis={"exception_type": "TimeoutError", "confidence_score": 0.75},
        duplicate={"duplicate_status": "Related Issue"},
    )
    assert result["status"] in {"completed", "partial"}
    assert len(result["recommendations"]) >= 2
    assert any(item["evidence_type"] == "historical_evidence" for item in result["recommendations"])
    assert result["explanation"]


def test_remediation_missing_upstream_evidence():
    result = RemediationAgent().analyze(
        {"title": "Unknown issue", "description": "No details are available."},
        [],
        root_cause={},
        log_analysis={},
        duplicate={},
    )
    assert result["status"] == "insufficient_evidence"
    assert result["recommendations"][0]["evidence_type"] == "general_best_practice"


def test_retrieval_failure_is_reported_and_pipeline_continues():
    class FailingRAG:
        def search(self, *args, **kwargs):
            raise RuntimeError("vector store unavailable")

        def search_submitted_bugs(self, *args, **kwargs):
            raise RuntimeError("submitted vector store unavailable")

    orchestrator = AgentOrchestrator(FailingRAG())
    result = orchestrator.run({
        "bug_id": "BUG-RAG-FAIL",
        "title": "Database timeout",
        "description": "The database query times out.",
        "component": "Database",
    })
    assert result["analysis_status"] == "partial"
    assert {failure["agent"] for failure in result["agent_failures"]} >= {
        "historical_retrieval",
        "submitted_bug_retrieval",
    }
    assert result["triage_analysis"]
    assert result["root_cause_analysis"]["status"] in {"partial", "insufficient_evidence"}


def test_seeded_duplicate_classification_metrics(capsys):
    pairs = [
        (0.90, "Likely Duplicate"),
        (0.82, "Likely Duplicate"),
        (0.62, "Related Issue"),
        (0.58, "Related Issue"),
        (0.20, "New / No Significant Match"),
        (0.10, "New / No Significant Match"),
    ]
    correct = 0
    agent = DuplicateDetectionAgent()
    for score, expected in pairs:
        result = agent.analyze(
            {"bug_id": "SEEDED-NEW"},
            historical(score, f"SEEDED-HIST-{score}"),
        )
        if result["duplicate_status"] == expected:
            correct += 1
    metrics = {
        "duplicate_classification_accuracy": round(correct / len(pairs), 4),
        "evaluated_pairs": len(pairs),
        "correct_pairs": correct,
    }
    print(metrics)


def test_orchestrator_partial_failure_preserves_outputs(monkeypatch):
    orchestrator = AgentOrchestrator()
    monkeypatch.setattr(
        orchestrator.agents["log_analysis"],
        "analyze",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("parser failure")),
    )
    result = orchestrator.run(
        {
            "bug_id": "BUG-PARTIAL",
            "title": "Database timeout",
            "description": "The database query repeatedly times out.",
            "component": "Database",
        },
        historical(),
    )
    assert result["analysis_status"] == "partial"
    assert result["triage_analysis"]["affected_component"] == "Database"
    assert result["root_cause_analysis"]["status"] in {"completed", "partial", "insufficient_evidence"}
    assert result["duplicate_detection"]["matching_bugs"]
    assert result["remediation"]["recommendations"]


def test_api_persists_and_retrieves_milestone3_findings():
    headers = _auth_headers()
    response = client.post("/api/bugs", json={
        "title": "Database timeout after repeated retry",
        "description": "The database pool becomes exhausted after repeated connection retry attempts.",
        "language": "Python",
        "project_name": "Core Service",
        "component": "Database",
        "severity": "high",
        "priority": "high",
        "error_logs": "TimeoutError: database pool exhausted",
        "stack_trace": '  File "/app/db.py", line 42, in retry',
    }, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["root_cause_analysis"] is not None
    assert body["duplicate_detection"] is not None
    assert body["remediation"] is not None

    detail = client.get(f"/api/bugs/{body['bug_id']}/analysis", headers=headers)
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["root_cause_analysis"]["status"]
    assert "duplicate_status" in detail_body["duplicate_detection"]
    assert "recommendations" in detail_body["remediation"]


def test_retry_analysis_endpoint():
    headers = _auth_headers()
    created = client.post("/api/bugs", json={
        "title": "Retry analysis behavior",
        "description": "A submit issue needs a complete diagnosis and remediation analysis.",
        "component": "API",
    }, headers=headers)
    assert created.status_code == 200
    retried = client.post(f"/api/bugs/{created.json()['bug_id']}/analysis/retry", headers=headers)
    assert retried.status_code == 200
    assert retried.json()["root_cause_analysis"] is not None
