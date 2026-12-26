# Graph Report - DevPilot  (2026-12-26)

## Corpus Check
- 89 files · ~47,286 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 8 file(s) not represented in the graph (top: .mmd 6, (none) 1, .example 1)

## Summary
- 889 nodes · 2103 edges · 49 communities (36 shown, 13 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 113 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `404726f6`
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
- content_hash (SHA check in Neon)
- main_graph.py
- GitHub OAuth Login Flow
- HITL Approval & PR Gate
- Core Documentation & Contracts
- 001_init.sql
- Runner WebSocket Auth Channel
- github_read.py
- gateway.py
- pool.py
- test_phase8_graph.py
- Centralized LLM Gateway (Token Buckets & Fallback)
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- pytest
- test_decide_approval_confirm_pr_rejects_concurrent_duplicate
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- test_github_and_repos.py
- create_pr_node
- AppError
- _FakeCursor
- get_pool
- _enqueue_and_poll_jobs
- test_auth.py
- test_two_step_hitl_reject_confirm_pr_skips_documentation
- register_exception_handlers
- test_get_repos_endpoint_syncs_and_returns_chunk_count
- test_execute_run_marks_whitespace_only_patch_completed
- Query Router (Symbol/path vs conceptual)
- manager.py
- test_github_write_guard.py

## God Nodes (most connected - your core abstractions)
1. `AppError` - 76 edges
2. `get_pool()` - 50 edges
3. `invoke_chat()` - 24 edges
4. `ModelSpec` - 23 edges
5. `build_main_graph()` - 21 edges
6. `apiRequest()` - 21 edges
7. `HierarchicalRateLimiter` - 20 edges
8. `DevPilotState` - 17 edges
9. `Layout()` - 17 edges
10. `index_chunks()` - 17 edges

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

## Communities (49 total, 13 thin omitted)

### Community 0 - "Frontend Pages & API Client"
Cohesion: 0.08
Nodes (54): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, API_BASE, apiRequest() (+46 more)

### Community 1 - "auth.py"
Cohesion: 0.14
Nodes (8): auth_logout(), auth_me(), github_callback(), github_login(), cookie_kwargs(), extract_session_from_ws(), verify_payload(), verify_runner_bearer()

### Community 2 - "Backend Config, Logging & Errors"
Cohesion: 0.11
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
Cohesion: 0.08
Nodes (21): _build_client(), _classify_error(), _extract_tokens(), invoke_chat(), _jitter(), HierarchicalRateLimiter, build_chat_registry(), ModelSpec (+13 more)

### Community 7 - "DevPilot AI Project Memory & Progress"
Cohesion: 0.39
Nodes (8): ADR-001: Defer Redis in v1 (PostgreSQL + In-Process Coordination), ADR-002: Hybrid Neon-Backed Job Queue + Outbound WS & Docker Sandbox, ADR-003: Unified Neon PostgreSQL Memory & Hybrid AST-Aware pgvector RAG, ADR-004: Centralized Hierarchical LLM Gateway (Gemini, Groq, NVIDIA), ADR-005: Single LangGraph StateGraph, Testing Subgraph, and Split MCP Boundary, ADR-006: Three-Tier Testing (Static, Concolic w/ 10-Branch Cap, Dynamic) & LangSmith, DevPilot AI Project Memory & Progress, DevPilot AI Setup & Documentation Map

### Community 8 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.15
Nodes (17): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), AST Branch Counter (<= 10 branches gate), bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), create_branch_and_pr (Write-Gated GitHub MCP), dispatch_docker_job (Isolated --network none) (+9 more)

### Community 9 - "content_hash (SHA check in Neon)"
Cohesion: 0.33
Nodes (7): content_hash (SHA check in Neon), File Filtering (Skip binaries, node_modules, lockfiles), Gemini Embed (Via LLM Gateway), GitHub MCP (Read-only Adapter), Metadata Extract (symbol_name/type, imports, file_path), Neon PostgreSQL code_chunks Table (pgvector HNSW + tsvector GIN + B-Tree), tree-sitter AST (Python, JS/JSX, TS, SQL chunks)

### Community 10 - "main_graph.py"
Cohesion: 0.15
Nodes (13): build_main_graph(), _combined_diff(), confirm_pr_node(), human_approval_node(), _route_after_approval(), _route_after_confirm_pr(), _route_after_tests(), _route_approval() (+5 more)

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

### Community 17 - "github_read.py"
Cohesion: 0.20
Nodes (12): _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry, GitHubTreeResponse, _headers(), _jitter() (+4 more)

### Community 18 - "gateway.py"
Cohesion: 0.09
Nodes (25): bug_detection_node(), _format_static_findings(), code_review_node(), _format_static_findings(), pack_context_chunks(), documentation_node(), _finding_priority(), fix_generator_node() (+17 more)

### Community 21 - "pool.py"
Cohesion: 0.05
Nodes (17): prune_old_checkpoints(), run_migrations(), check_db_health(), close_pool(), init_pool(), _safe_close(), health(), health_ready() (+9 more)

### Community 23 - "test_phase8_graph.py"
Cohesion: 0.18
Nodes (4): compute_patch_hash(), compute_verification_status(), test_compute_verification_status_distinguishes_all_outcomes(), test_patch_hash_changes_with_patch_content()

### Community 25 - "Centralized LLM Gateway (Token Buckets & Fallback)"
Cohesion: 0.25
Nodes (8): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.29
Nodes (8): Query Input (From codebase_node or user prompt), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF), LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL), Neon App Tables (users, repos, runs, execution_jobs, approvals, quota_usage, runner_state), code_chunks (pgvector HNSW + tsvector GIN)

### Community 30 - "pytest"
Cohesion: 0.07
Nodes (33): codebase_node(), _fetch_and_chunk(), embed_texts(), chunk_source(), walk(), CodeChunk, _extract_symbol_name(), _hash() (+25 more)

### Community 31 - "test_decide_approval_confirm_pr_rejects_concurrent_duplicate"
Cohesion: 0.10
Nodes (5): test_decide_approval_confirm_pr_rejects_concurrent_duplicate(), test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline(), test_fix_generator_prioritizes_newest_verified_failure_over_older_findings(), fake_invoke(), test_resume_run_marks_failed_when_create_pr_returns_errors()

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.47
Nodes (6): 429 Daily (RPD/TPD exhausted_until in Neon), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA), 200 OK Success (Update quota_usage & LangSmith Trace), 429 Transient (RPM/TPM Cooldown & Fallback-First), Two-Level asyncio Token Bucket (Account + Per-Model RPM)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "test_github_and_repos.py"
Cohesion: 0.34
Nodes (8): get_branch_head_sha(), _mock_response(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check(), test_get_repo_tree_preserves_truncated_flag(), test_github_read_rejects_repo_and_path_traversal_before_http_call(), test_list_user_repos_follows_pagination()

### Community 36 - "create_pr_node"
Cohesion: 0.18
Nodes (4): create_pr_node(), _FakePool, test_create_pr_node_returns_existing_pr_url_idempotently(), test_two_step_hitl_approve_runs_docs_then_pr_approval()

### Community 37 - "AppError"
Cohesion: 0.19
Nodes (10): _get_github_token(), _run_indexing_job(), AppError, decrypt_token(), create_github_client(), get_file_content(), get_repo_tree(), _use_client() (+2 more)

### Community 39 - "get_pool"
Cohesion: 0.13
Nodes (21): get_repos(), trigger_index(), ApprovalDecisionRequest, cancel_run(), create_run(), CreateRunRequest, decide_approval(), _execute_run() (+13 more)

### Community 40 - "_enqueue_and_poll_jobs"
Cohesion: 0.24
Nodes (6): _enqueue_and_poll_jobs(), _interpret_completed_job(), _is_run_cancelled(), run_testing_cycle(), test_interpret_completed_job_separates_execution_from_test_outcome(), test_run_testing_cycle_propagates_cancelled_flag()

### Community 41 - "test_auth.py"
Cohesion: 0.33
Nodes (5): sign_payload(), test_callback_allowlisted_user_success(), test_callback_forbidden_non_allowlisted_user(), test_callback_state_mismatch(), test_me_unauthenticated_and_authenticated_and_logout()

### Community 44 - "test_get_repos_endpoint_syncs_and_returns_chunk_count"
Cohesion: 0.22
Nodes (4): encrypt_token(), _auth_cookie(), test_get_repos_endpoint_syncs_and_returns_chunk_count(), test_trigger_index_returns_202_and_409_on_conflict()

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 56 - "manager.py"
Cohesion: 0.09
Nodes (23): aggregate_report_node(), _classify_finding(), estimate_message_tokens(), _extract_message_text(), _finding_dedup_key(), _format_untrusted_memory(), plan_task_node(), trim_conversation_history() (+15 more)

### Community 57 - "test_github_write_guard.py"
Cohesion: 0.06
Nodes (22): _call_mcp_tool(), claim_approved_run_for_write(), compute_changeset_digest(), create_branch_commit_and_pr(), _extract_mcp_payload(), _mcp_headers(), _set_approval_status(), _split_repo() (+14 more)

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 301 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **13 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `auth.py`, `gateway.py`, `main_graph.py`, `github_read.py`, `test_phase8_graph.py`, `pytest`, `test_decide_approval_confirm_pr_rejects_concurrent_duplicate`, `test_github_and_repos.py`, `create_pr_node`, `get_pool`, `register_exception_handlers`, `manager.py`, `test_github_write_guard.py`?**
  _High betweenness centrality (0.113) - this node is a cross-community bridge._
- **Are the 18 inferred relationships involving `AppError` (e.g. with `github_callback()` and `create_pr_node()`) actually correct?**
  _`AppError` has 18 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Pages & API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.07721518987341772 - nodes in this community are weakly interconnected._
- **Why does `get_pool()` connect `get_pool` to `auth.py`, `gateway.py`, `main_graph.py`, `pool.py`, `pytest`, `create_pr_node`, `AppError`, `_enqueue_and_poll_jobs`, `manager.py`, `test_github_write_guard.py`?**
  _High betweenness centrality (0.049) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `ModelSpec` (e.g. with `_build_client()` and `HierarchicalRateLimiter`) actually correct?**
  _`ModelSpec` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `auth.py` be split into smaller, more focused modules?**
  _Cohesion score 0.1383399209486166 - nodes in this community are weakly interconnected._