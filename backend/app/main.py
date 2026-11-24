from datetime import datetime
import json
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.agents.agent_orchestrator import AgentOrchestrator
from app.database.database import SessionLocal, create_database
from app.schemas.bug import BugCreate, BugReportResponse, ImportResponse, SearchRequest
from app.services.bugzilla_collector import (
    MOZILLA_COLLECTION_NAME,
    BugzillaAPIError,
    MozillaBugzillaCollector,
)
from app.services.bug_service import create_bug_record, delete_bug_report, get_all_bugs, get_bug_report
from app.services.rag_service import HistoricalBugRAG

create_database()
app = FastAPI(title="Intelligent Bug Diagnosis Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.state.rag_service = HistoricalBugRAG()
app.state.agent_orchestrator = AgentOrchestrator()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def serialize_bug(bug) -> dict:
    try:
        triage_analysis = json.loads(bug.triage_analysis) if bug.triage_analysis else None
    except (TypeError, json.JSONDecodeError):
        triage_analysis = None
    try:
        log_analysis = json.loads(bug.log_analysis) if bug.log_analysis else None
    except (TypeError, json.JSONDecodeError):
        log_analysis = None
    return {
        "bug_id": bug.bug_id,
        "title": bug.title,
        "description": bug.description,
        "language": bug.language,
        "project_name": bug.project_name,
        "component": bug.component,
        "severity": bug.severity,
        "priority": bug.priority,
        "status": bug.status,
        "error_logs": bug.error_logs,
        "stack_trace": bug.stack_trace,
        "source": bug.source,
        "triage_analysis": triage_analysis,
        "log_analysis": log_analysis,
        "analysis_status": getattr(bug, "analysis_status", None) or "pending",
        "created_at": bug.created_at.isoformat() if bug.created_at else "",
        "updated_at": bug.updated_at.isoformat() if bug.updated_at else "",
    }


def run_and_store_bug_analysis(db: Session, bug) -> dict:
    report = {
        "bug_id": bug.bug_id,
        "title": bug.title,
        "description": bug.description,
        "language": bug.language,
        "project_name": bug.project_name,
        "component": bug.component,
        "severity": bug.severity,
        "priority": bug.priority,
        "error_logs": bug.error_logs,
        "stack_trace": bug.stack_trace,
    }
    result = app.state.agent_orchestrator.run(report)
    triage = result["triage_analysis"]
    bug.triage_analysis = json.dumps(triage, ensure_ascii=False)
    bug.log_analysis = json.dumps(result["log_analysis"], ensure_ascii=False)
    bug.analysis_status = result["analysis_status"]
    bug.severity = triage["severity"]
    bug.priority = triage["priority"]
    if triage["affected_component"] != "General":
        bug.component = triage["affected_component"]
    db.commit()
    db.refresh(bug)
    return result


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "intelligent-bug-diagnosis-platform"}


@app.post("/api/bugs", response_model=BugReportResponse)
def submit_bug(payload: BugCreate, db: Session = Depends(get_db)):
    try:
        bug = create_bug_record(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    run_and_store_bug_analysis(db, bug)
    return serialize_bug(bug)


@app.get("/api/bugs", response_model=list[BugReportResponse])
def list_bugs(severity: Optional[str] = None, status: Optional[str] = None, db: Session = Depends(get_db)):
    bugs = get_all_bugs(db, severity=severity, status=status)
    return [serialize_bug(bug) for bug in bugs]


@app.get("/api/bugs/{bug_id}", response_model=BugReportResponse)
def get_bug(bug_id: str, db: Session = Depends(get_db)):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    return serialize_bug(bug)


@app.delete("/api/bugs/{bug_id}")
def delete_bug(bug_id: str, db: Session = Depends(get_db)):
    success = delete_bug_report(db, bug_id)
    if not success:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    return {"message": "Bug report deleted successfully.", "bug_id": bug_id}


@app.post("/api/bugs/upload", response_model=BugReportResponse)
async def upload_bug_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    allowed = {".txt", ".log", ".json", ".csv", ".md"}
    file_path = Path(file.filename or "upload")
    if file_path.suffix.lower() not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use TXT, LOG, JSON, CSV or MD.")
    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Uploaded files cannot exceed 2MB.")

    try:
        decoded = content.decode("utf-8")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1", errors="replace")

    payload = BugCreate(
        title=(file.filename or "Uploaded bug report").replace(".", " ").strip() or "Uploaded bug report",
        description=decoded[:2000] if decoded else "Uploaded file had no readable content.",
        error_logs=decoded if len(decoded) < 6000 else decoded[:6000],
        source="upload",
    )
    bug = create_bug_record(db, payload)
    run_and_store_bug_analysis(db, bug)
    return serialize_bug(bug)


@app.post("/api/knowledge-base/import")
async def import_knowledge_base(
    request: Request,
    file: Optional[UploadFile] = File(default=None),
    file_format: str = Form(default="json"),
    db: Session = Depends(get_db),
):
    _ = db
    if file is not None:
        allowed = {".csv", ".json"}
        file_name = Path(file.filename or "dataset")
        if file_name.suffix.lower() not in allowed:
            raise HTTPException(status_code=400, detail="Only CSV and JSON files are supported for dataset import.")
        content = await file.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Dataset file exceeds the 5MB limit.")
        temp_dir = Path(__file__).resolve().parents[2] / "backend" / "uploads"
        temp_dir.mkdir(parents=True, exist_ok=True)
        temp_file = temp_dir / file_name.name
        temp_file.write_bytes(content)
        result = app.state.rag_service.import_file(str(temp_file), file_format or file_name.suffix.lstrip("."))
        return ImportResponse(
            message=result["message"],
            imported_records=result["imported_records"],
            source=file_name.suffix.upper().lstrip("."),
        )

    payload = await request.json()
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise HTTPException(status_code=400, detail="Expected a JSON object containing a 'records' list.")
    result = app.state.rag_service.import_records(records)
    return ImportResponse(
        message=result["message"],
        imported_records=result["imported_records"],
        source="json",
    )


@app.get("/api/knowledge-base/stats")
def knowledge_base_stats():
    return app.state.rag_service.get_stats()


@app.post("/api/knowledge-base/search")
def search_knowledge_base(payload: SearchRequest):
    return app.state.rag_service.search(payload.query, limit=payload.limit)


@app.post("/api/knowledge-base/mozilla/collect")
def collect_mozilla_bugzilla(limit: int = Query(default=5, ge=1, le=25)):
    try:
        return MozillaBugzillaCollector().collect_and_index(app.state.rag_service, batch_size=limit)
    except BugzillaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/knowledge-base/mozilla/stats")
def mozilla_knowledge_base_stats():
    return app.state.rag_service.get_stats(collection_name=MOZILLA_COLLECTION_NAME)


@app.post("/api/knowledge-base/mozilla/search")
def search_mozilla_knowledge_base(payload: SearchRequest):
    return app.state.rag_service.search(
        payload.query,
        limit=payload.limit,
        collection_name=MOZILLA_COLLECTION_NAME,
    )


@app.post("/api/diagnosis/analyze")
def analyze_bug_report(payload: BugCreate):
    historical = app.state.rag_service.search(payload.description, limit=3)
    orchestrated = app.state.agent_orchestrator.run(payload.model_dump(), historical.get("results", []))
    return {
        "message": "Triage and log analysis completed.",
        "report": payload.model_dump(),
        "historical_matches": historical.get("results", []),
        "bug_id": orchestrated.get("bug_id"),
        "triage_analysis": orchestrated["triage_analysis"],
        "log_analysis": orchestrated["log_analysis"],
        "analysis_status": orchestrated["analysis_status"],
        "agent_failures": orchestrated["agent_failures"],
    }


@app.get("/api/bugs/{bug_id}/analysis")
def get_bug_analysis(bug_id: str, db: Session = Depends(get_db)):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    try:
        triage = json.loads(bug.triage_analysis) if bug.triage_analysis else {}
    except (TypeError, json.JSONDecodeError):
        triage = {}
    try:
        log = json.loads(bug.log_analysis) if bug.log_analysis else {}
    except (TypeError, json.JSONDecodeError):
        log = {}
    return {
        "bug_id": bug.bug_id,
        "triage_analysis": triage,
        "log_analysis": log,
        "analysis_status": getattr(bug, "analysis_status", None) or "pending",
    }


@app.get("/api/system-info")
def system_info():
    return {
        "project": "Intelligent Bug Diagnosis Platform",
        "phase": "Milestone 2: Triage and Log Analysis",
        "database": "SQLite",
        "vector_store": "ChromaDB",
        "embedding_model": "all-MiniLM-L6-v2",
        "last_updated": datetime.utcnow().isoformat() + "Z",
    }
