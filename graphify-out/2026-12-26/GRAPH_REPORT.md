# Graph Report - DevPilot  (2026-12-25)

## Corpus Check
- 82 files · ~41,674 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: .mmd 6, (none) 1, .example 1)

## Summary
- 741 nodes · 1711 edges · 48 communities (34 shown, 14 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 65 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `aba13010`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Frontend Pages & API Client
- auth.py
- Backend Config, Logging & Errors
- Frontend Packages & Tooling
- 5. Docker Run (Allowlisted exec array, --network none, RO, 120s)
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
- AppError
- gateway.py
- test_db.py
- Centralized LLM Gateway (Token Buckets & Fallback)
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- pytest
- analyze_failures (Classify & Retry if iter < 3)
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- AST Branch Counter (<= 10 branches gate)
- github_write.py
- AppError
- main.py
- get_pool
- asyncio
- test_auth.py
- check_db_health
- register_exception_handlers
- test_prune_old_checkpoints_cleans_blobs_and_writes
- auth_logout
- manager.py
- test_github_write_guard.py

## God Nodes (most connected - your core abstractions)
1. `AppError` - 65 edges
2. `get_pool()` - 32 edges
3. `invoke_chat()` - 24 edges
4. `ModelSpec` - 23 edges
5. `apiRequest()` - 21 edges
6. `HierarchicalRateLimiter` - 20 edges
7. `index_chunks()` - 17 edges
8. `hybrid_search()` - 17 edges
9. `Layout()` - 17 edges
10. `_run_indexing_job()` - 16 edges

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

## Communities (48 total, 14 thin omitted)

### Community 0 - "Frontend Pages & API Client"
Cohesion: 0.08
Nodes (54): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, API_BASE, apiRequest() (+46 more)

### Community 1 - "auth.py"
Cohesion: 0.17
Nodes (9): auth_me(), github_callback(), github_login(), cookie_kwargs(), encrypt_token(), extract_session_from_ws(), get_current_session(), verify_payload() (+1 more)

### Community 2 - "Backend Config, Logging & Errors"
Cohesion: 0.10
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

### Community 6 - "gateway.py"
Cohesion: 0.10
Nodes (17): _classify_error(), HierarchicalRateLimiter, build_chat_registry(), ModelSpec, select_candidates(), _make_fake_pool(), test_build_chat_registry_and_select_candidates(), test_classify_error_does_not_match_tpd_or_rpd_substrings() (+9 more)

### Community 7 - "DevPilot AI Project Memory & Progress"
Cohesion: 0.39
Nodes (8): ADR-001: Defer Redis in v1 (PostgreSQL + In-Process Coordination), ADR-002: Hybrid Neon-Backed Job Queue + Outbound WS & Docker Sandbox, ADR-003: Unified Neon PostgreSQL Memory & Hybrid AST-Aware pgvector RAG, ADR-004: Centralized Hierarchical LLM Gateway (Gemini, Groq, NVIDIA), ADR-005: Single LangGraph StateGraph, Testing Subgraph, and Split MCP Boundary, ADR-006: Three-Tier Testing (Static, Concolic w/ 10-Branch Cap, Dynamic) & LangSmith, DevPilot AI Project Memory & Progress, DevPilot AI Setup & Documentation Map

### Community 8 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 9 - "AST Chunking & Hybrid RAG"
Cohesion: 0.18
Nodes (14): content_hash (SHA check in Neon), Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), File Filtering (Skip binaries, node_modules, lockfiles), Gemini Embed (Via LLM Gateway), GitHub MCP (Read-only Adapter), Graph State (retrieved_chunk_ids + summary), Metadata Extract (symbol_name/type, imports, file_path) (+6 more)

### Community 10 - "chunker.py"
Cohesion: 0.14
Nodes (13): _fetch_and_chunk(), chunk_source(), walk(), _extract_symbol_name(), _hash(), _line_fallback(), should_index_file(), test_chunk_source_js_arrow_functions() (+5 more)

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
Cohesion: 0.20
Nodes (16): approvals, code_chunks, execution_jobs, idx_chunks_embedding, idx_chunks_fts, idx_chunks_repo_hash, idx_chunks_symbol, idx_jobs_claimable (+8 more)

### Community 16 - "Runner WebSocket Auth Channel"
Cohesion: 0.67
Nodes (3): Constant-Time Verify (hmac.compare_digest), Trusted Job Channel (runner.sync, heartbeat, job.log, job.result), Windows 11 Runner (WSS /ws/runner Bearer RUNNER_AUTH_TOKEN)

### Community 17 - "AppError"
Cohesion: 0.08
Nodes (30): _jitter(), create_github_client(), get_branch_head_sha(), get_file_content(), get_repo_tree(), _github_get(), _GitHubRefObject, GitHubRefResponse (+22 more)

### Community 18 - "gateway.py"
Cohesion: 0.12
Nodes (22): bug_detection_node(), code_review_node(), documentation_node(), fix_generator_node(), FindingDraft, FindingItem, FindingsOutput, PatchOutput (+14 more)

### Community 21 - "test_db.py"
Cohesion: 0.13
Nodes (7): _reset_pool_state(), test_acquire_thread_lock_serializes_same_thread(), worker(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes(), test_langgraph_checkpointer_and_store_share_app_pool()

### Community 25 - "Centralized LLM Gateway (Token Buckets & Fallback)"
Cohesion: 0.25
Nodes (8): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.29
Nodes (8): Query Input (From codebase_node or user prompt), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF), LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL), Neon App Tables (users, repos, runs, execution_jobs, approvals, quota_usage, runner_state), code_chunks (pgvector HNSW + tsvector GIN)

### Community 30 - "pytest"
Cohesion: 0.13
Nodes (19): embed_texts(), CodeChunk, _activate_generation(), _cleanup_failed_generation(), index_chunks(), validate_and_format_vector(), hybrid_search(), _make_chunk() (+11 more)

### Community 31 - "analyze_failures (Classify & Retry if iter < 3)"
Cohesion: 0.40
Nodes (6): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), create_branch_and_pr (Write-Gated GitHub MCP), documentation_node (Conditional), END (PR URL or Report only), human_approval (LangGraph interrupt & PostgresSaver)

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.47
Nodes (6): 429 Daily (RPD/TPD exhausted_until in Neon), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA), 200 OK Success (Update quota_usage & LangSmith Trace), 429 Transient (RPM/TPM Cooldown & Fallback-First), Two-Level asyncio Token Bucket (Account + Per-Model RPM)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "AST Branch Counter (<= 10 branches gate)"
Cohesion: 0.67
Nodes (4): AST Branch Counter (<= 10 branches gate), dispatch_docker_job (Isolated --network none), python_concolic (CrossHair in Docker), Skip CrossHair (Log exceeds_branch_cap)

### Community 36 - "github_write.py"
Cohesion: 0.12
Nodes (11): _call_mcp_tool(), compute_changeset_digest(), create_branch_commit_and_pr(), _mcp_headers(), _set_approval_status(), _split_repo(), _validate_commit_paths(), _validate_required_tools() (+3 more)

### Community 37 - "AppError"
Cohesion: 0.18
Nodes (7): parse_uuid(), AppError, approve_run_changes(), create_or_replace_pending_approval(), _extract_mcp_payload(), revoke_run_approval(), test_extract_mcp_payload_handles_error_and_json_text()

### Community 38 - "main.py"
Cohesion: 0.22
Nodes (4): close_pool(), init_pool(), _safe_close(), lifespan()

### Community 39 - "get_pool"
Cohesion: 0.28
Nodes (6): _get_github_token(), get_repos(), _run_indexing_job(), trigger_index(), decrypt_token(), get_pool()

### Community 41 - "test_auth.py"
Cohesion: 0.39
Nodes (5): sign_payload(), test_callback_allowlisted_user_success(), test_callback_forbidden_non_allowlisted_user(), test_callback_state_mismatch(), test_me_unauthenticated_and_authenticated_and_logout()

### Community 42 - "check_db_health"
Cohesion: 0.25
Nodes (3): check_db_health(), health(), health_ready()

### Community 56 - "manager.py"
Cohesion: 0.09
Nodes (23): codebase_node(), aggregate_report_node(), _classify_finding(), estimate_message_tokens(), _extract_message_text(), _format_untrusted_memory(), plan_task_node(), trim_conversation_history() (+15 more)

### Community 57 - "test_github_write_guard.py"
Cohesion: 0.11
Nodes (8): claim_approved_run_for_write(), _FakeConn, _FakeCursor, _FakePool, test_claim_approved_run_detects_digest_mismatch(), test_claim_approved_run_rejects_wrong_user_and_expired_and_consumed(), test_github_write_rejects_unsafe_commit_paths(), test_internal_tools_hide_user_and_repo_ids_and_check_ownership()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 237 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **14 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `auth.py`, `gateway.py`, `AppError`, `gateway.py`, `pytest`, `github_write.py`, `get_pool`, `manager.py`, `test_github_write_guard.py`?**
  _High betweenness centrality (0.094) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `AppError` (e.g. with `github_callback()` and `hybrid_search()`) actually correct?**
  _`AppError` has 16 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Pages & API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.07721518987341772 - nodes in this community are weakly interconnected._
- **Why does `get_pool()` connect `get_pool` to `auth.py`, `gateway.py`, `pytest`, `github_write.py`, `AppError`, `main.py`, `check_db_health`, `test_prune_old_checkpoints_cleans_blobs_and_writes`, `manager.py`, `test_github_write_guard.py`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `ModelSpec` (e.g. with `_build_client()` and `HierarchicalRateLimiter`) actually correct?**
  _`ModelSpec` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Backend Config, Logging & Errors` be split into smaller, more focused modules?**
  _Cohesion score 0.09815078236130868 - nodes in this community are weakly interconnected._