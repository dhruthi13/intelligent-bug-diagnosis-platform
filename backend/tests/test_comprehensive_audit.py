import json
import math
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import chromadb
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.agent_orchestrator import AgentOrchestrator
from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.triage_agent import TriageAgent
from app.database.database import Base
from app.main import app, get_db
from app.models.user import User
from app.services.rag_service import HistoricalBugRAG
from app.services.tracker_collectors import (
    APACHE_COLLECTION_NAME,
    ECLIPSE_COLLECTION_NAME,
    ApacheJiraCollector,
    EclipseBugzillaCollector,
)


client = TestClient(app)
REPO_ROOT = Path(__file__).resolve().parents[2]


class _FakeHTTPResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def _isolated_rag(tmp_path: Path, name_suffix: str = "test") -> HistoricalBugRAG:
    rag = HistoricalBugRAG.__new__(HistoricalBugRAG)
    rag.model = app.state.rag_service.model
    rag.client = chromadb.PersistentClient(path=str(tmp_path / f"chroma_{name_suffix}"))
    rag.collection = rag._get_collection("historical_bug_reports")
    return rag


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setattr("app.services.auth_service.SMTP_FILE", tmp_path / ".env")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    db_file = tmp_path / "test_audit.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    original_rag = app.state.rag_service
    original_orchestrator = app.state.agent_orchestrator
    temp_rag = _isolated_rag(tmp_path, "api")
    app.dependency_overrides[get_db] = override_get_db
    app.state.rag_service = temp_rag
    app.state.agent_orchestrator = AgentOrchestrator(temp_rag)
    try:
        yield TestingSessionLocal, temp_rag
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.state.rag_service = original_rag
        app.state.agent_orchestrator = original_orchestrator
        engine.dispose()


def test_m1_4_preprocessing_cleaning_dedup_and_update(tmp_path):
    rag = _isolated_rag(tmp_path, "m14_clean")
    records = [
        {"bug_id": "CLEAN-1", "title": "Auth token crash", "summary": "", "description": "  Session   expires\x00 abruptly. ", "resolution": "Refresh token"},
        {"bug_id": "CLEAN-1", "title": "Duplicate", "description": "Should be skipped on same batch"},
        {"bug_id": "NAN-1", "summary": "CSV NaN test", "description": float("nan"), "error_logs": "nan", "resolution": "Check null"},
        {"bug_id": "EMPTY-BAD", "summary": "", "description": "  "},
        {"title": "Auto ID one", "description": "First report without explicit ID"},
        {"title": "Auto ID two", "description": "Second report without explicit ID"},
    ]
    res = rag.import_records(records)
    assert res["imported_records"] == 4
    assert res["skipped_records"] == 1
    assert res["failed_records"] == 1

    fetched = rag.get_record("NAN-1")
    assert fetched is not None
    assert fetched["metadata"]["description"] == ""
    assert fetched["metadata"]["error_logs"] == ""

    # Short resolution ("Refresh token" < 20 chars) must be indexed rather than silently dropped
    clean1 = rag.get_record("CLEAN-1")
    assert clean1 is not None
    assert "Refresh token" in clean1["documents"]

    # Update existing record
    update_res = rag.upsert_record({
        "bug_id": "CLEAN-1",
        "title": "Auth token crash",
        "description": "Updated description after investigation.",
        "resolution": "Rotate refresh token and invalidate stale cookies.",
    })
    assert update_res["updated_records"] == 1
    updated = rag.get_record("CLEAN-1")
    assert updated is not None
    assert "Rotate refresh token and invalidate stale cookies." in updated["documents"]


def test_m1_4_real_embeddings_retrieval_validation(tmp_path, capsys):
    rag = _isolated_rag(tmp_path, "m14_retrieval")
    sample_path = REPO_ROOT / "data" / "sample_bug_reports.json"
    records = json.loads(sample_path.read_text(encoding="utf-8"))
    imported = rag.import_records(records)
    assert imported["imported_records"] == len(records)

    similar_queries = [
        ("Browser crashes when closing many tabs under memory pressure", "MOZ-1001"),
        ("HTTP client sends duplicate retry requests after server already returned 200 OK", "APACHE-2002"),
        ("Eclipse build runner fails with NullPointerException on UTF-8 non-ASCII path", "ECLIPSE-3003"),
        ("Worker threads deadlock because database connection pool handles leak on exception", "APACHE-2105"),
    ]
    hits = 0
    for query, expected_id in similar_queries:
        result = rag.search(query, limit=3)["results"]
        assert result, f"Expected results for query: {query}"
        if result[0]["bug_id"] == expected_id:
            hits += 1
        assert result[0]["resolution"] and result[0]["resolution"] != "No resolution recorded"

    unrelated = rag.search("Blue gradient CSS border radius slightly misaligned on footer icon", limit=3)["results"]
    top_unrelated_score = unrelated[0]["similarity_score"] if unrelated else 0.0
    top_similar_score = rag.search(similar_queries[0][0], limit=1)["results"][0]["similarity_score"]

    assert hits == len(similar_queries)
    assert top_similar_score > top_unrelated_score
    assert top_unrelated_score < 0.45
    print(json.dumps({
        "retrieval_top1_hits": hits,
        "retrieval_queries": len(similar_queries),
        "top_similar_score": top_similar_score,
        "top_unrelated_score": top_unrelated_score,
    }))


def test_m1_4_apache_and_eclipse_collectors(tmp_path):
    def apache_opener(request, timeout):
        return _FakeHTTPResponse({
            "issues": [{
                "key": "HTTPCLIENT-9999",
                "fields": {
                    "summary": "Retry handler duplicates POST requests",
                    "description": "Completion callback races with timeout scheduler.",
                    "status": {"name": "Resolved"},
                    "resolution": {"name": "Fixed"},
                    "priority": {"name": "Critical"},
                    "components": [{"name": "Retry"}],
                    "created": "2026-01-01T00:00:00Z",
                    "updated": "2026-01-02T00:00:00Z",
                    "comment": {"comments": [{"body": "Reproduced under load."}]},
                },
            }]
        })

    def eclipse_opener(request, timeout):
        parsed = urlparse(request.full_url)
        if parsed.path.endswith("/bug"):
            return _FakeHTTPResponse({
                "bugs": [{
                    "id": 555111,
                    "summary": "Workspace builder fails on non-ASCII folder",
                    "status": "RESOLVED",
                    "resolution": "FIXED",
                    "creation_time": "2026-01-05T00:00:00Z",
                    "last_change_time": "2026-01-06T00:00:00Z",
                    "product": "Platform",
                    "component": "Build",
                    "priority": "P2",
                    "severity": "normal",
                }]
            })
        return _FakeHTTPResponse({"bugs": {"555111": {"comments": [{"text": "NullPointerException in BuildRunner."}]}}})

    rag = _isolated_rag(tmp_path, "collectors")
    apache = ApacheJiraCollector(data_dir=tmp_path / "apache", opener=apache_opener, request_interval_seconds=0, sleep=lambda _: None)
    eclipse = EclipseBugzillaCollector(data_dir=tmp_path / "eclipse", opener=eclipse_opener, request_interval_seconds=0, sleep=lambda _: None)

    apache_res = apache.collect_and_index(rag, batch_size=1)
    eclipse_res = eclipse.collect_and_index(rag, batch_size=1)

    assert apache_res["collection_name"] == APACHE_COLLECTION_NAME
    assert apache_res["bug_ids"] == ["HTTPCLIENT-9999"]
    assert apache_res["indexed_records"] == 1
    assert eclipse_res["collection_name"] == ECLIPSE_COLLECTION_NAME
    assert eclipse_res["bug_ids"] == ["ECLIPSE-555111"]
    assert eclipse_res["indexed_records"] == 1

    multi = rag.search_all_historical("Retry handler duplicates POST requests", limit=5)["results"]
    assert any(item["bug_id"] == "HTTPCLIENT-9999" for item in multi)


def test_m2_4_triage_and_log_analysis_accuracy_evaluation(capsys):
    fixture_path = Path(__file__).resolve().parent / "fixtures" / "m2_evaluation_dataset.json"
    dataset = json.loads(fixture_path.read_text(encoding="utf-8"))

    triage_agent = TriageAgent()
    log_agent = LogAnalysisAgent()

    counters = {
        "severity": [0, 0],
        "priority": [0, 0],
        "component": [0, 0],
        "exception_type": [0, 0],
        "file_name": [0, 0],
        "method_name": [0, 0],
        "line_number": [0, 0],
        "code_path": [0, 0],
    }
    failures = []

    for case in dataset:
        expected = case["expected"]
        triage = triage_agent.analyze(case)
        log = log_agent.analyze(case)

        for field, pred in [
            ("severity", triage["severity"]),
            ("priority", triage["priority"]),
            ("component", triage["affected_component"]),
        ]:
            if expected.get(field) is not None:
                counters[field][1] += 1
                if str(pred).lower() == str(expected[field]).lower():
                    counters[field][0] += 1
                else:
                    failures.append({"id": case["id"], "field": field, "predicted": pred, "expected": expected[field]})

        fp = log["failure_point"]
        for field, pred in [
            ("exception_type", log["exception_type"]),
            ("file_name", fp["file_name"]),
            ("method_name", fp["method_name"]),
            ("line_number", fp["line_number"]),
        ]:
            if expected.get(field) is not None:
                counters[field][1] += 1
                if pred == expected[field]:
                    counters[field][0] += 1
                else:
                    failures.append({"id": case["id"], "field": field, "predicted": pred, "expected": expected[field]})

        if expected.get("code_path") is not None:
            counters["code_path"][1] += 1
            if log["affected_code_path"] == expected["code_path"]:
                counters["code_path"][0] += 1
            else:
                failures.append({"id": case["id"], "field": "code_path", "predicted": log["affected_code_path"], "expected": expected["code_path"]})

        # Ensure incomplete / malformed logs never fabricate file names or line numbers
        if expected.get("file_name") is None and case["id"] in {"EVAL-09", "EVAL-15", "EVAL-16"}:
            assert fp["file_name"] is None
            assert fp["line_number"] is None

    metrics = {
        key: {
            "correct": val[0],
            "total": val[1],
            "accuracy": round(val[0] / val[1], 4) if val[1] else None,
        }
        for key, val in counters.items()
    }
    print(json.dumps({"m2_evaluation_metrics": metrics, "incorrect_predictions": failures}))
    assert metrics["severity"]["accuracy"] >= 0.85
    assert metrics["priority"]["accuracy"] >= 0.85
    assert metrics["component"]["accuracy"] >= 0.85
    assert metrics["exception_type"]["accuracy"] >= 0.85
    assert metrics["file_name"]["accuracy"] >= 0.85
    assert metrics["line_number"]["accuracy"] >= 0.85


def test_m2_3_orchestrator_timeout_and_invalid_input(tmp_path):
    rag = _isolated_rag(tmp_path, "orch")
    orchestrator = AgentOrchestrator(rag, agent_timeout_seconds=0.1)

    # Empty/invalid input
    invalid = orchestrator.run({})
    assert invalid["analysis_status"] == "failed"
    assert invalid["agent_failures"][0]["agent"] == "input_validation"

    # Simulated slow/timeout agent
    def slow_agent(*args, **kwargs):
        time.sleep(0.35)
        return {}

    orchestrator.agents["root_cause"].analyze = slow_agent
    timed_out = orchestrator.run({
        "bug_id": "BUG-TIMEOUT",
        "title": "Database timeout",
        "description": "The database query times out after retries.",
        "error_logs": "TimeoutError: pool exhausted",
    })
    assert timed_out["analysis_status"] == "partial"
    assert any(item["agent"] == "root_cause" and "timed out" in item["error"].lower() for item in timed_out["agent_failures"])
    assert timed_out["triage_analysis"]["severity"] in {"high", "critical"}
    assert timed_out["duplicate_detection"]["duplicate_status"]
    assert "total_ms" in timed_out["agent_timings_ms"]


def test_m4_e2e_upload_growth_analytics_and_retrieval(isolated_env, capsys):
    TestingSessionLocal, temp_rag = isolated_env

    # Register user and promote to admin for growth tests
    reg = client.post("/api/auth/register", json={
        "username": "e2e_admin",
        "email": "e2e_admin@example.local",
        "password": "strong-password-123",
    })
    assert reg.status_code == 200
    headers = {"Authorization": f"Bearer {reg.cookies['bugsense_session']}"}

    # First registered user in fresh DB gets admin role automatically; verify!
    assert reg.json()["user"]["role"] == "admin"

    # Submit via file upload (.log)
    upload = client.post(
        "/api/bugs/upload",
        files={"file": ("worker_crash.log", b"2026-12-09 ERROR TimeoutError: redis cache pool exhausted\n  File \"/app/cache.py\", line 77, in get_conn", "text/plain")},
        headers=headers,
    )
    assert upload.status_code == 200
    uploaded_bug = upload.json()
    assert uploaded_bug["source"] == "upload"
    assert uploaded_bug["log_analysis"]["exception_type"] == "TimeoutError"
    assert uploaded_bug["log_analysis"]["failure_point"]["file_name"] == "cache.py"

    # Submit a bug manually, resolve it, and approve for KB growth
    created = client.post("/api/bugs", json={
        "title": "Redis pool exhausted in worker cache",
        "description": "Worker cache connections leak on timeout and exhaust the Redis pool under concurrency.",
        "language": "Python",
        "component": "Database",
        "expected_behavior": "Connections return to pool after timeout.",
        "actual_behavior": "Pool fills up and blocks worker threads.",
        "steps_to_reproduce": "Run 50 concurrent cache reads with short timeout.",
        "environment": "Python 3.12 / Linux",
        "error_logs": "TimeoutError: redis cache pool exhausted",
        "stack_trace": "  File \"/app/cache.py\", line 77, in get_conn",
    }, headers=headers)
    assert created.status_code == 200
    bug_id = created.json()["bug_id"]
    assert created.json()["expected_behavior"] == "Connections return to pool after timeout."

    resolved = client.post(f"/api/bugs/{bug_id}/resolve", json={
        "confirmed_resolution": "Close idle Redis connections in a finally block and enforce socket timeout.",
        "confirmed_fix_details": "Added try/finally release() in get_conn().",
        "confirmed_root_cause": "Missing connection release on exception path.",
        "resolution_status": "resolved",
    }, headers=headers)
    assert resolved.status_code == 200

    approved = client.post(f"/api/bugs/{bug_id}/knowledge-approve", json={
        "confirmed_resolution": "Close idle Redis connections in a finally block and enforce socket timeout.",
        "confirmed_fix_details": "Added try/finally release() in get_conn().",
        "confirmed_root_cause": "Missing connection release on exception path.",
    }, headers=headers)
    assert approved.status_code == 200
    assert approved.json()["kb_indexed"] is True

    # Submit a brand-new similar bug and verify Root Cause, Duplicate Detection, and Remediation all retrieve the newly indexed KB record!
    followup = client.post("/api/bugs", json={
        "title": "Redis cache pool leaks on worker timeout",
        "description": "Worker jobs fail with Redis pool exhausted after connection timeouts.",
        "language": "Python",
        "component": "Database",
        "error_logs": "TimeoutError: redis cache pool exhausted",
        "stack_trace": "  File \"/app/cache.py\", line 77, in get_conn",
    }, headers=headers)
    assert followup.status_code == 200
    f_body = followup.json()
    assert bug_id in f_body["root_cause_analysis"]["historical_bug_ids"]
    assert any(m["bug_id"] == bug_id for m in f_body["duplicate_detection"]["matching_bugs"])
    assert bug_id in f_body["remediation"]["supporting_historical_bugs"]

    # Verify KB records browser, evaluation summary, and system info endpoints
    kb_records = client.get("/api/knowledge-base/records", params={"q": "Redis"}, headers=headers)
    assert kb_records.status_code == 200
    assert kb_records.json()["total"] >= 1

    eval_summary = client.get("/api/evaluation/summary", headers=headers)
    assert eval_summary.status_code == 200
    assert eval_summary.json()["m2_benchmark_size"] >= 16

    sys_info = client.get("/api/system-info", headers=headers)
    assert sys_info.status_code == 200
    assert sys_info.json()["database_connected"] is True

    # Analytics including date_to inclusive today and duplicate_clusters
    today = f_body["created_at"][:10]
    analytics = client.get("/api/analytics/defects", params={"date_to": today}, headers=headers)
    assert analytics.status_code == 200
    a_body = analytics.json()
    assert a_body["total_bugs"] >= 3
    assert "TimeoutError" in a_body["exceptions"]
    assert a_body["duplicate_clusters"]
    assert a_body["historical_summary"]["record_count"] >= 1


def test_phase3_auth_security_isolation_and_password_recovery(isolated_env):
    from datetime import datetime, timedelta, timezone
    from app.models.user import PasswordResetToken
    from app.services.auth_service import create_password_reset_token

    TestingSessionLocal, _ = isolated_env

    # 1. Protected routes reject unauthenticated requests
    for method, path in [
        ("GET", "/api/bugs"),
        ("GET", "/api/analytics/defects"),
        ("GET", "/api/knowledge-base/stats"),
        ("GET", "/api/knowledge-base/records"),
        ("GET", "/api/evaluation/summary"),
        ("GET", "/api/system-info"),
        ("GET", "/api/llm/providers"),
        ("PUT", "/api/auth/preferences"),
    ]:
        resp = client.request(method, path)
        assert resp.status_code == 401, f"{method} {path} expected 401, got {resp.status_code}"

    # 2. Registration validation, full_name, and duplicate prevention
    mismatch = client.post("/api/auth/register", json={
        "full_name": "Alice Tester",
        "email": "alice@example.local",
        "password": "password1234",
        "confirm_password": "different1234",
    })
    assert mismatch.status_code == 400

    admin_reg = client.post("/api/auth/register", json={
        "full_name": "Admin One",
        "email": "admin1@example.local",
        "password": "password1234",
        "confirm_password": "password1234",
    })
    assert admin_reg.status_code == 200
    assert admin_reg.json()["user"]["role"] == "admin"

    user_a = client.post("/api/auth/register", json={
        "full_name": "User Alpha",
        "email": "alpha@example.local",
        "password": "alpha-password-1",
        "confirm_password": "alpha-password-1",
    })
    assert user_a.status_code == 200
    assert user_a.json()["user"]["role"] == "user"
    assert user_a.json()["user"]["full_name"] == "User Alpha"

    dup_email = client.post("/api/auth/register", json={
        "full_name": "Duplicate",
        "email": "alpha@example.local",
        "password": "alpha-password-1",
    })
    assert dup_email.status_code == 409

    user_b = client.post("/api/auth/register", json={
        "full_name": "User Beta",
        "email": "beta@example.local",
        "password": "beta-password-1",
    })
    assert user_b.status_code == 200

    # 3. Login by email + remember_me
    email_login = client.post("/api/auth/login", json={
        "username": "alpha@example.local",
        "password": "alpha-password-1",
        "remember_me": True,
    })
    assert email_login.status_code == 200
    headers_a = {"Authorization": f"Bearer {email_login.cookies['bugsense_session']}"}
    headers_b = {"Authorization": f"Bearer {user_b.cookies['bugsense_session']}"}

    # 4. User data isolation (User A vs User B)
    bug_a = client.post("/api/bugs", json={
        "title": "Alpha private crash", "language": "Python", "steps_to_reproduce": "Open report",
        "description": "Only User Alpha should view or delete this report.",
    }, headers=headers_a).json()
    bug_b = client.post("/api/bugs", json={
        "title": "Beta private crash", "language": "Java",
        "description": "Only User Beta should view or delete this report.",
    }, headers=headers_b).json()

    list_a = client.get("/api/bugs", headers=headers_a).json()
    assert [item["bug_id"] for item in list_a] == [bug_a["bug_id"]]
    assert client.get(f"/api/bugs/{bug_b['bug_id']}", headers=headers_a).status_code == 403
    assert client.delete(f"/api/bugs/{bug_b['bug_id']}", headers=headers_a).status_code == 403
    analytics_a = client.get("/api/analytics/defects", headers=headers_a).json()
    assert analytics_a["total_bugs"] == 1
    assert analytics_a["languages"] == ["Python"]
    assert analytics_a["reproduction_patterns"] == {"Open report": 1}
    assert sum(analytics_a["categories"].values()) == 1
    assert client.get("/api/analytics/defects?language=python", headers=headers_a).json()["total_bugs"] == 1
    assert client.get("/api/analytics/defects?language=Java", headers=headers_a).json()["total_bugs"] == 0

    # 5. Preferences & password change
    pref_res = client.put("/api/auth/preferences", json={
        "full_name": "User Alpha Updated",
        "preferences": {"default_language": "TypeScript", "compact_view": True},
    }, headers=headers_a)
    assert pref_res.status_code == 200
    assert pref_res.json()["user"]["full_name"] == "User Alpha Updated"
    assert pref_res.json()["user"]["preferences"]["default_language"] == "TypeScript"

    # 6. Password recovery (forgot-password does not leak token, reset-password validates expiry & revokes sessions)
    forgot = client.post("/api/auth/forgot-password", json={"email": "alpha@example.local"})
    assert forgot.status_code == 200
    assert "token" not in forgot.json()
    assert forgot.json()["smtp_configured"] is False

    db = TestingSessionLocal()
    try:
        alpha_user = db.query(User).filter(User.email == "alpha@example.local").first()
        valid_token = create_password_reset_token(db, alpha_user, ttl_minutes=15)
        expired_token = create_password_reset_token(db, alpha_user, ttl_minutes=-5)
        # Re-create a fresh valid token since create_password_reset_token invalidates prior unused ones
        raw_reset = create_password_reset_token(db, alpha_user, ttl_minutes=15)
        # Manually insert an expired token to test expiration rejection
        expired_row = PasswordResetToken(
            token_hash="expired_" + ("0" * 56),
            user_id=alpha_user.id,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        db.add(expired_row)
        db.commit()
    finally:
        db.close()

    assert client.post("/api/auth/reset-password", json={
        "token": "invalid-reset-token-1234567890",
        "new_password": "new-alpha-password",
    }).status_code == 400

    reset_ok = client.post("/api/auth/reset-password", json={
        "token": raw_reset,
        "new_password": "new-alpha-password",
    })
    assert reset_ok.status_code == 200

    # Prior session token must be invalidated after password reset
    assert client.get("/api/auth/me", headers=headers_a).status_code == 401
    # Reusing the same reset token must fail
    assert client.post("/api/auth/reset-password", json={
        "token": raw_reset,
        "new_password": "another-password",
    }).status_code == 400

    # Login with updated password succeeds
    new_login = client.post("/api/auth/login", json={
        "username": "alpha@example.local",
        "password": "new-alpha-password",
    })
    assert new_login.status_code == 200


def test_m4_3_performance_across_kb_sizes(tmp_path, capsys):
    def run_benchmark(record_count: int, label: str):
        rag = _isolated_rag(tmp_path, f"perf_{label}")
        records = [
            {
                "bug_id": f"PERF-{i}",
                "summary": f"Service defect {i} in component {i % 5}",
                "description": f"Application encounters timeout or null pointer during batch {i} execution.",
                "component": ["Database", "Authentication", "API", "Frontend", "File Upload"][i % 5],
                "severity": "high",
                "priority": "high",
                "resolution": f"Applied guard and resource cleanup for batch {i}.",
            }
            for i in range(record_count)
        ]
        t0 = time.perf_counter()
        rag.import_records(records)
        index_ms = round((time.perf_counter() - t0) * 1000, 2)

        orchestrator = AgentOrchestrator(rag)
        result = orchestrator.run({
            "bug_id": f"PERF-QUERY-{label}",
            "title": "Database timeout during batch execution",
            "description": "Application encounters timeout during database batch execution.",
            "error_logs": "TimeoutError: batch execution timed out",
            "stack_trace": "  File \"/app/batch.py\", line 42, in run_batch",
        })
        assert result["analysis_status"] == "completed"
        return {"records": record_count, "index_ms": index_ms, "timings_ms": result["agent_timings_ms"]}

    small = run_benchmark(5, "5")
    medium = run_benchmark(50, "50")
    print(json.dumps({"performance_comparison": {"kb_5": small, "kb_50": medium}}))


def test_auth_browser_session(isolated_env, monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    browser = TestClient(app)
    origin = "http://localhost:5173"
    preflight = browser.options("/api/auth/login", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert preflight.headers["access-control-allow-origin"] == origin
    email = "browser@example.local"
    credentials = {"username": email, "password": "Browser-Test-123"}
    registered = browser.post("/api/auth/register", json={"email": email, "password": credentials["password"]})
    assert registered.status_code == 200
    assert "httponly" in registered.headers["set-cookie"].lower()
    assert set(registered.json()) == {"user"}
    assert "password_hash" not in registered.json()["user"]
    assert browser.get("/api/auth/me").json()["user"]["email"] == email
    assert browser.post("/api/auth/logout").status_code == 200
    assert browser.get("/api/auth/me").status_code == 401
    invalid = browser.post("/api/auth/login", json={**credentials, "password": "wrong"})
    assert invalid.status_code == 401
    assert "Invalid" in invalid.json()["detail"]
    login = browser.post("/api/auth/login", json={**credentials, "remember_me": True})
    assert set(login.json()) == {"user"}
    assert "Max-Age=604800" in login.headers["set-cookie"]
    assert browser.get("/api/auth/me").status_code == 200
    assert browser.get("/api/bugs").status_code == 200
    forgot = browser.post("/api/auth/forgot-password", json={"email": email})
    assert forgot.json()["email_sent"] is False
    bad = browser.post("/api/auth/reset-password", json={"token": "test-probe-123", "new_password": "tiny"})
    assert bad.status_code == 422
    assert "test-probe-123" not in bad.text and "tiny" not in bad.text


def test_upload_matrix_and_analytics(isolated_env):
    with TestClient(app) as session:
        registered = session.post("/api/auth/register", json={"username":"uploadmatrix",
            "email":"matrix@example.local", "password":str(__import__("uuid").uuid4())})
        assert registered.status_code == 200
        def send(name, content):
            return session.post("/api/bugs/upload", files={"file":(name, content)})
        for name, content in [
            ("details.txt", b"Search bar freezes after loading results"),
            ("details.md", b"# Report\nPage freezes when opening the menu"),
            ("trace.log", b'File "math.py", line 9, in compute\nKeyError: row\nZeroDivisionError: division by zero'),
            ("details.csv", b"title,description,component,language\nReport,API fails on report generation,API,Python"),
            ("details.json", b'{"title":"Report API","language":"Python","component":"API","description":"API fails on missing key","error_logs":"KeyError: account","steps_to_reproduce":"Open account"}'),
        ]:
            r = send(name, content)
            assert r.status_code == 200, r.text
            assert r.json()["analysis_status"] == "completed"
            if name == "trace.log":
                assert r.json()["log_analysis"]["exception_type"] == "ZeroDivisionError"
        for name, content in [("empty.txt",b" "), ("bad.md",b"\xff"),("bad.log",b"\x00\x01"),
                              ("x.zip",b"PK"), ("../bad.log",b"bad"),("bad.json",b"{"),
                              ("bad.csv",b"title,description\nx"), ("big.txt",b"a"*(2097152+1))]:
            assert send(name,content).status_code == 400
        url = "/api/analytics/defects"
        assert session.get(url).json()["total_bugs"] == 5
        result = session.get(url, params={"language":"python","component":"API","severity":"high",
                             "priority":"high","exception_type":"KeyError","date_from":"2000-01-01","date_to":"2099-01-01"}).json()
        assert result["total_bugs"] == 1
        assert result["components"] == {"API":1}
        assert result["reproduction_patterns"] == {"Open account":1}
        assert result["remediation_patterns"] and not result["confirmed_resolutions"]


def test_traceback_is_not_a_race_and_wrong_history_is_rejected(monkeypatch):
    agent = AgentOrchestrator()
    report = dict(title="Report generation API fails", component="Database",
                  description="Report endpoint fails dividing a total by zero days.",
                  source_code="def average(total, days):\n    return total / days",
                  expected_behavior="Return HTTP 400 for zero days",
                  stack_trace='Traceback (most recent call last):\nFile "reports.py", line 2, in average\nZeroDivisionError: division by zero')
    result = agent.run(report, [{"bug_id":"old","title":"database timeout","resolution":"Process files in chunks",
                                 "similarity_score":0.91}, None, {"bug_id":"bad","similarity_score":"broken"}])
    assert result["triage_analysis"]["affected_component"] == "API"
    root = result["root_cause_analysis"]
    assert len(root["root_cause_hypotheses"]) == 1 and not root["supporting_evidence"]
    assert "days" in root["root_cause_hypotheses"][0]["hypothesis"]
    fix = result["remediation"]
    assert "denominator" in fix["recommendation_description"] and "HTTP 400" in fix["implementation_guidance"]
    assert "chunks" not in str(fix)
    monkeypatch.setattr(agent.agents["triage"], "analyze", lambda *a, **kw: {})
    assert agent.run(report)["analysis_status"] == "partial"


def test_agent_context_and_chained_exception(monkeypatch):
    pipeline = AgentOrchestrator()
    calls = {}
    for key in ("root_cause", "duplicate_detection", "remediation"):
        original = pipeline.agents[key].analyze
        def capture(*args, agent=key, delegate=original, **kw):
            calls[agent] = kw
            return delegate(*args, **kw)
        monkeypatch.setattr(pipeline.agents[key], "analyze", capture)
    out = pipeline.run({"description":"Database fails to connect",
                        "stack_trace":"RuntimeException: outer\n at Foo.run(Foo.java:4)\nCaused by: java.sql.SQLException: deadlock\n at Db.read(Db.java:7)"})
    assert out["log_analysis"]["failure_point"]["file_name"] == "Db.java"
    for kw in calls.values():
        assert kw["triage"] == out["triage_analysis"] and kw["log_analysis"] == out["log_analysis"]
    assert calls["remediation"]["root_cause"] == out["root_cause_analysis"]
    assert calls["remediation"]["duplicate"] == out["duplicate_detection"]


def test_scoped_vectors_self_and_stale_records(isolated_env):
    _, rag = isolated_env
    report = {"title":"Database pool exhausted", "description":"Timeout while borrowing a database connection"}
    for bid in ("same-owner", "other-owner", "removed"):
        rag.index_submitted_bug(dict(report, bug_id=bid))
    result = AgentOrchestrator(rag).run(dict(report, bug_id="current"), allowed_ids=["same-owner"])
    assert [m["bug_id"] for m in result["duplicate_detection"]["matching_bugs"]] == ["same-owner"]
    assert not result["root_cause_analysis"]["supporting_evidence"]
    assert not AgentOrchestrator(rag).run(dict(report, bug_id="same-owner"), allowed_ids=["same-owner"])["duplicate_detection"]["matching_bugs"]


def test_chunk_fields_and_failed_update(isolated_env, monkeypatch):
    _, rag = isolated_env
    record = {"id":"KNOWN-1","title":"Document validation failure","root_cause":"Invalid schema",
              "patch":"if not valid: return", "comments":[{"body":"Reproduced twice"}]}
    rag.import_records([record])
    first = rag.collection.get(include=["metadatas","documents"])
    assert {"comments","root_cause","patch"} <= {m["chunk_type"] for m in first["metadatas"]}
    assert rag.import_records([record])["indexed_chunks"] == 0
    with monkeypatch.context() as ctx:
        ctx.setattr(rag.model,"encode",lambda *a,**kw: (_ for _ in ()).throw(RuntimeError("offline")))
        with pytest.raises(RuntimeError):
            rag.upsert_record(dict(record,patch="return False"))
    assert rag.collection.get(include=["documents"])["documents"] == first["documents"]
    rag.upsert_record(dict(record,patch="return False"))
    assert rag.collection.count() == len(first["ids"])
    assert "return False" in rag.collection.get(include=["documents"])["documents"]


def test_isolated_evaluation_report(isolated_env):
    with TestClient(app) as session:
        assert session.post("/api/auth/register", json={
            "username":"metricsadmin", "email":"metrics@example.local",
            "password":str(__import__("uuid").uuid4())}).status_code == 200
        body = session.get("/api/evaluation/summary").json()
        assert body["m2_benchmark_size"] == 16
        assert "RAG recall at 5" in body["offline_metrics"]
        stored = REPO_ROOT / "backend/benchmarks/verification.json"
        if stored.exists():
            measured = json.loads(stored.read_text(encoding="utf8"))
            for field, score in body["m2_metrics"].items():
                assert [score["correct"],score["total"]] == measured["original"]["scores"][field]
            assert body["duplicate_classification"]["accuracy"] == measured["pairs"]["accuracy"]
            assert body["demo_count"] == len(measured["demos"])
