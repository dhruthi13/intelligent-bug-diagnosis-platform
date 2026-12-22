# Performance report

## Five-agent pipeline

Measured with the cached CPU encoder after warm-up. The [runner](../backend/benchmarks/verify.py) times five inputs three times each. These isolated service measurements exclude browser, network, database commits and model council calls. There were no eligible prior submitted IDs in the timed runs. Materializing the Pydantic request is separate.

|Stage|Median ms|Min–max ms|
|---|---:|---:|
|BugCreate validation|0.032|0.026–0.051|
|Triage|1.42|0.80–3.36|
|Log extraction|0.73|0.50–1.04|
|Historical lookup|29.58|26.52–38.75|
|Submitted lookup, empty eligible set|0.00|0.00–0.01|
|Root cause|1.39|1.08–1.96|
|Duplicate detection|1.09|0.67–2.35|
|Remediation|0.76|0.56–2.78|
|Whole pipeline|35.22|32.12–44.08|

The separate single-record approval call took 110.83 ms including seven new chunks. This is one observation. Never add medians and present the sum as an observed run.

## Scaling

|Public records|Chunks|Incremental insert s|Search median ms|Diagnosis median ms|Correct first ranks|Likely duplicate hits|
|---:|---:|---:|---:|---:|---:|---:|
|26|83|0.217|22.97|42.35|3/3|3/3|
|100|302|0.438|25.46|40.62|3/3|3/3|
|500|1,488|3.429|22.26|35.07|3/3|3/3|
|1,000|3,032|4.876|25.14|37.39|3/3|3/3|

Each insert measures only the new tranche of precomputed vectors. It excludes download, normalization and embedding. Timings reflect a single local machine under variable load. [Raw measurements](../backend/benchmarks/scaling.json) include lookup and diagnosis ranges, ranks and scores. The three probes do not support conclusions about other query distributions.

## Optional Ollama

[Two sequential connection probes per model](../backend/benchmarks/ollama_sample.json) requested six generated tokens. The first attempt may include loading. The repeated attempt reflects immediate reuse. These are provider-reported durations for short probes, not correction workloads.

|Model|Load ms first / repeat|Generation ms first / repeat|Total ms first / repeat|
|---|---:|---:|---:|
|llama3.2:3b|5757.11 / 28.19|372.10 / 366.20|6744.03 / 477.70|
|qwen2.5-coder:7b|14864.45 / 14.22|804.53 / 787.34|16973.05 / 972.66|
|qwen2.5-coder-claude:7b|11635.34 / 16.27|913.77 / 876.72|14054.78 / 1074.80|

The adapter requests ten-minute retention subject to memory availability. Provider deduplication, structured output and using the last debate round avoid repeated evaluation. A failed check may trigger one bounded repair. The [earlier two-model correction measurements](../backend/benchmarks/RESULTS.md) have a different workload. No new model was installed.
