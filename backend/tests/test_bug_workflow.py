import uuid
import chromadb
import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.services.rag_service import HistoricalBugRAG

client = TestClient(app)


def _auth_headers():
    uname = f"wf_{uuid.uuid4().hex[:8]}"
    res = client.post("/api/auth/register", json={
        "username": uname,
        "email": f"{uname}@example.local",
        "password": "correct-horse-battery",
    })
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.cookies['bugsense_session']}"}


class TestEmbeddingModel:
    def encode(self, texts, batch_size=32, convert_to_numpy=True):
        return np.ones((len(texts), 3), dtype=np.float32)


def test_submit_bug_and_fetch():
    payload = {
        "title": "Login flow fails after password reset",
        "description": "After resetting the password, the login page redirects to a blank screen. The error appears for both web and mobile sessions.",
        "language": "Python",
        "project_name": "Auth Service",
        "component": "Login",
        "severity": "high",
        "priority": "urgent",
        "error_logs": "RuntimeError: token expired",
        "stack_trace": "Traceback: auth_service.py -> login()",
    }

    headers = _auth_headers()
    response = client.post("/api/bugs", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    bug = response.json()
    assert bug["title"] == payload["title"]
    assert bug["bug_id"].startswith("BUG-")

    list_response = client.get("/api/bugs", headers=headers)
    assert list_response.status_code == 200
    assert any(item["bug_id"] == bug["bug_id"] for item in list_response.json())

    detail = client.get(f"/api/bugs/{bug['bug_id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["description"] == payload["description"]


def test_invalid_bug_submission():
    headers = _auth_headers()
    payload = {"title": "X", "description": ""}
    response = client.post("/api/bugs", json=payload, headers=headers)
    assert response.status_code == 422


def test_upload_validation():
    headers = _auth_headers()
    file = ("bad.exe", b"#!/usr/bin/env python\nprint('hello')", "application/octet-stream")
    response = client.post("/api/bugs/upload", files={"file": file}, headers=headers)
    assert response.status_code == 400


def test_knowledge_base_import_and_search(monkeypatch, tmp_path):
    rag = HistoricalBugRAG.__new__(HistoricalBugRAG)
    rag.client = chromadb.PersistentClient(path=str(tmp_path / "vector_store"))
    rag.model = TestEmbeddingModel()
    rag.collection = rag._get_collection("historical_bug_reports")
    monkeypatch.setattr(app.state, "rag_service", rag)

    payload = {
        "records": [
            {
                "bug_id": "TEST-100",
                "summary": "Database timeout after retry",
                "description": "The application times out after repeated HTTP retries when the database pool is saturated.",
                "product": "Core service",
                "component": "database",
                "severity": "high",
                "priority": "high",
                "status": "resolved",
                "resolution": "Reduced retry loops and cleaned the queued jobs after a timeout.",
                "comments": "The timeout loop caused repeated retries when the DB pool was exhausted.",
                "error_logs": "TimeoutError: database pool exhausted",
                "stack_trace": "at JobQueue.retry()"
            }
        ]
    }

    headers = _auth_headers()
    import_response = client.post("/api/knowledge-base/import", json=payload, headers=headers)
    assert import_response.status_code == 200, import_response.text
    assert import_response.json()["imported_records"] == 1

    search_response = client.post(
        "/api/knowledge-base/search",
        json={"query": "The system times out after recursive retry loops when the database pool is full", "limit": 3},
        headers=headers,
    )
    assert search_response.status_code == 200, search_response.text
    data = search_response.json()
    assert "results" in data
    assert data["results"]
