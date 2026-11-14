# Dataset Notes

This directory intentionally contains a small synthetic sample dataset for local testing and demonstration.

The project is designed to accept public Mozilla, Apache, and Eclipse bug reports later, but it does not claim to ship a real historical dataset. Public datasets are imported manually by the application when available.

## Files

- `sample_bug_reports.json` — synthetic sample records used to test ingestion, cleaning, chunking, embedding generation, and semantic retrieval.

## Importing real datasets

Future developers can import official CSV or JSON exports from public bug trackers.

Example PowerShell commands:

```powershell
cd C:\Users\Dhruthi\Desktop\Intelligent Bug Diagnosis Platform
python -m uvicorn backend.app.main:app --reload
```

Then call the API:

```powershell
curl -X POST "http://127.0.0.1:8000/api/knowledge-base/import" -F "file=@data/sample_bug_reports.json" -F "file_format=json"
```
