# Graph Report - DevPilot  (2026-12-22)

## Corpus Check
- 59 files · ~69,481 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 9 file(s) not represented in the graph (top: .mmd 6, (none) 1, .css 1)

## Summary
- 888 nodes · 1251 edges · 74 communities (50 shown, 24 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 50 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Frontend Pages & API Client
- Backend Auth & OAuth
- Backend Config, Logging & Errors
- Frontend Packages & Tooling
- 5. Docker Run (Allowlisted exec array, --network none, RO, 120s)
- Backend & Frontend Dependencies
- ADRs, Agents & Backend Design
- High-Level System Architecture
- generate_tests (pytest/hypothesis or vitest/jest)
- AST Chunking & Hybrid RAG
- Local Docker Runner & Testing
- WebSocket Bridge & Session ADRs
- GitHub OAuth Login Flow
- HITL Approval & PR Gate
- Core Documentation & Contracts
- Neon Pool & Memory Checkpointing
- Runner WebSocket Auth Channel
- Design & Planning Docs
- test_db.py
- Backend Dev & Test Tools
- Phase 10 WebSockets
- Phase 1.1 Login Page
- Phase 1 Frontend Overview
- Phase 2 Backend Overview
- Phase 3 Database & Memory
- Phase 4 LLM Gateway
- Phase 5 Repository RAG
- Phase 6 MCP Integrations
- Phase 7 Agent Nodes
- Phase 8 LangGraph & Runs
- Phase 9 Local Docker Runner
- phases.md
- Phase 2.1: FastAPI Scaffold, Config Validation, Logging & Error Envelope
- Phase 6.1: GitHub MCP (Read-Only) & Repo Endpoints
- Phase 3.1: Neon Connection Pool & SQL Migrations
- Phase 4.1: Env-Driven Model Registry & Hierarchical Rate Limiter
- Phase 5.1: File Filtering & `tree-sitter` AST Chunker
- Phase 7.1: Manager, Codebase, Bug Detection, Code Review, Testing & Documentation Nodes
- Phase 14.1: Production Deployment (Neon + Render + Vercel + GitHub OAuth + Local Runner)
- Phase 9.1: Deterministic AST Branch Counter, Sandbox & Allowlisted Docker Executor
- Phase 8: LangGraph Orchestration (`ADR-005`)
- Phase 1.9: WebSocket Status and Execution Logs
- Phase 12.1: Tracing Configuration & Baseline RAG/Agent Evaluation Script
- Phase 1.7: Results and Code Review Interface
- Phase 1.8: Human Approval Interface
- Phase 1.3: GitHub Repository Connection
- langgraph_memory.py
- pool.py
- get_checkpointer
- Phase 1.5: Task Submission Interface
- Phase 1.6: Agent Execution Progress
- Phase 1.2: Dashboard
- Phase 1.4: Repository Selection
- How to do it
- Phase 1.1: Login/Logout Page
- Centralized LLM Gateway (Token Buckets & Fallback)
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- migrate.py
- analyze_failures (Classify & Retry if iter < 3)
- Provider API Call (Gemini, Groq, NVIDIA)
- How to do it
- Local Execution Agent (Python, Windows 11)
- acquire_thread_lock
- AST Branch Counter (<= 10 branches gate)

## God Nodes (most connected - your core abstractions)
1. `apiRequest()` - 21 edges
2. `Layout()` - 18 edges
3. `react-router-dom` - 14 edges
4. `react` - 13 edges
5. `react-hot-toast` - 13 edges
6. `AppError` - 12 edges
7. `App()` - 12 edges
8. `github_callback()` - 11 edges
9. `Settings` - 11 edges
10. `init_pool()` - 11 edges

## Surprising Connections (you probably didn't know these)
- `Completion checklist` --references--> `RepoCard()`  [INFERRED]
  backend/phases.md → frontend/src/components/RepoCard.jsx
- `Goal` --references--> `RepoCard()`  [INFERRED]
  backend/phases.md → frontend/src/components/RepoCard.jsx
- `Goal` --references--> `RepoSelector()`  [INFERRED]
  backend/phases.md → frontend/src/components/RepoSelector.jsx
- `Step 3: Wire `RunnerStatusProvider` into `frontend/src/App.jsx`` --references--> `RunnerStatusProvider()`  [INFERRED]
  backend/phases.md → frontend/src/context/RunnerStatusContext.jsx
- `Step 4: Update `frontend/src/components/Layout.jsx`` --references--> `useRunnerStatus()`  [INFERRED]
  backend/phases.md → frontend/src/context/RunnerStatusContext.jsx

## Import Cycles
- None detected.

## Communities (74 total, 24 thin omitted)

### Community 0 - "Frontend Pages & API Client"
Cohesion: 0.06
Nodes (66): Completion checklist, Explanation, Explanation, Explanation, Files to create/update, Files to create/update, Files to create/update, Goal (+58 more)

### Community 1 - "Backend Auth & OAuth"
Cohesion: 0.06
Nodes (20): auth_logout(), auth_me(), github_callback(), github_login(), AppError, register_exception_handlers(), cookie_kwargs(), decrypt_token() (+12 more)

### Community 2 - "Backend Config, Logging & Errors"
Cohesion: 0.09
Nodes (13): Settings, configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, _base_env_kwargs(), test_config_enforces_production_secret_lengths(), test_config_rejects_bad_database_scheme() (+5 more)

### Community 3 - "Frontend Packages & Tooling"
Cohesion: 0.08
Nodes (34): devDependencies, eslint@^9.17.0, @eslint/js@^9.39.5, eslint-plugin-react-hooks@^7.1.1, eslint-plugin-react-refresh@^0.5.8, globals@^17.15.0, jsdom@^31.3.0, @testing-library/jest-dom@^8.0.0 (+26 more)

### Community 4 - "5. Docker Run (Allowlisted exec array, --network none, RO, 120s)"
Cohesion: 0.22
Nodes (9): 3. Atomic Claim (POST /runner/jobs/claim FOR UPDATE SKIP LOCKED), 5. Docker Run (Allowlisted exec array, --network none, RO, 120s), Heartbeat Loop (Every 15s, renews 60s Neon lease), Idempotent Result Write (job.result guarded by idempotency_key), Live Log Streaming (WSS job.log -> UI /ws/ui), 1. Persist Job (execution_jobs row, idempotency_key), 4. Pre-Flight (realpath check + AST branch counter), Reconnect & Cancel (runner.sync, job.cancel, RUNNER_OFFLINE) (+1 more)

### Community 5 - "Backend & Frontend Dependencies"
Cohesion: 0.06
Nodes (28): FastAPI + Uvicorn + Pydantic Dependencies, LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith, psycopg + pgvector Dependencies, tree-sitter AST Parser Dependencies, Frontend HTML Entrypoint (index.html), /src/main.jsx Entry Script, Atomic Job Claiming (FOR UPDATE SKIP LOCKED), Deterministic 10-Branch AST Gate for CrossHair (+20 more)

### Community 6 - "ADRs, Agents & Backend Design"
Cohesion: 0.08
Nodes (27): AppError & Exception Handlers (errors.py), Bug Detection Agent (bug_detection_node), Code Review Agent (code_review_node), Codebase Agent (codebase_node), DevPilotState (state.py), Documentation Agent (documentation_node), LLM Gateway invoke_chat & embed_texts (gateway.py), GitHub Read-Only MCP & /api/repos (github_read.py, repos.py) (+19 more)

### Community 7 - "High-Level System Architecture"
Cohesion: 0.11
Nodes (28): Backend FastAPI Server (Render Single Instance), Isolated Docker Desktop Sandbox (--network none), Frontend React Vite SPA (Vercel), GitHub MCP (Read-Only and Write-Gated), DevPilot AI High-Level Architecture, Hybrid RAG Service (Exact SQL + pgvector + tsvector RRF), LangGraph Multi-Agent StateGraph & Testing Subgraph, Centralized Hierarchical LLM Gateway (+20 more)

### Community 8 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 9 - "AST Chunking & Hybrid RAG"
Cohesion: 0.18
Nodes (14): content_hash (SHA check in Neon), Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), File Filtering (Skip binaries, node_modules, lockfiles), Gemini Embed (Via LLM Gateway), GitHub MCP (Read-only Adapter), Graph State (retrieved_chunk_ids + summary), Metadata Extract (symbol_name/type, imports, file_path) (+6 more)

### Community 10 - "Local Docker Runner & Testing"
Cohesion: 0.22
Nodes (7): AST Branch Counter (branch_counter.py, cap=10), Allowlisted Docker Executor (executor.py & Dockerfiles), Honest Finding Taxonomy (verified_failure / static_finding / llm_hypothesis), Phase 11: Three-Tier Testing Framework, Phase 13: Security & Hardening (Static Analysis Self-Audit), Phase 1.7: Results and Code Review Interface (ReviewReportPage & FindingCard), SandboxWorkspace (sandbox.py)

### Community 11 - "WebSocket Bridge & Session ADRs"
Cohesion: 0.29
Nodes (6): ConnectionHub (backend/app/ws/hub.py), Local Runner Outbound WSS Client (local-runner/runner/main.py), Phase 14: Integration & Production Deployment, Phase 2.2: GitHub OAuth & Single-User Allowlist Session Auth, Runner API & WebSockets (backend/app/api/runner.py), security.py (Fernet, itsdangerous, verify_runner_bearer)

### Community 12 - "GitHub OAuth Login Flow"
Cohesion: 0.40
Nodes (5): Allowlist Gate (ALLOWED_GITHUB_USER_ID), GitHub Callback (Verify CSRF & Exchange Token), Owner Clicks Login (GET /api/auth/login), Persist & Encrypt Token in Neon PostgreSQL, Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)

### Community 13 - "HITL Approval & PR Gate"
Cohesion: 0.40
Nodes (5): API Updates DB (POST /runs/:id/approval), GitHub PR (New Branch Only, Never Main), Graph Pauses (LangGraph interrupt & Neon Checkpoint), MCP Double-Check (Write-Gated Tool Verifies DB Approval), Owner Reviews Diff (ApprovalPage UI)

### Community 14 - "Core Documentation & Contracts"
Cohesion: 0.40
Nodes (5): DevPilot AI Platform, docs/diagrams/system-architecture.svg, architecture.md, decisions.md, Three-Bucket Finding Honesty Contract

### Community 15 - "Neon Pool & Memory Checkpointing"
Cohesion: 0.50
Nodes (3): Phase 1.3: GitHub Repository Connection (ReposPage & RepoCard), Phase 3.1: Neon Connection Pool & SQL Migrations, Phase 3.2: AsyncPostgresSaver & AsyncPostgresStore

### Community 16 - "Runner WebSocket Auth Channel"
Cohesion: 0.67
Nodes (3): Constant-Time Verify (hmac.compare_digest), Trusted Job Channel (runner.sync, heartbeat, job.log, job.result), Windows 11 Runner (WSS /ws/runner Bearer RUNNER_AUTH_TOKEN)

### Community 17 - "Design & Planning Docs"
Cohesion: 0.67
Nodes (3): decisions.md, design.md, DevPilot AI Implementation Plan (phases.md)

### Community 21 - "test_db.py"
Cohesion: 0.14
Nodes (4): _reset_pool_state(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes()

### Community 41 - "phases.md"
Cohesion: 0.05
Nodes (42): Completion checklist, Completion checklist, Completion checklist, Edge cases, Edge cases, Edge cases, Expected result, Expected result (+34 more)

### Community 42 - "Phase 2.1: FastAPI Scaffold, Config Validation, Logging & Error Envelope"
Cohesion: 0.06
Nodes (34): lifespan(), Completion checklist, Completion checklist, Edge cases, Edge cases, Expected result, Expected result, Explanation (+26 more)

### Community 43 - "Phase 6.1: GitHub MCP (Read-Only) & Repo Endpoints"
Cohesion: 0.07
Nodes (27): Completion checklist, Completion checklist, Edge cases, Edge cases, Expected result, Expected result, Explanation, Explanation (+19 more)

### Community 44 - "Phase 3.1: Neon Connection Pool & SQL Migrations"
Cohesion: 0.08
Nodes (26): Completion checklist, Completion checklist, Edge cases, Edge cases, Expected result, Expected result, Explanation, Explanation (+18 more)

### Community 45 - "Phase 4.1: Env-Driven Model Registry & Hierarchical Rate Limiter"
Cohesion: 0.08
Nodes (25): Completion checklist, Completion checklist, Edge cases, Edge cases, Expected result, Expected result, Explanation, Explanation (+17 more)

### Community 46 - "Phase 5.1: File Filtering & `tree-sitter` AST Chunker"
Cohesion: 0.08
Nodes (25): Completion checklist, Completion checklist, Edge cases, Edge cases, Expected result, Expected result, Explanation, Explanation (+17 more)

### Community 47 - "Phase 7.1: Manager, Codebase, Bug Detection, Code Review, Testing & Documentation Nodes"
Cohesion: 0.11
Nodes (18): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+10 more)

### Community 48 - "Phase 14.1: Production Deployment (Neon + Render + Vercel + GitHub OAuth + Local Runner)"
Cohesion: 0.12
Nodes (17): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+9 more)

### Community 49 - "Phase 9.1: Deterministic AST Branch Counter, Sandbox & Allowlisted Docker Executor"
Cohesion: 0.12
Nodes (16): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+8 more)

### Community 50 - "Phase 8: LangGraph Orchestration (`ADR-005`)"
Cohesion: 0.13
Nodes (15): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+7 more)

### Community 51 - "Phase 1.9: WebSocket Status and Execution Logs"
Cohesion: 0.14
Nodes (14): Completion checklist, Edge cases, Expected result, Explanation, Goal, How to do it, Libraries to install, Phase 1.9: WebSocket Status and Execution Logs (+6 more)

### Community 52 - "Phase 12.1: Tracing Configuration & Baseline RAG/Agent Evaluation Script"
Cohesion: 0.14
Nodes (14): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+6 more)

### Community 53 - "Phase 1.7: Results and Code Review Interface"
Cohesion: 0.15
Nodes (13): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+5 more)

### Community 54 - "Phase 1.8: Human Approval Interface"
Cohesion: 0.15
Nodes (13): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+5 more)

### Community 55 - "Phase 1.3: GitHub Repository Connection"
Cohesion: 0.15
Nodes (13): Completion checklist, Edge cases, Expected result, Files to create/update, Goal, How to do it, Libraries to install, Phase 1.3: GitHub Repository Connection (+5 more)

### Community 57 - "pool.py"
Cohesion: 0.25
Nodes (4): check_db_health(), get_pool(), init_pool(), _safe_close()

### Community 58 - "get_checkpointer"
Cohesion: 0.20
Nodes (5): get_checkpointer(), get_store(), setup_langgraph_tables(), close_pool(), test_langgraph_checkpointer_and_store_share_app_pool()

### Community 59 - "Phase 1.5: Task Submission Interface"
Cohesion: 0.18
Nodes (11): Completion checklist, Edge cases, Expected result, Explanation, Files to create/update, Goal, How to do it, Libraries to install (+3 more)

### Community 60 - "Phase 1.6: Agent Execution Progress"
Cohesion: 0.18
Nodes (11): Completion checklist, Edge cases, Expected result, Goal, How to do it, Libraries to install, Phase 1.6: Agent Execution Progress, Prerequisites (+3 more)

### Community 61 - "Phase 1.2: Dashboard"
Cohesion: 0.20
Nodes (11): Edge cases, Edge cases, Expected result, Explanation, Files to create/update, Libraries to install, Phase 1.2: Dashboard, Phase 1: Frontend (React + Vite + JavaScript  Vercel) (+3 more)

### Community 62 - "Phase 1.4: Repository Selection"
Cohesion: 0.20
Nodes (10): Completion checklist, Edge cases, Expected result, Files to create/update, Goal, How to do it, Libraries to install, Phase 1.4: Repository Selection (+2 more)

### Community 63 - "How to do it"
Cohesion: 0.20
Nodes (10): How to do it, Step 1: Copy `.env.example` to `.env`, Step 2: Create `frontend/vite.config.js`, Step 3: Create `frontend/index.html`, Step 4: Create `frontend/src/styles/app.css`, Step 5: Create `frontend/src/api/httpClient.js`, Step 6: Create `frontend/src/context/AuthContext.jsx`, Step 7: Create `frontend/src/components/ProtectedRoute.jsx` (+2 more)

### Community 64 - "Phase 1.1: Login/Logout Page"
Cohesion: 0.25
Nodes (8): Completion checklist, Expected result, Explanation, Goal, Libraries to install, Phase 1.1: Login/Logout Page, Prerequisites, Testing

### Community 65 - "Centralized LLM Gateway (Token Buckets & Fallback)"
Cohesion: 0.25
Nodes (8): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback)

### Community 66 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.29
Nodes (8): Query Input (From codebase_node or user prompt), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF), LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL), Neon App Tables (users, repos, runs, execution_jobs, approvals, quota_usage, runner_state), code_chunks (pgvector HNSW + tsvector GIN)

### Community 68 - "analyze_failures (Classify & Retry if iter < 3)"
Cohesion: 0.40
Nodes (6): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), create_branch_and_pr (Write-Gated GitHub MCP), documentation_node (Conditional), END (PR URL or Report only), human_approval (LangGraph interrupt & PostgresSaver)

### Community 69 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.47
Nodes (6): 429 Daily (RPD/TPD exhausted_until in Neon), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA), 200 OK Success (Update quota_usage & LangSmith Trace), 429 Transient (RPM/TPM Cooldown & Fallback-First), Two-Level asyncio Token Bucket (Account + Per-Model RPM)

### Community 70 - "How to do it"
Cohesion: 0.40
Nodes (5): How to do it, Step 1: Create `frontend/src/components/RunnerStatusBadge.jsx`, Step 2: Create `frontend/src/components/Layout.jsx`, Step 3: Create `frontend/src/pages/DashboardPage.jsx`, Step 4: Register `/` in `frontend/src/App.jsx`

### Community 71 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 72 - "acquire_thread_lock"
Cohesion: 0.50
Nodes (3): acquire_thread_lock(), test_acquire_thread_lock_serializes_same_thread(), worker()

### Community 73 - "AST Branch Counter (<= 10 branches gate)"
Cohesion: 0.67
Nodes (4): AST Branch Counter (<= 10 branches gate), dispatch_docker_job (Isolated --network none), python_concolic (CrossHair in Docker), Skip CrossHair (Log exceeds_branch_cap)

## Knowledge Gaps
- **76 isolated node(s):** `SandboxWorkspace (sandbox.py)`, `Phase 13: Security & Hardening (Static Analysis Self-Audit)`, `Phase 1.7: Results and Code Review Interface (ReviewReportPage & FindingCard)`, `ConnectionHub (backend/app/ws/hub.py)`, `Local Runner Outbound WSS Client (local-runner/runner/main.py)` (+71 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 486 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **24 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Phase 1: Frontend (React + Vite + JavaScript  Vercel)` connect `Phase 1.2: Dashboard` to `Phase 1.1: Login/Logout Page`, `phases.md`, `Phase 1.9: WebSocket Status and Execution Logs`, `Phase 1.7: Results and Code Review Interface`, `Phase 1.8: Human Approval Interface`, `Phase 1.3: GitHub Repository Connection`, `Phase 1.5: Task Submission Interface`, `Phase 1.6: Agent Execution Progress`, `Phase 1.4: Repository Selection`?**
  _High betweenness centrality (0.302) - this node is a cross-community bridge._
- **What connects `SandboxWorkspace (sandbox.py)`, `Phase 13: Security & Hardening (Static Analysis Self-Audit)`, `Phase 1.7: Results and Code Review Interface (ReviewReportPage & FindingCard)` to the rest of the system?**
  _76 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Pages & API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.06330625895843286 - nodes in this community are weakly interconnected._
- **Why does `Phase 2: Backend Foundation (FastAPI — Render)` connect `Phase 2.1: FastAPI Scaffold, Config Validation, Logging & Error Envelope` to `phases.md`?**
  _High betweenness centrality (0.169) - this node is a cross-community bridge._
- **Should `Backend Auth & OAuth` be split into smaller, more focused modules?**
  _Cohesion score 0.06363636363636363 - nodes in this community are weakly interconnected._
- **Should `Backend Config, Logging & Errors` be split into smaller, more focused modules?**
  _Cohesion score 0.09487179487179487 - nodes in this community are weakly interconnected._
- **Should `Frontend Packages & Tooling` be split into smaller, more focused modules?**
  _Cohesion score 0.07539118065433854 - nodes in this community are weakly interconnected._