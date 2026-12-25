# Project Memory — DevPilot AI

## 1. Project Overview
- **Purpose:** Portfolio- and interview-grade autonomous software engineering platform (`DevPilot AI`) for **single-user** personal use (allowlisted GitHub account).
- **Core Capabilities:** Repository understanding (AST-aware RAG), bug detection, code/security review, static + concolic + dynamic test generation & execution in isolated local Docker containers, and human-approved PR creation.
- **Target Repos (v1 Core):** Full RAG, bug detection, code review, and static analysis for **MERN + Python/FastAPI + PostgreSQL + MySQL**; **CrossHair** concolic testing on deterministic Python modules; Docker unit test execution (Pytest/Hypothesis + Vitest/Jest). Live DB sidecar containers are a post-v1 stretch goal.
- **Tech Stack:** React + Vite (JS, Vercel), FastAPI (Python, Render), Neon PostgreSQL (SSL, `PostgresSaver`, `PostgresStore`), Local Docker Desktop (Windows 11) via outbound authenticated WebSocket, free-tier LLM Gateway (Gemini, NVIDIA, Groq), LangGraph + LangChain + MCP + LangSmith.

## 2. Current Progress
- **Current Stage:** Phase 6 (Hybrid GitHub Integration 6.1–6.2) & Phase 7 (Individual Agent Nodes 7.1) Complete — Ready for Phase 8 (LangGraph Orchestration & `/api/runs`).
- **Completed Phases:** Phase 0 (Requirements & Scope Lock); Architecture Discussions 1–6 (All 6 Core ADRs Accepted); Documentation Suite (`prd.md`, `architecture.md`, `design.md`, `decisions.md`, `phases.md`, `readme.md`); Implementation Phase 1 (Frontend 1.1–1.9 w/ `react-hot-toast` & Vitest suite); Implementation Phase 2 (Backend 2.1–2.2); Implementation Phase 3 (Database & Memory 3.1–3.2); Implementation Phase 4 (LLM Gateway); Implementation Phase 5 (RAG Chunker, Generation-Based Indexer & RRF Retriever); Implementation Phase 6.1 (`httpx` GitHub read client & repo endpoints); Implementation Phase 6.2 (`003_approval_hardening.sql`, `authz.py`, write-gated `github_write.py` MCP client w/ SHA-256 digest + expiry + atomic claim + `list_tools()`, closure-bound `tools/internal.py`); Implementation Phase 7.1 (hardened `agents/` schemas & nodes w/ token estimator, `<untrusted_repo_memory>`, server-assigned finding IDs, explicit patch status, and verified-failure downgrade guard).
- **Completed Discussions:** Discussion 1 — Redis (`9.3/10`); Discussion 2 — Local Docker Runner & WS (`9.4/10`); Discussion 3 — Neon Memory & Hybrid RAG (`9.2/10`); Discussion 4 — LLM Gateway (`9.4/10`); Discussion 5 — LangGraph & MCP (`9.4/10`); Discussion 6 — Three-Tier Testing w/ 10-Branch Concolic Cap (`9.5/10`).
- **Generated Artifacts:** `gemini.md`, `prd.md`, `architecture.md`, `design.md`, `decisions.md`, `phases.md` (all Phases 1–14 complete w/ copy-pasteable code), `readme.md`, `.gitignore`, `frontend/package.json`, `frontend/.env.example`, `backend/requirements.txt`, `backend/.env.example`, `local-runner/requirements.txt`, `local-runner/.env.example`.

## 3. Accepted Architectural Decisions
- **ADR-001 (Accepted, 9.3/10):** Defer Redis in v1; use Neon PostgreSQL + in-process `asyncio` coordination behind swappable interfaces. *(See `decisions.md`.)*
- **ADR-002 (Accepted, 9.4/10):** Hybrid Neon-backed job queue + outbound authenticated `wss://` WebSocket (`15s` heartbeat, `60s` lease, `idempotency_key`, exponential backoff) + allowlisted exec-array Docker sandbox (`--network none`, non-root, read-only rootfs, no Docker socket, no host secrets). *(See `decisions.md`.)*
- **ADR-003 (Accepted, 9.2/10):** Unified Neon PostgreSQL with 5 separated layers (app tables, `PostgresSaver`, trimmed conversation state, `PostgresStore`, and hybrid AST-aware `code_chunks` RAG using `pgvector` HNSW + `tsvector` GIN + exact symbol lookup merged via RRF, with `content_hash` incremental indexing). *(See `decisions.md`.)*
- **ADR-004 (Accepted, 9.4/10):** Centralized hierarchical LLM Gateway (Gemini embeddings, Groq + NVIDIA primary agents, optional Gemini chat fallback), single API key per provider, account + per-model token buckets, Neon daily RPD/TPD persistence, fallback-first cooldowns on 429, strict capability matching. *(See `decisions.md`.)*
- **ADR-005 (Accepted, 9.4/10):** Single LangGraph `StateGraph` (Manager routing, Codebase node, parallel Bug Detection & Code Review nodes, conditional Documentation node) + 1 `Testing Agent` subgraph (`max_iters = 3`). Mandatory HITL `interrupt()` only before branch/commit/PR writes. Hybrid GitHub boundary: direct `httpx` REST for bulk RAG indexing/repo listing + write-gated GitHub Remote MCP client (`mcp` SDK over Streamable HTTP) for branch/commit/PR writes, plus native Python tools for internal RAG/memory. *(See `decisions.md`.)*
- **ADR-006 (Accepted, 9.5/10):** Three-tier testing (Static, Concolic via CrossHair w/ **10-branch AST cap** to prevent path explosion, Dynamic w/ Pytest/Hypothesis/Vitest), strict finding taxonomy (`Verified failure` / `Static finding` / `LLM hypothesis`), and LangSmith tracing & eval. *(See `decisions.md`.)*

## 4. Frontend Design Progress
- Implemented all 9 subphases (1.1–1.9) in `frontend/` with `react-hot-toast` notifications, `AuthContext`, `RunnerStatusContext`, all 7 routes, and 6 Vitest unit/component tests (`npm run lint`, `npm run build`, `npm test` passing).

## 5. Backend Design Progress
- All 6 core ADRs, API/WS contracts, Neon SQL schema, and LangGraph state schemas documented in `architecture.md` and `design.md`.
- Implemented Phase 6.2 & Phase 7.1: `003_approval_hardening.sql` (applied to Neon), `app/core/authz.py`, `app/mcp/github_write.py` (canonical SHA-256 digest binding, user/repo ID ownership, expiry, TOCTOU-safe atomic claim, `session.list_tools()` check, `create_branch`/`push_files`/`create_pull_request` lifecycle), `app/tools/internal.py` (closure-bound `build_internal_tools` without LLM-supplied `user_id`/`repo_id`), and `app/agents/` (`schemas.py`, `manager.py`, `codebase.py`, `bug_detection.py`, `code_review.py`, `documentation.py`, `fix_generator.py`). Verified with `ruff`, `mypy`, `bandit`, and unit tests.

## 6. Unresolved Questions & Pending Discussions
- None blocking implementation.
- Governing instructions are now saved in `gemini.md` at the repo root (enforcing the full 10-section subphase format with complete copy-pasteable code for ALL phases in `phases.md`).
- Post-v1 stretch goals: ephemeral DB sidecar containers (Mongo/Postgres/MySQL) for live integration tests; read-only recruiter demo/replay mode.

## 7. Important Constraints
- Single-user allowlisted GitHub auth; never push directly to `main` (always branch + HITL approval + PR).
- Render cannot directly access local Docker Desktop; Local Runner must initiate outbound authenticated `wss://` WebSocket.
- Free-tier LLM APIs only (Gemini, NVIDIA, Groq) with strict retry/backoff (max 4 retries, >=30s initial delay, jitter, respect `Retry-After`).
- Strict Docker isolation: no privileged containers, no Docker socket mount, non-root, read-only rootfs where practical, CPU/RAM/timeout caps, restricted network, no arbitrary host execution.
- Concolic testing capped at `<= 10` AST branches per function.

## 8. Next Steps
1. Start **Phase 8: LangGraph Orchestration (`ADR-005`)** — wire the main `StateGraph`, `Testing Agent` subgraph, and `/api/runs` + `/api/runs/{run_id}/approve` endpoints using the hardened approval lifecycle helpers in `app/mcp/github_write.py`.
