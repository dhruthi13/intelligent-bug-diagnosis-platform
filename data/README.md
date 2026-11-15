# Dataset Notes

This directory intentionally contains a small synthetic sample dataset for local testing and demonstration.

The project is designed to accept public Mozilla, Apache, and Eclipse bug reports later, but it does not claim to ship a real historical dataset. Public datasets are imported manually by the application when available.

## Files

- `sample_bug_reports.json` — synthetic sample records used to test ingestion, cleaning, chunking, embedding generation, and semantic retrieval.

## Importing real datasets

The backend includes a Mozilla Bugzilla collector that reads public Firefox reports
from Mozilla's REST API. It saves the API responses under `data/mozilla/raw/` and
normalized records under `data/mozilla/normalized/`, then indexes them in a separate
`mozilla_bug_reports` ChromaDB collection. This keeps real records separate from the
synthetic demonstration collection.

Start the backend and request a small collection batch (maximum 25 records per call):

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/api/knowledge-base/mozilla/collect?limit=5"
Invoke-RestMethod -Method Get "http://127.0.0.1:8000/api/knowledge-base/mozilla/stats"
```

Search the Mozilla collection separately:

```powershell
Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/knowledge-base/mozilla/search" `
  -ContentType "application/json" `
  -Body '{"query":"browser tabs crash after closing","limit":5}'
```

Repeated collection runs do not re-index bug IDs already present in the Mozilla
collection.

The existing application also accepts official CSV or JSON exports from public bug
trackers through its general import endpoint.

Example PowerShell commands:

```powershell
cd C:\Users\Dhruthi\Desktop\Intelligent Bug Diagnosis Platform
python -m uvicorn backend.app.main:app --reload
```

Then call the API:

```powershell
curl -X POST "http://127.0.0.1:8000/api/knowledge-base/import" -F "file=@data/sample_bug_reports.json" -F "file_format=json"
```
