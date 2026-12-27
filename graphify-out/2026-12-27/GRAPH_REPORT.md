# Graph Report - DevPilot  (2026-12-27)

## Corpus Check
- 112 files · ~62,003 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 9 file(s) not represented in the graph (top: .mmd 6, (none) 1, .example 1)

## Summary
- 1281 nodes · 3035 edges · 80 communities (52 shown, 28 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 190 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b97e318e`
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
- test_db.py
- backend/tests/test_audit_fixes.py
- SandboxWorkspace
- container_manager.py
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- test_rag_indexer_retriever.py
- test_phase8_graph.py
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- test_github_and_repos.py
- chunker.py
- repos.py
- _FakeCursor
- get_pool
- testing_subgraph.py
- runner/main.py
- test_phase8_graph.py
- main.py
- patch_applier.py
- test_execute_run_marks_whitespace_only_patch_completed
- Query Router (Symbol/path vs conceptual)
- _ScopedBranchVisitor
- pytest
- langgraph_memory.py
- _FakeCursor
- rules
- executor.py
- aggregate_report_node
- classify_python_source
- runner.py
- internal.py
- github_write.py
- estimate_message_tokens
- test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline
- generate_tests (pytest/hypothesis or vitest/jest)
- branch_counter.py
- test_prune_old_checkpoints_cleans_blobs_and_writes
- AppError
- classify_python_file
- ContainerResult
- _extract_mcp_payload
- test_timeout_explicitly_stops_and_removes_container
- test_two_step_hitl_reject_confirm_pr_skips_documentation
- pool.py
- migrate.py
- _read_stream_bounded
- test_completed_nonzero_exit_separates_status_from_passed

## God Nodes (most connected - your core abstractions)
1. `AppError` - 97 edges
2. `get_pool()` - 58 edges
3. `RunnerStateStore` - 27 edges
4. `invoke_chat()` - 25 edges
5. `SandboxWorkspace` - 25 edges
6. `ModelSpec` - 25 edges
7. `execute_container_lifecycle()` - 23 edges
8. `apiRequest()` - 22 edges
9. `build_main_graph()` - 21 edges
10. `HierarchicalRateLimiter` - 20 edges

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

## Communities (80 total, 28 thin omitted)

### Community 0 - "Frontend Pages & API Client"
Cohesion: 0.08
Nodes (56): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, API_BASE, apiRequest() (+48 more)

### Community 1 - "auth.py"
Cohesion: 0.11
Nodes (12): auth_me(), github_callback(), github_login(), cookie_kwargs(), extract_session_from_ws(), sign_payload(), verify_payload(), test_cookie_kwargs_production_case_insensitive() (+4 more)

### Community 2 - "Backend Config, Logging & Errors"
Cohesion: 0.07
Nodes (15): Settings, configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, ConnectionHub, test_hub_clear_runner_returns_false_for_stale_socket(), _base_env_kwargs() (+7 more)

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
Cohesion: 0.11
Nodes (17): _classify_error(), HierarchicalRateLimiter, build_chat_registry(), ModelSpec, select_candidates(), _make_fake_pool(), test_build_chat_registry_and_select_candidates(), test_classify_error_does_not_match_tpd_or_rpd_substrings() (+9 more)

### Community 7 - "DevPilot AI Project Memory & Progress"
Cohesion: 0.39
Nodes (8): ADR-001: Defer Redis in v1 (PostgreSQL + In-Process Coordination), ADR-002: Hybrid Neon-Backed Job Queue + Outbound WS & Docker Sandbox, ADR-003: Unified Neon PostgreSQL Memory & Hybrid AST-Aware pgvector RAG, ADR-004: Centralized Hierarchical LLM Gateway (Gemini, Groq, NVIDIA), ADR-005: Single LangGraph StateGraph, Testing Subgraph, and Split MCP Boundary, ADR-006: Three-Tier Testing (Static, Concolic w/ 10-Branch Cap, Dynamic) & LangSmith, DevPilot AI Project Memory & Progress, DevPilot AI Setup & Documentation Map

### Community 8 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.24
Nodes (10): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), AST Branch Counter (<= 10 branches gate), create_branch_and_pr (Write-Gated GitHub MCP), dispatch_docker_job (Isolated --network none), documentation_node (Conditional), END (PR URL or Report only), human_approval (LangGraph interrupt & PostgresSaver) (+2 more)

### Community 9 - "content_hash (SHA check in Neon)"
Cohesion: 0.33
Nodes (7): content_hash (SHA check in Neon), File Filtering (Skip binaries, node_modules, lockfiles), Gemini Embed (Via LLM Gateway), GitHub MCP (Read-only Adapter), Metadata Extract (symbol_name/type, imports, file_path), Neon PostgreSQL code_chunks Table (pgvector HNSW + tsvector GIN + B-Tree), tree-sitter AST (Python, JS/JSX, TS, SQL chunks)

### Community 10 - "main_graph.py"
Cohesion: 0.19
Nodes (12): decrypt_token(), build_main_graph(), _combined_diff(), confirm_pr_node(), create_pr_node(), human_approval_node(), _route_after_approval(), _route_after_confirm_pr() (+4 more)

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
Cohesion: 0.17
Nodes (17): approvals, code_chunks, execution_jobs, idx_chunks_embedding, idx_chunks_fts, idx_chunks_repo_hash, idx_chunks_symbol, idx_jobs_claimable (+9 more)

### Community 16 - "Runner WebSocket Auth Channel"
Cohesion: 0.67
Nodes (3): Constant-Time Verify (hmac.compare_digest), Trusted Job Channel (runner.sync, heartbeat, job.log, job.result), Windows 11 Runner (WSS /ws/runner Bearer RUNNER_AUTH_TOKEN)

### Community 17 - "github_read.py"
Cohesion: 0.18
Nodes (11): _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry, GitHubTreeResponse, _headers(), _jitter() (+3 more)

### Community 18 - "gateway.py"
Cohesion: 0.09
Nodes (28): bug_detection_node(), _format_static_findings(), code_review_node(), _format_static_findings(), pack_context_chunks(), documentation_node(), _finding_priority(), fix_generator_node() (+20 more)

### Community 21 - "test_db.py"
Cohesion: 0.11
Nodes (8): init_pool(), _safe_close(), _reset_pool_state(), test_acquire_thread_lock_serializes_same_thread(), worker(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes()

### Community 22 - "backend/tests/test_audit_fixes.py"
Cohesion: 0.16
Nodes (7): _parse_next_link(), test_chunk_source_caps_minified_single_line_file_to_max_chunk_chars(), test_gateway_falls_back_on_single_model_404_non_retryable(), test_get_file_content_allows_valid_empty_file(), test_parse_next_link_rejects_untrusted_host(), test_validation_error_handler_sanitizes_non_serializable_ctx(), test_verify_runner_bearer_handles_non_ascii_without_raising()

### Community 23 - "SandboxWorkspace"
Cohesion: 0.11
Nodes (8): get_sandbox_base_dir(), SandboxWorkspace, test_context_manager_cleans_up_on_exception(), test_prepare_files_writes_safely_inside_sandbox(), test_resolve_safe_path_blocks_symlink_escape(), test_resolve_safe_path_blocks_traversal_and_absolute_paths(), test_root_property_is_immutable(), test_validate_root_rejects_cleaned_workspace()

### Community 25 - "container_manager.py"
Cohesion: 0.09
Nodes (19): check_docker_available(), execute_container_lifecycle(), inspect_container_state(), _is_daemon_unavailable(), _is_daemon_unavailable_error(), _is_image_missing_error(), _parse_exit_code(), _remove_container() (+11 more)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.20
Nodes (11): Query Input (From codebase_node or user prompt), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF) (+3 more)

### Community 30 - "test_rag_indexer_retriever.py"
Cohesion: 0.12
Nodes (19): codebase_node(), embed_texts(), _activate_generation(), _cleanup_failed_generation(), index_chunks(), validate_and_format_vector(), hybrid_search(), _make_chunk() (+11 more)

### Community 31 - "test_phase8_graph.py"
Cohesion: 0.13
Nodes (5): ApprovalDecisionRequest, test_approval_decision_request_validates_branch_and_title(), test_decide_approval_confirm_pr_rejects_concurrent_duplicate(), test_interpret_completed_job_separates_execution_from_test_outcome(), test_route_after_tests_respects_max_iters_and_offline_and_timeout()

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.22
Nodes (11): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+3 more)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "test_github_and_repos.py"
Cohesion: 0.18
Nodes (11): encrypt_token(), _auth_cookie(), _mock_response(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check(), test_get_repo_tree_preserves_truncated_flag(), test_get_repos_endpoint_syncs_and_returns_chunk_count() (+3 more)

### Community 36 - "chunker.py"
Cohesion: 0.14
Nodes (15): chunk_source(), walk(), CodeChunk, _extract_symbol_name(), _hash(), _line_fallback(), _emit_chunk(), should_index_file() (+7 more)

### Community 37 - "repos.py"
Cohesion: 0.15
Nodes (12): _get_github_token(), get_repos(), _run_indexing_job(), _fetch_and_chunk(), trigger_index(), create_github_client(), get_branch_head_sha(), get_file_content() (+4 more)

### Community 39 - "get_pool"
Cohesion: 0.19
Nodes (17): cancel_run(), create_run(), CreateRunRequest, decide_approval(), _execute_run(), get_approval(), get_report(), get_run() (+9 more)

### Community 40 - "testing_subgraph.py"
Cohesion: 0.15
Nodes (9): compute_patch_hash(), compute_verification_status(), _enqueue_and_poll_jobs(), _interpret_completed_job(), _is_run_cancelled(), run_testing_cycle(), static_scan_job_node(), test_compute_verification_status_distinguishes_all_outcomes() (+1 more)

### Community 41 - "runner/main.py"
Cohesion: 0.08
Nodes (21): build_sync_payload(), _execute_claimed_job(), _flush_outbox(), _handle_sync_ack(), is_docker_healthy(), _parse_json_dict(), _recover_existing_job(), run_forever() (+13 more)

### Community 42 - "test_phase8_graph.py"
Cohesion: 0.15
Nodes (7): _FakePool, test_create_pr_node_returns_existing_pr_url_idempotently(), test_fix_generator_prioritizes_newest_verified_failure_over_older_findings(), fake_invoke(), test_resume_run_marks_failed_when_create_pr_returns_errors(), test_run_testing_cycle_propagates_cancelled_flag(), test_two_step_hitl_approve_runs_docs_then_pr_approval()

### Community 43 - "main.py"
Cohesion: 0.10
Nodes (9): auth_logout(), register_exception_handlers(), request_validation_error_handler(), validation_error_handler(), _sanitize_validation_errors(), close_pool(), health(), health_ready() (+1 more)

### Community 44 - "patch_applier.py"
Cohesion: 0.06
Nodes (23): apply_file_patch(), _apply_with_client(), build_files_to_commit_from_diff(), FilePatch, _normalize_lines(), parse_unified_diff(), PatchHunk, _split_preserving_meta() (+15 more)

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 48 - "pytest"
Cohesion: 0.16
Nodes (8): _load_trusted_image(), run_docker_job(), test_bounded_stream_caps_output_and_flags_truncation(), test_create_timeout_attempts_container_cleanup(), test_invalid_timeout_rejected(), test_load_trusted_image_rejects_non_dict_and_flag_like_values(), test_run_docker_job_has_no_image_parameter(), test_unsupported_job_type_rejected()

### Community 49 - "langgraph_memory.py"
Cohesion: 0.21
Nodes (4): get_checkpointer(), get_store(), setup_langgraph_tables(), test_langgraph_checkpointer_and_store_share_app_pool()

### Community 50 - "_FakeCursor"
Cohesion: 0.13
Nodes (7): claim_approved_run_for_write(), _FakeConn, _FakeCursor, _FakePool, test_claim_approved_run_detects_digest_mismatch(), test_claim_approved_run_rejects_wrong_user_and_expired_and_consumed(), test_internal_tools_hide_user_and_repo_ids_and_check_ownership()

### Community 51 - "rules"
Cohesion: 0.17
Nodes (12): pattern, pattern, pattern-either, pattern-not, rules, id, languages, message (+4 more)

### Community 52 - "executor.py"
Cohesion: 0.16
Nodes (3): build_create_args(), JobSpec, validate_timeout()

### Community 53 - "aggregate_report_node"
Cohesion: 0.47
Nodes (3): aggregate_report_node(), _classify_finding(), _finding_dedup_key()

### Community 54 - "classify_python_source"
Cohesion: 0.31
Nodes (8): classify_python_source(), test_branch_cap_boundary_10_eligible_11_skipped(), test_match_case_and_comprehension_and_boolop_counted(), test_negative_cap_rejected(), test_nested_class_and_lambda_excluded_from_outer(), test_nested_functions_counted_independently(), test_nul_byte_source_is_skipped_gracefully(), test_simple_straight_line_function_has_zero_branches()

### Community 55 - "runner.py"
Cohesion: 0.08
Nodes (26): claim_job(), _compute_infra_retry_delay(), JobResultBody, JobStartBody, mark_job_running(), _parse_valid_uuids(), reconcile_runner_sync(), _renew_owned_leases() (+18 more)

### Community 56 - "internal.py"
Cohesion: 0.24
Nodes (11): _format_untrusted_memory(), plan_task_node(), verify_repo_ownership(), lessons_namespace(), prefs_namespace(), repo_context_namespace(), build_internal_tools(), read_repo_memory() (+3 more)

### Community 57 - "github_write.py"
Cohesion: 0.13
Nodes (8): compute_changeset_digest(), create_branch_commit_and_pr(), _mcp_headers(), _set_approval_status(), _split_repo(), test_compute_changeset_digest_is_canonical_and_tamper_sensitive(), test_create_branch_commit_and_pr_blocks_protected_and_empty(), test_sanitize_memory_text_strips_escape_tags()

### Community 58 - "estimate_message_tokens"
Cohesion: 0.32
Nodes (5): estimate_message_tokens(), _extract_message_text(), trim_conversation_history(), test_estimate_message_tokens_counts_characters_not_messages(), test_trim_conversation_history_respects_token_budget()

### Community 60 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 63 - "AppError"
Cohesion: 0.21
Nodes (5): parse_uuid(), AppError, create_or_replace_pending_approval(), _validate_commit_paths(), test_github_write_rejects_unsafe_commit_paths()

### Community 66 - "_extract_mcp_payload"
Cohesion: 0.22
Nodes (5): _call_mcp_tool(), _extract_mcp_payload(), _validate_required_tools(), test_extract_mcp_payload_handles_error_and_json_text(), test_validate_required_tools_fails_when_tool_missing()

### Community 77 - "_read_stream_bounded"
Cohesion: 0.50
Nodes (3): _read_stream_bounded(), _collect_stderr(), _collect_stdout()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 453 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **28 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `auth.py`, `gateway.py`, `main_graph.py`, `github_read.py`, `gateway.py`, `backend/tests/test_audit_fixes.py`, `test_rag_indexer_retriever.py`, `test_phase8_graph.py`, `test_github_and_repos.py`, `repos.py`, `get_pool`, `main.py`, `patch_applier.py`, `_FakeCursor`, `runner.py`, `internal.py`, `github_write.py`, `_extract_mcp_payload`, `pool.py`?**
  _High betweenness centrality (0.077) - this node is a cross-community bridge._
- **Are the 25 inferred relationships involving `AppError` (e.g. with `github_callback()` and `create_pr_node()`) actually correct?**
  _`AppError` has 25 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Pages & API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.07557964468533575 - nodes in this community are weakly interconnected._
- **Why does `_ScopedBranchVisitor` connect `_ScopedBranchVisitor` to `branch_counter.py`, `.visit_BoolOp`, `.visit_ExceptHandler`, `.visit_IfExp`, `.visit_Lambda`?**
  _High betweenness centrality (0.038) - this node is a cross-community bridge._
- **Are the 6 inferred relationships involving `RunnerStateStore` (e.g. with `build_sync_payload()` and `_execute_claimed_job()`) actually correct?**
  _`RunnerStateStore` has 6 INFERRED edges - model-reasoned connections that need verification._
- **Should `auth.py` be split into smaller, more focused modules?**
  _Cohesion score 0.10846560846560846 - nodes in this community are weakly interconnected._