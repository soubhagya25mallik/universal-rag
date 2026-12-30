# Universal RAG

Local, project-independent question answering with cited sources.

**Stack:** LangGraph, LangChain, Hugging Face (embeddings and reranker, CPU), Ollama, PostgreSQL + pgvector, FastAPI.

**Features:** hybrid vector + keyword search, reranking, one automatic query retry, refusal when
unsupported, follow-up questions, incremental ingestion, multiple isolated projects, evals.

## Run (Windows PowerShell; needs Docker, Ollama, Python 3.11+, Node 20+)

    docker compose up -d
    ollama pull qwen3.5:4b
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m uvicorn app.main:app

Open http://localhost:8000. The first run downloads the Hugging Face models.

## Frontend (Angular)

The API must be running on http://localhost:8000.

    cd web
    npm install
    npm start

Open http://localhost:4200. The Angular dev server proxies `/projects` API calls to the FastAPI backend (`web/proxy.conf.json`).

Build:

    cd web
    npm run build

## New project

1. Copy `projects/default` to `projects/<name>` (letters, digits, `-`, `_`).
2. Write your overview in `project.yaml`.
3. Put files (pdf, docx, txt, md, html) in `docs/`, then run `.venv\Scripts\python ingest.py <name>`.
4. Add questions to `evals.jsonl`, then run `.venv\Scripts\python evaluate.py <name>`.

You can also create projects, edit overviews, upload/delete documents, and chat from the web UI.

## Limits

No login (keep it on localhost), no OCR for scanned files, no response streaming.
