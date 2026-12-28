# Graph Report - DevPilot  (2026-12-28)

## Corpus Check
- 127 files · ~73,908 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: .mmd 6, .ini 2, (none) 1)

## Summary
- 1531 nodes · 3746 edges · 89 communities (67 shown, 22 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 241 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `4381a644`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Layout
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
- errors.py
- test_hardening_fixes.py
- test_db.py
- steps
- pytest
- container_manager.py
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- test_rag_indexer_retriever.py
- test_decide_approval_confirm_pr_rejects_concurrent_duplicate
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- RunnerStateStore
- runner/main.py
- github_read.py
- _FakeCursor
- AppError
- testing_subgraph.py
- App.jsx
- test_execute_run_marks_whitespace_only_patch_completed
- app/main.py
- patch_applier.py
- apiRequest
- Query Router (Symbol/path vs conceptual)
- _ScopedBranchVisitor
- typing
- Settings
- create_branch_commit_and_pr
- rules
- get_pool
- manager.py
- classify_python_source
- runner.py
- AppError
- test_github_and_repos.py
- build_result_submission
- test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline
- generate_tests (pytest/hypothesis or vitest/jest)
- branch_counter.py
- Phase 13: Security & Hardening Self-Audit
- gateway.py
- classify_python_file
- ConnectionHub
- backend/tests/test_audit_fixes.py
- config.py
- test_e2e_smoke.py
- test_eval.py
- _stream_graph_and_get_state
- pool.py
- langgraph_memory.py
- SlidingWindowRateLimiter
- phase1.test.jsx
- conftest.py
- test_two_step_hitl_reject_confirm_pr_skips_documentation
- tracing.py
- react-hot-toast
- run_eval.py
- scripts
- _validate_repo_file_path
- executor.py

## God Nodes (most connected - your core abstractions)
1. `AppError` - 114 edges
2. `get_pool()` - 60 edges
3. `ModelSpec` - 32 edges
4. `SandboxWorkspace` - 31 edges
5. `RunnerStateStore` - 31 edges
6. `invoke_chat()` - 29 edges
7. `HierarchicalRateLimiter` - 26 edges
8. `parse_unified_diff()` - 26 edges
9. `run_docker_job()` - 25 edges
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

## Communities (89 total, 22 thin omitted)

### Community 0 - "Layout"
Cohesion: 0.18
Nodes (16): isSafeHttpUrl(), AgentTimeline(), StatusIcon(), STEPS, Layout(), LogViewer(), RunnerStatusBadge(), STATUS_META (+8 more)

### Community 1 - "auth.py"
Cohesion: 0.14
Nodes (10): auth_logout(), auth_me(), github_callback(), github_login(), cookie_kwargs(), sign_payload(), test_callback_allowlisted_user_success(), test_callback_forbidden_non_allowlisted_user() (+2 more)

### Community 2 - "logging"
Cohesion: 0.15
Nodes (13): configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, test_mask_secrets_redacts_json_and_quoted_values_with_spaces(), _base_env_kwargs(), test_config_enforces_production_secret_lengths(), test_config_rejects_bad_database_scheme() (+5 more)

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
Cohesion: 0.17
Nodes (13): HierarchicalRateLimiter, ModelSpec, _make_fake_pool(), test_gateway_401_fails_fast_without_retry(), test_gateway_429_falls_back_to_nvidia_without_sleeping(), test_gateway_all_providers_429_exhausts_retry_budget_and_cools_down(), test_gateway_embed_texts_empty_and_success(), test_invoke_chat_fails_fast_when_all_candidates_daily_exhausted() (+5 more)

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
Cohesion: 0.17
Nodes (13): documentation_node(), build_main_graph(), _combined_diff(), confirm_pr_node(), create_pr_node(), human_approval_node(), _route_after_approval(), _route_after_confirm_pr() (+5 more)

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
Cohesion: 0.11
Nodes (10): approve_run_changes(), _call_mcp_tool(), compute_changeset_digest(), create_or_replace_pending_approval(), _extract_mcp_payload(), _mcp_headers(), revoke_run_approval(), _validate_commit_paths() (+2 more)

### Community 18 - "errors.py"
Cohesion: 0.06
Nodes (44): bug_detection_node(), _format_static_findings(), _wrap_untrusted(), code_review_node(), _format_static_findings(), _wrap_untrusted(), pack_context_chunks(), _finding_priority() (+36 more)

### Community 19 - "test_hardening_fixes.py"
Cohesion: 0.13
Nodes (6): _fake_pool_returning(), test_broadcast_ui_sends_concurrently_and_drops_dead_sockets(), test_gateway_retry_budget_caps_total_sleep(), test_job_result_body_rejects_oversized_result_json(), test_reconcile_orphaned_runs_updates_running_rows(), _conn_with_tx()

### Community 21 - "test_db.py"
Cohesion: 0.12
Nodes (7): test_acquire_thread_lock_serializes_same_thread(), worker(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes(), test_langgraph_checkpointer_and_store_share_app_pool(), test_prune_old_checkpoints_cleans_blobs_and_writes()

### Community 22 - "steps"
Cohesion: 0.10
Nodes (26): defaults, runs-on, steps, run, defaults, runs-on, steps, jobs (+18 more)

### Community 23 - "pytest"
Cohesion: 0.06
Nodes (26): _load_trusted_image(), run_docker_job(), SandboxWorkspace, _make_complex_python_source(), test_bounded_stream_caps_output_and_flags_truncation(), test_completed_nonzero_exit_separates_status_from_passed(), test_create_timeout_attempts_container_cleanup(), test_docker_unavailable_returns_structured_error() (+18 more)

### Community 25 - "container_manager.py"
Cohesion: 0.10
Nodes (20): check_docker_available(), execute_container_lifecycle(), inspect_container_state(), _is_daemon_unavailable(), _is_daemon_unavailable_error(), _is_image_missing_error(), _parse_exit_code(), _read_stream_bounded() (+12 more)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.20
Nodes (11): Query Input (From codebase_node or user prompt), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF) (+3 more)

### Community 30 - "test_rag_indexer_retriever.py"
Cohesion: 0.07
Nodes (35): embed_texts(), chunk_source(), walk(), CodeChunk, _extract_symbol_name(), _hash(), _line_fallback(), _emit_chunk() (+27 more)

### Community 31 - "test_decide_approval_confirm_pr_rejects_concurrent_duplicate"
Cohesion: 0.13
Nodes (3): ApprovalDecisionRequest, test_approval_decision_request_validates_branch_and_title(), test_decide_approval_confirm_pr_rejects_concurrent_duplicate()

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.22
Nodes (11): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+3 more)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "RunnerStateStore"
Cohesion: 0.14
Nodes (12): _execute_claimed_job(), _flush_outbox(), _recover_existing_job(), RunnerSettings, upload_pending_result(), RunnerStateStore, test_state_store_equal_fencing_token_does_not_overwrite_uploaded(), test_state_store_prevents_late_result_overwriting_dropped_and_stale_restart() (+4 more)

### Community 36 - "runner/main.py"
Cohesion: 0.11
Nodes (10): build_sync_payload(), fetch_job_workspace(), _handle_sync_ack(), is_docker_healthy(), _parse_json_dict(), run_forever(), _claim_serialized(), _heartbeat() (+2 more)

### Community 37 - "github_read.py"
Cohesion: 0.13
Nodes (18): create_github_client(), get_repo_tree(), _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry, GitHubTreeResponse (+10 more)

### Community 39 - "AppError"
Cohesion: 0.13
Nodes (7): claim_approved_run_for_write(), _FakeConn, _FakeCursor, _FakePool, test_claim_approved_run_detects_digest_mismatch(), test_claim_approved_run_rejects_wrong_user_and_expired_and_consumed(), test_internal_tools_hide_user_and_repo_ids_and_check_ownership()

### Community 40 - "testing_subgraph.py"
Cohesion: 0.13
Nodes (10): compute_patch_hash(), compute_verification_status(), _enqueue_and_poll_jobs(), _get_or_create_wake_event(), _is_run_cancelled(), run_testing_cycle(), static_scan_job_node(), test_compute_verification_status_distinguishes_all_outcomes() (+2 more)

### Community 41 - "App.jsx"
Cohesion: 0.22
Nodes (13): getLoginUrl(), getWsBaseUrl(), App(), ProtectedRoute(), AuthContext, AuthProvider(), useAuth(), RunnerStatusContext (+5 more)

### Community 42 - "test_execute_run_marks_whitespace_only_patch_completed"
Cohesion: 0.10
Nodes (5): _FakePool, test_create_pr_node_returns_existing_pr_url_idempotently(), test_execute_run_marks_whitespace_only_patch_completed(), test_resume_run_marks_failed_when_create_pr_returns_errors(), test_two_step_hitl_approve_runs_docs_then_pr_approval()

### Community 43 - "app/main.py"
Cohesion: 0.13
Nodes (9): reconcile_orphaned_runs(), check_db_health(), close_pool(), health(), health_ready(), _is_trusted_http_origin(), lifespan(), _normalize_origin() (+1 more)

### Community 44 - "patch_applier.py"
Cohesion: 0.05
Nodes (24): apply_file_patch(), _apply_with_client(), build_files_to_commit_from_diff(), FilePatch, _normalize_lines(), parse_unified_diff(), PatchHunk, _split_preserving_meta() (+16 more)

### Community 45 - "apiRequest"
Cohesion: 0.18
Nodes (12): API_BASE, apiRequest(), formatErrorDetail(), DiffViewer(), INDEX_BADGE, RepoCard(), ApprovalPage(), submitDecision() (+4 more)

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 48 - "typing"
Cohesion: 0.21
Nodes (5): codebase_node(), parse_uuid(), verify_repo_ownership(), build_internal_tools(), search_repo_code()

### Community 50 - "create_branch_commit_and_pr"
Cohesion: 0.17
Nodes (9): create_branch_commit_and_pr(), _set_approval_status(), _split_repo(), _validate_required_tools(), test_create_branch_commit_and_pr_blocks_empty_commit(), test_create_branch_commit_and_pr_blocks_protected_branches(), test_create_branch_commit_and_pr_checks_approval_before_mcp_session(), test_github_write_rejects_unsafe_commit_paths() (+1 more)

### Community 51 - "rules"
Cohesion: 0.17
Nodes (12): pattern, pattern, pattern-either, pattern-not, rules, id, languages, message (+4 more)

### Community 52 - "get_pool"
Cohesion: 0.25
Nodes (14): cancel_run(), create_run(), decide_approval(), _execute_run(), get_approval(), get_report(), get_run(), list_runs() (+6 more)

### Community 53 - "manager.py"
Cohesion: 0.14
Nodes (17): aggregate_report_node(), _classify_finding(), estimate_message_tokens(), _extract_message_text(), _format_untrusted_memory(), plan_task_node(), trim_conversation_history(), get_store() (+9 more)

### Community 54 - "classify_python_source"
Cohesion: 0.23
Nodes (11): classify_python_source(), test_branch_cap_boundary_10_eligible_11_skipped(), test_branch_cap_boundary_values(), test_branch_cap_property_based_hypothesis(), check_invariant(), test_match_case_and_comprehension_and_boolop_counted(), test_negative_cap_rejected(), test_nested_class_and_lambda_excluded_from_outer() (+3 more)

### Community 55 - "runner.py"
Cohesion: 0.06
Nodes (38): claim_job(), _compute_infra_retry_delay(), get_job_workspace(), _fetch_one(), _is_allowed_ws_origin(), JobResultBody, JobStartBody, mark_job_running() (+30 more)

### Community 56 - "AppError"
Cohesion: 0.14
Nodes (10): _get_github_token(), get_repos(), _run_indexing_job(), _fetch_and_chunk(), trigger_index(), AppError, _assert_allowlisted_session(), decrypt_token() (+2 more)

### Community 57 - "test_github_and_repos.py"
Cohesion: 0.16
Nodes (13): encrypt_token(), get_branch_head_sha(), get_file_content(), _auth_cookie(), _mock_response(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check() (+5 more)

### Community 58 - "build_result_submission"
Cohesion: 0.12
Nodes (9): build_result_submission(), _serialized_byte_len(), _trim_result_json_to_budget(), _trim_text_to_drop_bytes(), test_result_mapper_rejects_bool_exit_code(), test_workspace_fetch_transient_maps_to_retryable_infra_error(), test_result_mapper_separates_completed_from_infra_errors(), test_result_mapper_trims_escaped_output_under_backend_cap() (+1 more)

### Community 60 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 62 - "Phase 13: Security & Hardening Self-Audit"
Cohesion: 0.22
Nodes (8): 1. Static Analysis Summary, 2. Test Suite Verification, 3. Dependency Vulnerability Audits, 4. Secret & `.env` Hygiene, 5. Reviewed `#nosec` Annotations, 6. Phase 13 Completion Checklist, Backend `pip-audit` Findings (Deferred Major-Version Upgrades), Phase 13: Security & Hardening Self-Audit

### Community 63 - "gateway.py"
Cohesion: 0.18
Nodes (9): _build_client(), _classify_error(), _extract_tokens(), _get_provider_key(), invoke_chat(), _jitter(), _key_fingerprint(), test_classify_error_does_not_match_tpd_or_rpd_substrings() (+1 more)

### Community 65 - "ConnectionHub"
Cohesion: 0.20
Nodes (3): ConnectionHub, test_hub_clear_runner_returns_false_for_stale_socket(), test_notify_runner_does_not_clear_replacement_socket()

### Community 66 - "backend/tests/test_audit_fixes.py"
Cohesion: 0.11
Nodes (11): _interpret_completed_job(), test_cookie_kwargs_production_case_insensitive(), test_devpilot_state_declares_gateway_meta(), test_gateway_excludes_non_retryable_and_surfaces_client_build_error(), test_gateway_falls_back_on_single_model_404_non_retryable(), test_get_file_content_allows_valid_empty_file(), test_interpret_completed_job_preserves_stdout_tail_when_stderr_present(), test_pack_context_chunks_accepts_structured_list_without_delimiter_split() (+3 more)

### Community 67 - "config.py"
Cohesion: 0.18
Nodes (3): build_chat_registry(), select_candidates(), test_build_chat_registry_and_select_candidates()

### Community 68 - "test_e2e_smoke.py"
Cohesion: 0.36
Nodes (4): test_cross_origin_state_change_rejected_with_csrf_error(), test_health_liveness_is_ok(), test_security_headers_attached_to_responses(), test_unauthenticated_protected_route_returns_401()

### Community 69 - "test_eval.py"
Cohesion: 0.19
Nodes (6): compare_with_baseline(), test_compare_with_baseline_reports_signed_deltas(), test_compute_retrieval_metrics_distinguishes_hit_rate_from_recall(), test_dataset_json_is_valid_and_has_broad_coverage(), test_evaluate_isolates_case_errors_and_persists_report(), test_validate_dataset_rejects_malformed_inputs()

### Community 74 - "_stream_graph_and_get_state"
Cohesion: 0.33
Nodes (5): _emit_node_update(), _set_step_status(), _stream_graph_and_get_state(), test_stream_graph_flags_aget_state_failure(), aget_state()

### Community 75 - "pool.py"
Cohesion: 0.20
Nodes (3): run_migrations(), init_pool(), _safe_close()

### Community 76 - "langgraph_memory.py"
Cohesion: 0.17
Nodes (3): get_checkpointer(), prune_old_checkpoints(), setup_langgraph_tables()

### Community 78 - "phase1.test.jsx"
Cohesion: 0.33
Nodes (7): CATEGORY_META, FindingCard(), RepoSelector(), NewRunPage(), ReviewReportPage(), TABS, react-router-dom

### Community 80 - "conftest.py"
Cohesion: 0.22
Nodes (3): clear_client_cache(), _reset_gateway_client_cache(), _reset_pool_state()

### Community 83 - "tracing.py"
Cohesion: 0.33
Nodes (4): redact_text(), _sanitize_trace_dict(), sanitize_trace_payload(), test_tracing_redacts_secrets_and_db_credentials()

### Community 84 - "react-hot-toast"
Cohesion: 0.25
Nodes (8): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, react-dom, react-hot-toast

### Community 85 - "run_eval.py"
Cohesion: 0.15
Nodes (9): configure_langsmith_tracing(), traceable_redacted(), compute_retrieval_metrics(), evaluate(), main(), _normalize_path(), _print_summary(), _traced_hybrid_search() (+1 more)

### Community 86 - "scripts"
Cohesion: 0.29
Nodes (7): scripts, build, dev, lint, preview, test, test:watch

### Community 89 - "executor.py"
Cohesion: 0.10
Nodes (8): ContainerResult, build_create_args(), _collect_concolic_admission(), JobSpec, validate_timeout(), get_sandbox_base_dir(), sweep_orphaned_sandboxes(), test_concolic_does_not_target_mixed_file_with_skipped_function()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 534 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **22 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `auth.py`, `ModelSpec`, `main_graph.py`, `github_write.py`, `errors.py`, `test_hardening_fixes.py`, `test_rag_indexer_retriever.py`, `test_decide_approval_confirm_pr_rejects_concurrent_duplicate`, `github_read.py`, `AppError`, `patch_applier.py`, `typing`, `create_branch_commit_and_pr`, `get_pool`, `runner.py`, `test_github_and_repos.py`, `gateway.py`, `backend/tests/test_audit_fixes.py`, `_validate_repo_file_path`?**
  _High betweenness centrality (0.089) - this node is a cross-community bridge._
- **Are the 33 inferred relationships involving `AppError` (e.g. with `documentation_node()` and `fix_generator_node()`) actually correct?**
  _`AppError` has 33 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `auth.py` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `_ScopedBranchVisitor` connect `_ScopedBranchVisitor` to `branch_counter.py`, `.visit_IfExp`, `.visit_Lambda`, `.visit_ClassDef`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `ModelSpec` (e.g. with `_build_client()` and `HierarchicalRateLimiter`) actually correct?**
  _`ModelSpec` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Frontend Packages & Tooling` be split into smaller, more focused modules?**
  _Cohesion score 0.0989247311827957 - nodes in this community are weakly interconnected._