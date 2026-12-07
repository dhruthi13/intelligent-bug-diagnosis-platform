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
    root_cause_analysis: Optional[dict] = None
    duplicate_detection: Optional[dict] = None
    remediation: Optional[dict] = None
    agent_failures: list[dict] = Field(default_factory=list)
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


class CodeFixGenerateRequest(BaseModel):
    title: Optional[str] = None
    language: str = Field(default="Unknown", min_length=1)
    description: Optional[str] = None
    original_code: Optional[str] = None
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    affected_file: Optional[str] = None
    line_number: Optional[int] = None
    expected_behavior: Optional[str] = None
    preset_id: Optional[str] = None


class CodeDiffRequest(BaseModel):
    original_code: str = Field(..., min_length=1)
    corrected_code: str = Field(..., min_length=1)


class ProviderConfigRequest(BaseModel):
    provider: str = Field(..., min_length=2)
    enabled: bool = True
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    model: Optional[str] = None


class ProviderTestRequest(BaseModel):
    provider: str = Field(..., min_length=2)
    timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)


class EvaluationRequest(BaseModel):
    providers: list[str] = Field(..., min_length=1)
    title: Optional[str] = None
    description: Optional[str] = None
    language: Optional[str] = None
    original_code: Optional[str] = None
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    affected_file: Optional[str] = None
    line_number: Optional[int] = None
    timeout_seconds: float = Field(default=60.0, ge=1.0, le=180.0)


class DebateRequest(EvaluationRequest):
    rounds: int = Field(default=1, ge=1, le=3)
