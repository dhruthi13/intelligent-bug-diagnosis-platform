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

## Design intent

This flow intentionally keeps each stage logically separated so future AI agents can plug into the same pipeline without breaking the core ingestion and retrieval model.
