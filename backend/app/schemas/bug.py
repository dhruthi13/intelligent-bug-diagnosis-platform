from typing import Optional, Literal

from pydantic import BaseModel, ConfigDict, Field


class BugCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=10)
    language: Optional[str] = None
    project_name: Optional[str] = None
    component: Optional[str] = None
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    error_logs: Optional[str] = None
    stack_trace: Optional[str] = None
    status: Optional[str] = "new"
    source: Optional[str] = "manual"


class BugReportResponse(BaseModel):
    bug_id: str
    title: str
    description: str
    language: Optional[str] = None
    project_name: Optional[str] = None
    component: Optional[str] = None
    severity: str
    priority: str
    status: str
    error_logs: Optional[str] = None
    stack_trace: Optional[str] = None
    source: str
    triage_analysis: Optional[dict] = None
    log_analysis: Optional[dict] = None
    analysis_status: str = "pending"
    created_at: str
    updated_at: str

    model_config = ConfigDict(from_attributes=True)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=3)
    limit: int = Field(default=5, ge=1, le=10)


class ImportResponse(BaseModel):
    message: str
    imported_records: int
    source: str
