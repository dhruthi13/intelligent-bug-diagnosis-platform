# Development Defect Tracker

This tracker contains only defects confirmed from implementation work. Repeated project defects are placeholders only if their history is unknown.

| Serial | Submitted By | Submitted Date | Description | Detected Sprint | Assigned Role | Defect Type | Action Taken | Action Date | Status |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Developer | 2026-12-07 | SQL preset module referenced an undefined Python variable at import time. | M4 | Backend Developer | Code defect | Replaced the invalid expression with a literal demonstration query. | 2026-12-07 | Closed |
| 2 | Developer | 2026-12-07 | ChromaDB stats counted chunks instead of unique bug IDs. | M1 | Backend/AI | Retrieval defect | Updated stats to count unique bug metadata IDs and expose chunk count separately. | 2026-12-07 | Closed |
| 3 | Developer | 2026-12-07 | Duplicate-email registration lookup used an invalid SQLAlchemy attribute expression. | M4/Auth | Backend Developer | Authentication defect | Replaced duplicate lookup with a Python-side lower-case comparison. | 2026-12-07 | Closed |
