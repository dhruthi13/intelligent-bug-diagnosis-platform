# Intelligent Bug Diagnosis Platform — Implemented Architecture

This architecture reflects the current source code only. The companion [system architecture diagram](./system_architecture.svg) shows the same components and data flows.

![Implemented Intelligent Bug Diagnosis Platform architecture](./system_architecture.svg)

## Presentation layer

The React/Vite single-page application in `frontend/src/App.jsx` provides:

- Dashboard with counts and severity distribution based on returned bug reports and knowledge-base statistics.
- Bug submission form, including title, description, language, project, component, reported severity/priority, error logs, and stack trace.
- File upload through the bug-submission interface.
- Bug History with persisted triage and log-analysis output.
- Knowledge Base CSV/JSON import and collection statistics.
- Semantic Search over the default historical collection.
- System Information populated from the system-info API.

The frontend calls the FastAPI service at `http://127.0.0.1:8000` using JSON and multipart REST requests. The browser does not call either database directly.

## Application and API layer

`backend/app/main.py` creates the FastAPI application, configures CORS, initializes the database and application services, and defines the HTTP routes. Pydantic request models in `backend/app/schemas/bug.py` validate bug submissions and search requests.

### Bug report routes

- `POST /api/bugs` — validates a `BugCreate`, creates a report, runs triage and log analysis, persists their outputs, and returns the serialized report.
- `POST /api/bugs/upload` — validates file extension and size, decodes the uploaded content into a bug report, then runs the same analysis and persistence workflow.
- `GET /api/bugs` — returns reports, optionally filtered by severity or status.
- `GET /api/bugs/{bug_id}` — returns one report.
- `GET /api/bugs/{bug_id}/analysis` — returns that report's stored triage/log analysis and analysis status.
- `DELETE /api/bugs/{bug_id}` — deletes a report.

`BugCreate` validates required title/description lengths and the accepted severity/priority values. Upload handling accepts `.txt`, `.log`, `.json`, `.csv`, and `.md` files up to 2 MB; uploaded text is used as the description and error-log content.

### Historical knowledge and system routes

- `POST /api/knowledge-base/import` — accepts CSV/JSON file uploads or JSON records. File imports are limited to 5 MB.
- `GET /api/knowledge-base/stats` — returns the default ChromaDB collection name and record count.
- `POST /api/knowledge-base/search` — validates the query and result limit and returns similar records.
- `POST /api/knowledge-base/mozilla/collect` — fetches public Mozilla Bugzilla records and indexes them into the separate `mozilla_bug_reports` collection.
- `GET /api/knowledge-base/mozilla/stats` and `POST /api/knowledge-base/mozilla/search` — inspect and search that separate collection.
- `POST /api/diagnosis/analyze` — searches historical records using the submitted description and returns those matches alongside triage/log-analysis output.
- `GET /api/system-info` and `GET /health` — expose system metadata and service health.

The React Knowledge Base and Semantic Search pages use the default knowledge-base routes; the Mozilla collection routes are backend endpoints, not separate React pages.

## Bug submission and analysis workflow

1. The React submission form sends a JSON `BugCreate` request to `POST /api/bugs`. The file-upload control sends multipart form data to `POST /api/bugs/upload`.
2. FastAPI validates the payload. `app.services.bug_service.create_bug_record` normalizes report fields, generates a `BUG-…` identifier, and creates the SQLAlchemy record.
3. `run_and_store_bug_analysis` in `app/main.py` passes report fields to `AgentOrchestrator.run`.
4. The orchestrator executes the Triage Agent and Log Analysis Agent independently. A failure from one does not prevent the other analysis from running; the combined status is `completed`, `partial`, or `failed`.
5. Triage returns severity, priority, affected component, confidence score, and reasoning. The log agent returns exception type, message, failure-point fields, affected code path, and confidence score.
6. FastAPI stores each agent result as JSON text in the report row, sets `analysis_status`, updates the report severity/priority and inferred component, commits, then returns the serialized report.
7. Bug list/detail/analysis responses provide the stored result to React, where Bug History displays the analysis.

### Diagnosis-preview route boundary

`POST /api/diagnosis/analyze` separately calls `HistoricalBugRAG.search` and includes `historical_matches` in its response. It also passes those matches to the orchestrator, but the current `AgentOrchestrator.run` implementation does not use them in either implemented agent's analysis. The automatic bug-submission workflow does not call RAG. Therefore, the architecture does **not** show retrieved historical matches as evidence consumed by the agents.

## Bug analysis layer

`app.agents.agent_orchestrator.AgentOrchestrator` invokes:

- **TriageAgent** (`app/agents/triage_agent.py`): deterministic, rule-based severity and priority classification, component identification, evidence-based confidence calculation, and explanatory reasoning.
- **LogAnalysisAgent** (`app/agents/log_analysis_agent.py`): local parsing of available logs and stack traces into structured exception/message/failure-point/code-path fields and a confidence score.

The orchestration output combines the two results and status. No external LLM call is part of this flow. Although other agent modules exist in the source tree, `AgentOrchestrator.run` does not invoke them; they are not represented as active components here. No implemented fix-recommendation output is produced by this workflow.

## Data storage layer

### SQLite bug reports

`app.models.bug.BugReport` is the SQLAlchemy ORM model for the `bug_reports` table. It stores the report identity, title, description, language, project/component, severity, priority, status, logs, stack trace, source and timestamps. Analysis is stored in:

- `triage_analysis` — JSON text.
- `log_analysis` — JSON text.
- `analysis_status` — `pending`, `completed`, `partial`, or `failed`.

The SQLite engine is configured in `app/database/database.py`; startup creates the table and adds the analysis columns to an existing Milestone 1 table when necessary.

### ChromaDB historical vectors

`HistoricalBugRAG` uses `chromadb.PersistentClient` with its local persistent directory at `backend/vector_store`. It creates or opens the default `historical_bug_reports` collection and the separate `mozilla_bug_reports` collection when that collection is selected. ChromaDB stores record IDs, combined document text, metadata, and the explicitly generated embeddings.

## Historical knowledge processing and semantic retrieval

### CSV/JSON ingestion

1. The import route passes the uploaded file and format to `HistoricalBugRAG.import_file`; JSON-record requests call `import_records` directly.
2. CSV files are read with Pandas. JSON files are parsed with Python's `json` module.
3. `clean_record` normalizes keys and string values, supplies missing-field defaults, and prepares identifiers.
4. `import_records` skips repeated identifiers within the input and IDs already in the selected Chroma collection.
5. One combined document is assembled per record from available summary, description, logs/stack trace, comments, and resolution.
6. `SentenceTransformer("all-MiniLM-L6-v2")` encodes those documents in batches; the vectors, documents, IDs, and metadata are added to ChromaDB.

There is **no separate text-chunking stage** in the current `HistoricalBugRAG` implementation; each imported record produces one combined document and one embedding.

### Mozilla Bugzilla ingestion

The implemented `MozillaBugzillaCollector` fetches public Mozilla Bugzilla records/comments, normalizes them, saves raw and normalized JSON snapshots, then calls `HistoricalBugRAG.import_records` for the separate `mozilla_bug_reports` collection. This is a separate optional backend ingestion endpoint.

### Semantic search

1. React sends the user's query and result limit to `POST /api/knowledge-base/search`.
2. `HistoricalBugRAG.search` embeds the query with the same Sentence Transformers model.
3. The service queries the selected ChromaDB collection using the query embedding; the default collection uses cosine distance.
4. It maps returned metadata/documents into bug results and calculates `similarity_score` as `1 - distance`.
5. FastAPI returns the results to React for display. This retrieval flow does not feed the automatic submission agents.

## Verified implementation boundaries

- No full LLM diagnosis or fix recommendation is generated.
- No separate text-chunking component is implemented.
- No ChromaDB retrieval result is consumed by the Triage Agent or Log Analysis Agent during automatic bug submission.
- Other agent classes present in the repository are not invoked by the current orchestrator workflow.

## Milestone 3 implemented extension

The active orchestrator now extends the submission workflow with Root Cause, Duplicate Detection, and Remediation agents.

- The existing historical ChromaDB collection supplies semantic evidence and resolutions.
- Submitted bug reports are indexed in a separate `submitted_bug_reports` collection for duplicate comparison.
- SQLite persists root-cause, duplicate, remediation, and agent-failure JSON fields.
- Bug History renders original report information, M1/M2 agent results, M3 findings, status, confidence, references, and recommendations.
- `POST /api/bugs/{bug_id}/analysis/retry` reruns the complete pipeline for an existing report.
- The implementation is deterministic and local-first; no paid or external LLM is required.
