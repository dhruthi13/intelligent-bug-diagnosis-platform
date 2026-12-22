# Deployed system

```mermaid
flowchart TD
  U[React workspace] --> A[FastAPI sessions and role checks]
  A --> B[Manual form or bounded text upload]
  B --> V[Decode and validate with BugCreate]
  V --> DB[(SQLite submitted reports)]
  DB --> O[AgentOrchestrator]
  O --> T[Triage]
  O --> L[Log analysis]
  T --> Q[Enriched retrieval query]
  L --> Q
  I[Public collectors or admin import] --> C[Normalize fields and IDs]
  C --> K[Chunk each field]
  K --> E[MiniLM embeddings]
  E --> H[(Historical Chroma collections)]
  Q --> S[Cosine search and ID ranking]
  H --> S
  X[(Submitted Chroma)] --> S
  DB --> F[Eligible prior IDs by owner]
  F --> S
  S --> R[Root cause with compatible history]
  S --> D[Duplicate detection]
  T --> R
  L --> R
  T --> D
  L --> D
  R --> M[Remediation]
  D --> M
  L --> M
  T --> M
  S --> M
  M --> P[Persist findings and failures]
  P --> DB
  P --> X
  P --> U
  DB --> G[Admin confirms resolution]
  G --> J[Admin approves]
  J --> C
  A --> Y[Code Fix and Diff]
  A --> W[Admin Council and bounded debate]
  Y -. optional .-> Z[Configured providers]
  W --> Z
  Z --> N[Candidate checks]
  N --> U
  DB --> AA[Pattern analytics and history]
  H --> AA
  AA --> U
```

The [editable source](system_architecture.mmd) is authoritative. Older static illustrations in the repository may show earlier milestones. React sends same-origin API calls. FastAPI validates inputs, resolves the session and enforces ownership or administrator permissions. SQLite is authoritative for submitted reports. Only approved knowledge is intended to be shared across accounts. An administrator must review its content before approval.

The runner invokes agents sequentially, with independent triage and log inputs. Retrieval combines title, description, inferred component, exception and technical text. The result set is ranked and then filtered by consumer. A match in previously submitted reports can support duplicate detection but is excluded from historical diagnosis evidence. The two final analysis stages before remediation are siblings. The last stage consumes both. The diagram shows dependencies, not concurrent execution.

The five agent records, errors and pipeline status are committed together after submission. Indexing submitted text follows persistence. Retrying a report reruns diagnosis. The dashboard counts completed reports with all five findings. An existing user can view the original source, logs and expected behavior separately from inferred causes and confirmed resolutions.

Council and Code Fix are separate paths. Suggestions never modify the repository. The Evaluation page combines a live labeled-fixture run with saved isolated benchmark measurements. System Information reads provider availability from the manager. Analytics aggregates permitted SQL records plus a global historical collection summary.

## Security boundaries

The first registration on an empty local database is privileged. Passwords use salted PBKDF2-HMAC-SHA256 with 200,000 iterations. The database stores digests for high-entropy session and recovery tokens. Session cookies use HttpOnly, Strict same-site, the /api path and Secure on HTTPS. Sessions expire in 12 hours or seven days with remember enabled. Reset tokens expire in 15 minutes and are consumed once. Missing SMTP or a delivery failure cannot prove email receipt. See [FastAPI security concepts](https://fastapi.tiangolo.com/tutorial/security/) and the local [API contracts](api_endpoints.md).

The service runs locally. Do not expose bootstrap registration on an untrusted network, submit secrets to models, or treat client-side visibility as authorization. Approved reports and uploaded corpora can contain sensitive text. Protect snapshots, review logs, restrict provider URLs operationally and redact submissions before sharing.
