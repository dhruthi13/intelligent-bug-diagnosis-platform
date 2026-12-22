# Approval and retrieval demonstration

The application stores the generated diagnosis first. A reviewed cause or confirmed fix requires a separate administrator action. Open Knowledge Base Growth, select the intended report, record the technical resolution, any confirmed cause and fix details, save as resolved, review the text for sharing, then approve. Check both kb_approved and kb_indexed. Approval alone does not indicate a successful write.

The isolated [verification runner](../backend/benchmarks/verify.py) registers the first administrator in a temporary installation. It submits a report API division failure, asserts that approval before resolution returns 400, records a denominator check and HTTP 400 response, approves and indexes, then repeats approval. The same record ID is preserved. A paraphrase is then searched and a second request enters the five-agent pipeline. Compare growth.hit, growth.followup.historical_bug_ids and growth.remediation.supporting_historical_bugs in [verification.json](../backend/benchmarks/verification.json). The Python/API analytics query returns two reports and one confirmed resolution.

|Observation|Measured result|
|---|---|
|Empty collection|0 records, 0 chunks|
|Approval|1 record, 7 chunks|
|Repeat approval|1 record, 7 chunks|
|Paraphrased query|Report average divides by zero when no days are supplied|
|Best similarity|0.7169|
|Follow-up|The same ID supported root cause and remediation|

The demonstration uses an authored expected solution. No production fix is applied. The Redis integration test independently checks retrieval through cause, duplicate and remediation. The SQL growth records already on the machine share a title and resolution but have 13 different IDs. Keep those records unless the administrator explicitly decides otherwise. Matching text alone is not an identity key.

Saving a revision clears approval state. Reapprove the saved revision. If the encoder is unavailable the old vectors can remain until a successful replacement. Repeating the same successful approval is a no-op. A different resolution requires a new save. There is no atomic transaction spanning SQL and Chroma. Review partial states and retry individually.
