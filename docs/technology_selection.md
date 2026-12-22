# Technology and operating constraints

|Layer|Choice|Benefit and cost|
|---|---|---|
|Client|React 19, Vite 8, native fetch, Vitest and Testing Library|Reuses the workspace and a same-origin development proxy. Production needs its own proxy.|
|API|FastAPI, Pydantic 2, Starlette|Typed requests and generated [OpenAPI](http://127.0.0.1:8000/openapi.json). Some response dictionaries need application-level checks.|
|Persistence|SQLAlchemy 2, SQLite|Small deployment and atomic SQL transactions. Chroma writes require separate recovery.|
|Semantic search|sentence-transformers 3.2.1 and Chroma 0.5.23|Local CPU execution and reusable vectors. Generic embeddings confuse similar symptoms.|
|Agents|Python regex, counters, AST and explicit evidence rules|Traceable hypotheses with coverage limited to supported patterns.|
|Optional providers|HTTPX, Ollama and configured external providers|Separate corrective proposals with administrator control. Model availability and memory vary.|
|Verification|pytest, TestClient, restricted interpreter and Vitest|Repeatable isolated tests. They cannot establish behavior for arbitrary repositories.|

Dependency versions live in [requirements.txt](../backend/requirements.txt) and [package-lock.json](../frontend/package-lock.json). The captured run used Python 3.12, Node 22.21, CPU Ollama and an existing cached embedding model. The Python dependency file pins direct dependencies, not every transitive wheel.
