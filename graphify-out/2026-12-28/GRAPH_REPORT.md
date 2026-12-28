# Graph Report - DevPilot  (2026-12-28)

## Corpus Check
- 125 files · ~72,595 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: .mmd 6, .ini 2, (none) 1)

## Summary
- 1504 nodes · 3642 edges · 85 communities (62 shown, 23 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 229 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `8200fe90`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- App.jsx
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
- github_write.py
- gateway.py
- test_hardening_fixes.py
- test_db.py
- steps
- SandboxWorkspace
- container_manager.py
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- test_rag_indexer_retriever.py
- test_decide_approval_confirm_pr_rejects_concurrent_duplicate
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- runner/main.py
- test_gateway_excludes_non_retryable_and_surfaces_client_build_error
- github_read.py
- _FakeCursor
- AppError
- testing_subgraph.py
- backend/tests/test_full_audit_invariants.py
- test_phase8_graph.py
- app/main.py
- patch_applier.py
- test_auth.py
- Query Router (Symbol/path vs conceptual)
- _ScopedBranchVisitor
- test_executor.py
- Settings
- test_review_fixes.py
- rules
- get_pool
- manager.py
- classify_python_source
- runner.py
- AppError
- test_github_and_repos.py
- executor.py
- test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline
- generate_tests (pytest/hypothesis or vitest/jest)
- branch_counter.py
- Phase 13: Security & Hardening Self-Audit
- gateway.py
- classify_python_file
- ConnectionHub
- backend/tests/test_audit_fixes.py
- Path
- test_e2e_smoke.py
- test_get_repos_endpoint_syncs_and_returns_chunk_count
- _stream_graph_and_get_state
- estimate_message_tokens
- langgraph_memory.py
- SlidingWindowRateLimiter
- test_execute_run_marks_whitespace_only_patch_completed
- TaskPlanOutput
- _classify_error
- run_eval.py
- run_docker_job

## God Nodes (most connected - your core abstractions)
1. `AppError` - 114 edges
2. `get_pool()` - 60 edges
3. `SandboxWorkspace` - 31 edges
4. `invoke_chat()` - 29 edges
5. `ModelSpec` - 29 edges
6. `RunnerStateStore` - 28 edges
7. `parse_unified_diff()` - 26 edges
8. `run_docker_job()` - 25 edges
9. `HierarchicalRateLimiter` - 23 edges
10. `execute_container_lifecycle()` - 23 edges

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

## Communities (85 total, 23 thin omitted)

### Community 0 - "App.jsx"
Cohesion: 0.08
Nodes (56): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, API_BASE, apiRequest() (+48 more)

### Community 1 - "auth.py"
Cohesion: 0.17
Nodes (9): auth_logout(), auth_me(), github_callback(), github_login(), _assert_allowlisted_session(), cookie_kwargs(), encrypt_token(), extract_session_from_ws() (+1 more)

### Community 2 - "logging"
Cohesion: 0.15
Nodes (13): configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, test_mask_secrets_redacts_json_and_quoted_values_with_spaces(), _base_env_kwargs(), test_config_enforces_production_secret_lengths(), test_config_rejects_bad_database_scheme() (+5 more)

### Community 3 - "Frontend Packages & Tooling"
Cohesion: 0.08
Nodes (34): devDependencies, eslint@^9.17.0, @eslint/js@^9.39.5, eslint-plugin-react-hooks@^7.1.1, eslint-plugin-react-refresh@^0.5.8, globals@^17.15.0, jsdom@^31.3.0, @testing-library/jest-dom@^8.0.0 (+26 more)

### Community 4 - "5. Docker Run (Allowlisted exec array, --network none, RO, 120s)"
Cohesion: 0.22
Nodes (9): 3. Atomic Claim (POST /runner/jobs/claim FOR UPDATE SKIP LOCKED), 5. Docker Run (Allowlisted exec array, --network none, RO, 120s), Heartbeat Loop (Every 15s, renews 60s Neon lease), Idempotent Result Write (job.result guarded by idempotency_key), Live Log Streaming (WSS job.log -> UI /ws/ui), 1. Persist Job (execution_jobs row, idempotency_key), 4. Pre-Flight (realpath check + AST branch counter), Reconnect & Cancel (runner.sync, job.cancel, RUNNER_OFFLINE) (+1 more)

### Community 5 - "Backend & Frontend Dependencies"
Cohesion: 0.06
Nodes (28): FastAPI + Uvicorn + Pydantic Dependencies, LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith, psycopg + pgvector Dependencies, tree-sitter AST Parser Dependencies, Frontend HTML Entrypoint (index.html), /src/main.jsx Entry Script, Atomic Job Claiming (FOR UPDATE SKIP LOCKED), Deterministic 10-Branch AST Gate for CrossHair (+20 more)

### Community 6 - "ModelSpec"
Cohesion: 0.16
Nodes (12): HierarchicalRateLimiter, ModelSpec, _make_fake_pool(), test_gateway_401_fails_fast_without_retry(), test_gateway_429_falls_back_to_nvidia_without_sleeping(), test_gateway_all_providers_429_exhausts_retry_budget_and_cools_down(), test_gateway_embed_texts_empty_and_success(), test_invoke_chat_fails_fast_when_all_candidates_daily_exhausted() (+4 more)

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
Nodes (13): codebase_node(), build_main_graph(), _combined_diff(), confirm_pr_node(), create_pr_node(), get_compiled_graph(), human_approval_node(), _route_after_approval() (+5 more)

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

### Community 17 - "github_write.py"
Cohesion: 0.12
Nodes (13): parse_uuid(), approve_run_changes(), _call_mcp_tool(), claim_approved_run_for_write(), compute_changeset_digest(), create_branch_commit_and_pr(), create_or_replace_pending_approval(), _extract_mcp_payload() (+5 more)

### Community 18 - "gateway.py"
Cohesion: 0.12
Nodes (20): bug_detection_node(), _format_static_findings(), code_review_node(), _format_static_findings(), pack_context_chunks(), documentation_node(), _finding_priority(), fix_generator_node() (+12 more)

### Community 19 - "test_hardening_fixes.py"
Cohesion: 0.10
Nodes (6): _fake_pool_returning(), test_broadcast_ui_sends_concurrently_and_drops_dead_sockets(), test_gateway_retry_budget_caps_total_sleep(), test_job_result_body_rejects_oversized_result_json(), test_reconcile_orphaned_runs_updates_running_rows(), _conn_with_tx()

### Community 21 - "test_db.py"
Cohesion: 0.07
Nodes (13): prune_old_checkpoints(), init_pool(), _safe_close(), clear_client_cache(), _reset_gateway_client_cache(), _reset_pool_state(), test_acquire_thread_lock_serializes_same_thread(), worker() (+5 more)

### Community 22 - "steps"
Cohesion: 0.10
Nodes (26): defaults, runs-on, steps, run, defaults, runs-on, steps, jobs (+18 more)

### Community 23 - "SandboxWorkspace"
Cohesion: 0.14
Nodes (9): test_validate_and_format_vector_checks_dim_and_finiteness(), SandboxWorkspace, test_invalid_timeout_rejected(), test_context_manager_cleans_up_on_exception(), test_prepare_files_writes_safely_inside_sandbox(), test_resolve_safe_path_blocks_symlink_escape(), test_resolve_safe_path_blocks_traversal_and_absolute_paths(), test_root_property_is_immutable() (+1 more)

### Community 25 - "container_manager.py"
Cohesion: 0.10
Nodes (19): check_docker_available(), execute_container_lifecycle(), inspect_container_state(), _is_daemon_unavailable(), _is_daemon_unavailable_error(), _is_image_missing_error(), _parse_exit_code(), _remove_container() (+11 more)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.20
Nodes (11): Query Input (From codebase_node or user prompt), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF) (+3 more)

### Community 30 - "test_rag_indexer_retriever.py"
Cohesion: 0.07
Nodes (23): register_exception_handlers(), request_validation_error_handler(), validation_error_handler(), _sanitize_validation_errors(), run_migrations(), embed_texts(), CodeChunk, _activate_generation() (+15 more)

### Community 31 - "test_decide_approval_confirm_pr_rejects_concurrent_duplicate"
Cohesion: 0.15
Nodes (3): ApprovalDecisionRequest, test_approval_decision_request_validates_branch_and_title(), test_decide_approval_confirm_pr_rejects_concurrent_duplicate()

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.22
Nodes (11): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+3 more)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "runner/main.py"
Cohesion: 0.07
Nodes (24): build_sync_payload(), _execute_claimed_job(), fetch_job_workspace(), _flush_outbox(), _handle_sync_ack(), is_docker_healthy(), _parse_json_dict(), _recover_existing_job() (+16 more)

### Community 36 - "test_gateway_excludes_non_retryable_and_surfaces_client_build_error"
Cohesion: 0.40
Nodes (3): test_gateway_excludes_non_retryable_and_surfaces_client_build_error(), test_gateway_falls_back_on_single_model_404_non_retryable(), test_get_file_content_allows_valid_empty_file()

### Community 37 - "github_read.py"
Cohesion: 0.17
Nodes (15): create_github_client(), get_branch_head_sha(), get_repo_tree(), _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry (+7 more)

### Community 39 - "AppError"
Cohesion: 0.08
Nodes (15): _validate_required_tools(), _FakeConn, _FakeCursor, _FakePool, test_claim_approved_run_detects_digest_mismatch(), test_claim_approved_run_rejects_wrong_user_and_expired_and_consumed(), test_compute_changeset_digest_is_canonical_and_tamper_sensitive(), test_create_branch_commit_and_pr_blocks_empty_commit() (+7 more)

### Community 40 - "testing_subgraph.py"
Cohesion: 0.12
Nodes (10): compute_patch_hash(), compute_verification_status(), _enqueue_and_poll_jobs(), _interpret_completed_job(), _is_run_cancelled(), static_scan_job_node(), test_interpret_completed_job_preserves_stdout_tail_when_stderr_present(), test_compute_verification_status_distinguishes_all_outcomes() (+2 more)

### Community 41 - "backend/tests/test_full_audit_invariants.py"
Cohesion: 0.23
Nodes (8): test_compute_retrieval_metrics_rejects_non_positive_top_k(), test_finding_dedup_key_preserves_distinct_verified_failures(), test_interpret_completed_job_fails_closed_on_malformed_fields_with_passed_true(), test_mask_secrets_redacts_postgres_url_password(), test_new_file_patch_rejects_existing_path(), test_pack_context_chunks_list_avoids_delimiter_collision(), test_stale_verified_failure_excluded_when_later_iteration_passes(), test_validate_repo_full_name_rejects_url_metacharacters()

### Community 42 - "test_phase8_graph.py"
Cohesion: 0.08
Nodes (8): run_testing_cycle(), _FakePool, test_create_pr_node_returns_existing_pr_url_idempotently(), test_resume_run_marks_failed_when_create_pr_returns_errors(), test_route_after_tests_respects_max_iters_and_offline_and_timeout(), test_run_testing_cycle_propagates_cancelled_flag(), test_two_step_hitl_approve_runs_docs_then_pr_approval(), test_two_step_hitl_reject_confirm_pr_skips_documentation()

### Community 43 - "app/main.py"
Cohesion: 0.12
Nodes (8): check_db_health(), close_pool(), health(), health_ready(), _is_trusted_http_origin(), lifespan(), _normalize_origin(), security_and_rate_limit_middleware()

### Community 44 - "patch_applier.py"
Cohesion: 0.06
Nodes (24): apply_file_patch(), _apply_with_client(), build_files_to_commit_from_diff(), FilePatch, _normalize_lines(), parse_unified_diff(), PatchHunk, _split_preserving_meta() (+16 more)

### Community 45 - "test_auth.py"
Cohesion: 0.33
Nodes (5): sign_payload(), test_callback_allowlisted_user_success(), test_callback_forbidden_non_allowlisted_user(), test_callback_state_mismatch(), test_me_unauthenticated_and_authenticated_and_logout()

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 48 - "test_executor.py"
Cohesion: 0.12
Nodes (8): _read_stream_bounded(), _collect_stderr(), _collect_stdout(), test_bounded_stream_caps_output_and_flags_truncation(), test_completed_nonzero_exit_separates_status_from_passed(), test_create_timeout_attempts_container_cleanup(), test_run_docker_job_has_no_image_parameter(), test_timeout_explicitly_stops_and_removes_container()

### Community 50 - "test_review_fixes.py"
Cohesion: 0.24
Nodes (7): CreateRunRequest, _get_or_create_wake_event(), signal_run_jobs_updated(), test_create_run_rejects_unindexed_repository(), test_sanitize_job_log_event_validates_schema_and_caps_size(), test_signal_run_jobs_updated_wakes_polling_event(), test_ws_ui_rejects_missing_or_wrong_origin_with_4403()

### Community 51 - "rules"
Cohesion: 0.17
Nodes (12): pattern, pattern, pattern-either, pattern-not, rules, id, languages, message (+4 more)

### Community 52 - "get_pool"
Cohesion: 0.25
Nodes (14): cancel_run(), create_run(), decide_approval(), _execute_run(), get_approval(), get_report(), get_run(), list_runs() (+6 more)

### Community 53 - "manager.py"
Cohesion: 0.15
Nodes (16): aggregate_report_node(), _classify_finding(), _finding_dedup_key(), _format_untrusted_memory(), plan_task_node(), verify_repo_ownership(), get_store(), lessons_namespace() (+8 more)

### Community 54 - "classify_python_source"
Cohesion: 0.23
Nodes (11): classify_python_source(), test_branch_cap_boundary_10_eligible_11_skipped(), test_branch_cap_boundary_values(), test_branch_cap_property_based_hypothesis(), check_invariant(), test_match_case_and_comprehension_and_boolop_counted(), test_negative_cap_rejected(), test_nested_class_and_lambda_excluded_from_outer() (+3 more)

### Community 55 - "runner.py"
Cohesion: 0.07
Nodes (30): claim_job(), _compute_infra_retry_delay(), _is_allowed_ws_origin(), JobResultBody, JobStartBody, mark_job_running(), _normalize_origin(), _parse_valid_uuids() (+22 more)

### Community 56 - "AppError"
Cohesion: 0.17
Nodes (10): _get_github_token(), get_repos(), _run_indexing_job(), _fetch_and_chunk(), trigger_index(), AppError, decrypt_token(), list_user_repos() (+2 more)

### Community 57 - "test_github_and_repos.py"
Cohesion: 0.22
Nodes (11): get_job_workspace(), _fetch_one(), get_file_content(), _validate_repo_file_path(), _mock_response(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check() (+3 more)

### Community 58 - "executor.py"
Cohesion: 0.15
Nodes (6): build_create_args(), JobSpec, _load_trusted_image(), validate_timeout(), test_load_trusted_image_rejects_non_dict_and_flag_like_values(), test_load_trusted_image_requires_pinned_file_in_production()

### Community 60 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 62 - "Phase 13: Security & Hardening Self-Audit"
Cohesion: 0.22
Nodes (8): 1. Static Analysis Summary, 2. Test Suite Verification, 3. Dependency Vulnerability Audits, 4. Secret & `.env` Hygiene, 5. Reviewed `#nosec` Annotations, 6. Phase 13 Completion Checklist, Backend `pip-audit` Findings (Deferred Major-Version Upgrades), Phase 13: Security & Hardening Self-Audit

### Community 63 - "gateway.py"
Cohesion: 0.16
Nodes (9): _build_client(), _extract_tokens(), _get_provider_key(), invoke_chat(), _jitter(), _key_fingerprint(), build_chat_registry(), select_candidates() (+1 more)

### Community 65 - "ConnectionHub"
Cohesion: 0.24
Nodes (3): ConnectionHub, test_hub_clear_runner_returns_false_for_stale_socket(), test_notify_runner_does_not_clear_replacement_socket()

### Community 66 - "backend/tests/test_audit_fixes.py"
Cohesion: 0.09
Nodes (21): chunk_source(), walk(), _extract_symbol_name(), _hash(), _line_fallback(), _emit_chunk(), should_index_file(), test_bug_detection_sorts_static_findings_by_severity() (+13 more)

### Community 68 - "test_e2e_smoke.py"
Cohesion: 0.36
Nodes (4): test_cross_origin_state_change_rejected_with_csrf_error(), test_health_liveness_is_ok(), test_security_headers_attached_to_responses(), test_unauthenticated_protected_route_returns_401()

### Community 69 - "test_get_repos_endpoint_syncs_and_returns_chunk_count"
Cohesion: 0.25
Nodes (3): _auth_cookie(), test_get_repos_endpoint_syncs_and_returns_chunk_count(), test_trigger_index_returns_202_and_409_on_conflict()

### Community 74 - "_stream_graph_and_get_state"
Cohesion: 0.33
Nodes (5): _emit_node_update(), _set_step_status(), _stream_graph_and_get_state(), test_stream_graph_flags_aget_state_failure(), aget_state()

### Community 75 - "estimate_message_tokens"
Cohesion: 0.32
Nodes (5): estimate_message_tokens(), _extract_message_text(), trim_conversation_history(), test_estimate_message_tokens_counts_characters_not_messages(), test_trim_conversation_history_respects_token_budget()

### Community 80 - "TaskPlanOutput"
Cohesion: 0.67
Nodes (6): Subtask, TaskPlanOutput, test_plan_task_node_delimits_untrusted_memory_and_optional_query(), fake_invoke(), test_plan_task_node_does_not_emit_duplicate_system_messages(), fake_invoke()

### Community 81 - "_classify_error"
Cohesion: 0.50
Nodes (3): _classify_error(), test_classify_error_does_not_match_tpd_or_rpd_substrings(), test_gateway_error_classification_word_boundary()

### Community 85 - "run_eval.py"
Cohesion: 0.08
Nodes (19): configure_langsmith_tracing(), redact_text(), _sanitize_trace_dict(), sanitize_trace_payload(), traceable_redacted(), compare_with_baseline(), compute_retrieval_metrics(), evaluate() (+11 more)

### Community 89 - "run_docker_job"
Cohesion: 0.14
Nodes (12): ContainerResult, _collect_concolic_admission(), run_docker_job(), _make_complex_python_source(), test_python_concolic_filters_targets_and_reports_skipped_functions(), test_python_concolic_skips_docker_when_all_functions_exceed_branch_cap(), test_python_static_and_test_ignore_branch_cap(), test_unsupported_job_type_rejected() (+4 more)

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 529 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `auth.py`, `ModelSpec`, `main_graph.py`, `github_write.py`, `gateway.py`, `test_hardening_fixes.py`, `test_rag_indexer_retriever.py`, `test_decide_approval_confirm_pr_rejects_concurrent_duplicate`, `test_gateway_excludes_non_retryable_and_surfaces_client_build_error`, `github_read.py`, `AppError`, `backend/tests/test_full_audit_invariants.py`, `test_phase8_graph.py`, `patch_applier.py`, `test_review_fixes.py`, `get_pool`, `manager.py`, `runner.py`, `test_github_and_repos.py`, `gateway.py`, `backend/tests/test_audit_fixes.py`?**
  _High betweenness centrality (0.075) - this node is a cross-community bridge._
- **Are the 33 inferred relationships involving `AppError` (e.g. with `documentation_node()` and `fix_generator_node()`) actually correct?**
  _`AppError` has 33 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `App.jsx` be split into smaller, more focused modules?**
  _Cohesion score 0.07557964468533575 - nodes in this community are weakly interconnected._
- **Why does `_ScopedBranchVisitor` connect `_ScopedBranchVisitor` to `branch_counter.py`, `.visit_IfExp`, `.visit_Lambda`, `.visit_ClassDef`?**
  _High betweenness centrality (0.029) - this node is a cross-community bridge._
- **Should `logging` be split into smaller, more focused modules?**
  _Cohesion score 0.14855072463768115 - nodes in this community are weakly interconnected._
- **Why does `test_two_step_hitl_reject_confirm_pr_skips_documentation()` connect `test_phase8_graph.py` to `main_graph.py`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._