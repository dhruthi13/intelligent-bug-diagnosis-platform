# Technology Selection

## 1. Frontend Technologies

- **React 19.3.1:** Component-based frontend development.
- **React DOM 19.3.1:** Rendering React components in the browser.
- **Vite 8.3.6:** Frontend development server and production build tooling.
- **@vitejs/plugin-react 6.1.2:** React integration with Vite.
- **CSS:** Custom styling and responsive dashboard design.
- **Oxlint 1.90.0:** Frontend code linting.

## 2. Backend Technologies

- **Python 3.12.6:** Primary backend programming language.
- **FastAPI 0.115.0:** REST API development.
- **Uvicorn 0.30.6:** ASGI server.
- **Pydantic 2.9.2:** Request validation and data modelling.
- **SQLAlchemy 2.0.36:** ORM-based database operations.
- **SQLite:** Lightweight relational database for local persistence.
- **python-multipart 0.0.9:** Multipart form data and file upload support.

## 3. AI and Semantic Search Technologies

- **Sentence Transformers 3.2.1:** Semantic embedding generation.
- **ChromaDB 0.5.23:** Vector storage, metadata management and similarity search.
- **Pandas 2.2.3:** Historical dataset processing and cleaning.
- **CSV and JSON:** Historical defect dataset ingestion formats.

## 4. Testing Technologies

- **Pytest 8.3.3:** Backend testing.
- **HTTPX 0.27.2:** HTTP client operations and API testing.

## 5. Technology Selection Justification

The selected technologies are lightweight, open-source and suitable for local development.

- React and Vite support component-based frontend development and efficient builds.
- FastAPI provides a lightweight framework for backend REST services.
- SQLite enables local relational data storage without requiring a separate database server.
- Sentence Transformers generates semantic representations of bug reports.
- ChromaDB provides vector storage and similarity-based retrieval.
- Pandas simplifies historical defect dataset processing.
- Pytest and HTTPX support backend testing and API validation.

## 6. Constraints and Scope

This milestone deliberately avoids requiring a paid external LLM API. The application is designed to run locally using open-source libraries and a small test dataset.

The current milestone focuses on bug submission, historical defect ingestion, data processing, embedding generation, vector indexing and semantic retrieval.

Advanced multi-agent orchestration, root-cause reasoning and automated remediation assistance are planned for subsequent milestones.