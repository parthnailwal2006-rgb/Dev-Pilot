# Project Memory — DevPilot AI

## 1. Project Overview
- **Purpose:** Portfolio- and interview-grade autonomous software engineering platform (`DevPilot AI`) for **single-user** personal use (allowlisted GitHub account).
- **Core Capabilities:** Repository understanding (AST-aware RAG), bug detection, code/security review, static + concolic + dynamic test generation & execution in isolated local Docker containers, and human-approved PR creation.
- **Target Repos (v1 Core):** Full RAG, bug detection, code review, and static analysis for **MERN + Python/FastAPI + PostgreSQL + MySQL**; **CrossHair** concolic testing on deterministic Python modules; Docker unit test execution (Pytest/Hypothesis + Vitest/Jest). Live DB sidecar containers are a post-v1 stretch goal.
- **Tech Stack:** React + Vite (JS, Vercel), FastAPI (Python, Render), Neon PostgreSQL (SSL, `PostgresSaver`, `PostgresStore`), Local Docker Desktop (Windows 11) via outbound authenticated WebSocket, free-tier LLM Gateway (Gemini, NVIDIA, Groq), LangGraph + LangChain + MCP + LangSmith.

## 2. Current Progress
- **Current Stage:** Phases 1–10 Complete (including Full-Codebase Adversarial Audits & Review Hardening) — Ready for Phase 11 (LangSmith Observability & Evaluation).
- **Completed Phases:** Phase 0 (Requirements & Scope Lock); Architecture Discussions 1–6 (All 6 Core ADRs Accepted); Documentation Suite (`prd.md`, `architecture.md`, `design.md`, `decisions.md`, `phases.md`, `readme.md`); Implementation Phase 1 (Frontend 1.1–1.9 w/ `react-hot-toast` & Vitest suite); Implementation Phase 2 (Backend 2.1–2.2); Implementation Phase 3 (Database & Memory 3.1–3.2); Implementation Phase 4 (LLM Gateway w/ client caching & bounded retry budget); Implementation Phase 5 (RAG Chunker, Generation-Based Indexer & RRF Retriever); Implementation Phase 6.1 (`httpx` GitHub read client & repo endpoints); Implementation Phase 6.2 (`003_approval_hardening.sql`, `authz.py`, write-gated `github_write.py` MCP client w/ SHA-256 digest + expiry + atomic claim + `list_tools()`, closure-bound `tools/internal.py`); Implementation Phase 7.1 (hardened `agents/` schemas & nodes); Implementation Phase 8 (LangGraph `StateGraph`, `Testing Agent` subgraph, event-driven polling, 2-step HITL, unified-diff `patch_applier.py`, orphaned-run reconciler); Implementation Phase 9 (Hardened local Docker runner w/ allowlisted `JOB_CONFIG`, explicit container lifecycle, offline Semgrep rules, `SandboxWorkspace`, production-strict `pinned_images.json`); Implementation Phase 10 (Resilient WSS runner w/ monotonic `fencing_token`, SQLite outbox, `runner.sync` reconciliation, CSWSH Origin checks, bounded `job.log` relay, parallelized workspace materialization); Security/Performance Hardening (HTTP security headers, CSRF Origin/Referer middleware, sliding-window rate limiter, `result_json` 1 MiB cap, configurable DB pool, concurrent WS `broadcast_ui`).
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
- Implemented Phases 6.2–10 + Security/Reliability/Performance Hardening: `003_approval_hardening.sql`, `app/core/authz.py`, `app/core/rate_limit.py`, `app/mcp/github_write.py`, `app/mcp/patch_applier.py`, `app/tools/internal.py`, `app/agents/*`, `app/graph/*`, `app/api/runs.py` (streamed updates, orphaned-run reconciler, simplified terminal transitions, snapshot-error fail-closed), `app/api/runner.py` (lease fencing, `runner.sync`, `result_json` 1 MiB cap, `db_owner` type guard, `Semaphore(8)` parallel workspace materialization), `app/ws/hub.py` (concurrent `broadcast_ui`), `app/gateway/gateway.py` (client caching & bounded retry budget), `app/db/pool.py` (configurable pool sizing), `app/db/langgraph_memory.py` (`pickle_fallback=False`), `app/main.py` (security headers, CSRF Origin/Referer check, rate limiting), and `local-runner/` (allowlisted `JOB_CONFIG`, explicit container lifecycle, SQLite outbox, production-strict `pinned_images.json`).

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
1. Start **Phase 11: LangSmith Observability & Evaluation** — wire tracing metadata, evaluation datasets, and regression checks before Phase 12+ hardening/deployment.
