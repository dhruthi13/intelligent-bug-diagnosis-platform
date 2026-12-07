from sqlalchemy import Column, DateTime, Integer, String, Text, func

from app.database.database import Base


class BugReport(Base):
    __tablename__ = "bug_reports"

    id = Column(Integer, primary_key=True, index=True)
    bug_id = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    language = Column(String(50), nullable=True)
    project_name = Column(String(150), nullable=True)
    component = Column(String(150), nullable=True)
    severity = Column(String(30), default="medium")
    priority = Column(String(30), default="medium")
    status = Column(String(30), default="new")
    error_logs = Column(Text, nullable=True)
    stack_trace = Column(Text, nullable=True)
    source = Column(String(50), default="manual")
    triage_analysis = Column(Text, nullable=True)
    log_analysis = Column(Text, nullable=True)
    root_cause_analysis = Column(Text, nullable=True)
    duplicate_detection = Column(Text, nullable=True)
    remediation = Column(Text, nullable=True)
    agent_failures = Column(Text, nullable=True)
    analysis_status = Column(String(30), default="pending")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
