# Local Council benchmark

Run `..\.venv\Scripts\python.exe -m benchmarks.council` from `backend` with both Ollama models installed.
The script uses synthetic data, a private provider manager and no application database. It prints one JSON line per case.

| Model | Case | Before (s) | Before checks | Updated (s) | Updated checks | Updated prompt / output tokens |
|---|---|---:|---|---:|---|---:|
| llama3.2:3b | Ratio | 18.370 | 4 passed, 1 failed, 1 unsupported | 13.280 | 6/6 | 198 / 131 |
| llama3.2:3b | Lookup | 17.736 | 5/6 | 14.304 | 6/6 | 271 / 132 |
| llama3.2:3b | Price | 18.809 | No patch | 16.120 | 6/6 | 393 / 172 |
| qwen2.5-coder:7b | Ratio | 56.455 | 6/6 | 20.601 | 6/6 | 187 / 112 |
| qwen2.5-coder:7b | Lookup | 43.927 | No patch | 28.905 | 6/6 | 260 / 147 |
| qwen2.5-coder:7b | Price | 70.513 | 5/6 | 28.950 | 6/6 | 203 / 162 |

Each entry is one measured wall-clock service call after a connection warm-up, on CPU, with a 180-second timeout. The revised calls include in-service validation. Llama Price includes one patch-only repair and restoration of the original helper. The separate six-check scoring pass is excluded from timing. The previous adapter did not record token counts.

Both models received the same reports. Lookup was rerun on both after refining the index guidance and deriving a fourth example from the explicit empty-list requirement. Earlier Llama attempts rejected negative indices or returned an empty list. Ratio and Price used the same prompts and checks as in the preceding run. These cases were used during development and some checks overlap report examples. They measure the delivered service output, including any repairs. They cannot establish accuracy on unseen reports or predict latency under different CPU load.

Python checks use an isolated, restricted AST interpreter. Unsupported constructs are unverified. No generated source or model-suggested test is directly executed. The scorecard confidence is a model estimate. The validation fields record the checks actually performed.
