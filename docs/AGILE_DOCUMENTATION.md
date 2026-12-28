# Agile Project Documentation

## Project

**Intelligent Bug Diagnosis Platform**
Infosys internship project: creation of an intelligent bug diagnosis platform with fix-recommendation assistance.

This document consolidates the repository's sprint backlog, defect tracker, retrospective prompts and stand-up record format. It records implementation evidence without inventing meeting attendance, dates or team statements that are not preserved in the repository.

## Product goal

Provide a local-first workspace that accepts software defect reports, runs a traceable five-agent diagnosis pipeline, retrieves compatible historical evidence, supports controlled knowledge-base growth and presents evidence-backed findings to an authenticated user.

## Increment plan

| Increment | Product focus | Evidence in repository |
|---|---|---|
| M1 | Core report persistence, validation, five-agent diagnosis and historical retrieval foundation | `MILESTONE_COMPLETION.md`, `docs/agent_design.md`, `docs/rag_architecture.md` |
| M2 | Extended agent contracts, duplicate detection, remediation, upload handling and evaluation fixtures | `PROJECT_COMPLETION_TRACKER.md`, `docs/m4_test_results.md`, backend tests and benchmark fixtures |
| M3 | Code Fix & Diff, provider council, public defect study and reliability improvements | `docs/M3_3_PATCH_STUDY.md`, Code Fix and Council services, benchmark artifacts |
| M4 | Defect Pattern Analytics, Knowledge Base Growth, final evaluation and academic documentation | `MILESTONE_COMPLETION.md`, `docs/m4_test_results.md`, `Milestone_4_Email_Submission/` |

## M4 sprint backlog

The following backlog is based on the maintained M4 backlog and completion evidence. Historical start and completion dates are intentionally not asserted where the source record contains placeholders.

| Story / task | Scope | Status | Evidence |
|---|---|---|---|
| Preserve bug submission flow | Keep manual submission, uploads and five-agent analysis available | Completed | Backend routes, frontend submit flow and current tests |
| Defect analytics aggregation | Aggregate component, severity, priority, language, exception and remediation signals with filters | Completed and verified | `backend/app/services/analytics_service.py`, `frontend/src/pages/Analytics.jsx`, analytics tests |
| Resolution and approval workflow | Resolve a submitted bug, review it, approve it and index it idempotently | Completed and verified | Knowledge-growth routes, Chroma replay and `docs/KNOWLEDGE_BASE_GROWTH.md` |
| RAG chunking and metadata | Normalize historical records, create field-aware chunks and persist embeddings | Completed | `docs/rag_architecture.md`, dataset manifest and vector-store tests |
| Code Fix & Diff | Preserve source context and return supported or explicitly unsupported corrections | Completed for recorded scope | Code Fix service, tests and demonstration artifacts |
| Multi-LLM Council | Configure providers, test connectivity and evaluate authorized requests | Completed for configured/local scope | Council service, provider tests and evaluation artifacts |
| Secure authentication | PBKDF2 password hashing, session-token hashing and role checks | Completed and tested | Auth service, auth routes and backend test suite |
| Verification and documentation | Run backend/frontend tests, production build, benchmark suite and prepare submission evidence | Completed for recorded scope | `MILESTONE_COMPLETION.md`, `docs/m4_test_results.md`, final submission PDFs |

## Definition of done

An increment is considered complete when the implementation is present, the relevant automated or isolated verification is recorded, failure states remain explicit, sensitive values are not exposed, and the change is documented. Benchmark percentages are sample-scoped and are not presented as universal defect-diagnosis accuracy.

## Defect tracking

Confirmed implementation defects are recorded in [`m4_defect_tracker.md`](m4_defect_tracker.md). The tracker records the observed defect, sprint/area, corrective action and status. It does not claim defects that lack a preserved implementation record.

## Retrospective themes

The maintained retrospective template identifies these working agreements:

- Test external integrations with mocks before UI work and retain meaningful provider errors.
- Keep ground-truth labels for accuracy measurements and distinguish sample benchmarks from general claims.
- Preserve backward compatibility across milestone outputs.
- Prefer local, deterministic fallback analysis when a provider is unavailable.
- Do not describe a patch as verified until syntax, isolated execution or upstream evidence supports the claim.

The source template is [`m4_retrospective_template.md`](m4_retrospective_template.md). No unrecorded meeting outcomes are added here.

## Stand-up record format

The repository retains a stand-up record template at [`m4_standup_template.md`](m4_standup_template.md). It is intentionally a template because no attendance log or daily meeting statements were supplied for this submission.

## Review and traceability

- Product and milestone status: [`MILESTONE_COMPLETION.md`](../MILESTONE_COMPLETION.md)
- Project tracker: [`PROJECT_COMPLETION_TRACKER.md`](../PROJECT_COMPLETION_TRACKER.md)
- Technical documentation index: [`DOCUMENTATION_INDEX.md`](DOCUMENTATION_INDEX.md)
- M4 test evidence: [`m4_test_results.md`](m4_test_results.md)
- Public patch verification: [`M3_3_PATCH_STUDY.md`](M3_3_PATCH_STUDY.md)
- Submission checklist: [`Milestone_4_Email_Submission/SUBMISSION_CHECKLIST.md`](../Milestone_4_Email_Submission/SUBMISSION_CHECKLIST.md)
