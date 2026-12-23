# Interview Preparation Guide — DevPilot AI

> **Implementation Status Notice (Read First — Accuracy Guarantee)**
>
> | Status Category | What Exists Today in This Repository |
> |---|---|
> | **Planned / Designed** | Full requirements (`prd.md`), architecture (`architecture.md`), UI/API/DB/LangGraph design (`design.md`), 6 mutually accepted ADRs (`decisions.md`, all scored `>= 9.2/10`), implementation plan (`phases.md`), and 6 architecture/flow diagrams (`docs/diagrams/`). |
> | **Config / Manifests Created** | `frontend/package.json`, `frontend/.env`, `backend/requirements.txt`, `backend/.env.example`, `local-runner/requirements.txt`, `local-runner/.env.example`, `.gitignore`. |
> | **Implemented** | **None yet.** No `frontend/src/`, `backend/app/`, `local-runner/runner/`, or `tests/` source files exist yet. |
> | **Tested / Verified / Measured** | **Not yet run.** Zero test coverage numbers, latency numbers, evaluation scores, or benchmark metrics exist at this stage. |
>
> In interviews, always speak honestly about what is **designed vs. built vs. tested**. Never claim a planned feature or unmeasured metric is already running in production.

---

## A. Project Overview

### A.1 30-Second Project Introduction
DevPilot AI is a single-user, portfolio-grade AI software engineering platform I am building to analyze GitHub repositories (**MERN + Python/FastAPI + PostgreSQL + MySQL**), spot bugs and security issues, run automated tests safely inside isolated local Docker containers, and open pull requests only after I explicitly approve the code changes. It combines a **React + Vite** dashboard, a **FastAPI + LangGraph** backend, **Neon PostgreSQL with `pgvector`** for memory and hybrid code search, a **centralized free-tier LLM Gateway**, and an **outbound-authenticated Windows 11 Docker runner**.

### A.2 1-Minute Technical Explanation
DevPilot AI solves a coordination problem between cloud AI orchestration and safe local code execution. The frontend on **Vercel** talks to a single-instance **FastAPI** backend on **Render** over HTTPS REST and a WebSocket (`/ws/ui`) using HTTP-only cookie authentication limited to my allowlisted GitHub user ID. Inside FastAPI, a single **LangGraph `StateGraph`** coordinates six conceptual roles—Manager, Codebase, Bug Detection, Code Review, a bounded **Testing subgraph** (`max_iters = 3`), and conditional Documentation—backed by **Neon PostgreSQL** for five separated layers: app tables, `AsyncPostgresSaver` checkpoints, trimmed conversation state, `AsyncPostgresStore` long-term memory, and AST-aware hybrid RAG (`pgvector` HNSW + `tsvector` GIN + exact symbol lookup merged with Reciprocal Rank Fusion). Every LLM and embedding call goes through a **centralized hierarchical LLM Gateway** that enforces strict capability matching, account + per-model rate limits, daily quota persistence in Neon, and fallback-first cooldowns across free-tier **Groq, NVIDIA, and Gemini** APIs. Because Render cannot reach my laptop directly, a **Local Execution Agent** opens an outbound authenticated `wss://` connection, claims durable jobs from Neon using `FOR UPDATE SKIP LOCKED`, and runs allowlisted tools (static scanners, `CrossHair` concolic testing capped at `<= 10` AST branches, and `pytest`/`hypothesis`/`vitest`) inside `--network none`, non-root, read-only Docker containers. Finally, the graph pauses at a mandatory **human-in-the-loop `interrupt()`** before any branch/commit/PR write via write-gated GitHub MCP.

### A.3 Detailed Project Explanation
When analyzing an unfamiliar repository, engineers normally bounce between an IDE, linters, security scanners, test runners, and GitHub PR reviews. DevPilot AI brings those steps into one auditable workflow with a strict **honesty contract**: every report clearly separates:
1. **Verified failures** (red) — actually reproduced by a failing dynamic test or a `CrossHair` counterexample.
2. **Static findings** (amber) — matched by deterministic rules (`ruff`, `mypy`, `bandit`, `pip-audit`, `eslint`, `npm audit`, `semgrep`), which can occasionally be false positives.
3. **LLM hypotheses** (blue) — AI suggestions that have not yet been reproduced by code execution.

The system is intentionally scoped for **one allowlisted owner** (not public multi-tenant SaaS) because running untrusted strangers' code on a personal Windows laptop would be a serious security risk. Every major design choice is recorded as an Architecture Decision Record (`ADR-001` through `ADR-006`) in [decisions.md](./decisions.md).

### A.4 Problem Being Solved
- **Tool fragmentation:** Static analysis, dynamic tests, symbolic edge-case checks, code review, and PR drafting live in separate tools.
- **Unreliable AI suggestions:** Pure LLM code reviews hallucinate bugs and mix confident guesses with real defects.
- **Unsafe AI execution:** Letting an LLM run arbitrary shell commands or push directly to `main` risks host compromise and broken branches.
- **Cloud-to-local gap:** Free cloud hosts (like Render) cannot directly connect to a local Docker Desktop daemon behind home NAT/Wi-Fi.
- **Free-tier API fragility:** Free LLM tiers share tight account-level RPM/TPM and daily RPD/TPD limits that cause `429` storms if agents call providers directly.

### A.5 Key Features (All Currently *Planned*)
1. Single-user allowlisted GitHub OAuth login (`HttpOnly; Secure; SameSite=Lax` cookie).
2. Incremental, AST-aware repository indexing (`tree-sitter`) with `content_hash` deduplication to protect free-tier embedding quotas.
3. Hybrid code search (exact SQL symbol/path lookup + `pgvector` HNSW + `tsvector` GIN merged via RRF).
4. Single LangGraph `StateGraph` with parallel Bug Detection & Code Review fan-out and a bounded Testing subgraph (`max_iters = 3`).
5. Centralized hierarchical LLM Gateway for Groq, NVIDIA, and Gemini free tiers (no hardcoded model names in agents).
6. Hybrid Neon-backed job queue + outbound authenticated WebSocket (`wss://`) to a Windows 11 Docker sandbox.
7. Three-tier testing: Static + Concolic (`CrossHair` gated by `<= 10` AST branches) + Dynamic (`pytest`, `hypothesis`, `vitest`/`jest`).
8. Mandatory HITL `interrupt()` approval gate before any branch creation, commit, or PR via write-gated GitHub MCP.
9. LangSmith tracing and evaluation hooks for RAG, agent routing, and deterministic test outcomes.

### A.6 Major Engineering Challenges
- **Bridging Render to local Docker safely** across Wi-Fi drops, laptop sleep, and Render restarts without exposing inbound ports.
- **Preventing duplicate job execution** when a network hiccup happens between claiming a job and returning its result.
- **Preventing path explosion** in `CrossHair` concolic testing so symbolic execution doesn't hang forever on complex functions.
- **Staying within free-tier LLM quotas** without stalling live runs for 7+ minutes waiting on retries.
- **Keeping LangGraph checkpoints lean** so multi-megabyte raw Docker logs don't bloat Neon PostgreSQL storage.
- **Enforcing write safety structurally** (in database/server code, not just hoping the LLM obeys a prompt).

---

## B. Architecture Explanation

### B.1 Visual Diagrams Directory (`docs/diagrams/`)

All editable Mermaid sources (`.mmd`) and rendered SVG images (`.svg`) reflect the accepted architecture (`ADR-001` – `ADR-006`) and are clearly labeled as **Planned Architecture**:

| Diagram | Editable Source | Rendered Visual | What It Explains |
|---|---|---|---|
| **High-Level System Architecture** | [system-architecture.mmd](./docs/diagrams/system-architecture.mmd) | [system-architecture.svg](./docs/diagrams/system-architecture.svg) | Deployment boundaries (Vercel, Render, Neon, Windows 11), trust boundaries, sync vs. async protocols, external APIs |
| **Hybrid AST-Aware RAG Pipeline** | [rag-pipeline.mmd](./docs/diagrams/rag-pipeline.mmd) | [rag-pipeline.svg](./docs/diagrams/rag-pipeline.svg) | Incremental indexing (`tree-sitter`, `content_hash`, Gemini embeddings) + exact-first hybrid RRF retrieval |
| **LangGraph Orchestration** | [langgraph-orchestration.mmd](./docs/diagrams/langgraph-orchestration.mmd) | [langgraph-orchestration.svg](./docs/diagrams/langgraph-orchestration.svg) | Single `StateGraph`, parallel fan-out, Testing subgraph (`max_iters = 3`, 10-branch gate), HITL `interrupt()` |
| **Centralized LLM Gateway** | [llm-gateway-flow.mmd](./docs/diagrams/llm-gateway-flow.mmd) | [llm-gateway-flow.svg](./docs/diagrams/llm-gateway-flow.svg) | Capability filtering, Neon daily RPD/TPD, 2-level token buckets, fallback-first `429` cooldowns |
| **Runner Job Queue & Docker Lifecycle** | [runner-job-lifecycle.mmd](./docs/diagrams/runner-job-lifecycle.mmd) | [runner-job-lifecycle.svg](./docs/diagrams/runner-job-lifecycle.svg) | `execution_jobs`, `FOR UPDATE SKIP LOCKED`, `60s` lease, `15s` heartbeat, log streaming, idempotent results |
| **Auth, Security & HITL Gate** | [auth-and-security-flow.mmd](./docs/diagrams/auth-and-security-flow.mmd) | [auth-and-security-flow.svg](./docs/diagrams/auth-and-security-flow.svg) | Allowlisted GitHub OAuth cookie, `RUNNER_AUTH_TOKEN` (`hmac.compare_digest`), server-side PR approval guard |

![DevPilot AI High-Level System Architecture](./docs/diagrams/system-architecture.svg)

### B.2 Overall Architecture & Component Responsibilities

| Component | Deployment | Core Responsibility | Status |
|---|---|---|---|
| **Frontend SPA** | Vercel | Stateless React 18 + Vite 6 (JS) dashboard. Renders login, repos, live runs, finding taxonomy tabs, and diff approval UI. Holds **zero secrets**. | Planned (`package.json` ready) |
| **FastAPI Backend** | Render (1 instance) | REST API, GitHub OAuth, cookie verification, in-memory WebSocket hub (`/ws/ui`, `/ws/runner`), job claim/result endpoints. | Planned (`requirements.txt` ready) |
| **LangGraph Orchestrator** | Inside FastAPI | Runs 1 main `StateGraph` + 1 `Testing Agent` subgraph (`max_iters = 3`), parallel fan-out, and HITL `interrupt()`. | Planned |
| **Centralized LLM Gateway** | Inside FastAPI | Single entry point for every LLM/embedding call. Enforces capability checks, 2-level RPM/TPM caps, Neon daily RPD/TPD, fallback-first cooldowns. | Planned |
| **Hybrid RAG Service** | Inside FastAPI | `tree-sitter` AST chunking, `content_hash` deduplication, exact SQL lookup + `pgvector` HNSW + `tsvector` GIN merged via RRF. | Planned |
| **GitHub MCP Adapter** | Inside FastAPI | Split boundary: **read-only** tools for repos/files/SHAs; **write-gated** tools for branch/commit/PR only after DB-verified approval. | Planned |
| **Neon PostgreSQL** | Managed Cloud (SSL) | Single durable source of truth (5 layers): app tables, `AsyncPostgresSaver`, trimmed conversation state, `AsyncPostgresStore`, `code_chunks`. | Planned |
| **Local Execution Agent** | Windows 11 Laptop | Outbound `wss://` daemon, `15s` heartbeat, `realpath` check, AST branch counter (`<= 10`), allowlisted Docker launcher, cleanup. | Planned (`requirements.txt` ready) |
| **Docker Desktop Sandbox** | Windows 11 Laptop | Isolated execution with pinned images (`Dockerfile.python`, `Dockerfile.js`), `--network none`, non-root `1000:1000`, read-only rootfs, no Docker socket. | Planned |
| **LangSmith** | External Cloud | Backend-only tracing and evaluation datasets (RAG relevance, agent routing, deterministic test outcomes). Zero secrets logged. | Planned |

### B.3 Communication Protocols & Data Flow
- **Browser → Frontend:** HTTPS (static SPA).
- **Frontend → Backend (Synchronous):** HTTPS REST with `HttpOnly; Secure; SameSite=Lax` signed cookie (`devpilot_session`).
- **Frontend ↔ Backend (Asynchronous):** `WSS /ws/ui` streaming `runner.status`, `run.node_update`, `job.log`, `run.approval_required`, and `run.completed`.
- **Backend ↔ Neon PostgreSQL (SSL):** `psycopg` connection pool for SQL CRUD, `SELECT ... FOR UPDATE SKIP LOCKED`, `AsyncPostgresSaver`, `AsyncPostgresStore`, `pgvector` HNSW, and `tsvector` GIN.
- **Local Runner → Backend (Outbound Asynchronous + Sync Claim):** Runner opens `WSS /ws/runner` (authenticated with `RUNNER_AUTH_TOKEN`, never inbound from Render). Wakeup pings arrive via WS; atomic claims (`POST /api/runner/jobs/claim`) and idempotent results (`POST /api/runner/jobs/{job_id}/result` or WS `job.result`) hit the database cleanly.
- **Backend → External APIs:** HTTPS calls to GitHub API/OAuth, Groq, NVIDIA, Gemini, and async redacted traces to LangSmith.

### B.4 Design Patterns Used
- **Gateway Pattern (`LLM Gateway`):** Centralizes cross-cutting concerns (rate limits, quotas, retries, fallbacks, logging) so agents stay simple and never import provider SDKs.
- **Adapter / Split-Capability Pattern (`GitHub MCP`):** Separates read-only and write-gated tool surfaces behind server-side authorization checks.
- **Transactional Outbox / Hybrid Queue + Wakeup:** Durable database table (`execution_jobs`) provides reliability, while WebSocket pings provide low latency.
- **Lease-Based Ownership & Idempotency:** Prevents stuck jobs on crash (`60s` lease renewed every `15s`) and duplicate writes on retry (`idempotency_key` + terminal-state guard).
- **Fan-Out / Fan-In Orchestration:** Bug Detection and Code Review share the exact same retrieved code context and static scan results in parallel.
- **Defense-in-Depth:** Multiple independent security layers (allowlisted OAuth, constant-time runner token check, `realpath` check, Docker isolation, DB-checked HITL approval).

---

## C. Technology Deep Dive

*(All versions below come directly from the repo manifests or planned docs; none are running yet.)*

### C.1 React 18 + Vite 6 + JavaScript (`frontend/package.json`)
- **What it is:** A component-based UI library (`react ^18.3.1`, `react-router-dom ^7.1.1`, `lucide-react ^0.469.0`) bundled by Vite (`^6.0.7`).
- **Why selected:** Fast local dev builds, simple deployment on Vercel, zero SSR complexity needed for a single-user authenticated dashboard.
- **How it works:** Builds into static HTML/JS/CSS served by Vercel; communicates with FastAPI via HTTPS REST and `WSS /ws/ui`. Uses React Context (`AuthContext`, `RunnerStatusContext`) instead of Redux/Zustand.
- **Where used:** `frontend/src/pages/` (`LoginPage`, `DashboardPage`, `ReposPage`, `NewRunPage`, `RunDetailPage`, `ReviewReportPage`, `ApprovalPage`).
- **Alternatives considered:** Next.js (rejected: SSR adds unnecessary complexity for a private single-user dashboard with a separate Python backend); Redux/Zustand (rejected: overkill for two small contexts).
- **Advantages / Disadvantages:** Very light bundle and simple mental model; trade-off is no built-in server actions or automatic TypeScript type safety (using JS in v1).
- **Limitations:** Any `VITE_*` env var is public in the browser bundle—never put API keys or secrets there.

### C.2 FastAPI + Uvicorn + Pydantic (`backend/requirements.txt`)
- **What it is:** High-performance async Python web framework (`fastapi >=0.115.0`, `uvicorn[standard] >=0.32.0`, `pydantic >=2.9.0`).
- **Why selected:** Native `asyncio` fits WebSockets, streaming logs, and concurrent LLM calls; pairs seamlessly with Python's AI ecosystem (LangGraph, `tree-sitter`, `psycopg`).
- **How it works:** Runs as a single Uvicorn worker on Render, exposing typed REST routes and `/ws/ui` + `/ws/runner` WebSocket endpoints validated by Pydantic models.
- **Alternatives considered:** Django (heavier than needed, less native async ergonomics for streaming WS/LangGraph); Node/Express (awkward for LangGraph/CrossHair/tree-sitter Python ecosystem).
- **Advantages / Disadvantages:** Clean automatic validation and async I/O; trade-off is single-instance in-memory WS map means horizontal scaling would later require Redis Pub/Sub (`ADR-001`).

### C.3 Neon PostgreSQL + `pgvector` + `tsvector` (`backend/requirements.txt`)
- **What it is:** Serverless managed PostgreSQL (SSL required) with the `pgvector` extension (`>=0.3.5`) and built-in full-text search (`tsvector`).
- **Why selected:** Replaces both Redis (`ADR-001`) and a separate vector DB (`ADR-003`) in v1, keeping all 5 data layers inside one ACID-compliant database.
- **How it works:** Uses `psycopg[binary,pool] >=3.2.0` with `sslmode=require`. Stores relational app tables, LangGraph checkpoints, long-term memory, and `code_chunks` with an HNSW cosine index + generated GIN full-text index.
- **Alternatives considered:** Pinecone / Qdrant / Chroma (extra vendor, extra credentials, harder metadata joins); Redis (deferred in `ADR-001`).
- **Advantages / Disadvantages:** Single backup, atomic SQL joins with vector/FTS filtering, zero extra infra; trade-off is Neon free-tier storage/compute limits require checkpoint pruning and chunk exclusions.

### C.4 LangGraph + `langgraph-checkpoint-postgres` (`backend/requirements.txt`)
- **What it is:** Graph-based stateful orchestration library (`langgraph >=0.2.60`) with PostgreSQL checkpoint persistence (`>=2.0.9`).
- **Why selected:** Gives deterministic routing, parallel fan-out, bounded retry loops, crash recovery, and native `interrupt()` / `Command(resume=...)` for human-in-the-loop approval.
- **How it works:** One main `StateGraph` passes a lean `DevPilotState` TypedDict between nodes, using `operator.add` reducers so parallel branches (`bug_detection_node` and `code_review_node`) don't overwrite each other.
- **Alternatives considered:** 6 separate graphs (too much handoff overhead); pure ReAct supervisor loop (less predictable, risks burning free-tier RPM/TPM).
- **Advantages / Disadvantages:** Predictable control flow and durable pause/resume across Render restarts; trade-off is state schemas must be kept small (no raw logs in checkpoints).

### C.5 `tree-sitter` (Python, JS, TS) (`backend/requirements.txt`)
- **What it is:** Incremental parser generator that turns source code into an Abstract Syntax Tree (AST).
- **Why selected:** Naive fixed-size text chunking splits functions and classes in half; AST-aware chunking preserves complete symbols (`function`, `class`, `route`, `schema`) and extracts metadata (`symbol_name`, `imports`, `start_line..end_line`).
- **Alternatives considered:** Fixed-size character/line splitting (kept only as fallback for unparseable/unsupported files); regex parsing (fragile on nested syntax).
- **Limitations:** Requires language grammar packages for each supported language.

### C.6 Multi-Provider Free-Tier LLMs: Groq, NVIDIA, Gemini
- **What it is:** `langchain-groq`, `langchain-nvidia-ai-endpoints`, and `langchain-google-genai`, all accessed strictly through the centralized **LLM Gateway** (`ADR-004`).
- **Why selected:** Free-tier friendly with single API key per provider: Gemini handles embeddings (+ optional chat fallback), while Groq (~30 RPM account cap) and NVIDIA (~40 RPM account cap, 3 models soft-capped at ~13–15 RPM each) power primary agent calls.
- **Alternatives considered:** Direct SDK calls inside each agent (causes 429 storms and duplicates retry logic); multiple accounts per provider (rejected for ToS compliance).
- **Limitations:** Free-tier quotas change over time and must stay env-configurable; if all daily quotas hit 0, tasks must fail clearly until reset.

### C.7 Local Runner + Docker Desktop (`local-runner/requirements.txt`)
- **What it is:** Python daemon (`websockets >=13.1`, `docker >=7.1.0`, `httpx >=0.27.0`) running on Windows 11 with Docker Desktop.
- **Why selected:** Executes untrusted target-repo code safely inside isolated containers (`--network none`, non-root `1000:1000`, `--read-only` rootfs, `--cap-drop ALL`, no Docker socket) without opening inbound ports on the home network.
- **Limitations:** Laptop must be awake and online with Docker Desktop running; otherwise UI shows `Runner Offline` or `Docker Unhealthy`.

### C.8 Three-Tier Testing Tools & LangSmith
- **Static:** `ruff`, `mypy`, `bandit`, `pip-audit`, `eslint`, `npm audit`, `semgrep`, secret scan, Dockerfile checks.
- **Concolic (Python only):** `CrossHair` (Z3-backed symbolic/concolic explorer) gated by a deterministic AST branch counter (`<= 10` branches).
- **Dynamic:** `pytest`, `hypothesis` (Python); `vitest`/`jest` (JS/MERN with mocked/in-memory DBs in v1).
- **Observability:** `langsmith >=0.2.0` traces node latencies, `provider`, `model`, tokens, `retry_count`, `fallback_reason`, and errors (redacted, zero secrets).

---

## D. Implementation Deep Dive *(Planned Design — Code Not Written Yet)*

### D.1 Planned Monorepo Layout
From [architecture.md](./architecture.md):
- `frontend/src/` → `api/`, `components/`, `pages/`, `context/`
- `backend/app/` → `main.py`, `core/`, `db/`, `gateway/`, `rag/`, `mcp/`, `agents/`, `graph/`, `ws/`, `api/`
- `local-runner/runner/` → `main.py`, `executor.py`, `branch_counter.py`, `sandbox.py`
- `local-runner/docker/` → `Dockerfile.python`, `Dockerfile.js`
- `tests/` → cross-layer unit, API, E2E, and runner tests

### D.2 Core Algorithms & Mechanisms (Planned)

#### 1. Hybrid Retrieval with Reciprocal Rank Fusion (RRF) (`ADR-003`)
![DevPilot AI Hybrid AST-Aware RAG Pipeline](./docs/diagrams/rag-pipeline.svg)

Instead of picking just keyword search *or* just vector search, DevPilot combines three signals filtered by `repo_id` (and `commit_sha`):
1. **Exact SQL lookup:** Matches `symbol_name` or `file_path` directly (highest precision when a function or filename is known).
2. **`pgvector` HNSW cosine search:** Finds conceptually similar code even when variable names differ.
3. **PostgreSQL `tsvector` GIN full-text search:** Matches exact error strings, SQL keywords, and identifiers.

**Reciprocal Rank Fusion (RRF)** combines ranked lists without needing fragile score normalization across different scales (cosine similarity vs. `ts_rank`). In plain English, every retriever awards each result `1 / (k + rank)` (commonly `k = 60`), and we sum those points so chunks that rank well in *multiple* lists rise to the top.

#### 2. Atomic Job Claiming with `FOR UPDATE SKIP LOCKED` (`ADR-002`)
![DevPilot AI Runner Job Queue & Docker Lifecycle](./docs/diagrams/runner-job-lifecycle.svg)

When the Local Runner calls `POST /api/runner/jobs/claim`, PostgreSQL locks a single claimable row (`status = 'pending'` or expired `lease_expires_at`) using `SELECT ... FOR UPDATE SKIP LOCKED`.
- **Why this matters:** Even if two requests arrive at the exact same millisecond (say after a reconnect), the second query skips the locked row instead of grabbing the same job twice or blocking forever.
- **Lease renewal:** Every `15s`, the runner sends `runner.heartbeat` with `active_job_ids`; the backend pushes `lease_expires_at` out to `NOW() + 60s`.

#### 3. Deterministic 10-Branch AST Gate for Concolic Testing (`ADR-006`)
Symbolic execution (`CrossHair`) explores possible execution paths through a function using a constraint solver (Z3). Each `if`/`elif`/branch roughly doubles the number of paths — 10 branches can already represent up to $2^{10} = 1,024$ paths!
- Before invoking `CrossHair` inside Docker, `branch_counter.py` walks the Python AST deterministically:
  - **`<= 10 branches`:** Eligible for `CrossHair` with strict `--per_condition_timeout` and `--per_path_timeout`.
  - **`> 10 branches`:** Automatically skipped, logged under `execution_limitations` as `exceeds_branch_cap (N > 10)`, and falls back to `Hypothesis` + `pytest`.

#### 4. Centralized Hierarchical LLM Gateway (`ADR-004`)
![DevPilot AI Centralized Hierarchical LLM Gateway](./docs/diagrams/llm-gateway-flow.svg)

Error classification drives three distinct paths:
- **`429` transient RPM/TPM/CPM:** Put `(provider, model)` in cooldown (`Retry-After` or `30s → 60s → 120s → 240s` + jitter) and **fall back first** to another healthy model with the required capabilities. Sleep only if *every* candidate is cooling.
- **`429` daily RPD/TPD exhausted:** Persist `exhausted_until` in Neon `quota_usage` so Render restarts don't forget it; **never retry** that model today—switch immediately.
- **`401` / `400` / schema validation error:** Fail fast with a structured redacted error; never retry.

### D.3 Key Schema Excerpt (Planned — from [design.md](./design.md))
```python
class DevPilotState(TypedDict):
    run_id: str
    repo_id: str
    commit_sha: str
    user_request: str
    include_docs: bool
    run_concolic: bool
    task_plan: list[dict]
    retrieved_chunk_ids: list[str]       # IDs only, NOT megabytes of raw code!
    retrieved_context_summary: str
    findings: Annotated[list[Finding], operator.add]  # Safe for parallel fan-out
    test_summary: dict
    concolic_summary: dict               # Includes skipped_branch_cap (> 10 branches)
    proposed_patch_diff: str
    doc_patch_diff: str
    execution_limitations: Annotated[list[str], operator.add]
    remaining_risks: Annotated[list[str], operator.add]
    approval_status: Literal["not_needed", "pending", "approved", "rejected"]
    pr_url: str | None
    errors: Annotated[list[dict], operator.add]
```
Notice `Annotated[list[...], operator.add]`: because `bug_detection_node` and `code_review_node` run **in parallel**, using `operator.add` merges both lists instead of letting whichever node finishes last overwrite the other node's findings.

### D.4 LangGraph Orchestration Flow (Planned)
![DevPilot AI LangGraph Multi-Agent Orchestration](./docs/diagrams/langgraph-orchestration.svg)

---

## E. Interview Questions (Derived from Accepted Architecture)

> Note: Since implementation hasn't started yet, frame answers honestly as *"In my DevPilot AI architecture (`ADR-00X`), I designed..."* until the code is built and tested.

### E.1 Beginner Questions

#### Q1. Why did you choose *not* to use Redis in v1?
- **What the interviewer is testing:** Practical judgment, avoiding over-engineering (YAGNI), understanding trade-offs.
- **Concise interview-ready answer:** Since v1 is a single-user app running on a single FastAPI instance on Render, Neon PostgreSQL plus in-process `asyncio` handles rate limiting, job queues, embedding caches, and checkpoints cleanly without adding another hosted dependency.
- **Detailed technical explanation:** Redis was originally considered for 8 things (LLM/embedding cache, rate limiting, agent coordination, task state, WS map, locks, job queue, sessions). In `ADR-001`, we mapped every single one to what we already have: `content_hash` in Postgres for embeddings, `asyncio` token buckets + Neon `quota_usage` for rate limits, `FOR UPDATE SKIP LOCKED` for queues/locks, signed HTTP-only cookies for sessions, and an in-memory map for WebSockets. We kept rate-limiting and caching behind clean Python interfaces so Redis can be plugged in later if we scale to 2+ backend workers.
- **Possible follow-up:** When *would* you add Redis?
- **Follow-up answer:** The moment I run 2 or more FastAPI worker instances behind a load balancer—because an in-memory WebSocket connection map and in-memory RPM token bucket can no longer share state across separate server processes.

#### Q2. Why does the Local Runner connect *to* Render instead of Render calling your laptop?
- **What the interviewer is testing:** Basic networking (NAT, firewalls, outbound vs. inbound connections).
- **Concise interview-ready answer:** My Windows 11 laptop sits behind a home router/NAT and firewall, so a cloud server on Render cannot directly reach Docker Desktop on it. Having the runner initiate an outbound `wss://` connection solves that without opening dangerous inbound ports.
- **Detailed technical explanation:** Outbound WebSockets work just like normal HTTPS traffic from the router's point of view—your laptop dials out to Render's public URL and authenticates with a dedicated `RUNNER_AUTH_TOKEN`. Render then sends wakeup pings down that open tunnel, and the runner can disconnect and reconnect gracefully whenever Wi-Fi blinks.
- **Possible follow-up:** How does Render know if your laptop goes to sleep?
- **Follow-up answer:** The runner sends a `runner.heartbeat` every `15s` containing `docker_healthy` and `active_job_ids`. If Render hears nothing for `45s`, it marks the runner `Offline` in the UI so jobs don't silently hang.

#### Q3. What is the difference between a Verified Failure, a Static Finding, and an LLM Hypothesis?
- **What the interviewer is testing:** Engineering honesty, understanding reliability of AI vs. deterministic tools.
- **Concise interview-ready answer:** A **Verified failure** was actually reproduced by a failing test or `CrossHair` counterexample; a **Static finding** matched a deterministic linter/security rule (which can still have false positives); and an **LLM hypothesis** is an unverified AI suggestion.
- **Detailed technical explanation:** LLMs are great at spotting patterns but can hallucinate bugs. By separating findings into three color-coded buckets (red/amber/blue) with explicit evidence, rule IDs, and `execution_limitations`, a developer knows immediately which issues are proven and which ones still need human verification.
- **Possible follow-up:** Can a passing test suite prove there are no bugs?
- **Follow-up answer:** No. Every report explicitly documents coverage, skipped functions (such as `> 10` AST branches), and remaining risks—passing tests only prove the tested cases passed.

### E.2 Intermediate Questions

#### Q4. Why use a hybrid Neon job queue + WebSocket instead of pure WebSocket push?
- **What the interviewer is testing:** Reliability, crash recovery, delivery guarantees.
- **Concise interview-ready answer:** Pure WebSockets are fast but fragile—if Wi-Fi drops or Render restarts, in-flight messages vanish. Persisting every job in Neon (`execution_jobs`) gives durability and idempotency, while the WebSocket provides instant wakeup pings and live log streaming.
- **Detailed technical explanation:** Every job starts as a `pending` row in Neon with a unique `idempotency_key`. Render sends a lightweight `job.available` ping over WS if the runner is online. The runner then atomically claims the job over REST using `SELECT ... FOR UPDATE SKIP LOCKED` with a `60s` lease renewed by `15s` heartbeats. If the WS drops mid-job, the runner reconnects with exponential backoff (`2s → 30s` + jitter) and sends `runner.sync`, and final `job.result` writes are idempotent.
- **Possible follow-up:** What happens if the runner finishes a job, sends `job.result`, the network drops before the ACK, and it retries sending `job.result`?
- **Follow-up answer:** The backend checks the job's `idempotency_key` and terminal-state guard (`completed`/`failed`/`cancelled`), so the duplicate submission is safely ignored without overwriting state or triggering a second run.

#### Q5. Why combine `pgvector`, `tsvector`, and exact SQL lookup in RAG instead of using only vector search?
- **What the interviewer is testing:** Practical RAG engineering, understanding semantic vs. lexical search on source code.
- **Concise interview-ready answer:** Vector search understands concepts ("where is auth checked?") but often misses exact identifiers like function names, error codes, or file paths. Combining exact SQL lookup, `tsvector` full-text search, and `pgvector` HNSW via Reciprocal Rank Fusion (RRF) handles both conceptual and exact code queries accurately.
- **Detailed technical explanation:** All three signals live in the same `code_chunks` table in Neon, filtered by `repo_id` and `commit_sha`. Before embedding, `tree-sitter` splits code along AST boundaries (functions, classes, routes, schemas) instead of chopping code mid-function, and `content_hash` deduplication ensures unchanged files never waste Gemini embedding quota on re-indexing.
- **Possible follow-up:** Why not use a dedicated vector database like Pinecone or Qdrant?
- **Follow-up answer:** At single-user portfolio scale (hundreds of files per repo), a separate vector DB adds another vendor, extra credentials, network hops, and metadata sync bugs. Keeping vectors inside PostgreSQL lets us join and filter atomically in SQL.

#### Q6. How do you handle `429` rate limits across free-tier LLM providers without stalling a run?
- **What the interviewer is testing:** Rate limiting, resilience, API quota architecture.
- **Concise interview-ready answer:** Instead of sleeping for minutes on the first rate-limited model, the centralized LLM Gateway uses **fallback-first cooldowns**: it puts that model on cooldown and immediately routes the request to another healthy, capability-matched model.
- **Detailed technical explanation:** Every agent calls `gateway.invoke(tier, required_capabilities, messages, schema)`—zero hardcoded model names. A two-level `asyncio` token bucket enforces both the account cap (e.g., Groq ~30 RPM, NVIDIA ~40 RPM) and per-model soft caps (~13–15 RPM each). Daily RPD/TPD exhaustion is persisted in Neon's `quota_usage` table so Render restarts don't reset daily tracking. We only sleep through backoff (`30s → 60s → 120s → 240s` + jitter) if *every* capability-matched candidate is cooling down, and we never silently downgrade a model that lacks required features like `tool_calling` or `structured_output`.
- **Possible follow-up:** What happens if a provider returns `401 Unauthorized` or `400 Bad Request`?
- **Follow-up answer:** Those are non-retryable errors. The gateway fails fast immediately without retrying or wasting time, logs redacted metadata (never the API key), and surfaces a clear error.

### E.3 Advanced Questions

#### Q7. Why cap `CrossHair` concolic testing at 10 AST branches per function?
- **What the interviewer is testing:** Understanding symbolic execution limits (path explosion) and pragmatic fallbacks.
- **Concise interview-ready answer:** Symbolic execution faces exponential **path explosion**—each branching condition can roughly double the search space, so a function with 20 branches could explore over a million paths and hang inside Docker. Counting AST branches deterministically and capping at `<= 10` protects execution time while falling back to `Hypothesis` + `pytest` for complex functions.
- **Detailed technical explanation:** Before dispatching `python_concolic`, `branch_counter.py` parses the target Python function's AST (no LLM involved, 100% deterministic). Functions with `<= 10` branches run `CrossHair` with strict `--per_condition_timeout` and `--per_path_timeout`. Functions with `> 10` branches are skipped, explicitly recorded under `execution_limitations` as `exceeds_branch_cap (N > 10)`, and tested dynamically with property-based `Hypothesis` tests instead. We also do not attempt concolic testing on JS/React, live DBs, or nondeterministic LLM outputs.
- **Possible follow-up:** Why not just increase the Docker timeout instead of capping branches?
- **Follow-up answer:** Because exponential growth defeats linear timeout increases—going from 10 to 25 branches can multiply paths by over $30,000\times$. A deterministic AST cap keeps runtime predictable and gives the user actionable feedback (suggesting refactoring complex functions).

#### Q8. How do you guarantee the AI can *never* push to GitHub without your approval?
- **What the interviewer is testing:** AI safety, security boundaries, defense-in-depth vs. prompt injection.
- **Concise interview-ready answer:** I never rely on prompt instructions alone. The LangGraph pauses at `human_approval` via `interrupt()`, and the write-gated GitHub MCP tools independently verify in PostgreSQL that `approvals.status == 'approved'` before creating a branch, committing, or opening a PR—and never push directly to `main`.
- **Detailed technical explanation:** Even if a prompt injection inside a target repo tricked an LLM into trying to call a write tool early, the tool's server-side Python code checks the persisted `approvals` row tied to that `run_id` and owner. Read-only GitHub MCP tools and write-gated tools are kept structurally separate. Docker execution doesn't need pre-approval because it runs isolated (`--network none`, non-root, read-only rootfs, zero host secrets).
- **Possible follow-up:** What happens if Render restarts while the graph is waiting for your approval?
- **Follow-up answer:** Because `AsyncPostgresSaver` persists the checkpoint keyed by `thread_id` in Neon, the paused workflow survives restarts. When I later click **Approve**, the backend calls `Command(resume=...)` on that exact `thread_id` and picks up right where it left off.

#### Q9. Why use 1 LangGraph `StateGraph` with parallel fan-out instead of 6 separate agent graphs?
- **What the interviewer is testing:** Multi-agent architecture, token efficiency, state consistency.
- **Concise interview-ready answer:** Six separate graphs create unnecessary LLM handoffs, duplicate code retrieval, burn free-tier tokens faster, and complicate checkpoint recovery. One `StateGraph` lets Bug Detection and Code Review fan out in parallel over shared context, while isolating iterative retries inside a single bounded Testing subgraph (`max_iters = 3`).
- **Detailed technical explanation:** To prevent race conditions where two parallel nodes overwrite each other's outputs in state, list fields like `findings`, `execution_limitations`, `remaining_risks`, and `errors` use `Annotated[list[...], operator.add]` reducers. We also enforce a global `recursion_limit` alongside `max_iters = 3` in the Testing subgraph so no loop can run forever.
- **Possible follow-up:** Why not put full Docker logs inside `DevPilotState`?
- **Follow-up answer:** Checkpoints are serialized to Neon on every graph step. Storing multi-megabyte raw logs inside `DevPilotState` would bloat storage and slow down every transition. Logs stream directly over `/ws/ui` and stay outside graph state—only compact summaries, IDs, and diffs live in the checkpoint.

---

## F. Architectural Decisions and Trade-offs

All 6 ADRs are documented in full in [decisions.md](./decisions.md).

| ADR | Decision | Score | Key Alternatives Rejected | Main Trade-off | Reconsider When... |
|---|---|---|---|---|---|
| **ADR-001** | Defer Redis in v1; use Neon Postgres + in-process `asyncio` | `9.3/10` | Managed Redis (Upstash / Render Redis) | In-memory RPM buckets & WS map reset on Render restart | Scaling to `2+` Render backend workers or multi-user traffic |
| **ADR-002** | Hybrid Neon job queue + outbound `wss://` + allowlisted Docker sandbox | `9.4/10` | Pure WS push; raw shell commands; HTTP polling only | More state logic (leases/heartbeats); laptop sleep pauses runs | Multi-user SaaS (would require ephemeral cloud sandboxes) |
| **ADR-003** | Unified Neon Postgres (5 layers) + hybrid AST `pgvector` RAG + RRF | `9.2/10` | Separate vector DB (Pinecone/Qdrant/Chroma); fixed-size chunking | Free-tier storage/compute limits require pruning & exclusions | Multi-million-chunk scale exceeding Neon RAM/storage |
| **ADR-004** | Centralized hierarchical LLM Gateway (single key/provider, fallback-first) | `9.4/10` | Direct SDK calls per agent; retry-first sleeping; multi-account rotation | In-memory RPM resets on restart; total daily exhaustion halts runs | Moving to paid dedicated throughput or multi-worker Redis limiter |
| **ADR-005** | Single `StateGraph` + parallel fan-out + Testing subgraph (`max_iters=3`) + split MCP | `9.4/10` | 6 separate graphs; pure ReAct supervisor loop; MCP-wrapping internal DB | Needs careful TypedDict reducers for parallel state updates | Workflow grows beyond a single team's maintainability |
| **ADR-006** | 3-tier testing (Static, Concolic w/ 10-branch cap, Dynamic) + LangSmith | `9.5/10` | Unbounded `CrossHair`; dynamic-only; LLM-as-a-judge only | Concolic is Python-only; `>10` branches fall back to `Hypothesis` | Live DB sidecar containers added post-v1 |

---

## G. Security and Edge Cases

![DevPilot AI Authentication, Authorization & HITL Security](./docs/diagrams/auth-and-security-flow.svg)

### G.1 Security Mechanisms (Planned)
- **Authentication:** Single-user GitHub OAuth restricted to `ALLOWED_GITHUB_USER_ID`, signed CSRF `state` param, `HttpOnly; Secure; SameSite=Lax` cookie (`devpilot_session`). Separate `RUNNER_AUTH_TOKEN` checked via `hmac.compare_digest` (close code `4401` on failure).
- **Authorization:** Server-side `repo_id` ownership checks on every endpoint; write-gated GitHub MCP checks persisted `approvals.status == 'approved'` in Neon.
- **Docker Sandbox Hardening:** Pre-built pinned images, allowlisted exec arrays (never `bash -c`), `os.path.realpath` containment check, `--network none`, non-root `1000:1000`, `--read-only` rootfs + bounded `--tmpfs /tmp`, `--cap-drop ALL`, `--security-opt no-new-privileges`, no `--privileged`, no Docker socket mount, `--cpus 1.0`, `--memory 512m` (`1g` for JS), `--pids-limit 128`, `120s` timeout, zero host secrets injected, unconditional temp cleanup in `finally`.
- **Secret Hygiene:** Separate `.env` files per component; `VITE_*` contains only public URLs; redacted logs and LangSmith traces.

### G.2 Key Failure Scenarios & Recovery Strategies (from [architecture.md](./architecture.md))
- **Render restarts mid-run:** Runner reconnects (`2s → 30s` + jitter) and sends `runner.sync`; `AsyncPostgresSaver`, `execution_jobs`, and `quota_usage` survive in Neon.
- **Wi-Fi blinks during Docker test:** `60s` job lease outlives short drops; runner retries idempotent `job.result` on reconnect.
- **Laptop offline / Docker stopped:** `docker_healthy=false` or `45s` heartbeat timeout displays `Runner Offline` / `Docker Unhealthy`; jobs expire with `RUNNER_OFFLINE` after `max_attempts = 2`.
- **Malicious repo path traversal:** Rejected by `os.path.realpath` containment check before Docker launches.
- **User rejects HITL approval:** Zero writes to GitHub; `approvals` records `rejected` with timestamp.
- **Partial agent failure:** Structured `errors` reducer captures the failed subtask while `aggregate_report` still surfaces valid partial findings and limitations.

### G.3 Known Limitations (v1 Scope)
- **Single-user only:** Not designed for untrusted multi-tenant code execution.
- **Local hardware dependency:** Requires Windows 11 laptop awake with Docker Desktop running.
- **No live DB sidecars in v1:** JS/MERN/Python target unit tests use mocked/in-memory DBs (ephemeral Mongo/Postgres/MySQL containers are a post-v1 stretch goal).
- **Concolic scope:** `CrossHair` applies only to deterministic Python functions with `<= 10` AST branches.

---

## H. Testing and Performance

### H.1 Planned Testing Strategy (Zero Tests Run Yet)
| Layer | Planned Tools | What Will Be Tested | Current Status |
|---|---|---|---|
| **Static Analysis** | `ruff`, `mypy`, `bandit`, `pip-audit`, `eslint`, `npm audit`, `semgrep`, secret scan | Lint, types, security anti-patterns, dependency CVEs, SQLi/ORM rules | **Planned** |
| **Concolic Testing** | `CrossHair` (gated by `branch_counter.py` `<= 10`) | Counterexamples on deterministic Python functions | **Planned** |
| **Dynamic Target-Repo Tests** | `pytest`, `hypothesis`, `vitest`/`jest` | Unit/property-based tests inside isolated `--network none` Docker | **Planned** |
| **DevPilot Platform Tests** | `pytest`, `httpx`, `playwright`, Docker runner integration tests | Auth/allowlist, job leases, idempotency, gateway 429 fallback, HITL resume | **Planned** |
| **AI / RAG Evaluation** | LangSmith datasets | RAG relevance/precision/recall/citations; agent tool selection & recovery | **Planned** |

### H.2 Performance Considerations & Measurements
- **Actual measurements:** **None yet** (project is at the completed design stage; no benchmarks, latencies, or coverage percentages are claimed).
- **Design-level optimizations:**
  - `content_hash` deduplication avoids re-embedding unchanged files across commits.
  - Parallel fan-out (`bug_detection_node` + `code_review_node`) shares one RAG lookup and one static scan.
  - `pgvector` HNSW index avoids full-table cosine scans as repos grow.
  - Lean `DevPilotState` avoids serializing raw multi-megabyte Docker logs into Neon checkpoints.

---

## I. Resume and Project Presentation

> **Honesty Rule:** Only add the completed-verb bullet points below to a live resume *after* implementing, testing, and verifying the features. While still in design/in-progress state, clearly label the project as *In Development*.

### I.1 Resume-Ready Project Description (Post-Implementation Target)
**DevPilot AI — Autonomous Software Engineering Platform** | *React, Vite, FastAPI, LangGraph, Neon PostgreSQL (`pgvector`), Docker, MCP, LangSmith*
Single-user AI engineering platform that analyzes MERN and Python/FastAPI repositories, detects bugs and security vulnerabilities, executes static/concolic/dynamic tests inside isolated local Docker containers over an authenticated outbound WebSocket bridge, and opens pull requests behind human-in-the-loop approval.

### I.2 Strong Technical Bullet Points (Verify Before Using)
- Architected a **single LangGraph `StateGraph`** coordinating parallel Bug Detection and Code Review nodes over shared context with a bounded **Testing subgraph (`max_iters = 3`)** and durable **`AsyncPostgresSaver`** pause/resume before GitHub PR writes.
- Built a **hybrid AST-aware RAG pipeline** inside **Neon PostgreSQL** combining `tree-sitter` chunking, `content_hash` deduplication, exact SQL symbol lookup, `pgvector` HNSW, and `tsvector` GIN merged via **Reciprocal Rank Fusion (RRF)**—eliminating separate Redis and vector DB services (`ADR-001`, `ADR-003`).
- Designed a **centralized hierarchical LLM Gateway** managing free-tier **Groq, NVIDIA, and Gemini** quotas with two-level `asyncio` token buckets, Neon daily RPD/TPD persistence, strict capability checks, and **fallback-first `429` cooldowns**.
- Implemented a **hybrid Neon-backed job queue + outbound authenticated `wss://` runner** (`FOR UPDATE SKIP LOCKED`, `60s` leases, `15s` heartbeats, idempotent results) executing allowlisted tools inside hardened **`--network none`, non-root, read-only Docker containers**.
- Integrated a **three-tier testing strategy** (static scanners, `CrossHair` concolic testing gated by a **deterministic 10-branch AST cap** to prevent path explosion, and dynamic `pytest`/`hypothesis`/`vitest`), separating **Verified failures**, **Static findings**, and **LLM hypotheses**.

### I.3 Recommended Live-Demo Sequence (Once Implemented)
1. **Show `docs/diagrams/system-architecture.svg`** for 30 seconds so the interviewer sees the trust boundaries immediately.
2. **Sign in via GitHub OAuth** (mention single-user allowlist + HTTP-only cookie).
3. **Select a small Python/FastAPI repo** and show incremental indexing (`content_hash` reuse on unchanged files).
4. **Submit a bug/review/test task** and watch the live LangGraph timeline + Docker `job.log` stream over `/ws/ui`.
5. **Show the 3-bucket report:** Verified failure (red), Static finding (amber), LLM hypothesis (blue), plus a function skipped by the `> 10` AST branch cap.
6. **Show the HITL diff approval screen**, click Approve, and show the new branch + PR created (never pushing to `main`).
7. **Simulate one failure** (disconnect runner or trigger a `429` fallback) and show graceful recovery + LangSmith trace.

### I.4 Potential Interviewer Objections & Honest Responses
- **"Why not make it multi-tenant?"** → *"Running arbitrary untrusted code from strangers on my personal Windows laptop is unsafe. Keeping it single-user let me focus on deep architecture and security; multi-tenancy would require ephemeral cloud microVMs or isolated remote runners."*
- **"Why no Redis?"** → *"At one backend worker and one user, Redis adds credentials, network hops, and free-tier maintenance without solving a real bottleneck. I documented the exact trigger (`2+` workers) in `ADR-001` and kept clean Python interfaces so it can be swapped in later."*
- **"What about live database integration tests for target repos?"** → *"Out of scope for v1 to keep resource usage and cleanup simple on Windows 11. v1 uses mocked/in-memory DBs; ephemeral Mongo/Postgres/MySQL sidecar containers are a documented post-v1 stretch goal."*
- **"Isn't `interview.md` written before the code?"** → *"Yes—right now this document strictly reflects my accepted architecture (`ADR-001` – `ADR-006`) and marks every feature as Planned. As I implement each phase in `phases.md`, I will update it with real code snippets, tests, and measured results."*
