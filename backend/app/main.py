from datetime import datetime
import json
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.agents.agent_orchestrator import AgentOrchestrator
from app.database.database import SessionLocal, create_database
from app.schemas.bug import (
    BugCreate,
    BugReportResponse,
    ImportResponse,
    SearchRequest,
    CodeFixGenerateRequest,
    CodeDiffRequest,
    ProviderConfigRequest,
    ProviderTestRequest,
    EvaluationRequest,
    DebateRequest,
)
from app.services.bugzilla_collector import (
    MOZILLA_COLLECTION_NAME,
    BugzillaAPIError,
    MozillaBugzillaCollector,
)
from app.services.bug_service import create_bug_record, delete_bug_report, get_all_bugs, get_bug_report
from app.services.rag_service import HistoricalBugRAG
from app.services.code_fix_service import CodeFixService
from app.services.llm_provider_service import LlmProviderManager, LlmProviderAdapter
from app.services.evaluation_service import EvaluationService
from app.models.evaluation import LlmEvaluation
import uuid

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
app.state.agent_orchestrator = AgentOrchestrator(app.state.rag_service)
app.state.code_fix_service = CodeFixService()
app.state.llm_provider_manager = LlmProviderManager()
app.state.llm_provider_adapter = LlmProviderAdapter(app.state.llm_provider_manager)
app.state.evaluation_service = EvaluationService(app.state.llm_provider_adapter)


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
    def load_json(field):
        value = getattr(bug, field, None)
        try:
            return json.loads(value) if value else None
        except (TypeError, json.JSONDecodeError):
            return None
    try:
        agent_failures = json.loads(bug.agent_failures) if bug.agent_failures else []
    except (TypeError, json.JSONDecodeError):
        agent_failures = []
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
        "root_cause_analysis": load_json("root_cause_analysis"),
        "duplicate_detection": load_json("duplicate_detection"),
        "remediation": load_json("remediation"),
        "agent_failures": agent_failures,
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
    bug.root_cause_analysis = json.dumps(result["root_cause_analysis"], ensure_ascii=False)
    bug.duplicate_detection = json.dumps(result["duplicate_detection"], ensure_ascii=False)
    bug.remediation = json.dumps(result["remediation"], ensure_ascii=False)
    bug.agent_failures = json.dumps(result["agent_failures"], ensure_ascii=False)
    bug.analysis_status = result["analysis_status"]
    bug.severity = triage["severity"]
    bug.priority = triage["priority"]
    if triage["affected_component"] != "General":
        bug.component = triage["affected_component"]
    db.commit()
    db.refresh(bug)
    try:
        app.state.rag_service.index_submitted_bug(report)
    except Exception as exc:
        try:
            failures = json.loads(bug.agent_failures) if bug.agent_failures else []
        except (TypeError, json.JSONDecodeError):
            failures = []
        failures.append({"agent": "submitted_bug_indexing", "error": str(exc)})
        bug.agent_failures = json.dumps(failures, ensure_ascii=False)
        bug.analysis_status = "partial"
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
    historical = app.state.rag_service.search(payload.description, limit=5)
    orchestrated = app.state.agent_orchestrator.run(payload.model_dump(), historical.get("results", []))
    return {
        "message": "Complete diagnosis pipeline executed.",
        "report": payload.model_dump(),
        "historical_matches": historical.get("results", []),
        "bug_id": orchestrated.get("bug_id"),
        "triage_analysis": orchestrated["triage_analysis"],
        "log_analysis": orchestrated["log_analysis"],
        "root_cause_analysis": orchestrated["root_cause_analysis"],
        "duplicate_detection": orchestrated["duplicate_detection"],
        "remediation": orchestrated["remediation"],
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
    def load_json(field, default):
        value = getattr(bug, field, None)
        try:
            return json.loads(value) if value else default
        except (TypeError, json.JSONDecodeError):
            return default
    return {
        "bug_id": bug.bug_id,
        "triage_analysis": triage,
        "log_analysis": log,
        "root_cause_analysis": load_json("root_cause_analysis", {}),
        "duplicate_detection": load_json("duplicate_detection", {}),
        "remediation": load_json("remediation", {}),
        "agent_failures": load_json("agent_failures", []),
        "analysis_status": getattr(bug, "analysis_status", None) or "pending",
    }


@app.post("/api/bugs/{bug_id}/analysis/retry")
def retry_bug_analysis(bug_id: str, db: Session = Depends(get_db)):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    run_and_store_bug_analysis(db, bug)
    return serialize_bug(bug)


@app.get("/api/code-fix/presets")
def code_fix_presets():
    return {"presets": app.state.code_fix_service.list_presets()}


@app.post("/api/code-fix/generate")
def generate_code_fix(payload: CodeFixGenerateRequest):
    result = app.state.code_fix_service.generate(
        payload.model_dump(),
        rag_service=app.state.rag_service,
    )
    return result


@app.post("/api/code-fix/diff")
def generate_code_diff(payload: CodeDiffRequest):
    diff = app.state.code_fix_service.generate_diff(payload.original_code, payload.corrected_code)
    return {"unified_diff": diff}


@app.get("/api/code-fix/submitted-bugs")
def code_fix_submitted_bugs(db: Session = Depends(get_db)):
    return [serialize_bug(bug) for bug in get_all_bugs(db)]


@app.get("/api/llm/providers")
def llm_providers():
    return {"providers": app.state.llm_provider_manager.status()}


@app.post("/api/llm/providers/configure")
def configure_llm_provider(payload: ProviderConfigRequest):
    try:
        status = app.state.llm_provider_manager.configure(payload.model_dump(exclude={"api_key"}))
        if payload.api_key:
            # Retain the secret only in process environment variables, never in response data.
            import os
            env_name = {
                "gemini": "GEMINI_API_KEY",
                "groq": "GROQ_API_KEY",
                "openai": "OPENAI_API_KEY",
                "anthropic": "ANTHROPIC_API_KEY",
                "mistral": "MISTRAL_API_KEY",
                "custom": "CUSTOM_API_KEY",
            }.get(payload.provider)
            if env_name:
                os.environ[env_name] = payload.api_key
        return {"provider": status}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/llm/providers/test")
async def test_llm_provider(payload: ProviderTestRequest):
    result = await app.state.llm_provider_adapter.test_connection(
        payload.provider.lower(),
        timeout=payload.timeout_seconds,
    )
    return result


@app.post("/api/llm/evaluate")
async def evaluate_llm_models(payload: EvaluationRequest, db: Session = Depends(get_db)):
    providers = [provider.lower() for provider in payload.providers]
    unknown = [provider for provider in providers if provider not in app.state.llm_provider_manager.status()]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported providers: {', '.join(unknown)}")
    context = payload.model_dump(exclude={"providers", "timeout_seconds"})
    evaluation = await app.state.evaluation_service.evaluate(
        providers,
        context,
        timeout=payload.timeout_seconds,
    )
    record = LlmEvaluation(
        evaluation_id=evaluation["evaluation_id"],
        request_payload=json.dumps(context, ensure_ascii=False),
        scorecards=json.dumps(evaluation["scorecards"], ensure_ascii=False),
        consensus=json.dumps(evaluation["consensus"], ensure_ascii=False),
    )
    db.add(record)
    db.commit()
    return evaluation


@app.get("/api/llm/evaluate/{evaluation_id}")
def get_llm_evaluation(evaluation_id: str, db: Session = Depends(get_db)):
    record = db.query(LlmEvaluation).filter(LlmEvaluation.evaluation_id == evaluation_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    try:
        return {
            "evaluation_id": record.evaluation_id,
            "context": json.loads(record.request_payload),
            "scorecards": json.loads(record.scorecards),
            "consensus": json.loads(record.consensus) if record.consensus else None,
            "created_at": record.created_at.isoformat() if record.created_at else "",
        }
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="Stored evaluation data is invalid.") from exc


@app.post("/api/llm/council")
async def run_llm_council(payload: EvaluationRequest, db: Session = Depends(get_db)):
    return await evaluate_llm_models(payload, db)


@app.post("/api/llm/debate")
async def run_llm_debate(payload: DebateRequest, db: Session = Depends(get_db)):
    providers = [provider.lower() for provider in payload.providers]
    unknown = [provider for provider in providers if provider not in app.state.llm_provider_manager.status()]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported providers: {', '.join(unknown)}")
    context = payload.model_dump(exclude={"providers", "timeout_seconds", "rounds"})
    debate = await app.state.evaluation_service.debate(
        providers,
        context,
        rounds=payload.rounds,
        timeout=payload.timeout_seconds,
    )
    record = LlmEvaluation(
        evaluation_id=debate["debate_id"],
        request_payload=json.dumps(context, ensure_ascii=False),
        scorecards=json.dumps(debate["final_evaluation"]["scorecards"], ensure_ascii=False),
        consensus=json.dumps(debate["final_evaluation"]["consensus"], ensure_ascii=False),
        debate=json.dumps(debate["rounds"], ensure_ascii=False),
    )
    db.add(record)
    db.commit()
    return debate


@app.get("/api/system-info")
def system_info():
    return {
        "project": "Intelligent Bug Diagnosis Platform",
        "phase": "Milestone 3: Complete Diagnosis and Fix Assistance",
        "database": "SQLite",
        "vector_store": "ChromaDB",
        "embedding_model": "all-MiniLM-L6-v2",
        "last_updated": datetime.utcnow().isoformat() + "Z",
    }
