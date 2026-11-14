# System Architecture

## Overview

The Intelligent Bug Diagnosis Platform is designed around a layered architecture that separates user experience, API services, data persistence, and retrieval intelligence.

## Main components

1. Bug Submission UI
   - React-based dashboard and forms for bug intake
   - text entry, file upload, and validation

2. Backend API Layer
   - FastAPI routes for bug submission and knowledge retrieval
   - REST endpoints for direct client communication

3. Bug Report Validation
   - field validation for required title, description, severity, and file constraints

4. Bug Report Processing
   - normalizes text, extracts logs and stack traces, and stores the bug in SQLite

5. Bug Report Database
   - SQLite stores submitted reports and metadata

6. Historical Defect Dataset Ingestion
   - loads CSV or JSON files into the system

7. Data Cleaning Module
   - handles missing values, duplicates, standardization, and invalid records

8. Chunking Module
   - splits long bug descriptions, logs, and resolutions into searchable chunks

9. Embedding Generation
   - uses Sentence Transformers to create semantic vectors

10. Vector Database
   - ChromaDB stores embeddings and metadata for fast similarity lookup

11. Semantic Retrieval
   - queries the vector database using the new bug description and returns similar historical issues

12. RAG Pipeline
   - combines retrieval context and bug data into a clean evidence layer

13. AI Agent Layer
   - future agents for triage, log analysis, root cause analysis, duplicate detection, and remediation

14. Agent Orchestrator
   - coordinates modular agent steps for future milestones

15. Diagnosis and Recommendation Output
   - presents likely similar defects, candidate causes, and remediation ideas

## Architectural principle

The design is intentionally modular. Milestone 1 implements the ingestion, storage, retrieval, and API foundations. Future milestones can add more advanced orchestration and agent reasoning without rewriting the data model.
