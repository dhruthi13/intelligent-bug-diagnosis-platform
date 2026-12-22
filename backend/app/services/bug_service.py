import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.models.bug import BugReport
from app.schemas.bug import BugCreate


def generate_bug_id() -> str:
    return f"BUG-{uuid.uuid4().hex[:8].upper()}"


def validate_bug_payload(payload: BugCreate) -> None:
    if not payload.title.strip():
        raise ValueError("Bug title is required.")
    if not payload.description.strip():
        raise ValueError("Bug description is required.")


def create_bug_record(db: Session, payload: BugCreate, owner_id: Optional[int] = None) -> BugReport:
    validate_bug_payload(payload)
    bug = BugReport(
        bug_id=generate_bug_id(),
        title=payload.title.strip(),
        description=payload.description.strip(),
        language=(payload.language or "Unknown").strip() or None,
        project_name=(payload.project_name or "Unknown").strip() or None,
        component=(payload.component or "General").strip() or None,
        severity=payload.severity,
        priority=payload.priority,
        status=payload.status or "new",
        error_logs=(payload.error_logs or "").strip() or None,
        stack_trace=(payload.stack_trace or "").strip() or None,
        expected_behavior=(payload.expected_behavior or "").strip() or None,
        actual_behavior=(payload.actual_behavior or "").strip() or None,
        steps_to_reproduce=(payload.steps_to_reproduce or "").strip() or None,
        environment=(payload.environment or "").strip() or None,
        source_code=(payload.source_code or "").strip() or None,
        source=(payload.source or "manual").strip() or "manual",
        owner_id=owner_id,
    )
    db.add(bug)
    db.commit()
    db.refresh(bug)
    return bug


def get_all_bugs(
    db: Session,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    owner_id: Optional[int] = None,
):
    query = db.query(BugReport)
    if owner_id is not None:
        query = query.filter(BugReport.owner_id == owner_id)
    if severity:
        query = query.filter(BugReport.severity.ilike(f"%{severity}%"))
    if status:
        query = query.filter(BugReport.status.ilike(f"%{status}%"))
    return query.order_by(BugReport.created_at.desc()).all()


def get_bug_report(db: Session, bug_id: str) -> Optional[BugReport]:
    return db.query(BugReport).filter(BugReport.bug_id == bug_id).first()


def delete_bug_report(db: Session, bug_id: str) -> bool:
    bug = db.query(BugReport).filter(BugReport.bug_id == bug_id).first()
    if not bug:
        return False
    db.delete(bug)
    db.commit()
    return True
