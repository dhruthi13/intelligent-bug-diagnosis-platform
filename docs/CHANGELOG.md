# Four-milestone completion changes

This change list describes the audit increment in a workspace which already contained uncommitted work.

- **Data** — [public ingestion](../backend/benchmarks/public_issues.py), [membership](../backend/benchmarks/public_ids.json), [RAG service](../backend/app/services/rag_service.py), idempotent IDs, field-aware chunking, grouped search and recoverable replacement.
- **Diagnosis** — changed all five agent files and agent_orchestrator.py under backend/app/agents. Added evidence.py for relevance thresholds and conflict checks. Improved causal explanations, session handling, denominator checks, source attribution and thread timeout behavior.
- **Integration** — backend/app/main.py and services/analytics_service.py handle validation, ownership, confirmed outcomes, aggregate historical stats and saved evaluation metrics. frontend/src/App.jsx, components/Analytics.jsx, BugHistory.jsx and SystemPages.jsx retain the existing presentation while exposing missing findings and refreshing availability.
- **Testing** — extended backend/tests/test_comprehensive_audit.py. Added backend/benchmarks/{cases,verify,scaling,suite,ollama_sample}.py and JSON measurements. Earlier Code Fix, authentication, Council and frontend tests were retained.
- **Submission** — updated .gitignore, README, data/README, the milestone matrix, architecture and maintained evidence documents. Removed two raw Mozilla files from Git tracking while keeping local copies. No schema migration, history rewrite, remote push or production report reanalysis was performed.

## M3.3 verification

The [public patch study](M3_3_PATCH_STUDY.md) records four verified regression pairs and their remediation reviews. Triage now recognizes native crashes and cosmetic wording. Duplicate detection checks competing triggers and corroborating title terms.
