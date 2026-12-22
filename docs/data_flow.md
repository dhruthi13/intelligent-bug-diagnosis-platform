# Transactions and partial results

```mermaid
sequenceDiagram
  participant UI
  participant API
  participant SQL
  participant Runner
  participant Chroma
  UI->>API: Authenticated report
  API->>SQL: Validate and commit new row
  API->>Runner: Submission and permitted prior IDs
  Runner->>Runner: Triage and log extraction
  Runner->>Chroma: Historical and scoped submitted lookup
  Chroma-->>Runner: Ranked chunks grouped by ID
  Runner->>Runner: Cause, duplicate, remediation
  Runner-->>API: Findings, failures and timings
  API->>SQL: Persist findings
  API->>Chroma: Embed submitted report
  API-->>UI: Structured diagnosis
  UI->>API: Admin resolution and approval
  API->>SQL: Save approval
  API->>Chroma: Upsert confirmed fields
  API->>SQL: Record success or retryable error
```

A timeout releases the waiting request but cannot terminate arbitrary work already running in a Python thread. A failing retrieval records a failure and remaining agents can still use the report. SQL and Chroma do not share a transaction. On an indexing error inspect the two flags, fix availability and retry the approval. A previously approved version may remain searchable until its replacement succeeds.
