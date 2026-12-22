from datetime import datetime, timezone
import json
import csv
import io
from app.models.bug import BugReport
from pathlib import Path
import re
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.agents.agent_orchestrator import AgentOrchestrator
from app.agents.log_analysis_agent import LogAnalysisAgent
from app.agents.triage_agent import TriageAgent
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
    ResolveBugRequest,
    ApproveKnowledgeBaseRequest,
)
from app.services.bugzilla_collector import (
    MOZILLA_COLLECTION_NAME,
    BugzillaAPIError,
    MozillaBugzillaCollector,
)
from app.services.tracker_collectors import (
    APACHE_COLLECTION_NAME,
    ECLIPSE_COLLECTION_NAME,
    ApacheJiraCollector,
    EclipseBugzillaCollector,
)
from app.services.bug_service import create_bug_record, delete_bug_report, get_all_bugs, get_bug_report
from app.services.rag_service import HistoricalBugRAG
from app.services.code_fix_service import CodeFixService
from app.services.llm_provider_service import LlmProviderManager, LlmProviderAdapter
from app.services.evaluation_service import EvaluationService
from app.models.evaluation import LlmEvaluation
from app.services.analytics_service import DefectAnalyticsService
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    PreferencesUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.models.user import AuthSession, User
from app.services.auth_service import (
    create_password_reset_token,
    create_session,
    get_user_from_token,
    hash_password,
    revoke_user_sessions,
    send_password_reset_email,
    smtp_configured,
    token_hash,
    verify_and_consume_reset_token,
    verify_password,
)
import uuid

create_database()
app = FastAPI(title="Intelligent Bug Diagnosis Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
    ],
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
app.state.analytics_service = DefectAnalyticsService()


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
        "expected_behavior": getattr(bug, "expected_behavior", None),
        "actual_behavior": getattr(bug, "actual_behavior", None),
        "steps_to_reproduce": getattr(bug, "steps_to_reproduce", None),
        "environment": getattr(bug, "environment", None),
        "source_code": getattr(bug, "source_code", None),
        "source": bug.source,
        "triage_analysis": triage_analysis,
        "log_analysis": log_analysis,
        "root_cause_analysis": load_json("root_cause_analysis"),
        "duplicate_detection": load_json("duplicate_detection"),
        "remediation": load_json("remediation"),
        "agent_failures": agent_failures,
        "resolution_status": getattr(bug, "resolution_status", None) or "unresolved",
        "confirmed_resolution": getattr(bug, "confirmed_resolution", None),
        "confirmed_fix_details": getattr(bug, "confirmed_fix_details", None),
        "confirmed_root_cause": getattr(bug, "confirmed_root_cause", None),
        "kb_approved": bool(getattr(bug, "kb_approved", 0)),
        "kb_indexed": bool(getattr(bug, "kb_indexed", 0)),
        "kb_indexing_error": getattr(bug, "kb_indexing_error", None),
        "resolved_at": bug.resolved_at.isoformat() if getattr(bug, "resolved_at", None) else None,
        "kb_approved_at": bug.kb_approved_at.isoformat() if getattr(bug, "kb_approved_at", None) else None,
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
        "expected_behavior": getattr(bug, "expected_behavior", None),
        "actual_behavior": getattr(bug, "actual_behavior", None),
        "steps_to_reproduce": getattr(bug, "steps_to_reproduce", None),
        "environment": getattr(bug, "environment", None),
        "source_code": getattr(bug, "source_code", None),
    }
    # Restrict candidates in SQL before nearest-neighbor ranking, including for legacy vectors.
    eligible = db.query(BugReport.bug_id).filter(BugReport.owner_id == bug.owner_id, BugReport.bug_id != bug.bug_id)
    report["owner_id"] = bug.owner_id
    result = app.state.agent_orchestrator.run(report, allowed_ids=[row[0] for row in eligible] if bug.owner_id else [])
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


SESSION_COOKIE = "bugsense_session"


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default validation response can echo passwords and reset tokens.
    errors = [{"loc": e["loc"], "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


def set_session(response: Response, request: Request, token: str, remember: bool = False):
    response.set_cookie(
        SESSION_COOKIE, token, httponly=True, secure=request.url.scheme == "https",
        samesite="strict", path="/api", max_age=7 * 86400 if remember else None,
    )
    response.headers["Cache-Control"] = "no-store"


def session_token(request: Request, authorization: Optional[str] = Header(default=None)):
    if authorization is None:
        return request.cookies.get(SESSION_COOKIE)
    return authorization[7:].strip() if authorization.lower().startswith("bearer ") else None


def require_user(token: Optional[str] = Depends(session_token), db: Session = Depends(get_db)):
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")
    user = get_user_from_token(db, token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")
    return user


def get_optional_user(db: Session, authorization: Optional[str]) -> Optional[User]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    return get_user_from_token(db, token)


def require_admin(user: User = Depends(require_user)):
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return user


def serialize_user(user: User) -> dict:
    try:
        prefs = json.loads(user.preferences) if getattr(user, "preferences", None) else {}
        if not isinstance(prefs, dict):
            prefs = {}
    except (TypeError, json.JSONDecodeError):
        prefs = {}
    return {
        "id": user.id,
        "username": user.username,
        "full_name": getattr(user, "full_name", None) or user.username,
        "email": user.email,
        "role": user.role,
        "is_active": bool(user.is_active),
        "preferences": prefs,
        "created_at": user.created_at.isoformat() if user.created_at else "",
    }


def _check_bug_access(bug, user: User, action: str = "access") -> None:
    if user.role == "admin":
        return
    if bug.owner_id != user.id:
        raise HTTPException(status_code=403, detail=f"You do not have permission to {action} another user's bug report.")


@app.post("/api/auth/register")
def register(request: Request, response: Response, payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if any(user.email.lower() == email for user in db.query(User).all()):
        raise HTTPException(status_code=409, detail="Email is already in use.")

    raw_username = (payload.username or "").strip()
    if not raw_username:
        base = re.sub(r"[^a-zA-Z0-9_.-]+", "_", email.split("@")[0]).strip("_") or "user"
        raw_username = base[:60]
        candidate = raw_username
        suffix = 1
        while db.query(User).filter(User.username == candidate).first():
            suffix += 1
            candidate = f"{raw_username[:54]}_{suffix}"
        raw_username = candidate
    elif db.query(User).filter(User.username == raw_username).first():
        raise HTTPException(status_code=409, detail="Username is already in use.")

    role = "admin" if db.query(User).count() == 0 else "user"
    full_name = (payload.full_name or "").strip() or raw_username
    user = User(
        username=raw_username,
        full_name=full_name,
        email=email,
        password_hash=hash_password(payload.password),
        role=role,
        is_active=1,
        preferences=json.dumps({"default_language": "Python", "compact_view": False}),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_session(db, user)
    set_session(response, request, token)
    return {"user": serialize_user(user)}


@app.post("/api/auth/login")
def login(request: Request, response: Response, payload: LoginRequest, db: Session = Depends(get_db)):
    identifier = payload.username.strip()
    user = (
        db.query(User)
        .filter((User.username == identifier) | (User.email == identifier.lower()))
        .filter(User.is_active == 1)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username/email or password.")
    token = create_session(db, user, remember_me=payload.remember_me)
    set_session(response, request, token, payload.remember_me)
    return {"user": serialize_user(user)}


@app.post("/api/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    if not smtp_configured():
        return {
            "message": "Email delivery is not configured. No reset email was sent. Contact your administrator.",
            "smtp_configured": False, "email_sent": False,
        }
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active == 1).first()
    if user:
        raw_token = create_password_reset_token(db, user)
        try:
            delivery = send_password_reset_email(user.email, raw_token)
            if not delivery.get("delivered"):
                raise RuntimeError("Delivery unavailable")
        except Exception:
            raise HTTPException(status_code=502, detail="Reset email delivery failed. Try again later.") from None
    return {
        "message": "If the address belongs to an active account, check your inbox for reset instructions.",
        "smtp_configured": True,
    }


@app.post("/api/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = verify_and_consume_reset_token(db, payload.token, payload.new_password)
    if not user:
        raise HTTPException(status_code=400, detail="Invalid, expired, or already used password reset token.")
    return {"message": "Password reset successfully. Please sign in with your new password."}


@app.post("/api/auth/change-password")
def change_password(request: Request, response: Response,
    payload: ChangePasswordRequest,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    revoke_user_sessions(db, user.id)
    new_token = create_session(db, user)
    set_session(response, request, new_token)
    return {"message": "Password updated successfully."}


@app.put("/api/auth/preferences")
def update_preferences(
    payload: PreferencesUpdateRequest,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if len(cleaned_name) < 2:
            raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
        user.full_name = cleaned_name
    if payload.preferences is not None:
        user.preferences = json.dumps(payload.preferences, ensure_ascii=False)
    db.commit()
    db.refresh(user)
    return {"user": serialize_user(user)}


@app.post("/api/auth/logout")
def logout(response: Response, token: Optional[str] = Depends(session_token), db: Session = Depends(get_db)):
    response.delete_cookie(SESSION_COOKIE, path="/api")
    if token:
        session = db.query(AuthSession).filter(AuthSession.token_hash == token_hash(token)).first()
        if session:
            db.delete(session)
            db.commit()
    return {"message": "Logged out."}


@app.get("/api/auth/me")
def auth_me(user: User = Depends(require_user)):
    return {"user": serialize_user(user)}


@app.get("/api/admin/users")
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    _ = admin
    return [serialize_user(user) for user in db.query(User).order_by(User.created_at.desc()).all()]


@app.post("/api/admin/users/{user_id}/toggle")
def toggle_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="Administrators cannot disable their own account.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_active = 0 if user.is_active else 1
    db.commit()
    db.refresh(user)
    return {"user": serialize_user(user)}


@app.post("/api/bugs", response_model=BugReportResponse)
def submit_bug(
    payload: BugCreate,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    try:
        bug = create_bug_record(db, payload, owner_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    run_and_store_bug_analysis(db, bug)
    return serialize_bug(bug)


@app.get("/api/bugs", response_model=list[BugReportResponse])
def list_bugs(
    severity: Optional[str] = None,
    status: Optional[str] = None,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    owner_filter = None if user.role == "admin" else user.id
    bugs = get_all_bugs(db, severity=severity, status=status, owner_id=owner_filter)
    return [serialize_bug(bug) for bug in bugs]


@app.get("/api/bugs/{bug_id}", response_model=BugReportResponse)
def get_bug(bug_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    _check_bug_access(bug, user, "view")
    return serialize_bug(bug)


@app.delete("/api/bugs/{bug_id}")
def delete_bug(
    bug_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    _check_bug_access(bug, user, "delete")
    if not delete_bug_report(db, bug_id):
        raise HTTPException(status_code=404, detail="Bug report not found.")
    return {"message": "Bug report deleted successfully.", "bug_id": bug_id}


@app.post("/api/bugs/upload", response_model=BugReportResponse)
async def upload_bug_file(
    file: UploadFile = File(...),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    allowed = {".txt", ".log", ".json", ".csv", ".md"}
    file_path = Path(file.filename or "upload")
    if file_path.suffix.lower() not in allowed:
        raise HTTPException(status_code=400, detail="Unsupported file type. Use TXT, LOG, JSON, CSV or MD.")
    if any(c in file.filename for c in "/\\:\r\n") or len(file.filename) > 240:
        raise HTTPException(status_code=400, detail="Use a plain filename without directory paths.")
    content = await file.read(2 * 1024 * 1024 + 1)
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Uploaded files cannot exceed 2MB.")
    try:
        decoded = content.decode("utf-8-sig").strip()
        if not decoded or "\x00" in decoded:
            raise ValueError
        fields = {}
        if file_path.suffix.lower() == ".json":
            entry = json.loads(decoded)
            if isinstance(entry, list) and len(entry) == 1:
                entry = entry[0]
            if not isinstance(entry, dict):
                raise ValueError
            fields = entry
        elif file_path.suffix.lower() == ".csv":
            reader = csv.DictReader(io.StringIO(decoded), strict=True)
            fields = next(reader)
            if None in fields or None in fields.values() or next(reader, None) is not None:
                raise ValueError
        if file_path.suffix.lower() in {".json", ".csv"}:
            fields = {str(k).lower().strip(): v.strip() for k, v in fields.items() if isinstance(v, str) and v.strip()}
            fields["error_logs"] = fields.get("error_logs") or fields.get("logs") or fields.get("message")
            decoded = fields.get("description") or fields.get("error_logs") or fields.get("stack_trace") or ""
            if not decoded:
                raise ValueError
        else:
            fields["error_logs"] = decoded[:6000]
        extras = {k: fields[k] for k in ("language", "component", "project_name", "steps_to_reproduce",
                  "environment", "expected_behavior", "actual_behavior", "source_code", "stack_trace", "error_logs")
                  if fields.get(k)}
        payload = BugCreate(title=fields.get("title") or file.filename.replace(".", " ").strip(),
                            description=decoded[:2000] if len(decoded) >= 10 else f"Uploaded report: {decoded}",
                            source="upload", **extras)
    except (ValueError, csv.Error, StopIteration, RecursionError):
        raise HTTPException(status_code=400, detail="Use non-empty UTF-8 text or one JSON/CSV report with description, error_logs or stack_trace.")
    bug = create_bug_record(db, payload, owner_id=user.id)
    run_and_store_bug_analysis(db, bug)
    return serialize_bug(bug)


@app.post("/api/knowledge-base/import")
async def import_knowledge_base(
    request: Request,
    file: Optional[UploadFile] = File(default=None),
    file_format: str = Form(default="json"),
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    _ = (db, user)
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
            indexed_chunks=result.get("indexed_chunks", 0),
            skipped_records=result.get("skipped_records", 0),
            failed_records=result.get("failed_records", 0),
            failed_record_reasons=result.get("failed_record_reasons", []),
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
        indexed_chunks=result.get("indexed_chunks", 0),
        skipped_records=result.get("skipped_records", 0),
        failed_records=result.get("failed_records", 0),
        failed_record_reasons=result.get("failed_record_reasons", []),
    )


@app.get("/api/knowledge-base/stats")
def knowledge_base_stats(user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.historical_stats()


@app.get("/api/knowledge-base/records")
def list_knowledge_base_records(
    q: str = "",
    component: str = "",
    source: str = "",
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(require_user),
):
    _ = user
    return app.state.rag_service.list_records(
        query=q,
        component=component,
        source=source,
        limit=limit,
        offset=offset,
    )


@app.post("/api/knowledge-base/reindex")
async def reindex_knowledge_base(request: Request, admin: User = Depends(require_admin)):
    _ = admin
    payload = await request.json()
    records = payload.get("records") if isinstance(payload, dict) else payload
    if not isinstance(records, list):
        raise HTTPException(status_code=400, detail="Expected a JSON object containing a 'records' list.")
    result = app.state.rag_service.reindex_records(records)
    return result


@app.post("/api/knowledge-base/backup")
def backup_knowledge_base(collection_name: Optional[str] = None, admin: User = Depends(require_admin)):
    _ = admin
    return app.state.rag_service.backup_collection(collection_name)


@app.post("/api/knowledge-base/search")
def search_knowledge_base(payload: SearchRequest, user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.search_all_historical(payload.query, limit=payload.limit)


@app.post("/api/knowledge-base/mozilla/collect")
def collect_mozilla_bugzilla(limit: int = Query(default=5, ge=1, le=25), admin: User = Depends(require_admin)):
    _ = admin
    try:
        return MozillaBugzillaCollector().collect_and_index(app.state.rag_service, batch_size=limit)
    except BugzillaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/knowledge-base/mozilla/stats")
def mozilla_knowledge_base_stats(user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.get_stats(collection_name=MOZILLA_COLLECTION_NAME)


@app.post("/api/knowledge-base/mozilla/search")
def search_mozilla_knowledge_base(payload: SearchRequest, user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.search(
        payload.query,
        limit=payload.limit,
        collection_name=MOZILLA_COLLECTION_NAME,
    )


@app.post("/api/knowledge-base/apache/collect")
def collect_apache_jira(limit: int = Query(default=5, ge=1, le=25), project: str = Query(default="HTTPCLIENT"), admin: User = Depends(require_admin)):
    _ = admin
    try:
        return ApacheJiraCollector().collect_and_index(app.state.rag_service, batch_size=limit, product=project)
    except BugzillaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/knowledge-base/apache/stats")
def apache_knowledge_base_stats(user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.get_stats(collection_name=APACHE_COLLECTION_NAME)


@app.post("/api/knowledge-base/apache/search")
def search_apache_knowledge_base(payload: SearchRequest, user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.search(
        payload.query,
        limit=payload.limit,
        collection_name=APACHE_COLLECTION_NAME,
    )


@app.post("/api/knowledge-base/eclipse/collect")
def collect_eclipse_bugzilla(limit: int = Query(default=5, ge=1, le=25), product: str = Query(default="Platform"), admin: User = Depends(require_admin)):
    _ = admin
    try:
        return EclipseBugzillaCollector().collect_and_index(app.state.rag_service, batch_size=limit, product=product)
    except BugzillaAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/knowledge-base/eclipse/stats")
def eclipse_knowledge_base_stats(user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.get_stats(collection_name=ECLIPSE_COLLECTION_NAME)


@app.post("/api/knowledge-base/eclipse/search")
def search_eclipse_knowledge_base(payload: SearchRequest, user: User = Depends(require_user)):
    _ = user
    return app.state.rag_service.search(
        payload.query,
        limit=payload.limit,
        collection_name=ECLIPSE_COLLECTION_NAME,
    )


@app.post("/api/diagnosis/analyze")
def analyze_bug_report(payload: BugCreate, user: User = Depends(require_user)):
    _ = user
    orchestrated = app.state.agent_orchestrator.run(payload.model_dump(), allowed_ids=[])
    return {
        "message": "Complete diagnosis pipeline executed.",
        "report": payload.model_dump(),
        "historical_matches": orchestrated["root_cause_analysis"].get("supporting_evidence", []),
        "bug_id": orchestrated.get("bug_id"),
        "triage_analysis": orchestrated["triage_analysis"],
        "log_analysis": orchestrated["log_analysis"],
        "root_cause_analysis": orchestrated["root_cause_analysis"],
        "duplicate_detection": orchestrated["duplicate_detection"],
        "remediation": orchestrated["remediation"],
        "analysis_status": orchestrated["analysis_status"],
        "agent_failures": orchestrated["agent_failures"],
        "agent_timings_ms": orchestrated.get("agent_timings_ms", {}),
    }


@app.get("/api/bugs/{bug_id}/analysis")
def get_bug_analysis(bug_id: str, user: User = Depends(require_user), db: Session = Depends(get_db)):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    _check_bug_access(bug, user, "view")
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
def retry_bug_analysis(
    bug_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    _check_bug_access(bug, user, "retry")
    run_and_store_bug_analysis(db, bug)
    return serialize_bug(bug)


@app.get("/api/analytics/defects")
def defect_analytics(
    language: Optional[str] = None,
    component: Optional[str] = None,
    severity: Optional[str] = None,
    priority: Optional[str] = None,
    exception_type: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    user: User = Depends(require_user),
    db: Session = Depends(get_db),
):
    return app.state.analytics_service.calculate(
        db,
        language=language,
        component=component,
        severity=severity,
        priority=priority,
        exception_type=exception_type,
        date_from=date_from,
        date_to=date_to,
        rag_service=app.state.rag_service,
        owner_id=None if user.role == "admin" else user.id,
    )


@app.get("/api/knowledge-growth")
def knowledge_growth_bugs(
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _ = user
    bugs = get_all_bugs(db)
    return [
        serialize_bug(bug)
        for bug in bugs
        if (bug.status or "").lower() in {"resolved", "closed"}
        or bool(getattr(bug, "confirmed_resolution", None))
        or bool(getattr(bug, "resolution_status", None) not in {None, "unresolved"})
    ]


@app.post("/api/bugs/{bug_id}/resolve")
def resolve_bug_for_knowledge(
    bug_id: str,
    payload: ResolveBugRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _ = admin
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    if len(payload.confirmed_resolution.strip()) < 10:
        raise HTTPException(status_code=400, detail="Enter a substantive resolution.")
    bug.status = payload.resolution_status
    bug.resolution_status = payload.resolution_status
    bug.confirmed_resolution = payload.confirmed_resolution.strip()
    bug.confirmed_fix_details = payload.confirmed_fix_details.strip() if payload.confirmed_fix_details else bug.confirmed_fix_details
    bug.confirmed_root_cause = payload.confirmed_root_cause.strip() if payload.confirmed_root_cause else bug.confirmed_root_cause
    bug.resolved_at = datetime.now(timezone.utc)
    bug.kb_approved_at = None
    bug.kb_approved = 0
    bug.kb_indexed = 0
    bug.kb_indexing_error = None
    db.commit()
    db.refresh(bug)
    return serialize_bug(bug)


@app.post("/api/bugs/{bug_id}/knowledge-approve")
def approve_bug_for_knowledge(
    bug_id: str,
    payload: ApproveKnowledgeBaseRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _ = admin
    bug = get_bug_report(db, bug_id)
    if not bug:
        raise HTTPException(status_code=404, detail="Bug report not found.")
    if len(payload.confirmed_resolution.strip()) < 10:
        raise HTTPException(status_code=400, detail="Confirmed resolution is required.")
    if not bug.description.strip():
        raise HTTPException(status_code=400, detail="Bug description is required.")
    if (bug.status or "").lower() not in {"resolved", "closed"} or not bug.resolved_at or not bug.confirmed_resolution:
        raise HTTPException(status_code=400, detail="The bug must be marked resolved or closed before approval.")
    if bool(bug.kb_indexed):
        if payload.confirmed_resolution.strip() != bug.confirmed_resolution:
            raise HTTPException(status_code=409, detail="Save the revised resolution before approving again.")
        return serialize_bug(bug)

    bug.confirmed_resolution = payload.confirmed_resolution.strip()
    bug.confirmed_fix_details = payload.confirmed_fix_details.strip() if payload.confirmed_fix_details else bug.confirmed_fix_details
    bug.confirmed_root_cause = payload.confirmed_root_cause.strip() if payload.confirmed_root_cause else bug.confirmed_root_cause
    bug.kb_approved = 1
    bug.kb_approved_at = datetime.now(timezone.utc)
    db.commit()

    record = {
        "bug_id": bug.bug_id,
        "summary": bug.title,
        "description": bug.description,
        "component": bug.component or "unknown",
        "severity": bug.severity or "medium",
        "priority": bug.priority or "medium",
        "status": "resolved",
        "resolution": bug.confirmed_resolution,
        "confirmed_fix_details": bug.confirmed_fix_details or "",
        "root_cause": bug.confirmed_root_cause or "",
        "comments": bug.confirmed_fix_details or "",
        "error_logs": bug.error_logs or "",
        "stack_trace": bug.stack_trace or "",
        "source": "confirmed_user_resolution",
        "source_url": f"sqlite://bug_reports/{bug.bug_id}",
        "created_at": bug.created_at.isoformat() if bug.created_at else "",
        "exception_type": "",
    }
    try:
        log = json.loads(bug.log_analysis) if bug.log_analysis else {}
        record["exception_type"] = str(log.get("exception_type") or "")
        result = app.state.rag_service.upsert_record(record)
        if result["indexed_chunks"] == 0:
            raise RuntimeError("No record chunks were generated.")
        bug.kb_indexed = 1
        bug.kb_indexing_error = None
    except Exception:
        bug.kb_approved = 1
        bug.kb_indexed = 0
        bug.kb_indexing_error = "Indexing failed. Check the local embedding model and Chroma store before retrying."
    db.commit()
    db.refresh(bug)
    return serialize_bug(bug)


@app.get("/api/code-fix/presets")
def code_fix_presets(user: User = Depends(require_user)):
    _ = user
    return {"presets": app.state.code_fix_service.list_presets()}


@app.post("/api/code-fix/generate")
async def generate_code_fix(payload: CodeFixGenerateRequest, user: User = Depends(require_user)):
    _ = user
    result = app.state.code_fix_service.generate(
        payload.model_dump(),
        rag_service=app.state.rag_service,
    )
    if (
        (payload.original_code or "").strip()
        and result["status"] == "insufficient_evidence"
        and payload.provider
    ):
        provider = payload.provider.lower()
        status = app.state.llm_provider_manager.status().get(provider, {})
        if status.get("available"):
            prompt = (
                "Generate a proposed corrected implementation only. "
                "Preserve all original function names and unrelated code. Return the complete source. "
                "Respect the expected behavior. Handle invalid inputs gracefully without replacing one uncaught exception with another. "
                "If the defect cannot be located, return an empty corrected_code. "
                "Return valid JSON with corrected_code, explanation, changes, validation_steps, defect_type, confidence_score. "
                "Do not claim tests passed and do not claim the patch was applied.\n\n"
                f"Language={payload.language}\n"
                f"Bug title={payload.title or ''}\n"
                f"Description={payload.description or ''}\n"
                f"Expected behavior={payload.expected_behavior or ''}\n"
                f"File={payload.affected_file or ''}, line={payload.line_number or ''}\n"
                f"Error={payload.error_message or ''}\n"
                f"Stack trace={payload.stack_trace or ''}\n"
                f"Original code:\n{payload.original_code}"
            )
            try:
                provider_result = await app.state.llm_provider_adapter.complete(provider, prompt, timeout=60)
            except (TimeoutError, OSError, ValueError, RuntimeError):
                return result
            text = provider_result.get("text") if isinstance(provider_result, dict) else None
            if isinstance(text, str) and provider_result.get("status") == "success":
                try:
                    generated = json.loads(text)
                except json.JSONDecodeError:
                    start = text.find("{")
                    end = text.rfind("}")
                    generated = {}
                    if start >= 0 and end > start:
                        try:
                            generated = json.loads(text[start:end + 1])
                        except json.JSONDecodeError:
                            generated = {}
                corrected = generated.get("corrected_code") if isinstance(generated, dict) else None
                if app.state.code_fix_service.accepts_provider_code(payload.language, payload.original_code, corrected):
                    result["status"] = "completed"
                    result["corrected_code"] = corrected
                    result["defect_type"] = str(generated.get("defect_type") or payload.error_message or "Unspecified defect")
                    result["explanation"] = str(generated.get("explanation") or "The provider returned a proposed patch.")
                    result["changes"] = [v for v in generated["changes"] if isinstance(v, str)] if isinstance(generated.get("changes"), list) else []
                    result["validation_steps"] = [v for v in generated["validation_steps"] if isinstance(v, str)] if isinstance(generated.get("validation_steps"), list) else []
                    result["is_proposed"] = True
                    result["provider"] = provider
                    result["model"] = provider_result.get("model")
                    result["confidence_score"] = generated.get("confidence_score")
                    result["unified_diff"] = app.state.code_fix_service.generate_diff(payload.original_code, corrected)
    return result


@app.post("/api/code-fix/diff")
def generate_code_diff(payload: CodeDiffRequest, user: User = Depends(require_user)):
    _ = user
    diff = app.state.code_fix_service.generate_diff(payload.original_code, payload.corrected_code)
    return {"unified_diff": diff}


@app.get("/api/code-fix/submitted-bugs")
def code_fix_submitted_bugs(user: User = Depends(require_user), db: Session = Depends(get_db)):
    owner_filter = None if user.role == "admin" else user.id
    return [serialize_bug(bug) for bug in get_all_bugs(db, owner_id=owner_filter)]


@app.get("/api/llm/providers")
def llm_providers(user: User = Depends(require_user)):
    _ = user
    return {"providers": app.state.llm_provider_manager.status()}


@app.post("/api/llm/providers/configure")
def configure_llm_provider(
    payload: ProviderConfigRequest,
    admin: User = Depends(require_admin),
):
    _ = admin
    try:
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
        status = app.state.llm_provider_manager.configure(payload.model_dump(exclude={"api_key"}))
        return {"provider": status}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/llm/providers/test")
async def test_llm_provider(
    payload: ProviderTestRequest,
    admin: User = Depends(require_admin),
):
    _ = admin
    result = await app.state.llm_provider_adapter.test_connection(
        payload.provider.lower(),
        timeout=payload.timeout_seconds,
    )
    return result


@app.post("/api/llm/evaluate")
async def evaluate_llm_models(
    payload: EvaluationRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _ = admin
    providers = [provider.lower() for provider in payload.providers]
    status_map = app.state.llm_provider_manager.status()
    unknown = [provider for provider in providers if provider not in status_map]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported providers: {', '.join(unknown)}")
    providers = [provider for provider in providers if status_map[provider].get("available")]
    if not providers:
        raise HTTPException(status_code=400, detail="No selected provider is configured and available.")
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


@app.get("/api/llm/evaluations")
def list_llm_evaluations(db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    _ = admin
    records = db.query(LlmEvaluation).order_by(LlmEvaluation.created_at.desc()).all()
    return [
        {
            "evaluation_id": record.evaluation_id,
            "participants": list({card.get("provider") for card in (json.loads(record.scorecards) if record.scorecards else [])}),
            "consensus": json.loads(record.consensus) if record.consensus else None,
            "created_at": record.created_at.isoformat() if record.created_at else "",
            "has_debate": bool(record.debate),
        }
        for record in records
    ]


@app.get("/api/llm/evaluate/{evaluation_id}")
def get_llm_evaluation(
    evaluation_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _ = admin
    record = db.query(LlmEvaluation).filter(LlmEvaluation.evaluation_id == evaluation_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Evaluation not found.")
    try:
        return {
            "evaluation_id": record.evaluation_id,
            "context": json.loads(record.request_payload),
            "scorecards": json.loads(record.scorecards),
            "consensus": json.loads(record.consensus) if record.consensus else None,
            "debate": json.loads(record.debate) if getattr(record, "debate", None) else None,
            "created_at": record.created_at.isoformat() if record.created_at else "",
        }
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="Stored evaluation data is invalid.") from exc


@app.post("/api/llm/council")
async def run_llm_council(
    payload: EvaluationRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _ = admin
    return await evaluate_llm_models(payload, db)


@app.post("/api/llm/debate")
async def run_llm_debate(
    payload: DebateRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    _ = admin
    providers = [provider.lower() for provider in payload.providers]
    status_map = app.state.llm_provider_manager.status()
    unknown = [provider for provider in providers if provider not in status_map]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unsupported providers: {', '.join(unknown)}")
    providers = [provider for provider in providers if status_map[provider].get("available")]
    if not providers:
        raise HTTPException(status_code=400, detail="No selected provider is configured and available.")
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


@app.get("/api/evaluation/summary")
def evaluation_summary(user: User = Depends(require_user), db: Session = Depends(get_db)):
    _ = user
    fixture_path = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "m2_evaluation_dataset.json"
    triage_agent = TriageAgent()
    log_agent = LogAnalysisAgent()
    # Supplement the live M2 metrics with results from the offline isolated suite.

    m2_cases = []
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
    if fixture_path.exists():
        dataset = json.loads(fixture_path.read_text(encoding="utf-8"))
        for case in dataset:
            expected = case["expected"]
            triage = triage_agent.analyze(case)
            log = log_agent.analyze(case)
            fp = log["failure_point"]
            for field, pred in [("severity", triage["severity"]), ("priority", triage["priority"]), ("component", triage["affected_component"])]:
                if expected.get(field) is not None:
                    counters[field][1] += 1
                    if str(pred).lower() == str(expected[field]).lower():
                        counters[field][0] += 1
            for field, pred in [("exception_type", log["exception_type"]), ("file_name", fp["file_name"]), ("method_name", fp["method_name"]), ("line_number", fp["line_number"])]:
                if expected.get(field) is not None:
                    counters[field][1] += 1
                    if pred == expected[field]:
                        counters[field][0] += 1
            if expected.get("code_path") is not None:
                counters["code_path"][1] += 1
                if log["affected_code_path"] == expected["code_path"]:
                    counters["code_path"][0] += 1
            predictions = dict(severity=triage["severity"], priority=triage["priority"],
                               component=triage["affected_component"], exception_type=log["exception_type"],
                               file_name=fp["file_name"], method_name=fp["method_name"],
                               line_number=fp["line_number"], code_path=log["affected_code_path"])
            m2_cases.append({
                "id": case["id"],
                "language": case.get("language"),
                "title": case.get("title"),
                "expected_severity": expected.get("severity"),
                "predicted_severity": triage["severity"],
                "expected_exception": expected.get("exception_type"),
                "predicted_exception": log["exception_type"],
                "passed": all(expected.get(field) is None or value == expected[field]
                              for field, value in predictions.items()),
            })

    m2_metrics = {
        key: {
            "correct": val[0],
            "total": val[1],
            "accuracy": round(val[0] / val[1], 4) if val[1] else None,
        }
        for key, val in counters.items()
    }

    directory = Path(__file__).resolve().parents[1] / "benchmarks"
    def artifact(name, fallback):
        try:
            return json.loads((directory / name).read_text(encoding="utf8"))
        except (OSError, ValueError):
            return fallback

    report = artifact("verification.json", {})
    scale = artifact("scaling.json", [])
    pairs = report.get("pairs", {})
    rows = pairs.get("rows", [])
    demos = report.get("demos", [])
    def measured(key):
        return sum(bool(row["checks"][key]) for row in demos) / len(demos) if demos else None

    metrics = {
        "Root cause top 1": measured("top"),
        "Remediation action alignment": measured("action"),
        "Expected behavior retained": measured("contract"),
        "Duplicate precision": pairs.get("precision"),
        "Duplicate recall": pairs.get("recall"),
        "Duplicate F1": pairs.get("f1"),
        "RAG recall at 5": scale[-1]["recall5"] if scale else None,
        "RAG reciprocal rank": scale[-1]["mrr"] if scale else None,
        "End-to-end completion": (sum(row["actual"]["analysis_status"] == "completed" for row in demos)
                                  / len(demos)) if demos else None,
    }
    user_bugs = get_all_bugs(db, owner_id=None if user.role == "admin" else user.id)
    kb_stats = app.state.rag_service.historical_stats()
    return {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "m2_benchmark_size": len(m2_cases),
        "m2_metrics": m2_metrics,
        "m2_cases": m2_cases,
        "duplicate_classification": {
            "correct": sum(r["expected"] == r["predicted"] for r in rows),
            "total": len(rows), "accuracy": pairs.get("accuracy"),
        },
        "offline_metrics": metrics,
        "timings_ms": report.get("timings_ms", {}),
        "demo_count": len(demos),
        "scale_records": scale[-1]["records"] if scale else None,
        "knowledge_base": kb_stats,
        "submitted_bugs_analyzed": sum(1 for b in user_bugs if b.analysis_status == "completed" and b.triage_analysis and b.log_analysis and b.root_cause_analysis and b.duplicate_detection and b.remediation),
        "submitted_bugs_total": len(user_bugs),
    }


@app.get("/api/system-info")
def system_info(user: User = Depends(require_user), db: Session = Depends(get_db)):
    _ = user
    db_ok = True
    try:
        db.query(User).count()
    except Exception:
        db_ok = False
    kb_stats = app.state.rag_service.historical_stats()
    providers = app.state.llm_provider_manager.status()
    return {
        "project": "Intelligent Bug Diagnosis Platform",
        "version": app.version,
        "phase": "Milestones 1-4: Complete Integrated Platform",
        "database": "SQLite",
        "database_connected": db_ok,
        "vector_store": "ChromaDB",
        "embedding_model": "all-MiniLM-L6-v2",
        "knowledge_base": kb_stats,
        "smtp_configured": smtp_configured(),
        "llm_providers": {
            name: {
                "enabled": bool(info.get("enabled")),
                "configured": bool(info.get("configured")),
                "available": bool(info.get("available")),
                "model": info.get("model"),
            }
            for name, info in providers.items()
        },
        "last_updated": datetime.now(timezone.utc).isoformat(),
    }
