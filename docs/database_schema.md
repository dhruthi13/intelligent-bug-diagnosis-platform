# Database Schema

## Bug reports table

The main SQLite table is `bug_reports` and stores bug reports collected through the submission UI.

### Fields

- `id`: internal primary key
- `bug_id`: unique identifier such as BUG-A1B2C3D4
- `title`: short report name
- `description`: detailed bug description
- `language`: programming language or runtime
- `project_name`: affected application or project
- `component`: product area such as API, UI, database, or build system
- `severity`: low, medium, high, critical
- `priority`: low, medium, high, urgent
- `status`: new, triaged, in_progress, resolved, closed
- `error_logs`: captured log file output
- `stack_trace`: exception trace
- `source`: manual or uploaded file
- `created_at`: timestamp for report creation
- `updated_at`: timestamp for modification tracking
- `triage_analysis`: persisted JSON triage output
- `log_analysis`: persisted JSON log-analysis output
- `analysis_status`: `completed`, `partial`, `failed`, or `pending`
- `root_cause_analysis`: persisted JSON root-cause hypotheses and evidence
- `duplicate_detection`: persisted JSON duplicate classification and matching bugs
- `remediation`: persisted JSON fix recommendations and validation guidance
- `agent_failures`: persisted JSON list of agent execution failures

## Historical bug knowledge table concept

The historical knowledge base is stored in ChromaDB as a vector collection, not a classic relational table. Each indexed record keeps the following metadata:

- bug_id
- summary
- product
- component
- severity
- priority
- status
- resolution
- source

This allows effective semantic search while preserving context for future reasoning.
