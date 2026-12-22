# M4 Product Backlog

| Story ID | User Story | MOSCOW | Dependency | Assignee | Status |
|---|---|---|---|---|---|
| US-01 | Register and login securely | Must | SQLite auth tables | Developer | Completed |
| US-02 | Submit bug reports with logs, traces and code context | Must | Bug API | Developer | Completed |
| US-03 | View prior bug reports and complete diagnosis | Must | Bug History | Developer | Completed |
| US-04 | Administrator manages users and access | Should | Authentication | Developer | Backend partial |
| US-05 | Analyze submitted bugs automatically | Must | M2 orchestrator | Developer | Completed |
| US-06 | Classify severity and affected component | Must | Triage Agent | Developer | Completed |
| US-07 | Explain suspected root causes | Must | M3 RAG | Developer | Completed |
| US-08 | Identify similar historical bugs | Must | ChromaDB | Developer | Completed |
| US-09 | Recommend possible fixes | Must | Remediation Agent | Developer | Completed |
| US-10 | Rank remediation options with confidence | Should | M3 schema | Developer | Completed |
| US-11 | Display defect analytics | Must | Analytics API | Developer | Completed |
| US-12 | Approve confirmed resolved bugs for the knowledge base | Must | KB growth workflow | Developer | Backend completed |
| US-13 | Generate a proposed code fix and unified diff | Should | Code-fix service | Developer | Backend/UI partial |
| US-14 | Configure and evaluate external LLM providers | Could | Provider adapters | Developer | Backend partial |

Actual implementation status is based on the source code and test suite, not screenshots or planned functionality.
