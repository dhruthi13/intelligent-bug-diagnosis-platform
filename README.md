# Intelligent Bug Diagnosis Platform with Fix Recommendation Assistance

## 1. Project Introduction

The **Intelligent Bug Diagnosis Platform** is a local-first software defect analysis application designed to help developers submit, store, analyze, and retrieve software bug reports.

The platform combines a React-based frontend, FastAPI backend, SQLite database, Sentence Transformers, and ChromaDB vector database to support structured bug analysis and semantic retrieval of historical software defects.

The current implementation covers:

- **Milestone 1: Foundation and Bug Understanding**
- **Milestone 2: Bug Triage, Log Analysis, and Agent Orchestration**
- **Milestone 3: Root Cause, Duplicate Detection, Remediation, and Structured Findings**

The platform includes two implemented analysis agents:

1. **Triage Agent:** Classifies bugs based on severity, priority, and affected software components.
2. **Log Analysis Agent:** Analyzes error logs and stack traces to identify exception types, error messages, failure points, and probable code paths.

The system also supports historical defect dataset ingestion, embedding generation, vector indexing, and semantic search for similar bug reports.

---

## 2. Problem Statement

Software development teams frequently receive bug reports containing inconsistent descriptions, incomplete error logs, stack traces, and technical information.

Manually analyzing these reports requires time and effort. Developers may also find it difficult to identify similar historical defects or determine the severity and priority of newly reported issues.

The Intelligent Bug Diagnosis Platform addresses these challenges by providing a centralized application for bug submission, storage, automated first-level analysis, and semantic retrieval of historical defects.

---

## 3. Project Objectives

- Develop a web-based bug submission and management application.
- Allow developers to submit bug descriptions, error logs, and stack traces.
- Support file uploads for supported bug report and log formats.
- Store submitted bug reports in an SQLite database.
- Build a historical defect knowledge base using CSV and JSON datasets.
- Clean, normalize, deduplicate, and chunk historical defect records.
- Generate text embeddings using Sentence Transformers.
- Store historical bug embeddings in ChromaDB.
- Perform semantic similarity search to retrieve relevant historical defects.
- Develop a Triage Agent for severity, priority, and component identification.
- Develop a Log Analysis Agent for extracting useful information from logs and stack traces.
- Implement orchestration to execute both analysis agents during bug submission.
- Persist structured agent analysis results.
- Validate the agents using seeded datasets and test cases.

---

## 4. Implemented Features

### 4.1 Bug Submission and Management

- React-based bug submission interface.
- Submission of bug title, description, programming language, project, component, severity, and priority.
- Support for error logs and stack traces.
- File upload support for TXT, LOG, JSON, CSV, and MD formats, subject to backend validation.
- Input validation using Pydantic.
- Storage of submitted bug reports in SQLite.
- Bug History page to view submitted reports.
- Search and filtering of bug reports.

### 4.2 Historical Defect Knowledge Base

- Import historical defect datasets using CSV and JSON formats.
- Support for synthetic sample bug records for testing and demonstration.
- Data cleaning and normalization using Pandas.
- Duplicate record handling.
- Text chunking for historical defect information.
- Embedding generation using Sentence Transformers.
- Persistent vector indexing using ChromaDB.
- Storage of historical bug metadata.

### 4.3 Semantic Search

- Accepts a bug description or error message as a search query.
- Converts the search query into a numerical embedding.
- Performs vector similarity search using ChromaDB.
- Retrieves similar historical bug records.
- Displays matching bug information and similarity scores.

### 4.4 Triage Agent

The Triage Agent performs the first-level assessment of submitted bug reports.

Implemented capabilities:

- Classifies severity as Critical, High, Medium, or Low.
- Assigns bug priority.
- Identifies the affected software component.
- Calculates a confidence score.
- Generates human-readable reasoning for its classification.
- Returns structured analysis results.

### 4.5 Log Analysis Agent

The Log Analysis Agent processes application logs, error messages, and stack traces.

Implemented capabilities:

- Supports Python, Java, Node.js, database, and generic log patterns.
- Identifies exception or error types.
- Extracts relevant error messages.
- Identifies failure points.
- Extracts file names, classes, methods, and line numbers when available.
- Identifies probable code paths from stack-trace information.
- Generates structured analysis results with confidence scores.
- Handles missing, empty, and malformed log information.

### 4.6 Multi-Agent Orchestration

- Connects bug submission with the Triage Agent and Log Analysis Agent.
- Triggers both agents automatically during bug submission and supported file-upload workflows.
- Passes the relevant bug description, error logs, and stack traces to the agents.
- Collects their outputs into a structured bug analysis context.
- Supports completed, partial, and failed analysis statuses.
- Handles missing information and individual agent failures.
- Persists agent analysis results in SQLite.
- Makes analysis results available through backend APIs and the Bug History interface.

---

## 5. Technology Stack

### Frontend

| Technology | Purpose |
|---|---|
| React.js | Building the user interface |
| React DOM | Rendering React components |
| Vite | Frontend development server and build tool |
| JavaScript | Frontend application logic |
| CSS | User interface styling |

### Backend

| Technology | Purpose |
|---|---|
| Python | Backend programming language |
| FastAPI | REST API development |
| Uvicorn | Running the backend server |
| Pydantic | Request validation and data schemas |
| SQLAlchemy | Database interaction and ORM |
| SQLite | Persistent storage for bug reports and analysis |
| python-multipart | Handling multipart file uploads |

### AI and Retrieval

| Technology | Purpose |
|---|---|
| Sentence Transformers | Generating text embeddings |
| all-MiniLM-L6-v2 | Embedding model |
| ChromaDB | Vector storage and similarity search |
| Pandas | Historical dataset preprocessing |
| CSV | Historical dataset format |
| JSON | Structured bug data format |

### Testing

| Technology | Purpose |
|---|---|
| Pytest | Backend testing |
| HTTPX | API testing and HTTP requests |

---

## 6. System Architecture Overview

The platform follows a modular architecture consisting of presentation, application, bug analysis, persistence, and historical knowledge processing components.

### 6.1 Presentation Layer

The presentation layer is developed using React and Vite.

It provides the following pages:

- Dashboard
- Submit Bug
- Bug History
- Knowledge Base
- Semantic Search
- System Information

Users interact with these pages to submit bug reports, upload datasets, view analysis results, and search historical defects.

### 6.2 Application and API Layer

The backend is developed using FastAPI.

Responsibilities include:

- Receiving frontend requests through REST APIs.
- Validating incoming bug report information.
- Processing bug submissions and file uploads.
- Managing database operations.
- Triggering bug analysis.
- Handling knowledge base imports and semantic searches.
- Returning structured responses to the frontend.

### 6.3 Bug Analysis Layer

This layer contains the implemented agent modules.

**Triage Agent**

- Severity classification.
- Priority assignment.
- Affected component identification.
- Confidence calculation.
- Reasoning generation.

**Log Analysis Agent**

- Exception identification.
- Error message extraction.
- Failure point identification.
- Code path extraction.
- Confidence calculation.

**Agent Orchestrator**

- Coordinates the Triage and Log Analysis agents.
- Executes the analysis workflow during bug submission.
- Collects agent outputs.
- Combines results into structured analysis information.
- Handles incomplete or failed agent execution.

### 6.4 Persistence Layer

The platform uses SQLite and ChromaDB for different storage requirements.

**SQLite Database**

Stores:

- Submitted bug reports.
- Bug information and metadata.
- Triage analysis results.
- Log analysis results.
- Analysis execution status.

SQLAlchemy is used for database interaction.

**ChromaDB Vector Store**

Stores:

- Historical bug embeddings.
- Associated historical bug metadata.
- Vector information used for similarity retrieval.

### 6.5 Historical Knowledge Processing Layer

This layer prepares historical defect records for semantic retrieval.

Processing steps:

1. Historical CSV or JSON dataset ingestion.
2. Data cleaning and normalization.
3. Duplicate handling.
4. Text chunking.
5. Embedding generation using Sentence Transformers.
6. Vector indexing and storage in ChromaDB.

### 6.6 Semantic Retrieval Layer

The semantic retrieval workflow:

1. Accepts a bug description or error message from the user.
2. Generates an embedding for the search query.
3. Compares the query with stored historical bug embeddings.
4. Retrieves similar historical defect records.
5. Returns relevant records and similarity information to the frontend.

---

## 7. Project Structure

```text
intelligent-bug-diagnosis-platform/
│
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── triage_agent.py
│   │   │   ├── log_analysis_agent.py
│   │   │   └── agent_orchestrator.py
│   │   │
│   │   ├── database/
│   │   │   └── database.py
│   │   │
│   │   ├── models/
│   │   │   └── bug.py
│   │   │
│   │   ├── schemas/
│   │   │   └── bug.py
│   │   │
│   │   ├── services/
│   │   │
│   │   ├── __init__.py
│   │   └── main.py
│   │
│   ├── tests/
│   │   └── test_milestone2_agents.py
│   │
│   ├── uploads/
│   │   ├── sample_historical_bug_dataset.csv
│   │   └── sample_historical_bug_dataset.json
│   │
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.css
│   │
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
│
├── data/
│   ├── README.md
│   └── sample_bug_reports.json
│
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
│
├── .gitignore
├── README.md
└── ...
```

---

## 8. Installation Instructions (Windows PowerShell)

### 8.1 Clone the Repository

```powershell
cd C:\Users\YourUsername\Desktop

git clone https://github.com/dhruthi13/intelligent-bug-diagnosis-platform.git

cd .\intelligent-bug-diagnosis-platform
```

### 8.2 Create and Activate a Python Virtual Environment

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

Then activate the environment again.

### 8.3 Install Backend Dependencies

From the project root:

```powershell
cd .\backend

python -m pip install --upgrade pip

python -m pip install -r requirements.txt
```

### 8.4 Install Frontend Dependencies

```powershell
cd ..\frontend

npm install
```

---

## 9. Running the Application

The backend and frontend must run in separate terminals.

### 9.1 Start the Backend

Open the first PowerShell terminal:

```powershell
cd "C:\Users\YourUsername\Desktop\intelligent-bug-diagnosis-platform"

.\.venv\Scripts\Activate.ps1

cd .\backend

python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URL:

http://127.0.0.1:8000

Swagger API documentation:

http://127.0.0.1:8000/docs

### 9.2 Start the Frontend

Open a second PowerShell terminal:

```powershell
cd "C:\Users\YourUsername\Desktop\intelligent-bug-diagnosis-platform\frontend"

npm run dev
```

Frontend URL:

http://127.0.0.1:5173

### 9.3 Application Workflow

1. Start the backend server.
2. Start the frontend development server.
3. Open the frontend in a browser.
4. Submit a bug report with its description and available technical details.
5. The backend validates and stores the bug report.
6. The Triage and Log Analysis agents process the available information.
7. View the structured analysis in Bug History.
8. Import historical bug datasets through the Knowledge Base.
9. Use Semantic Search to find similar historical defects.

---

## 10. Knowledge Base Dataset Import

The platform supports historical defect dataset ingestion using CSV and JSON files.

### 10.1 Supported Dataset Formats

- CSV
- JSON

The dataset should contain useful bug information, such as:

- Bug ID
- Summary or title
- Description
- Error message
- Stack trace
- Resolution, when available
- Project or component information

The actual field requirements depend on the dataset importer.

### 10.2 Import Using the API

The knowledge base import endpoint is:

```text
POST /api/knowledge-base/import
```

Example using a JSON dataset in PowerShell:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/api/knowledge-base/import" `
  -F "file=@C:\path\to\sample_bug_reports.json" `
  -F "file_format=json"
```

Replace the file path with the actual location of your dataset.

After importing, the system processes the records and indexes their embeddings in ChromaDB.

---

## 11. Semantic Search

The semantic search endpoint is:

```text
POST /api/knowledge-base/search
```

Example:

```powershell
$body = @{
    query = "The application crashes when tabs are closed under memory pressure"
    limit = 5
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/knowledge-base/search" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body
```

The system generates an embedding for the query and retrieves similar historical bug records from ChromaDB.

The returned results contain relevant historical bug information and similarity scores.

---

## 12. API Endpoints

The following endpoints are part of the current Milestone 2 API implementation:

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/bugs` | Submit a bug and trigger analysis |
| POST | `/api/bugs/upload` | Upload a bug report and trigger analysis |
| GET | `/api/bugs` | Retrieve bug reports |
| GET | `/api/bugs/{bug_id}` | Retrieve an individual bug report |
| GET | `/api/bugs/{bug_id}/analysis` | Retrieve combined analysis results |
| POST | `/api/bugs/{bug_id}/analysis/retry` | Retry complete persisted analysis |
| POST | `/api/diagnosis/analyze` | Run the diagnosis analysis endpoint |
| POST | `/api/knowledge-base/import` | Import historical datasets |
| POST | `/api/knowledge-base/search` | Search similar historical defects |
| GET | `/api/system-info` | Retrieve system information |

For the complete request and response schemas, open the interactive Swagger documentation:

http://127.0.0.1:8000/docs

---

## 13. Validation and Testing

The project includes backend tests covering bug submission, validation, retrieval, M1/M2 agents, and the M3 diagnosis and remediation workflow.

### 13.1 Run Backend Tests

From the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
```

### 13.2 Build the Frontend

```powershell
cd .\frontend

npm run build
```

### 13.3 Milestone 3 Validation Results

The recorded test results after implementing Milestone 3 are:

| Validation | Result |
|---|---:|
| Complete backend test suite | 30 passed |
| Milestone 3 focused tests | 10 passed |
| Frontend production build | Successful |

One existing Starlette deprecation warning was reported during backend testing.

### 13.4 Triage Agent Accuracy

The following measurements were recorded using five seeded historical records:

| Measurement | Accuracy |
|---|---:|
| Severity classification | 80% |
| Priority classification | 100% |
| Component identification | 100% |

One severity prediction was incorrect:

- Bug ID: MOZ-1012
- Predicted severity: Medium
- Expected severity: Low

These results are based on the small seeded dataset and should not be interpreted as general production accuracy.

### 13.5 Log Analysis Validation

Log Analysis Agent testing covers:

- Python stack traces.
- Java stack traces.
- Database errors.
- Authentication errors.
- Generic and malformed logs.
- Missing or empty log information.

An aggregate log-analysis accuracy percentage is not reported because the seeded dataset does not contain complete verified labels for exception types, failure points, and code paths.

---

## 14. Current Limitations

- Triage accuracy measurements are based on a small seeded dataset.
- Log-analysis parsing is tested across multiple formats, but a fully labelled benchmark is not yet available.
- Classification and parsing results depend on the quality and completeness of submitted bug information.
- The historical knowledge base currently contains a limited demonstration dataset.
- Semantic retrieval identifies similar historical records; similarity alone does not establish the actual root cause of a bug.
- Root-cause and remediation outputs are deterministic, evidence-aware local reasoning; they are not verified fixes or a generative LLM diagnosis.
- Duplicate thresholds are configurable defaults and should be tuned as the indexed dataset grows.

---

## 15. Future Enhancements

- LLM-based diagnosis and explanation generation.
- Expanded historical datasets from public software repositories.
- Larger manually labelled datasets for more comprehensive accuracy evaluation.
- Enhanced bug analytics and reporting dashboards.
- Integration with external issue trackers and GitHub repositories.

---

## 16. Repository

**GitHub Repository:**

https://github.com/dhruthi13/intelligent-bug-diagnosis-platform

**Backend API Documentation:**

http://127.0.0.1:8000/docs

---

## 17. Project Status

| Milestone | Description | Status |
|---|---|---|
| Milestone 1 | Foundation and Bug Understanding | Completed |
| Milestone 2 | Bug Triage, Log Analysis and Agent Orchestration | Completed |
| Milestone 3 | Root Cause, Duplicate Detection, Remediation and Structured Findings | Completed |

**Project Title:** Intelligent Bug Diagnosis Platform with Fix Recommendation Assistance

**Programme:** Infosys Springboard Internship – Batch 5 (2026–27)
