"""Optional local-only timing probe. Never downloads models."""
import json
from urllib.request import urlopen, Request
from pathlib import Path

api = "http://127.0.0.1:11434/api/"
models = [m["name"] for m in json.load(urlopen(api+"tags",timeout=5))["models"]]
rows = []
for model in ("llama3.2:3b", "qwen2.5-coder:7b", "qwen2.5-coder-claude:7b"):
    if model not in models:
        continue
    for attempt in range(2):
        payload = dict(model=model, prompt='Reply with valid JSON only: {"status":"ok"}', stream=False,
                       format="json", keep_alive="10m", options={"temperature":0, "num_predict":24})
        request = Request(api+"generate", data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
        response = json.load(urlopen(request, timeout=150))
        row = dict(model=model, attempt=attempt+1, tokens=response.get("eval_count"),
                   valid=json.loads(response["response"]).get("status") == "ok")
        for name in ("load_duration","prompt_eval_duration","eval_duration","total_duration"):
            row[name+"_ms"] = round(response[name]/1e6,2)
        print(row,flush=True)
        rows.append(row)
        Path("benchmarks/ollama_sample.json").write_text(json.dumps(rows,indent=2))

