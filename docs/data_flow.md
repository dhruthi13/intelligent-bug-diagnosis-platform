# Data Flow

## End-to-end flow

1. User submits a bug report through the frontend form or an uploaded file.
2. The frontend sends a request to the FastAPI backend.
3. Input validation checks required fields and file constraints.
4. The report is stored in the SQLite database.
5. The system optionally enriches the report with logs and stack trace data.
6. Historical bug datasets are imported into the ingestion pipeline.
7. Records are cleaned, deduplicated, and chunked.
8. Chunks are converted to embeddings using Sentence Transformers.
9. The vectors are indexed in ChromaDB.
10. A new bug report is embedded and compared against historical records.
11. Similar historical defects are returned with metadata and scores.
12. The UI displays the results for diagnosis and follow-up work.

## Milestone 2 analysis flow

1. A manual submission or upload creates and stores the bug record.
2. The orchestrator sends the title, description, component metadata, logs, and stack trace to the agents.
3. The Triage Agent calculates severity, priority, component, confidence, and reasoning.
4. The Log Analysis Agent independently extracts structured exception evidence.
5. If one agent fails, the orchestrator preserves the other result and sets `partial` status.
6. Triage and log JSON are stored on the bug record.
7. Bug list/detail and dedicated analysis API responses expose the combined context.

## Milestone 3 complete diagnosis flow

1. The orchestrator executes Triage and Log Analysis first.
2. It embeds the combined bug title, description, logs, and stack trace with the existing `all-MiniLM-L6-v2` model.
3. `HistoricalBugRAG.search` retrieves top historical matches from ChromaDB.
4. Submitted reports are also indexed in a separate `submitted_bug_reports` ChromaDB collection and searched for duplicate candidates.
5. Root Cause Analysis combines log/triage context with ranked historical evidence and returns hypotheses or `insufficient_evidence`.
6. Duplicate Detection applies configurable thresholds and returns likely duplicate, related issue, or no-significant-match status.
7. Remediation receives all upstream outputs and historical resolutions, then produces structured recommendations and validation steps.
8. SQLite stores all five agents' outputs and failure information as JSON text.
9. Bug History retrieves the complete persisted findings through the existing report and analysis endpoints.

## Design intent

This flow intentionally keeps each stage logically separated so future AI agents can plug into the same pipeline without breaking the core ingestion and retrieval model.
