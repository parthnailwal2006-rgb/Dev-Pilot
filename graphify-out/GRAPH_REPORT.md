# Graph Report - DevPilot  (2026-12-27)

## Corpus Check
- 115 files · ~66,553 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 9 file(s) not represented in the graph (top: .mmd 6, (none) 1, .example 1)

## Summary
- 1369 nodes · 3301 edges · 92 communities (63 shown, 29 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 209 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `97917b9b`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- apiRequest
- auth.py
- logging
- Frontend Packages & Tooling
- 5. Docker Run (Allowlisted exec array, --network none, RO, 120s)
- Backend & Frontend Dependencies
- ModelSpec
- DevPilot AI Project Memory & Progress
- generate_tests (pytest/hypothesis or vitest/jest)
- content_hash (SHA check in Neon)
- main_graph.py
- GitHub OAuth Login Flow
- HITL Approval & PR Gate
- Core Documentation & Contracts
- 001_init.sql
- Runner WebSocket Auth Channel
- test_phase10_recovery.py
- gateway.py
- test_hardening_fixes.py
- test_db.py
- errors.py
- SandboxWorkspace
- container_manager.py
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- test_rag_indexer_retriever.py
- test_decide_approval_confirm_pr_rejects_concurrent_duplicate
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- RunnerStateStore
- backend/tests/test_audit_fixes.py
- github_read.py
- _FakeCursor
- AppError
- testing_subgraph.py
- runner/main.py
- test_phase8_graph.py
- app/main.py
- patch_applier.py
- test_auth.py
- Query Router (Symbol/path vs conceptual)
- _ScopedBranchVisitor
- test_executor.py
- test_core.py
- auth_logout
- rules
- get_pool
- manager.py
- classify_python_source
- runner.py
- AppError
- pytest
- executor.py
- App.jsx
- generate_tests (pytest/hypothesis or vitest/jest)
- branch_counter.py
- Layout
- test_gateway.py
- classify_python_file
- ConnectionHub
- chunk_source
- Path
- react
- test_two_step_hitl_reject_confirm_pr_skips_documentation
- estimate_message_tokens
- langgraph_memory.py
- SlidingWindowRateLimiter
- test_execute_run_marks_whitespace_only_patch_completed
- scripts
- phase1.test.jsx
- aggregate_report_node
- test_prune_old_checkpoints_cleans_blobs_and_writes
- ReviewReportPage.jsx
- ApprovalPage.jsx
- ContainerResult

## God Nodes (most connected - your core abstractions)
1. `AppError` - 105 edges
2. `get_pool()` - 60 edges
3. `invoke_chat()` - 28 edges
4. `RunnerStateStore` - 28 edges
5. `ModelSpec` - 28 edges
6. `SandboxWorkspace` - 25 edges
7. `parse_unified_diff()` - 24 edges
8. `execute_container_lifecycle()` - 23 edges
9. `HierarchicalRateLimiter` - 22 edges
10. `apiRequest()` - 22 edges

## Surprising Connections (you probably didn't know these)
- `FastAPI + Uvicorn + Pydantic Dependencies` --implements--> `FastAPI Backend (Render)`  [INFERRED]
  backend/requirements.txt → interview.md
- `LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith` --implements--> `LangGraph Orchestrator (StateGraph)`  [INFERRED]
  backend/requirements.txt → interview.md
- `tree-sitter AST Parser Dependencies` --implements--> `Hybrid AST-Aware RAG Service`  [INFERRED]
  backend/requirements.txt → interview.md
- `Local Runner Dependencies (websockets, httpx, pydantic, docker, pytest)` --implements--> `Local Execution Agent (Windows 11)`  [INFERRED]
  local-runner/requirements.txt → interview.md
- `test_devpilot_state_declares_gateway_meta()` --uses--> `DevPilotState`  [INFERRED]
  backend/tests/test_audit_fixes.py → backend/app/graph/state.py

## Import Cycles
- None detected.

## Communities (92 total, 29 thin omitted)

### Community 0 - "apiRequest"
Cohesion: 0.19
Nodes (12): API_BASE, apiRequest(), formatErrorDetail(), isSafeHttpUrl(), INDEX_BADGE, RepoCard(), DashboardPage(), load() (+4 more)

### Community 1 - "auth.py"
Cohesion: 0.22
Nodes (7): auth_me(), github_callback(), github_login(), cookie_kwargs(), encrypt_token(), extract_session_from_ws(), verify_payload()

### Community 2 - "logging"
Cohesion: 0.16
Nodes (9): configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, test_mask_secrets_redacts_json_and_quoted_values_with_spaces(), test_configure_logging_attaches_filter_to_existing_handlers(), test_json_formatter_escapes_and_masks_exceptions(), test_mask_secrets_redacts_bearer_and_provider_tokens() (+1 more)

### Community 3 - "Frontend Packages & Tooling"
Cohesion: 0.10
Nodes (27): devDependencies, eslint@^9.17.0, @eslint/js@^9.39.5, eslint-plugin-react-hooks@^7.1.1, eslint-plugin-react-refresh@^0.5.8, globals@^17.15.0, jsdom@^31.3.0, @testing-library/jest-dom@^8.0.0 (+19 more)

### Community 4 - "5. Docker Run (Allowlisted exec array, --network none, RO, 120s)"
Cohesion: 0.22
Nodes (9): 3. Atomic Claim (POST /runner/jobs/claim FOR UPDATE SKIP LOCKED), 5. Docker Run (Allowlisted exec array, --network none, RO, 120s), Heartbeat Loop (Every 15s, renews 60s Neon lease), Idempotent Result Write (job.result guarded by idempotency_key), Live Log Streaming (WSS job.log -> UI /ws/ui), 1. Persist Job (execution_jobs row, idempotency_key), 4. Pre-Flight (realpath check + AST branch counter), Reconnect & Cancel (runner.sync, job.cancel, RUNNER_OFFLINE) (+1 more)

### Community 5 - "Backend & Frontend Dependencies"
Cohesion: 0.06
Nodes (28): FastAPI + Uvicorn + Pydantic Dependencies, LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith, psycopg + pgvector Dependencies, tree-sitter AST Parser Dependencies, Frontend HTML Entrypoint (index.html), /src/main.jsx Entry Script, Atomic Job Claiming (FOR UPDATE SKIP LOCKED), Deterministic 10-Branch AST Gate for CrossHair (+20 more)

### Community 6 - "ModelSpec"
Cohesion: 0.19
Nodes (8): HierarchicalRateLimiter, ModelSpec, test_gateway_401_fails_fast_without_retry(), test_gateway_429_falls_back_to_nvidia_without_sleeping(), test_gateway_embed_texts_empty_and_success(), test_invoke_chat_fails_fast_when_all_candidates_daily_exhausted(), test_rate_limiter_cooldown_blocks_attempt(), test_rate_limiter_per_model_and_account_caps()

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
Cohesion: 0.15
Nodes (14): codebase_node(), build_main_graph(), _combined_diff(), confirm_pr_node(), create_pr_node(), human_approval_node(), _route_after_approval(), _route_after_confirm_pr() (+6 more)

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

### Community 17 - "test_phase10_recovery.py"
Cohesion: 0.24
Nodes (3): build_result_submission(), test_result_mapper_rejects_bool_exit_code(), test_result_mapper_separates_completed_from_infra_errors()

### Community 18 - "gateway.py"
Cohesion: 0.09
Nodes (31): bug_detection_node(), _format_static_findings(), code_review_node(), _format_static_findings(), pack_context_chunks(), documentation_node(), _finding_priority(), fix_generator_node() (+23 more)

### Community 19 - "test_hardening_fixes.py"
Cohesion: 0.14
Nodes (5): _fake_pool_returning(), test_broadcast_ui_sends_concurrently_and_drops_dead_sockets(), test_gateway_retry_budget_caps_total_sleep(), test_job_result_body_rejects_oversized_result_json(), test_reconcile_orphaned_runs_updates_running_rows()

### Community 21 - "test_db.py"
Cohesion: 0.13
Nodes (7): _reset_pool_state(), test_acquire_thread_lock_serializes_same_thread(), worker(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes(), test_langgraph_checkpointer_and_store_share_app_pool()

### Community 22 - "errors.py"
Cohesion: 0.16
Nodes (5): register_exception_handlers(), request_validation_error_handler(), validation_error_handler(), _sanitize_validation_errors(), test_validation_error_handler_sanitizes_non_serializable_ctx()

### Community 23 - "SandboxWorkspace"
Cohesion: 0.27
Nodes (7): SandboxWorkspace, test_context_manager_cleans_up_on_exception(), test_prepare_files_writes_safely_inside_sandbox(), test_resolve_safe_path_blocks_symlink_escape(), test_resolve_safe_path_blocks_traversal_and_absolute_paths(), test_root_property_is_immutable(), test_validate_root_rejects_cleaned_workspace()

### Community 25 - "container_manager.py"
Cohesion: 0.08
Nodes (20): check_docker_available(), execute_container_lifecycle(), inspect_container_state(), _is_daemon_unavailable(), _is_daemon_unavailable_error(), _is_image_missing_error(), _parse_exit_code(), _read_stream_bounded() (+12 more)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.20
Nodes (11): Query Input (From codebase_node or user prompt), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF) (+3 more)

### Community 30 - "test_rag_indexer_retriever.py"
Cohesion: 0.09
Nodes (24): embed_texts(), walk(), CodeChunk, _extract_symbol_name(), _hash(), _line_fallback(), _emit_chunk(), _activate_generation() (+16 more)

### Community 31 - "test_decide_approval_confirm_pr_rejects_concurrent_duplicate"
Cohesion: 0.15
Nodes (3): ApprovalDecisionRequest, test_approval_decision_request_validates_branch_and_title(), test_decide_approval_confirm_pr_rejects_concurrent_duplicate()

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.22
Nodes (11): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+3 more)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "RunnerStateStore"
Cohesion: 0.15
Nodes (11): _execute_claimed_job(), _flush_outbox(), _recover_existing_job(), upload_pending_result(), LocalJobRecord, RunnerStateStore, test_state_store_equal_fencing_token_does_not_overwrite_uploaded(), test_state_store_prevents_late_result_overwriting_dropped_and_stale_restart() (+3 more)

### Community 36 - "backend/tests/test_audit_fixes.py"
Cohesion: 0.14
Nodes (12): _parse_next_link(), test_bug_detection_sorts_static_findings_by_severity(), test_chunk_source_caps_minified_single_line_file_to_max_chunk_chars(), test_chunk_source_preserves_top_level_code_alongside_symbols(), test_cookie_kwargs_production_case_insensitive(), test_devpilot_state_declares_gateway_meta(), test_gateway_excludes_non_retryable_and_surfaces_client_build_error(), test_gateway_falls_back_on_single_model_404_non_retryable() (+4 more)

### Community 37 - "github_read.py"
Cohesion: 0.17
Nodes (15): create_github_client(), get_branch_head_sha(), get_repo_tree(), _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry (+7 more)

### Community 39 - "AppError"
Cohesion: 0.06
Nodes (21): _call_mcp_tool(), claim_approved_run_for_write(), compute_changeset_digest(), create_branch_commit_and_pr(), _extract_mcp_payload(), _mcp_headers(), _set_approval_status(), _split_repo() (+13 more)

### Community 40 - "testing_subgraph.py"
Cohesion: 0.13
Nodes (10): compute_patch_hash(), compute_verification_status(), _enqueue_and_poll_jobs(), _interpret_completed_job(), _is_run_cancelled(), run_testing_cycle(), static_scan_job_node(), test_interpret_completed_job_preserves_stdout_tail_when_stderr_present() (+2 more)

### Community 41 - "runner/main.py"
Cohesion: 0.13
Nodes (10): build_sync_payload(), fetch_job_workspace(), _handle_sync_ack(), is_docker_healthy(), _parse_json_dict(), run_forever(), _claim_serialized(), _heartbeat() (+2 more)

### Community 42 - "test_phase8_graph.py"
Cohesion: 0.09
Nodes (9): _FakePool, test_create_pr_node_returns_existing_pr_url_idempotently(), test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline(), test_fix_generator_prioritizes_newest_verified_failure_over_older_findings(), fake_invoke(), test_interpret_completed_job_separates_execution_from_test_outcome(), test_resume_run_marks_failed_when_create_pr_returns_errors(), test_run_testing_cycle_propagates_cancelled_flag() (+1 more)

### Community 43 - "app/main.py"
Cohesion: 0.13
Nodes (7): check_db_health(), health(), health_ready(), _is_trusted_http_origin(), lifespan(), _normalize_origin(), security_and_rate_limit_middleware()

### Community 44 - "patch_applier.py"
Cohesion: 0.05
Nodes (25): _validate_commit_paths(), apply_file_patch(), _apply_with_client(), build_files_to_commit_from_diff(), FilePatch, _normalize_lines(), parse_unified_diff(), PatchHunk (+17 more)

### Community 45 - "test_auth.py"
Cohesion: 0.39
Nodes (5): sign_payload(), test_callback_allowlisted_user_success(), test_callback_forbidden_non_allowlisted_user(), test_callback_state_mismatch(), test_me_unauthenticated_and_authenticated_and_logout()

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 48 - "test_executor.py"
Cohesion: 0.13
Nodes (7): test_bounded_stream_caps_output_and_flags_truncation(), test_completed_nonzero_exit_separates_status_from_passed(), test_create_timeout_attempts_container_cleanup(), test_docker_unavailable_returns_structured_error(), test_image_not_found_returns_structured_error(), test_run_docker_job_has_no_image_parameter(), test_timeout_explicitly_stops_and_removes_container()

### Community 49 - "test_core.py"
Cohesion: 0.17
Nodes (5): Settings, _base_env_kwargs(), test_config_enforces_production_secret_lengths(), test_config_rejects_bad_database_scheme(), test_config_rejects_bad_fernet_key()

### Community 51 - "rules"
Cohesion: 0.17
Nodes (12): pattern, pattern, pattern-either, pattern-not, rules, id, languages, message (+4 more)

### Community 52 - "get_pool"
Cohesion: 0.11
Nodes (24): runner_status(), cancel_run(), create_run(), decide_approval(), _emit_node_update(), _execute_run(), get_approval(), get_report() (+16 more)

### Community 53 - "manager.py"
Cohesion: 0.19
Nodes (13): _format_untrusted_memory(), plan_task_node(), parse_uuid(), verify_repo_ownership(), get_store(), lessons_namespace(), prefs_namespace(), repo_context_namespace() (+5 more)

### Community 54 - "classify_python_source"
Cohesion: 0.31
Nodes (8): classify_python_source(), test_branch_cap_boundary_10_eligible_11_skipped(), test_match_case_and_comprehension_and_boolop_counted(), test_negative_cap_rejected(), test_nested_class_and_lambda_excluded_from_outer(), test_nested_functions_counted_independently(), test_nul_byte_source_is_skipped_gracefully(), test_simple_straight_line_function_has_zero_branches()

### Community 55 - "runner.py"
Cohesion: 0.06
Nodes (36): claim_job(), _compute_infra_retry_delay(), _is_allowed_ws_origin(), JobResultBody, JobStartBody, mark_job_running(), _normalize_origin(), _parse_valid_uuids() (+28 more)

### Community 56 - "AppError"
Cohesion: 0.15
Nodes (11): _get_github_token(), get_repos(), _run_indexing_job(), _fetch_and_chunk(), trigger_index(), get_job_workspace(), _fetch_one(), AppError (+3 more)

### Community 57 - "pytest"
Cohesion: 0.18
Nodes (11): list_user_repos(), _auth_cookie(), _mock_response(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check(), test_get_repo_tree_preserves_truncated_flag(), test_get_repos_endpoint_syncs_and_returns_chunk_count() (+3 more)

### Community 58 - "executor.py"
Cohesion: 0.13
Nodes (9): build_create_args(), JobSpec, _load_trusted_image(), run_docker_job(), validate_timeout(), test_invalid_timeout_rejected(), test_load_trusted_image_rejects_non_dict_and_flag_like_values(), test_load_trusted_image_requires_pinned_file_in_production() (+1 more)

### Community 59 - "App.jsx"
Cohesion: 0.25
Nodes (13): getLoginUrl(), getWsBaseUrl(), App(), ProtectedRoute(), AuthContext, AuthProvider(), useAuth(), RunnerStatusContext (+5 more)

### Community 60 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 62 - "Layout"
Cohesion: 0.23
Nodes (11): AgentTimeline(), StatusIcon(), STEPS, Layout(), LogViewer(), RunnerStatusBadge(), STATUS_META, useRunnerStatus() (+3 more)

### Community 63 - "test_gateway.py"
Cohesion: 0.22
Nodes (9): _classify_error(), build_chat_registry(), select_candidates(), _make_fake_pool(), test_build_chat_registry_and_select_candidates(), test_classify_error_does_not_match_tpd_or_rpd_substrings(), test_gateway_error_classification_word_boundary(), test_openrouter_account_rpd_and_failed_request_tracking() (+1 more)

### Community 65 - "ConnectionHub"
Cohesion: 0.20
Nodes (3): ConnectionHub, test_hub_clear_runner_returns_false_for_stale_socket(), test_notify_runner_does_not_clear_replacement_socket()

### Community 66 - "chunk_source"
Cohesion: 0.26
Nodes (9): chunk_source(), should_index_file(), test_should_index_file_rejects_backslash_traversal_and_excluded_dirs(), test_chunk_source_js_arrow_functions(), test_chunk_source_python_function_and_class_methods(), test_chunk_source_rejects_binary_nul_bytes(), test_chunk_source_splits_oversized_ast_symbol_and_captures_nested_functions(), test_chunk_source_sql_uses_overlapping_line_windows() (+1 more)

### Community 69 - "react"
Cohesion: 0.20
Nodes (9): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, react, react-dom (+1 more)

### Community 75 - "estimate_message_tokens"
Cohesion: 0.32
Nodes (5): estimate_message_tokens(), _extract_message_text(), trim_conversation_history(), test_estimate_message_tokens_counts_characters_not_messages(), test_trim_conversation_history_respects_token_budget()

### Community 76 - "langgraph_memory.py"
Cohesion: 0.14
Nodes (5): setup_langgraph_tables(), run_migrations(), close_pool(), init_pool(), _safe_close()

### Community 81 - "scripts"
Cohesion: 0.29
Nodes (7): scripts, build, dev, lint, preview, test, test:watch

### Community 82 - "phase1.test.jsx"
Cohesion: 0.62
Nodes (4): RepoSelector(), NewRunPage(), handleSubmit(), react-router-dom

### Community 83 - "aggregate_report_node"
Cohesion: 0.47
Nodes (3): aggregate_report_node(), _classify_finding(), _finding_dedup_key()

### Community 86 - "ReviewReportPage.jsx"
Cohesion: 0.47
Nodes (4): CATEGORY_META, FindingCard(), ReviewReportPage(), TABS

### Community 88 - "ApprovalPage.jsx"
Cohesion: 0.60
Nodes (3): DiffViewer(), ApprovalPage(), submitDecision()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 482 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **29 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `auth.py`, `ModelSpec`, `main_graph.py`, `gateway.py`, `test_hardening_fixes.py`, `errors.py`, `test_rag_indexer_retriever.py`, `test_decide_approval_confirm_pr_rejects_concurrent_duplicate`, `backend/tests/test_audit_fixes.py`, `github_read.py`, `AppError`, `test_phase8_graph.py`, `patch_applier.py`, `get_pool`, `manager.py`, `runner.py`, `pytest`, `test_gateway.py`?**
  _High betweenness centrality (0.101) - this node is a cross-community bridge._
- **Are the 28 inferred relationships involving `AppError` (e.g. with `documentation_node()` and `github_callback()`) actually correct?**
  _`AppError` has 28 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Packages & Tooling` be split into smaller, more focused modules?**
  _Cohesion score 0.0989247311827957 - nodes in this community are weakly interconnected._
- **Why does `get_pool()` connect `get_pool` to `auth.py`, `ModelSpec`, `main_graph.py`, `test_rag_indexer_retriever.py`, `AppError`, `testing_subgraph.py`, `app/main.py`, `manager.py`, `runner.py`, `AppError`, `test_gateway.py`, `langgraph_memory.py`, `rate_limiter.py`, `test_prune_old_checkpoints_cleans_blobs_and_writes`?**
  _High betweenness centrality (0.036) - this node is a cross-community bridge._
- **Should `Backend & Frontend Dependencies` be split into smaller, more focused modules?**
  _Cohesion score 0.06417112299465241 - nodes in this community are weakly interconnected._
- **Why does `_ScopedBranchVisitor` connect `_ScopedBranchVisitor` to `branch_counter.py`, `.visit_BoolOp`, `.visit_IfExp`, `.visit_Lambda`, `.visit_AsyncFor`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._