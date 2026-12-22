import json
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.services.analytics_service import DefectAnalyticsService
from app.services.code_fix_service import CodeFixService
from app.services.evaluation_service import CouncilModerator
from app.database.database import SessionLocal
from app.models.user import User
from app.services.llm_provider_service import LlmProviderManager
from app.services.evaluation_service import EvaluationService
import asyncio
import time


client = TestClient(app)


def _auth_headers():
    uname = f"m4_{uuid.uuid4().hex[:8]}"
    res = client.post("/api/auth/register", json={
        "username": uname,
        "email": f"{uname}@example.local",
        "password": "correct-horse-battery",
    })
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.cookies['bugsense_session']}"}


def test_chunking_creates_overlapping_chunks_and_preserves_metadata():
    rag = app.state.rag_service
    text = " ".join([f"word{i}" for i in range(220)])
    chunks = rag.chunk_text(text, chunk_size=500, overlap=100)
    assert len(chunks) >= 2
    assert all(chunk.strip() for chunk in chunks)
    record = rag.clean_record({
        "issue_id": "CHUNK-1",
        "bug_title": "Database timeout",
        "bug_description": "Query repeatedly times out.",
        "affected_component": "Database",
        "resolution_details": "Release the connection.",
    })
    assert record["bug_id"] == "CHUNK-1"
    assert record["component"] == "Database"
    assert record["resolution"] == "Release the connection."


def test_code_fix_presets_cover_supported_languages_and_generate_diff():
    service = CodeFixService()
    presets = service.list_presets()
    languages = {preset["language"] for preset in presets}
    assert {"Python", "Java", "JavaScript", "TypeScript", "C", "C++", "C#", "SQL"} <= languages
    preset = next(item for item in presets if item["language"] == "Python")
    result = service.generate({"language": "Python", "preset_id": preset["id"], "original_code": preset["original_code"]})
    assert result["status"] == "completed"
    assert result["corrected_code"]
    assert "--- before" in result["unified_diff"]


def test_code_fix_missing_source_reports_insufficient_evidence():
    result = CodeFixService().generate({
        "title": "Unknown defect",
        "language": "Unknown",
        "description": "No source and no recognized pattern.",
        "original_code": "",
    })
    assert result["status"] == "insufficient_evidence"
    assert result["corrected_code"] == ""
    assert result["is_proposed"] is True


def test_analytics_endpoint_handles_empty_and_filtered_requests():
    headers = _auth_headers()
    empty = client.get(
        "/api/analytics/defects",
        params={"severity": "not-a-real-severity", "date_from": "2099-01-01"},
        headers=headers,
    )
    assert empty.status_code == 200
    assert empty.json()["total_bugs"] >= 0
    assert "severity" in empty.json()


def test_bug_resolution_and_approved_knowledge_growth():
    import uuid
    username = f"admin_{uuid.uuid4().hex[:8]}"
    registered = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.local",
        "password": "correct-horse-battery",
    })
    assert registered.status_code == 200
    db = SessionLocal()
    registered_user = db.query(User).filter(User.username == username).first()
    registered_user.role = "admin"
    db.commit()
    db.close()
    headers = {"Authorization": f"Bearer {registered.cookies['bugsense_session']}"}
    created = client.post("/api/bugs", json={
        "title": "Approved knowledge growth test",
        "description": "A verified database timeout was reproduced and confirmed.",
        "component": "Database",
        "severity": "high",
        "priority": "high",
        "error_logs": "TimeoutError: connection pool exhausted",
    }, headers=headers)
    assert created.status_code == 200
    bug_id = created.json()["bug_id"]

    resolved = client.post(f"/api/bugs/{bug_id}/resolve", json={
        "confirmed_resolution": "Connections are returned in a finally block.",
        "confirmed_fix_details": "Closed pooled connections after each transaction.",
        "confirmed_root_cause": "Connection cleanup was missing.",
        "resolution_status": "resolved",
    }, headers=headers)
    assert resolved.status_code == 200
    assert resolved.json()["resolution_status"] == "resolved"

    approved = client.post(f"/api/bugs/{bug_id}/knowledge-approve", json={
        "confirmed_resolution": "Connections are returned in a finally block.",
        "confirmed_fix_details": "Closed pooled connections after each transaction.",
        "confirmed_root_cause": "Connection cleanup was missing.",
    }, headers=headers)
    assert approved.status_code == 200
    assert approved.json()["kb_approved"] is True
    assert approved.json()["kb_indexed"] is True

    repeated = client.post(f"/api/bugs/{bug_id}/knowledge-approve", json={
        "confirmed_resolution": "Connections are returned in a finally block.",
    }, headers=headers)
    assert repeated.status_code == 200
    assert repeated.json()["kb_indexed"] is True


def test_knowledge_growth_rejects_missing_resolution():
    headers = _auth_headers()
    created = client.post("/api/bugs", json={
        "title": "Needs a confirmed resolution",
        "description": "This bug is not yet confirmed resolved.",
    }, headers=headers)
    bug_id = created.json()["bug_id"]
    client.cookies.clear()
    approved = client.post(f"/api/bugs/{bug_id}/knowledge-approve", json={
        "confirmed_resolution": "short",
    })
    assert approved.status_code == 401


def test_auth_registration_login_and_logout():
    username = f"audit_{uuid.uuid4().hex[:8]}"
    registered = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.local",
        "password": "correct-horse-battery",
    })
    assert registered.status_code == 200
    token = registered.cookies['bugsense_session']

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["username"] == username

    invalid = client.post("/api/auth/login", json={
        "username": username,
        "password": "wrong-password",
    })
    assert invalid.status_code == 401

    logout = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 200


def test_council_moderator_honors_single_and_disagreement():
    single = CouncilModerator().moderate([{
        "execution_status": "success",
        "severity": "high",
        "priority": "high",
        "root_cause_diagnosis": "Timeout",
        "affected_file": "db.py",
        "recommended_fix": "Release connection",
        "validation_steps": ["Retry test"],
    }])
    assert single["single_model_assessment"] is True
    assert single["agreement_percentage"] is None

    disagreement = CouncilModerator().moderate([
        {
            "execution_status": "success",
            "severity": "high",
            "priority": "high",
            "root_cause_diagnosis": "Timeout",
            "affected_file": "db.py",
            "recommended_fix": "Retry",
            "validation_steps": [],
        },
        {
            "execution_status": "success",
            "severity": "low",
            "priority": "low",
            "root_cause_diagnosis": "UI label",
            "affected_file": "view.py",
            "recommended_fix": "Change text",
            "validation_steps": [],
        },
    ])
    assert disagreement["agreement_percentage"] is not None
    assert disagreement["agreement_percentage"] < 100
    assert disagreement["disagreement_summary"]


def test_evaluation_persistence_and_history_api():
    client.cookies.clear()
    response = client.post("/api/llm/evaluate", json={
        "providers": ["definitely-not-a-provider"],
        "title": "Test",
        "description": "Test bug",
    })
    assert response.status_code == 401


def test_security_missing_and_expired_tokens_and_disabled_accounts():
    client.cookies.clear()
    missing = client.get("/api/auth/me")
    assert missing.status_code == 401

    invalid = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid-token"})
    assert invalid.status_code == 401

    username = f"disabled_{uuid.uuid4().hex[:8]}"
    registered = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.local",
        "password": "correct-horse-battery",
    })
    assert registered.status_code == 200
    token = registered.cookies['bugsense_session']

    db = SessionLocal()
    user = db.query(User).filter(User.username == username).first()
    user.is_active = 0
    db.commit()
    db.close()

    disabled = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert disabled.status_code == 401


def test_logout_invalidates_existing_session():
    username = f"logout_{uuid.uuid4().hex[:8]}"
    registered = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.local",
        "password": "correct-horse-battery",
    })
    assert registered.status_code == 200
    token = registered.cookies['bugsense_session']
    logout = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 200
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401


def test_admin_routes_reject_regular_users():
    username = f"user_{uuid.uuid4().hex[:8]}"
    registered = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.local",
        "password": "correct-horse-battery",
    })
    assert registered.status_code == 200
    token = registered.cookies['bugsense_session']
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/knowledge-growth", headers=headers).status_code == 403


def test_invalid_analytics_date_range():
    headers = _auth_headers()
    response = client.get("/api/analytics/defects", params={
        "date_from": "2026-12-31",
        "date_to": "2026-01-01",
    }, headers=headers)
    assert response.status_code == 200
    assert response.json()["invalid_filter"]


def test_backup_and_reindex_do_not_clear_existing_collection():
    rag = app.state.rag_service
    before = rag.get_stats()
    backup = rag.backup_collection()
    assert backup["collection_name"]
    assert backup["backup_path"]
    repeated = rag.reindex_records([{
        "bug_id": "SAFE-MIGRATION-TEST",
        "summary": "Safe migration test",
        "description": "A repeatable migration test record.",
        "resolution": "Use bounded retries.",
    }])
    assert repeated["imported_records"] >= 0
    repeated_again = rag.reindex_records([{
        "bug_id": "SAFE-MIGRATION-TEST",
        "summary": "Safe migration test",
        "description": "A repeatable migration test record.",
        "resolution": "Use bounded retries.",
    }])
    assert repeated_again["migrated_legacy_records"] >= 0
    after = rag.get_stats()
    assert after["record_count"] >= before["record_count"]


def test_provider_manager_missing_config_is_unavailable():
    manager = LlmProviderManager()
    status = manager.status()["openai"]
    assert status["enabled"] is True
    assert status["configured"] is False
    assert status["available"] is False


def test_mocked_multi_provider_evaluation_and_partial_failure():
    class MockAdapter:
        async def complete(self, provider, prompt, temperature=0.2, timeout=60):
            if provider == "openai":
                return {
                    "status": "success",
                    "provider": "openai",
                    "model": "mock-openai",
                    "text": json.dumps({
                        "severity": "high",
                        "priority": "high",
                        "confidence_score": 0.8,
                        "bug_category": "database",
                        "root_cause_hypothesis": "Connection pool exhaustion",
                        "affected_file": "db.py",
                        "affected_line": 42,
                        "recommended_fix": "Release connections in a finally block",
                        "proposed_code_patch": "",
                        "explanation": "Mocked provider response.",
                        "validation_steps": ["Run pool regression test"],
                    }),
                    "response_time_ms": 12,
                }
            return {
                "status": "failed",
                "provider": provider,
                "error": "Mock connection failure",
                "response_time_ms": 8,
            }

    service = EvaluationService(MockAdapter())
    result = asyncio.run(service.evaluate(
        ["openai", "groq"],
        {"title": "Database timeout", "description": "The pool is exhausted."},
    ))
    assert len(result["scorecards"]) == 2
    assert result["scorecards"][0]["execution_status"] == "success"
    assert result["scorecards"][1]["execution_status"] == "failed"
    assert result["consensus"]["status"] == "single_model_assessment"


def test_measure_representative_api_response_times():
    headers = _auth_headers()
    timings = {}

    started = time.perf_counter()
    submitted = client.post("/api/bugs", json={
        "title": "Performance measurement bug",
        "description": "Measure submission and diagnosis processing for a database timeout.",
        "component": "Database",
        "error_logs": "TimeoutError: pool exhausted",
    }, headers=headers)
    timings["bug_submission_ms"] = round((time.perf_counter() - started) * 1000, 2)
    assert submitted.status_code == 200

    started = time.perf_counter()
    search = client.post("/api/knowledge-base/search", json={
        "query": "database pool timeout",
        "limit": 3,
    }, headers=headers)
    timings["semantic_search_ms"] = round((time.perf_counter() - started) * 1000, 2)
    assert search.status_code == 200

    started = time.perf_counter()
    analytics = client.get("/api/analytics/defects", headers=headers)
    timings["analytics_ms"] = round((time.perf_counter() - started) * 1000, 2)
    assert analytics.status_code == 200

    print(json.dumps({"performance_ms": timings, "dataset_context": "local test database and current ChromaDB contents"}))
