# Evaluation results

[Measured inputs, predictions, mistakes and full submitted findings](../backend/benchmarks/verification.json) · [Public retrieval results](../backend/benchmarks/scaling.json) · [Protocol](TESTING_METHODOLOGY.md)

## Triage and log extraction

|Metric|Original 16, labeled only|Additional 11, including correct absence|
|---|---:|---:|
|Severity|15/15|11/11|
|Priority|15/15|11/11|
|Component|16/16|11/11|
|Exception|12/12|11/11|
|Message|Not evaluated|11/11|
|Filename|8/8|11/11|
|Class|Not evaluated|11/11|
|Method|9/9|11/11|
|Line|8/8|11/11|
|Code path|10/10|11/11|

The previous run scored 9/11 on severity and priority. Presentation-only alignment now stays low despite “wrong” and the log-only SIGSEGV is high. These cases now serve as regression checks. Perfect small-sample log scores include correctly blank fields and do not establish general parser coverage.

## Causes and recommendations

On the five source-based demonstrations the intended defect family was first in 5/5 and present anywhere in 5/5. There were five hypotheses and no extra unsupported hypothesis under the recorded checks. The ambiguous negative control returned insufficient_evidence. Confidence without references ranged from 0.62 to 0.75. The five separate synthetic historical probes returned exactly the intended distinct ID for both cause and remediation in 5/5, with no unrelated ID. Confidence rose to 0.75–0.88 when compatible evidence was present. Scores indicate feature coverage and have not been probabilistically calibrated.

All five leading recommendations contained the expected action, stated the contract and included validation guidance. Manual inspection finds an arithmetic guard, scoped release, missing-profile handling, session exception translation and key validation respectively. The session case initially lacked explicit HTTP translation. The revised guidance maps expiry errors without weakening authentication. A designed negative test supplies unrelated database advice to an arithmetic failure and verifies rejection. These are authored examples. The separate [public study](M3_3_PATCH_STUDY.md) reproduced four upstream regressions and verified four corresponding fixes. All four recommendation reviews passed.

## Duplicate detection and ranking

Eight embedding pairs gave **8/8** exact classifications. All three labeled duplicates were found, with zero false positive duplicate labels. Binary precision, recall and F1 are each 1.00 on this calibration set. The timeout pair is now new because its trigger conflicts with the zero-day input. The three public paraphrases were retrieved first and classified as likely duplicates at every size. Retrieval and duplicate classification have different criteria. Do not generalize the calibration scores.

At 26, 100, 500 and 1,000 public records all three original titles and three paraphrases ranked the target first. MRR, precision at one and recall at five were 1.00 at each size. Wrong first hits were 0/3 per size. The same probes were reused. See [performance](PERFORMANCE_REPORT.md) for latency and limitations.

## Integration

All five temporary API submissions were retrieved with original source, complete execution and initially unmatched status. Approval produced seven chunks, repeated approval did not add any, and the second diagnosis cited the new record. Filtered analytics returned two Python API reports and one confirmed outcome. The [matrix](../MILESTONE_COMPLETION.md) documents test totals, command scope and residual warnings.
