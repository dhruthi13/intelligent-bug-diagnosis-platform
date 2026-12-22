# Persistence and data dictionary

The active SQLite file is backend/bug_database.db when launched as documented. Startup creates tables and adds missing columns. Before any migration stop writers and take a consistent SQLite backup and a separate full vector-store copy. Keep both private. No stored statuses were rewritten during this audit.

```mermaid
erDiagram
    users ||--o{ auth_sessions : has
    users ||--o{ password_reset_tokens : requests
    users o|--o{ bug_reports : owns
    bug_reports ||--o{ vector_chunks : indexes
```

These are application-level relationships. Chroma is external and owner_id can be absent on old records. llm_evaluations stores administrator evaluations separately. It has no user foreign key. Treat the entire file as private.

## User

```python
__tablename__ = 'users'
id = Column(Integer, primary_key=True, index=True)
username = Column(String(80), unique=True, index=True, nullable=False)
full_name = Column(String(120), nullable=True)
email = Column(String(255), unique=True, index=True, nullable=False)
password_hash = Column(String(255), nullable=False)
role = Column(String(30), nullable=False, default='user')
is_active = Column(Integer, nullable=False, default=1)
preferences = Column(Text, nullable=True)
created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

## AuthSession

```python
__tablename__ = 'auth_sessions'
id = Column(Integer, primary_key=True, index=True)
token_hash = Column(String(64), unique=True, index=True, nullable=False)
user_id = Column(Integer, nullable=False, index=True)
created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
expires_at = Column(DateTime(timezone=True), nullable=False)
```

## PasswordResetToken

```python
__tablename__ = 'password_reset_tokens'
id = Column(Integer, primary_key=True, index=True)
token_hash = Column(String(64), unique=True, index=True, nullable=False)
user_id = Column(Integer, nullable=False, index=True)
created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
expires_at = Column(DateTime(timezone=True), nullable=False)
used_at = Column(DateTime(timezone=True), nullable=True)
```

## BugReport

```python
__tablename__ = 'bug_reports'
id = Column(Integer, primary_key=True, index=True)
bug_id = Column(String(64), unique=True, index=True, nullable=False)
title = Column(String(255), nullable=False)
description = Column(Text, nullable=False)
language = Column(String(50), nullable=True)
project_name = Column(String(150), nullable=True)
component = Column(String(150), nullable=True)
severity = Column(String(30), default='medium')
priority = Column(String(30), default='medium')
status = Column(String(30), default='new')
error_logs = Column(Text, nullable=True)
stack_trace = Column(Text, nullable=True)
expected_behavior = Column(Text, nullable=True)
actual_behavior = Column(Text, nullable=True)
steps_to_reproduce = Column(Text, nullable=True)
environment = Column(String(255), nullable=True)
source_code = Column(Text, nullable=True)
source = Column(String(50), default='manual')
triage_analysis = Column(Text, nullable=True)
log_analysis = Column(Text, nullable=True)
root_cause_analysis = Column(Text, nullable=True)
duplicate_detection = Column(Text, nullable=True)
remediation = Column(Text, nullable=True)
agent_failures = Column(Text, nullable=True)
resolution_status = Column(String(30), nullable=False, default='unresolved')
confirmed_resolution = Column(Text, nullable=True)
confirmed_fix_details = Column(Text, nullable=True)
confirmed_root_cause = Column(Text, nullable=True)
kb_approved = Column(Integer, nullable=False, default=0)
kb_indexed = Column(Integer, nullable=False, default=0)
kb_indexing_error = Column(Text, nullable=True)
resolved_at = Column(DateTime(timezone=True), nullable=True)
kb_approved_at = Column(DateTime(timezone=True), nullable=True)
analysis_status = Column(String(30), default='pending')
owner_id = Column(Integer, nullable=True, index=True)
created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
```

## LlmEvaluation

```python
__tablename__ = 'llm_evaluations'
id = Column(Integer, primary_key=True, index=True)
evaluation_id = Column(String(64), unique=True, index=True, nullable=False)
request_payload = Column(Text, nullable=False)
scorecards = Column(Text, nullable=False)
consensus = Column(Text, nullable=True)
debate = Column(Text, nullable=True)
created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
```

## Findings and approvals

JSON text in the five analysis columns follows [the agent contracts](agent_design.md). The original reported labels on new diagnoses live inside triage_analysis. The report columns hold inferred severity, priority and the chosen component. A completed pipeline may still have insufficient evidence. Resolution state is independent. The row contains the confirmed cause, fix and resolution, approval time, indexing flag and retry error. There is no separate immutable approval ledger.

Historical records and retrieved evidence use [Chroma metadata](rag_architecture.md). A confirmed record keeps its submitted bug_id. Evaluation request_payload, scorecards, consensus and debate are JSON text. Offline test artifacts are separate and contain only authored inputs and scores.
