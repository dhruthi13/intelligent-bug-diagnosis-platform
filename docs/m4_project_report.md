# Intelligent Bug Diagnosis Platform
## 1. Abstract

The project combines structured bug submission, local semantic retrieval and five specialized diagnostic agents. It separates observations, inferred causes, proposed corrections and administrator-confirmed knowledge. An audit identified a substring classification error, weak retrieval gates and legacy status discrepancies. Evaluation used an existing 16-case fixture, eleven supplementary cases, five end-to-end demonstrations and public issue subsets of up to 1,000 records. Three public paraphrases ranked first. The original cutoff accepted just one. Title corroboration recovered both remaining matches. This gap illustrates why ranked retrieval and duplicate classification need separate evaluation.

## 2. Introduction

Investigating a failure requires coordinating human reports, technical traces and lessons from past incidents. The same visible symptom can have several causes. Useful assistance should expose the observations behind a decision and allow reviewers to challenge the recommendation.

## 3. Problem statement

A support team needs to capture inconsistent evidence, identify impact, isolate technical failures, find meaningful prior incidents, propose a response and record what actually worked. Reusing unrelated prior advice risks delaying recovery. Generated confidence alone cannot validate a recommendation.

## 4. Objectives

1. Preserve original evidence and separate user labels from inferences.
2. Produce inspectable findings even when inputs or services are incomplete.
3. Search historical and eligible submitted defects with distinct access controls.
4. Maintain an approval boundary between proposals and reusable knowledge.
5. Measure errors, retrieval relevance and time costs honestly.

## 5. Literature survey

Sentence-BERT makes independent sentence representations suitable for retrieval. Retrieval-augmented generation couples a parametric component to external evidence. This project adopts the separation between retrieval and synthesis and uses bounded deterministic reasoning for routine diagnosis. The [literature review](research.md) discusses alternatives and primary sources. Public repositories differ in labels, issue structure, available fix detail and reporting practices. Closing an issue does not guarantee a verified correction.

## 6. Existing system

The audited application already supported authenticated reporting, file upload, stored analyses, semantic search, manual approval, code proposals and optional Council review. It had 26 default historical records and three in a separate Mozilla collection. Existing dashboard counts relied on stored status alone. Sixteen completed records lacked the three later findings. Root-cause rules matched race inside Traceback, and the remediation service could present any nonempty retrieved resolution.

## 7. Proposed system

Keep the existing modules. Apply compatibility checks before reusing evidence, verify stage outputs, restrict submitted candidates by owner and calculate ratings against independent labels. Add genuine issue ingestion and make unavailable metrics explicit. The normal workflow remains functional without Ollama.

## 8. Requirements analysis

Functional requirements include login, submission, diagnosis, searchable history, error handling, administrative approval and outcome evaluation. Non-functional requirements cover ownership isolation, traceable sources, reproducibility, bounded inputs, recoverability and usable latency. [The acceptance matrix](../MILESTONE_COMPLETION.md) links these requirements to code and tests.

## 9. System architecture

The React/Vite client uses the FastAPI application through a same-origin proxy. SQLAlchemy persists accounts and reports in SQLite. A separate Chroma database stores field embeddings. The [architecture diagram](system_architecture.md) and [sequence diagram](data_flow.md) show normal and failure paths. Approved text is explicitly shared. Provider calls are optional administrative operations.

## 10. Implementation

The audit preserved existing UI cards, session mechanisms and data. Changes were made in small, testable units. Upload parsing now checks a bounded byte count, UTF-8, name safety and a single structured report. Ingestion uses stable fallback IDs. Update embeddings are prepared before replacing old chunks. Evidence filters handle incompatible exceptions and unconfirmed reports. Test launchers create isolated workspaces. The system does not automatically patch repository files.

## 11. Five-agent workflow

Triage infers impact, urgency and component. Log analysis extracts exceptions and frames. Their shared query retrieves compatible history. The cause agent compares failure clues with supplied source, while duplicate detection ranks related records. Remediation combines the four outputs and the reported behavior. Each stage may return partial evidence. [Agent documentation](agent_design.md) describes confidence and limitations.

## 12. RAG pipeline

Public issue IDs remain linked to original URLs. Record fields are indexed independently with 800-character windows and 150-character overlap. A common MiniLM encoder is used for queries and records. The maximum cosine score per bug supplies ranking. Compatibility checks decide whether retrieved content may support a diagnosis. [The manifest](DATASET_MANIFEST.md) describes provenance, missing labels and usage conditions.

## 13. Database design

The SQLite tables are users, auth_sessions, password_reset_tokens, bug_reports and llm_evaluations. Ownership and administrator checks occur at the API boundary. Reports hold JSON findings, resolution text and indexing flags. A reviewed report links to vectors through its stable bug ID. See [the field dictionary](database_schema.md) and [API catalog](api_endpoints.md).

## 14. Testing methodology

The suite exercises FastAPI through TestClient, individual agents, negative controls, injected timeouts, real embedding search, controlled approvals and mocked interface requests. Public ranking uses a named target for each query. Three-way classification uses independent text pairs with measured embeddings. The [test protocol](TESTING_METHODOLOGY.md) specifies denominators and distinguishing correct absence from an unannotated field.

## 15. Actual results

- New public data contributed 1,091 records and 3,381 chunks. Total historical storage reached 1,120 IDs and 3,480 chunks.
- All evaluated original labels matched. Additional severity and priority were each 11/11, with component and the checked log fields 11/11.
- Five of five leading causes and action checks matched the authored cases. The five historical controls cited the intended distinct IDs. The eight duplicate pairs gave 8/8 exact classifications. The [patch study](M3_3_PATCH_STUDY.md) verified four fixes and matching recommendations.
- Approval generated seven chunks for one report, repeated approval retained seven and the follow-up cited that report.
- The 15 timed isolated runs had a median pipeline duration of 35.22 ms. At 1,000 records the median was 37.39 ms under a different test workload.
- The [results](m4_test_results.md), [performance report](PERFORMANCE_REPORT.md) and [verification artifact](../backend/benchmarks/verification.json) contain the underlying measurements.

## 16. Discussion

The clearest gains concern error specificity. A Python division failure no longer inherits a concurrency explanation merely from a traceback. A pool release recommendation is distinct from input validation. The original duplicate cutoff missed two strongly corroborated public titles. The revised rule retained all eight calibration labels and recovered both titles. Retrieval dominated measured processing time. CPU model loading was significant only in the optional provider pathway.

## 17. Limitations

The public sample is heavily weighted toward Apache Arrow. Four patch replays cover one library and the rubric was developed alongside the rules. The controlled diagnoses use authored inputs and simple oracles. The test suite does not prove arbitrary source safety or production throughput. Older SQL records can be incomplete, and there is no atomic transaction between the two stores. [Additional limitations](KNOWN_LIMITATIONS.md) include redistribution and operational constraints.

## 18. Future scope

Have independent reviewers label candidate pairs and record inter-rater agreement. Evaluate per-project drift, language-aware slicing and confidence calibration. Add transaction recovery reconciliation and a larger patch corpus with project-owned regression tests. Benchmark concurrent requests and memory use before deployment.

## 19. Conclusion

The current implementation supports a reproducible local demonstration from submission to reviewed knowledge growth. It offers useful evidence retrieval and specific guidance in the measured cases. The remaining classification errors and limited public validation support keeping a human decision maker in the loop.

## 20. References

1. Reimers and Gurevych (2019), [Sentence-BERT](https://aclanthology.org/D19-1410/).
2. Lewis et al. (2020), [Retrieval-Augmented Generation](https://arxiv.org/abs/2005.11401).
3. Sentence Transformers, [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2).
4. Chroma, [collections and distance measures](https://cookbook.chromadb.dev/core/collections/).
5. [GitHub REST issues](https://docs.github.com/en/rest/issues/issues), [Mozilla PDF.js](https://github.com/mozilla/pdf.js/issues), [Eclipse JDT](https://github.com/eclipse-jdt/eclipse.jdt.core/issues), [Apache Arrow](https://github.com/apache/arrow/issues).
6. FastAPI, [security documentation](https://fastapi.tiangolo.com/tutorial/security/).
