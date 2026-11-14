# Intelligent Bug Diagnosis Platform

## Project introduction

The Intelligent Bug Diagnosis Platform is a local-first project for understanding, submitting, storing, and semantically retrieving historical software defect reports. It is designed to support future bug diagnosis workflows that combine structured bug analysis, RAG-based retrieval, and AI agent orchestration.

This repository implements Milestone 1: Foundation & Bug Understanding.

## Problem statement

Software engineering teams often receive many bug reports with inconsistent wording, incomplete logs, or duplicate issues. Manual triage takes time and can miss useful historical lessons. This project addresses that gap by storing submitted reports, cleaning and indexing historical defects, and retrieving similar cases using semantic search.

## Objectives

- build a bug submission dashboard
- store bug reports in SQLite
- handle file uploads safely without executing files
- ingest historical bug datasets in CSV and JSON formats
- clean, chunk, and index historical data
- generate embeddings using Sentence Transformers
- store vectors in ChromaDB
- perform semantic retrieval and return relevant historical bug records
- provide a modular architecture for future agent-based diagnosis workflows

## Features

- responsive dashboard UI built with React and Vite
- backend REST APIs built with FastAPI and Pydantic
- SQLite persistence for submitted bug reports
- file validation for TXT, LOG, JSON, CSV, and MD uploads
- synthetic sample bug dataset for testing and demos
- data cleaning and deduplication pipeline
- text chunking for historical defects
- Sentence Transformer embeddings
- ChromaDB vector indexing
- semantic search API
- modular system architecture for future AI agents

## Technology stack

### Frontend

- React.js
- Vite
- JavaScript
- CSS

### Backend

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Pydantic

### AI and retrieval

- Sentence Transformers
- ChromaDB
- Pandas
- CSV and JSON ingestion

## Architecture overview

The platform separates the system into the following layers:

1. Frontend dashboard and user workflows
2. FastAPI backend validation and endpoints
3. SQLite persistence for submitted bug reports
4. Historical dataset ingestion and cleaning pipeline
5. Chunking and embedding generation
6. ChromaDB vector store for semantic similarity
7. Retrieval modules ready for future AI agent orchestration

## Project structure

```text
intelligent-bug-diagnosis-platform/
├── backend/
│   ├── app/
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── uploads/
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
├── docs/
│   ├── research.md
│   ├── rag_architecture.md
│   ├── embedding_and_semantic_search.md
│   ├── bug_report_analysis.md
│   ├── technology_selection.md
│   ├── system_architecture.md
│   ├── agent_design.md
│   ├── database_schema.md
│   ├── data_flow.md
│   ├── system_architecture.mmd
│   └── system_architecture.svg
├── data/
│   ├── README.md
│   └── sample_bug_reports.json
├── .gitignore
├── README.md
└── .
```

## Installation instructions (PowerShell)

### 1. Clone the repository

```powershell
cd C:\Users\Dhruthi\Desktop
git clone <repository-url>
cd .\intelligent-bug-diagnosis-platform
```

### 2. Create and activate a Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install backend dependencies

```powershell
cd .\backend
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 4. Install frontend dependencies

```powershell
cd ..\frontend
npm install
```

## Backend setup

From the project root:

```powershell
cd .\backend
. ..\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The backend will run on:

- http://127.0.0.1:8000
- OpenAPI docs: http://127.0.0.1:8000/docs

## Frontend setup

From the project root:

```powershell
cd .\frontend
npm run dev
```

The frontend runs at:

- http://127.0.0.1:5173

## How to run the application

1. Start the backend.
2. Start the frontend.
3. Open the frontend URL in a browser.
4. Submit a bug report from the dashboard.
5. Import the sample dataset or upload other CSV/JSON data.
6. Search for similar historical defects.

## How to import historical datasets

The project accepts CSV or JSON files through the knowledge-base import API.

### Using a sample dataset

```powershell
curl -X POST "http://127.0.0.1:8000/api/knowledge-base/import" -F "file=@C:\Users\Dhruthi\Desktop\Intelligent Bug Diagnosis Platform\data\sample_bug_reports.json" -F "file_format=json"
```

### Using raw JSON records

```powershell
curl -X POST "http://127.0.0.1:8000/api/knowledge-base/import" -H "Content-Type: application/json" -d "{\"records\":[{\"bug_id\":\"EXAMPLE-1\",\"summary\":\"Login fails after password reset\",\"description\":\"Users cannot sign in after resetting the password.\",\"resolution\":\"Clear the auth cache before redirecting the user.\"}] }"
```

## How to test semantic search

1. Import a dataset.
2. Call the search endpoint with a new bug description.

Example:

```powershell
curl -X POST "http://127.0.0.1:8000/api/knowledge-base/search" -H "Content-Type: application/json" -d "{\"query\":\"The application crashes when tabs are closed under memory pressure after opening many tabs\",\"limit\":5}"
```

## API documentation

The backend generates live Swagger docs at:

- http://127.0.0.1:8000/docs

## Screenshots

Add screenshots here after running the app locally. Example placeholders:

- Dashboard view
- Submit bug form
- Historical knowledge base
- Semantic search results

## Future enhancements

- advanced multi-agent orchestration
- LLM-based diagnosis with retrieved evidence
- duplicate alerting and bug clustering
- more robust bug classification and severity handling
- richer analytics dashboards
- integration with public issue trackers and GitHub data

## Validation and testing

The project includes backend tests for submission, validation, import, and retrieval flows.

```powershell
cd .\backend
. ..\.venv\Scripts\Activate.ps1
pytest -q
```

The frontend can be validated with:

```powershell
cd .\frontend
npm run build
```
