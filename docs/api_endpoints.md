# HTTP interface

The live contract is available in [Swagger](http://127.0.0.1:8000/docs). Routes below were extracted from backend/app/main.py. Use the same-origin /api proxy and the HttpOnly session cookie. The backend also accepts a bearer credential. Never paste a credential into a report. The admin dependency requires an active authenticated administrator.

|Method|Path|Access|Request model or parameters|Handler|
|---|---|---|---|---|
|GET|/health|Route-specific|—|health_check|
|POST|/api/auth/register|Route-specific|payload RegisterRequest|register|
|POST|/api/auth/login|Route-specific|payload LoginRequest|login|
|POST|/api/auth/forgot-password|Route-specific|payload ForgotPasswordRequest|forgot_password|
|POST|/api/auth/reset-password|Route-specific|payload ResetPasswordRequest|reset_password|
|POST|/api/auth/change-password|Signed in|payload ChangePasswordRequest|change_password|
|PUT|/api/auth/preferences|Signed in|payload PreferencesUpdateRequest|update_preferences|
|POST|/api/auth/logout|Route-specific|token Optional[str]|logout|
|GET|/api/auth/me|Signed in|—|auth_me|
|GET|/api/admin/users|Admin|—|list_users|
|POST|/api/admin/users/{user_id}/toggle|Admin|user_id int|toggle_user|
|POST|/api/bugs|Signed in|payload BugCreate|submit_bug|
|GET|/api/bugs|Signed in|severity Optional[str], status Optional[str]|list_bugs|
|GET|/api/bugs/{bug_id}|Signed in|bug_id str|get_bug|
|DELETE|/api/bugs/{bug_id}|Signed in|bug_id str|delete_bug|
|POST|/api/bugs/upload|Signed in|file UploadFile|upload_bug_file|
|POST|/api/knowledge-base/import|Signed in|file Optional[UploadFile], file_format str|import_knowledge_base|
|GET|/api/knowledge-base/stats|Signed in|—|knowledge_base_stats|
|GET|/api/knowledge-base/records|Signed in|q str, component str, source str, limit int, offset int|list_knowledge_base_records|
|POST|/api/knowledge-base/reindex|Admin|—|reindex_knowledge_base|
|POST|/api/knowledge-base/backup|Admin|collection_name Optional[str]|backup_knowledge_base|
|POST|/api/knowledge-base/search|Signed in|payload SearchRequest|search_knowledge_base|
|POST|/api/knowledge-base/mozilla/collect|Admin|limit int|collect_mozilla_bugzilla|
|GET|/api/knowledge-base/mozilla/stats|Signed in|—|mozilla_knowledge_base_stats|
|POST|/api/knowledge-base/mozilla/search|Signed in|payload SearchRequest|search_mozilla_knowledge_base|
|POST|/api/knowledge-base/apache/collect|Admin|limit int, project str|collect_apache_jira|
|GET|/api/knowledge-base/apache/stats|Signed in|—|apache_knowledge_base_stats|
|POST|/api/knowledge-base/apache/search|Signed in|payload SearchRequest|search_apache_knowledge_base|
|POST|/api/knowledge-base/eclipse/collect|Admin|limit int, product str|collect_eclipse_bugzilla|
|GET|/api/knowledge-base/eclipse/stats|Signed in|—|eclipse_knowledge_base_stats|
|POST|/api/knowledge-base/eclipse/search|Signed in|payload SearchRequest|search_eclipse_knowledge_base|
|POST|/api/diagnosis/analyze|Signed in|payload BugCreate|analyze_bug_report|
|GET|/api/bugs/{bug_id}/analysis|Signed in|bug_id str|get_bug_analysis|
|POST|/api/bugs/{bug_id}/analysis/retry|Signed in|bug_id str|retry_bug_analysis|
|GET|/api/analytics/defects|Signed in|language Optional[str], component Optional[str], severity Optional[str], priority Optional[str], exception_type Optional[str], date_from Optional[str], date_to Optional[str]|defect_analytics|
|GET|/api/knowledge-growth|Admin|—|knowledge_growth_bugs|
|POST|/api/bugs/{bug_id}/resolve|Admin|bug_id str, payload ResolveBugRequest|resolve_bug_for_knowledge|
|POST|/api/bugs/{bug_id}/knowledge-approve|Admin|bug_id str, payload ApproveKnowledgeBaseRequest|approve_bug_for_knowledge|
|GET|/api/code-fix/presets|Signed in|—|code_fix_presets|
|POST|/api/code-fix/generate|Signed in|payload CodeFixGenerateRequest|generate_code_fix|
|POST|/api/code-fix/diff|Signed in|payload CodeDiffRequest|generate_code_diff|
|GET|/api/code-fix/submitted-bugs|Signed in|—|code_fix_submitted_bugs|
|GET|/api/llm/providers|Signed in|—|llm_providers|
|POST|/api/llm/providers/configure|Admin|payload ProviderConfigRequest|configure_llm_provider|
|POST|/api/llm/providers/test|Admin|payload ProviderTestRequest|test_llm_provider|
|POST|/api/llm/evaluate|Admin|payload EvaluationRequest|evaluate_llm_models|
|GET|/api/llm/evaluations|Admin|—|list_llm_evaluations|
|GET|/api/llm/evaluate/{evaluation_id}|Admin|evaluation_id str|get_llm_evaluation|
|POST|/api/llm/council|Admin|payload EvaluationRequest|run_llm_council|
|POST|/api/llm/debate|Admin|payload DebateRequest|run_llm_debate|
|GET|/api/evaluation/summary|Signed in|—|evaluation_summary|
|GET|/api/system-info|Signed in|—|system_info|

## Request and response conventions

- JSON is the default. Submit one report with POST /api/bugs, for example `{"title":"Report error","description":"Division by zero in report API","language":"Python","error_logs":"ZeroDivisionError: division by zero"}`. The response includes bug_id, the stored submission, five structured findings, analysis_status and agent_failures. The same ID can be fetched and retried through the routes above.
- Upload uses multipart file. Dataset import accepts the records envelope or supported files. Search accepts `{"query":"pool exhausted","limit":5}` and returns a message plus results containing bug_id, title, description, resolution, similarity_score and metadata.
- Resolve and approval are separate calls. Both accept confirmed_resolution plus optional confirmed_fix_details and confirmed_root_cause. Inspect kb_indexed and kb_indexing_error even when the HTTP response is successful.
- Authentication returns safe profile fields and sets a cookie when a session is issued. Recovery delivery is conditional on SMTP. Provider tests return status and message. Evaluation returns scorecards and consensus, debate returns rounds and final_evaluation. The summary includes live M2 fields and offline metrics.
- Invalid requests may return 400 or 422. Expired sessions return 401, denied access 403, missing records 404 and conflicting approval revisions 409. Check detail and the individual agent statuses.

## Pydantic models

Fields without a default are required. Use the live schema for lengths, enums and configured limits.

### RegisterRequest

- `full_name: Optional[str] = Field(default=None, max_length=120)`
- `username: Optional[str] = Field(default=None, min_length=3, max_length=80)`
- `email: str = Field(..., min_length=5, max_length=255)`
- `password: str = Field(..., min_length=8, max_length=128)`
- `confirm_password: Optional[str] = Field(default=None, min_length=8, max_length=128)`
- `role: Literal['user', 'admin'] = 'user'`

### LoginRequest

- `username: str = Field(..., min_length=3, max_length=255)`
- `password: str = Field(..., min_length=1, max_length=128)`
- `remember_me: bool = False`

### ForgotPasswordRequest

- `email: str = Field(..., min_length=5, max_length=255)`

### ResetPasswordRequest

- `token: str = Field(..., min_length=16, max_length=255)`
- `new_password: str = Field(..., min_length=8, max_length=128)`

### ChangePasswordRequest

- `current_password: str = Field(..., min_length=1, max_length=128)`
- `new_password: str = Field(..., min_length=8, max_length=128)`

### PreferencesUpdateRequest

- `full_name: Optional[str] = Field(default=None, max_length=120)`
- `preferences: Optional[Dict[str, Any]] = None`

### UserResponse

- `id: int`
- `username: str`
- `full_name: Optional[str] = None`
- `email: str`
- `role: str`
- `is_active: bool`
- `preferences: Dict[str, Any] = Field(default_factory=dict)`
- `created_at: str`

### BugCreate

- `title: str = Field(..., min_length=3, max_length=255)`
- `description: str = Field(..., min_length=10)`
- `language: Optional[str] = None`
- `project_name: Optional[str] = None`
- `component: Optional[str] = None`
- `severity: Literal['low', 'medium', 'high', 'critical'] = 'medium'`
- `priority: Literal['low', 'medium', 'high', 'urgent'] = 'medium'`
- `error_logs: Optional[str] = None`
- `stack_trace: Optional[str] = None`
- `expected_behavior: Optional[str] = None`
- `actual_behavior: Optional[str] = None`
- `steps_to_reproduce: Optional[str] = None`
- `environment: Optional[str] = None`
- `source_code: Optional[str] = None`
- `status: Optional[str] = 'new'`
- `source: Optional[str] = 'manual'`

### BugReportResponse

- `bug_id: str`
- `title: str`
- `description: str`
- `language: Optional[str] = None`
- `project_name: Optional[str] = None`
- `component: Optional[str] = None`
- `severity: str`
- `priority: str`
- `status: str`
- `error_logs: Optional[str] = None`
- `stack_trace: Optional[str] = None`
- `expected_behavior: Optional[str] = None`
- `actual_behavior: Optional[str] = None`
- `steps_to_reproduce: Optional[str] = None`
- `environment: Optional[str] = None`
- `source_code: Optional[str] = None`
- `source: str`
- `triage_analysis: Optional[dict] = None`
- `log_analysis: Optional[dict] = None`
- `root_cause_analysis: Optional[dict] = None`
- `duplicate_detection: Optional[dict] = None`
- `remediation: Optional[dict] = None`
- `agent_failures: list[dict] = Field(default_factory=list)`
- `resolution_status: str = 'unresolved'`
- `confirmed_resolution: Optional[str] = None`
- `confirmed_fix_details: Optional[str] = None`
- `confirmed_root_cause: Optional[str] = None`
- `kb_approved: bool = False`
- `kb_indexed: bool = False`
- `kb_indexing_error: Optional[str] = None`
- `resolved_at: Optional[str] = None`
- `kb_approved_at: Optional[str] = None`
- `analysis_status: str = 'pending'`
- `created_at: str`
- `updated_at: str`

### SearchRequest

- `query: str = Field(..., min_length=3)`
- `limit: int = Field(default=5, ge=1, le=10)`

### ImportResponse

- `message: str`
- `imported_records: int`
- `source: str`
- `indexed_chunks: int = 0`
- `skipped_records: int = 0`
- `failed_records: int = 0`
- `failed_record_reasons: list[str] = Field(default_factory=list)`

### CodeFixGenerateRequest

- `input_mode: Optional[Literal['preset', 'submitted', 'custom']] = None`
- `title: Optional[str] = None`
- `language: str = Field(default='Unknown', min_length=1)`
- `description: Optional[str] = None`
- `original_code: Optional[str] = None`
- `error_message: Optional[str] = None`
- `stack_trace: Optional[str] = None`
- `affected_file: Optional[str] = None`
- `line_number: Optional[int] = None`
- `expected_behavior: Optional[str] = None`
- `preset_id: Optional[str] = None`
- `provider: Optional[str] = None`

### CodeDiffRequest

- `original_code: str = Field(..., min_length=1)`
- `corrected_code: str = Field(..., min_length=1)`

### ProviderConfigRequest

- `provider: str = Field(..., min_length=2)`
- `enabled: bool = True`
- `api_key: Optional[str] = None`
- `base_url: Optional[str] = None`
- `model: Optional[str] = None`

### ProviderTestRequest

- `provider: str = Field(..., min_length=2)`
- `timeout_seconds: float = Field(default=15.0, ge=1.0, le=120.0)`

### EvaluationRequest

- `providers: list[str] = Field(..., min_length=1)`
- `title: Optional[str] = None`
- `description: Optional[str] = None`
- `language: Optional[str] = None`
- `original_code: Optional[str] = None`
- `error_message: Optional[str] = None`
- `stack_trace: Optional[str] = None`
- `affected_file: Optional[str] = None`
- `line_number: Optional[int] = None`
- `timeout_seconds: float = Field(default=60.0, ge=1.0, le=180.0)`

### DebateRequest

- `rounds: int = Field(default=1, ge=1, le=3)`

### ResolveBugRequest

- `confirmed_resolution: str = Field(..., min_length=10)`
- `confirmed_fix_details: Optional[str] = None`
- `confirmed_root_cause: Optional[str] = None`
- `resolution_status: Literal['resolved', 'closed'] = 'resolved'`

### ApproveKnowledgeBaseRequest

- `confirmed_resolution: str = Field(..., min_length=10)`
- `confirmed_fix_details: Optional[str] = None`
- `confirmed_root_cause: Optional[str] = None`
