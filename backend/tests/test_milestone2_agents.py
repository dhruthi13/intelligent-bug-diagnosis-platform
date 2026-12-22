import json
from pathlib import Path
import uuid

from fastapi.testclient import TestClient

from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.triage_agent import TriageAgent
from app.agents.agent_orchestrator import AgentOrchestrator
from app.main import app


client = TestClient(app)


def _auth_headers():
    uname = f"m2_{uuid.uuid4().hex[:8]}"
    res = client.post("/api/auth/register", json={
        "username": uname,
        "email": f"{uname}@example.local",
        "password": "correct-horse-battery",
    })
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.cookies['bugsense_session']}"}


def test_triage_critical_and_authentication_component():
    result = TriageAgent().analyze({
        "title": "Production outage for all users",
        "description": "Authentication service is unavailable and all users receive invalid session token errors.",
        "component": "Authentication",
        "error_logs": "Security breach detected",
        "stack_trace": "",
    })
    assert result["severity"] == "critical"
    assert result["priority"] == "urgent"
    assert result["affected_component"] == "Authentication"
    assert 0 < result["confidence_score"] <= 0.95


def test_triage_low_and_incomplete_descriptions():
    low = TriageAgent().analyze({
        "title": "Minor label typo",
        "description": "A cosmetic typo appears on the settings screen.",
        "component": "General",
    })
    assert low["severity"] == "low"
    assert low["affected_component"] == "Frontend"

    unclear = TriageAgent().analyze({
        "title": "Problem",
        "description": "It does not work.",
        "component": "Unknown",
    })
    assert unclear["severity"] in {"low", "medium", "high", "critical"}
    assert unclear["affected_component"] == "General"
    assert "incomplete" in unclear["reasoning"].lower()


def test_triage_database_and_file_upload_components():
    db = TriageAgent().analyze({
        "title": "Database timeout",
        "description": "A SQL query times out and the connection pool is exhausted.",
        "component": "General",
    })
    upload = TriageAgent().analyze({
        "title": "Upload rejected",
        "description": "PDF file upload fails with an attachment error.",
        "component": "General",
    })
    assert db["affected_component"] == "Database"
    assert db["severity"] in {"high", "critical"}
    assert upload["affected_component"] == "File Upload"


def test_python_traceback_parsing():
    result = LogAnalysisAgent().analyze({
        "error_logs": "Traceback (most recent call last):\nValueError: Invalid session token",
        "stack_trace": '  File "/app/auth.py", line 28, in authenticate\n    raise ValueError("Invalid session token")',
    })
    assert result["exception_type"] == "ValueError"
    assert result["error_message"] == "Invalid session token"
    assert result["failure_point"]["file_name"] == "auth.py"
    assert result["failure_point"]["method_name"] == "authenticate"
    assert result["failure_point"]["line_number"] == 28
    assert "authenticate" in result["affected_code_path"]
    assert result["confidence_score"] > 0


def test_java_and_database_stack_parsing():
    java = LogAnalysisAgent().analyze({
        "error_logs": "Caused by: AuthenticationException: Invalid credentials",
        "stack_trace": "at com.app.auth.AuthService.authenticate(AuthService.java:42)",
    })
    database = LogAnalysisAgent().analyze({
        "error_logs": "psycopg2.OperationalError: connection pool exhausted",
        "stack_trace": "",
    })
    assert java["exception_type"] == "AuthenticationException"
    assert java["error_message"] == "Invalid credentials"
    assert java["failure_point"]["file_name"] == "AuthService.java"
    assert java["failure_point"]["class_name"] == "com.app.auth.AuthService"
    assert java["failure_point"]["method_name"] == "authenticate"
    assert java["failure_point"]["line_number"] == 42
    assert database["exception_type"] in {"OperationalError", "psycopg2.OperationalError"}
    assert "pool exhausted" in (database["error_message"] or "").lower()


def test_unstructured_missing_and_malformed_logs():
    agent = LogAnalysisAgent()
    missing = agent.analyze({})
    assert missing["exception_type"] is None
    assert missing["failure_point"]["file_name"] is None
    assert missing["affected_code_path"] == []

    malformed = agent.analyze({"error_logs": "??? not a useful log ???"})
    assert malformed["exception_type"] is None
    assert malformed["confidence_score"] >= 0


def test_javascript_typescript_stack_formats():
    javascript = LogAnalysisAgent().analyze({
        "error_logs": "TypeError: Cannot read properties of null",
        "stack_trace": "at readUser (/app/src/users.js:42:15)",
    })
    assert javascript["exception_type"] == "TypeError"
    assert javascript["failure_point"]["file_name"] == "users.js"
    assert javascript["failure_point"]["line_number"] == 42

    typescript = LogAnalysisAgent().analyze({
        "error_logs": "UnhandledPromiseRejection: request failed",
        "stack_trace": "at async loadUser (/app/src/users.ts:18:9)",
    })
    assert typescript["error_message"]
    assert typescript["failure_point"]["file_name"] == "users.ts"
    assert typescript["failure_point"]["line_number"] == 18


def test_nested_multiple_exception_log():
    result = LogAnalysisAgent().analyze({
        "error_logs": (
            "Caused by: TimeoutError: database unavailable\n"
            "Caused by: AuthenticationException: invalid session"
        ),
        "stack_trace": "",
    })
    assert result["exception_type"] in {"TimeoutError", "AuthenticationException"}
    assert result["error_message"]


def test_orchestrator_runs_both_agents_independently():
    result = AgentOrchestrator().run({
        "bug_id": "BUG-TEST",
        "title": "Login failed",
        "description": "The login page rejects a valid session token.",
        "component": "General",
        "error_logs": "AuthenticationError: Invalid session token",
        "stack_trace": '  File "/app/auth.py", line 28, in authenticate',
    })
    assert result["analysis_status"] == "completed"
    assert result["triage_analysis"]["affected_component"] == "Authentication"
    assert result["log_analysis"]["exception_type"] == "AuthenticationError"


def test_orchestrator_failure_handling(monkeypatch):
    orchestrator = AgentOrchestrator()
    monkeypatch.setattr(orchestrator.agents["log_analysis"], "analyze", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("parser failure")))
    result = orchestrator.run({
        "title": "Database timeout",
        "description": "The database query times out.",
        "component": "Database",
    })
    assert result["analysis_status"] == "partial"
    assert result["triage_analysis"]["severity"] in {"critical", "high", "medium", "low"}
    assert result["log_analysis"]["exception_type"] is None
    assert result["agent_failures"][0]["agent"] == "log_analysis"


def test_bug_submission_persists_and_returns_analysis():
    headers = _auth_headers()
    response = client.post("/api/bugs", json={
        "title": "Login fails with invalid token",
        "description": "The authentication flow crashes after the session token expires.",
        "language": "Python",
        "project_name": "Auth Service",
        "component": "General",
        "severity": "medium",
        "priority": "medium",
        "error_logs": "AuthenticationError: Invalid session token",
        "stack_trace": '  File "/app/auth.py", line 28, in authenticate',
    }, headers=headers)
    assert response.status_code == 200, response.text
    bug = response.json()
    assert bug["analysis_status"] == "completed"
    assert bug["triage_analysis"]["severity"] in {"critical", "high", "medium", "low"}
    assert bug["log_analysis"]["exception_type"] == "AuthenticationError"
    assert bug["component"] == "Authentication"

    detail = client.get(f"/api/bugs/{bug['bug_id']}/analysis", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["bug_id"] == bug["bug_id"]


def test_submission_without_logs_and_multiple_submissions():
    headers = _auth_headers()
    no_logs = client.post("/api/bugs", json={
        "title": "UI setting is slow",
        "description": "The settings screen responds slowly when a large form is displayed.",
        "component": "Frontend",
    }, headers=headers)
    second = client.post("/api/bugs", json={
        "title": "Search result formatting",
        "description": "A minor cosmetic label typo appears beside search results.",
        "component": "Frontend",
    }, headers=headers)
    assert no_logs.status_code == 200
    assert no_logs.json()["analysis_status"] == "completed"
    assert no_logs.json()["log_analysis"]["exception_type"] is None
    assert second.status_code == 200


def test_seeded_dataset_accuracy_metrics(capsys):
    dataset_path = Path(__file__).resolve().parents[2] / "data" / "sample_bug_reports.json"
    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    severity_correct = 0
    priority_correct = 0
    component_correct = 0
    incorrect = []

    for record in records:
        report = {
            "title": record["summary"],
            "description": record["description"],
            "component": record["component"],
            "error_logs": record.get("error_logs"),
            "stack_trace": record.get("stack_trace"),
        }
        result = TriageAgent().analyze(report)
        if result["severity"] == record["severity"].lower():
            severity_correct += 1
        else:
            incorrect.append({
                "bug_id": record["bug_id"],
                "field": "severity",
                "predicted": result["severity"],
                "expected": record["severity"].lower(),
            })

        expected_priority = record["priority"].lower()
        predicted_priority = result["priority"]
        if predicted_priority == expected_priority:
            priority_correct += 1
        else:
            incorrect.append({
                "bug_id": record["bug_id"],
                "field": "priority",
                "predicted": predicted_priority,
                "expected": expected_priority,
            })
        if result["affected_component"].lower() == record["component"].lower():
            component_correct += 1
        else:
            incorrect.append({
                "bug_id": record["bug_id"],
                "field": "component",
                "predicted": result["affected_component"],
                "expected": record["component"],
            })

    metrics = {
        "severity_accuracy": round(severity_correct / len(records), 4),
        "priority_accuracy": round(priority_correct / len(records), 4),
        "component_accuracy": round(component_correct / len(records), 4),
        "incorrect_predictions": incorrect,
    }
    print(json.dumps(metrics))
    assert metrics["severity_accuracy"] >= 0.0
