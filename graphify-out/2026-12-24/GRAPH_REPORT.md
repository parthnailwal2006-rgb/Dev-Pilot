# Graph Report - DevPilot  (2026-12-24)

## Corpus Check
- 62 files · ~30,949 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: .mmd 6, (none) 1, .example 1)

## Summary
- 506 nodes · 954 edges · 34 communities (20 shown, 14 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 36 edges (avg confidence: 0.92)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4f3d3cee`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Frontend Pages & API Client
- Backend Auth & OAuth
- Backend Config, Logging & Errors
- Frontend Packages & Tooling
- Provider API Call (Gemini, Groq, NVIDIA)
- Backend & Frontend Dependencies
- gateway.py
- DevPilot AI Project Memory & Progress
- generate_tests (pytest/hypothesis or vitest/jest)
- AST Chunking & Hybrid RAG
- chunker.py
- GitHub OAuth Login Flow
- HITL Approval & PR Gate
- Core Documentation & Contracts
- 001_init.sql
- Runner WebSocket Auth Channel
- test_db.py
- Backend Dev & Test Tools
- main.py
- langgraph_memory.py
- pool.py
- get_checkpointer
- migrate.py

## God Nodes (most connected - your core abstractions)
1. `apiRequest()` - 21 edges
2. `ModelSpec` - 21 edges
3. `HierarchicalRateLimiter` - 18 edges
4. `Layout()` - 17 edges
5. `AppError` - 17 edges
6. `get_pool()` - 14 edges
7. `react-router-dom` - 14 edges
8. `react` - 13 edges
9. `react-hot-toast` - 13 edges
10. `App()` - 12 edges

## Surprising Connections (you probably didn't know these)
- `FastAPI + Uvicorn + Pydantic Dependencies` --implements--> `FastAPI Backend (Render)`  [INFERRED]
  backend/requirements.txt → interview.md
- `LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith` --implements--> `LangGraph Orchestrator (StateGraph)`  [INFERRED]
  backend/requirements.txt → interview.md
- `tree-sitter AST Parser Dependencies` --implements--> `Hybrid AST-Aware RAG Service`  [INFERRED]
  backend/requirements.txt → interview.md
- `Local Runner Dependencies (websockets, httpx, pydantic, docker, pytest)` --implements--> `Local Execution Agent (Windows 11)`  [INFERRED]
  local-runner/requirements.txt → interview.md
- `LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)` --conceptually_related_to--> `START (User prompt + repo_id)`  [INFERRED]
  docs/diagrams/system-architecture.svg → docs/diagrams/langgraph-orchestration.svg

## Import Cycles
- None detected.

## Communities (34 total, 14 thin omitted)

### Community 0 - "Frontend Pages & API Client"
Cohesion: 0.09
Nodes (47): API_BASE, apiRequest(), getLoginUrl(), getWsBaseUrl(), App(), AgentTimeline(), StatusIcon(), STEPS (+39 more)

### Community 1 - "Backend Auth & OAuth"
Cohesion: 0.07
Nodes (18): auth_logout(), auth_me(), github_callback(), github_login(), AppError, register_exception_handlers(), cookie_kwargs(), decrypt_token() (+10 more)

### Community 2 - "Backend Config, Logging & Errors"
Cohesion: 0.11
Nodes (13): Settings, configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, _base_env_kwargs(), test_config_enforces_production_secret_lengths(), test_config_rejects_bad_database_scheme() (+5 more)

### Community 3 - "Frontend Packages & Tooling"
Cohesion: 0.06
Nodes (41): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, devDependencies, eslint@^9.17.0 (+33 more)

### Community 4 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.06
Nodes (36): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+28 more)

### Community 5 - "Backend & Frontend Dependencies"
Cohesion: 0.06
Nodes (28): FastAPI + Uvicorn + Pydantic Dependencies, LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith, psycopg + pgvector Dependencies, tree-sitter AST Parser Dependencies, Frontend HTML Entrypoint (index.html), /src/main.jsx Entry Script, Atomic Job Claiming (FOR UPDATE SKIP LOCKED), Deterministic 10-Branch AST Gate for CrossHair (+20 more)

### Community 6 - "gateway.py"
Cohesion: 0.08
Nodes (20): get_pool(), _build_client(), _classify_error(), embed_texts(), _extract_tokens(), invoke_chat(), _jitter(), HierarchicalRateLimiter (+12 more)

### Community 7 - "DevPilot AI Project Memory & Progress"
Cohesion: 0.39
Nodes (8): ADR-001: Defer Redis in v1 (PostgreSQL + In-Process Coordination), ADR-002: Hybrid Neon-Backed Job Queue + Outbound WS & Docker Sandbox, ADR-003: Unified Neon PostgreSQL Memory & Hybrid AST-Aware pgvector RAG, ADR-004: Centralized Hierarchical LLM Gateway (Gemini, Groq, NVIDIA), ADR-005: Single LangGraph StateGraph, Testing Subgraph, and Split MCP Boundary, ADR-006: Three-Tier Testing (Static, Concolic w/ 10-Branch Cap, Dynamic) & LangSmith, DevPilot AI Project Memory & Progress, DevPilot AI Setup & Documentation Map

### Community 8 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.15
Nodes (17): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), AST Branch Counter (<= 10 branches gate), bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), create_branch_and_pr (Write-Gated GitHub MCP), dispatch_docker_job (Isolated --network none) (+9 more)

### Community 9 - "AST Chunking & Hybrid RAG"
Cohesion: 0.18
Nodes (14): content_hash (SHA check in Neon), Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), File Filtering (Skip binaries, node_modules, lockfiles), Gemini Embed (Via LLM Gateway), GitHub MCP (Read-only Adapter), Graph State (retrieved_chunk_ids + summary), Metadata Extract (symbol_name/type, imports, file_path) (+6 more)

### Community 10 - "chunker.py"
Cohesion: 0.14
Nodes (12): chunk_source(), walk(), CodeChunk, _extract_symbol_name(), _hash(), _line_fallback(), should_index_file(), test_chunk_source_js_arrow_functions() (+4 more)

### Community 12 - "GitHub OAuth Login Flow"
Cohesion: 0.40
Nodes (5): Allowlist Gate (ALLOWED_GITHUB_USER_ID), GitHub Callback (Verify CSRF & Exchange Token), Owner Clicks Login (GET /api/auth/login), Persist & Encrypt Token in Neon PostgreSQL, Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)

### Community 13 - "HITL Approval & PR Gate"
Cohesion: 0.40
Nodes (5): API Updates DB (POST /runs/:id/approval), GitHub PR (New Branch Only, Never Main), Graph Pauses (LangGraph interrupt & Neon Checkpoint), MCP Double-Check (Write-Gated Tool Verifies DB Approval), Owner Reviews Diff (ApprovalPage UI)

### Community 14 - "Core Documentation & Contracts"
Cohesion: 0.40
Nodes (5): DevPilot AI Platform, docs/diagrams/system-architecture.svg, architecture.md, decisions.md, Three-Bucket Finding Honesty Contract

### Community 15 - "001_init.sql"
Cohesion: 0.26
Nodes (13): approvals, code_chunks, execution_jobs, idx_chunks_embedding, idx_chunks_fts, idx_chunks_repo_hash, idx_chunks_symbol, idx_jobs_claimable (+5 more)

### Community 16 - "Runner WebSocket Auth Channel"
Cohesion: 0.67
Nodes (3): Constant-Time Verify (hmac.compare_digest), Trusted Job Channel (runner.sync, heartbeat, job.log, job.result), Windows 11 Runner (WSS /ws/runner Bearer RUNNER_AUTH_TOKEN)

### Community 21 - "test_db.py"
Cohesion: 0.13
Nodes (6): _reset_pool_state(), test_acquire_thread_lock_serializes_same_thread(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes(), test_langgraph_checkpointer_and_store_share_app_pool()

### Community 42 - "main.py"
Cohesion: 0.19
Nodes (5): check_db_health(), close_pool(), health(), health_ready(), lifespan()

### Community 56 - "langgraph_memory.py"
Cohesion: 0.14
Nodes (3): acquire_thread_lock(), prune_old_checkpoints(), worker()

### Community 58 - "get_checkpointer"
Cohesion: 0.25
Nodes (3): get_checkpointer(), get_store(), setup_langgraph_tables()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 174 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `get_pool()` connect `gateway.py` to `Backend Auth & OAuth`, `main.py`, `langgraph_memory.py`, `pool.py`, `get_checkpointer`?**
  _High betweenness centrality (0.020) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `ModelSpec` (e.g. with `_build_client()` and `HierarchicalRateLimiter`) actually correct?**
  _`ModelSpec` has 7 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Pages & API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.08866057838660578 - nodes in this community are weakly interconnected._
- **Why does `AppError` connect `Backend Auth & OAuth` to `gateway.py`?**
  _High betweenness centrality (0.016) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `HierarchicalRateLimiter` (e.g. with `ModelSpec` and `test_gateway_401_fails_fast_without_retry()`) actually correct?**
  _`HierarchicalRateLimiter` has 7 INFERRED edges - model-reasoned connections that need verification._
- **Should `Backend Auth & OAuth` be split into smaller, more focused modules?**
  _Cohesion score 0.07013574660633484 - nodes in this community are weakly interconnected._