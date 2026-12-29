# DevPilot AI — Autonomous Software Engineering Platform

A portfolio- and interview-grade, single-user AI software engineering platform that analyzes **MERN + Python/FastAPI + PostgreSQL + MySQL** GitHub repositories, detects bugs and security issues, runs **static + concolic (`<= 10` AST branches) + dynamic** tests inside isolated local Docker containers, and prepares Pull Requests behind **human-in-the-loop (HITL)** approval.


## Tech Stack

- **Frontend (Vercel):** React + Vite + JavaScript
- **Backend (Render, single instance):** Python + FastAPI + LangGraph + LangChain + MCP
- **Database (Neon, SSL):** PostgreSQL + `pgvector` (HNSW) + `tsvector` (GIN) + `AsyncPostgresSaver` + `AsyncPostgresStore` *(no Redis in v1 — `ADR-001`)*
- **LLM Gateway:** Free-tier Gemini (embeddings + optional fallback), Groq & NVIDIA (primary agents) with hierarchical rate limiting (`ADR-004`)
- **Local Execution Agent (Windows 11):** Outbound authenticated `wss://` client + Docker Desktop (`--network none`, non-root, read-only rootfs, zero host secrets — `ADR-002`)
- **Testing & Observability:** Static (`ruff`, `mypy`, `bandit`, `pip-audit`, `eslint`, `npm audit`, `semgrep`), Concolic (`CrossHair` capped at `<= 10` AST branches), Dynamic (`pytest`, `hypothesis`, `vitest`/`jest`, `playwright`), and LangSmith (`ADR-006`)

## Quick Setup (After Implementation)

### 1. Frontend (`frontend/`)
```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

### 2. Backend (`backend/`)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

> **Windows note (`psycopg` async):** On Windows, `uvicorn`'s default `ProactorEventLoop` is incompatible with `psycopg` async. Start the backend with `SelectorEventLoop`:
> ```powershell
> .\venv\Scripts\python.exe -c "import asyncio, uvicorn; s = uvicorn.Server(uvicorn.Config('app.main:app', host='127.0.0.1', port=8000)); asyncio.run(s.serve(), loop_factory=asyncio.SelectorEventLoop)"
> ```

### 3. Local Runner (`local-runner/`)
```powershell
cd local-runner
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m runner.main
```

## Security Notes
- Never commit `.env` files, API keys, OAuth secrets, or `RUNNER_AUTH_TOKEN`.
- Frontend `VITE_*` variables are public in the browser bundle—never put secrets there.
- DevPilot never pushes directly to `main`; all repository writes require HITL approval and open a PR on a new branch.
