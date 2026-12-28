# Intelligent Bug Diagnosis Platform

This local academic application stores software defects, runs five diagnostic agents and retrieves related cases using all-MiniLM-L6-v2 and Chroma. An administrator can promote reviewed fixes into searchable knowledge. The optional model council and proposed diffs are separate from normal diagnosis.

Start with the [milestone matrix](MILESTONE_COMPLETION.md), [report](docs/m4_project_report.md), [technical index](docs/DOCUMENTATION_INDEX.md), [Agile documentation](docs/AGILE_DOCUMENTATION.md), [MIT License](LICENSE) and [demonstration](docs/m4_demo_scenarios.md).

## Reproduce the environment

Tested on Windows, Python 3.12 and Node 22.21. Use PowerShell from the checkout root. Allow disk space for the virtual environment, model cache and vector data. Internet access is needed for dependency installation and the first embedding download. Ollama is optional.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pip check
Set-Location frontend
npm.cmd ci
Set-Location ..
```

For a new installation, copy the blank settings in [.env.example](.env.example) into a private root .env if using providers. Keep existing configuration. SMTP settings belong in backend/.env or process variables. Set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, optional SMTP_FROM and APP_BASE_URL for recovery. No secret belongs in a Vite variable. See [frontend/.env.example](frontend/.env.example) for the optional proxy target.

## Start in two terminals

Run FastAPI from **backend**. SQLite resolves its filename against the working directory. Launching from the repository root opens a different database. Back up the database and vector store before schema changes or imports.

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
Set-Location frontend
npm.cmd run dev
```

Open [the app](http://localhost:5173) and [Swagger](http://127.0.0.1:8000/docs). Startup creates missing SQLite tables and adds missing columns. On a fresh private installation the first registration becomes administrator. Later registrations are users. Protect initial registration and use the existing administrator on an established installation. Keep the browser on one host. Vite proxies /api so session cookies reach the API. For deployment serve frontend/dist and proxy /api on the same HTTPS origin. Use a single local writer for embedded Chroma.

## Knowledge and local inference

From backend, with the server stopped, run these commands for the optional public issue corpus. Read the [manifest](docs/DATASET_MANIFEST.md) first. Snapshot contents change upstream.

```powershell
..\.venv\Scripts\python.exe -m benchmarks.public_issues fetch
..\.venv\Scripts\python.exe -m benchmarks.public_issues index
```

Alternatively import a licensed CSV or JSON array through Historical Knowledge Base. See [RAG details](docs/rag_architecture.md). Collections are private runtime data. An empty installation will lack the existing local records.

For Council, run `ollama list` and start `ollama serve` if the local service is stopped. Set OLLAMA_BASE_URL to http://127.0.0.1:11434 and OLLAMA_MODEL to an installed name such as qwen2.5-coder:7b. As administrator save and test the provider after restart. Cloud services use the corresponding backend API keys in the example file. Explicit provider use can transmit the supplied code and logs. Remove confidential information first. Do not commit private configuration.

## Tests and reproduction

Run Python commands from backend. The suite wrapper creates a disposable application, database and vector store. Direct pytest from a working installation can change development data. Benchmark JSON files are regenerated in backend/benchmarks. Run scaling only after public indexing, while the local server is stopped.

```powershell
..\.venv\Scripts\python.exe -m benchmarks.suite
..\.venv\Scripts\python.exe -m benchmarks.verify
..\.venv\Scripts\python.exe -m benchmarks.scaling
# Optional local provider measurements
..\.venv\Scripts\python.exe -m benchmarks.ollama_sample
..\.venv\Scripts\python.exe -m benchmarks.council
```

From frontend run `npm.cmd test`, `npm.cmd run lint` and `npm.cmd run build`. See [measurements](docs/m4_test_results.md) and [limitations](docs/KNOWN_LIMITATIONS.md).

## Troubleshooting and structure

- 401 means the session needs authentication. A 403 on administration requires a permitted account. A missing recovery configuration produces a delivery error. Check SMTP credentials and TLS without logging secrets.
- For fetch failures check /docs, the Vite port and API_TARGET. For empty knowledge check collection stats, model cache and the directory used for startup.
- A Chroma PostHog telemetry warning occurred with the installed versions. Confirm queries, vector counts and indexing separately. Do not reset a collection to silence logging.
- backend/app contains agents, services, models, schemas, database initialization and main.py routes. backend/tests holds fixtures and integration tests. backend/benchmarks contains measurement code and sanitized output. frontend/src contains App.jsx and reusable page components. docs holds the report, diagrams and evidence. data contains examples and local ingestion inputs.

## Submission

Review `git status --short`, `git diff`, `git diff --cached` and `git ls-files` before submitting. The original Git history contains raw tracker exports. Use a clean, reviewed source-only archive or a separate clean repository for public submission. Never include .git, .env, private exports, databases, model caches, uploads or dependency directories. No remote publication is required to run this project.

## M3.3 verification

The [public patch study](docs/M3_3_PATCH_STUDY.md) records four verified regression pairs and their remediation reviews. Triage now recognizes native crashes and cosmetic wording. Duplicate detection checks competing triggers and corroborating title terms.
