# Graph Report - DevPilot  (2026-12-29)

## Corpus Check
- 132 files · ~80,704 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 11 file(s) not represented in the graph (top: .mmd 6, .ini 2, (none) 1)

## Summary
- 1616 nodes · 4020 edges · 104 communities (77 shown, 27 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 253 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `68ef6970`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Layout
- security.py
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
- AppError
- fix_generator.py
- test_hardening_fixes.py
- test_db.py
- steps
- test_executor.py
- container_manager.py
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- test_rag_indexer_retriever.py
- test_phase8_graph.py
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- RunnerStateStore
- build_sync_payload
- github_read.py
- _FakeCursor
- AppError
- parse_unified_diff
- App.jsx
- test_execute_run_marks_whitespace_only_patch_completed
- app/main.py
- human_approval_node
- apiRequest
- Query Router (Symbol/path vs conceptual)
- _ScopedBranchVisitor
- internal.py
- runner/main.py
- test_github_write_guard.py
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
- backend/tests/test_full_audit_invariants.py
- Phase 13: Security & Hardening Self-Audit
- gateway.py
- json
- backend/tests/test_audit_fixes.py
- backend/tests/test_review_regressions.py
- test_e2e_smoke.py
- pytest
- errors.py
- test_security_and_perf_fixes.py
- runs.py
- runner.py
- langgraph_memory.py
- SlidingWindowRateLimiter
- phase1.test.jsx
- _reset_gateway_client_cache
- test_two_step_hitl_reject_confirm_pr_skips_documentation
- chunker.py
- chunk_source
- react-hot-toast
- run_eval.py
- scripts
- typing
- .prepare_files
- executor.py
- criticalFlows.test.jsx
- local-runner/tests/test_full_audit_invariants.py
- test_auth.py
- run_forever
- _FakeConn
- asyncio
- test_decide_approval_confirm_pr_rejects_concurrent_duplicate
- ReviewReportPage.jsx
- test_prune_old_checkpoints_cleans_blobs_and_writes
- indexer.py
- test_two_step_hitl_approve_runs_docs_then_pr_approval
- test_completed_nonzero_exit_separates_status_from_passed
- test_timeout_explicitly_stops_and_removes_container
- vercel.json

## God Nodes (most connected - your core abstractions)
1. `AppError` - 121 edges
2. `get_pool()` - 62 edges
3. `ModelSpec` - 33 edges
4. `parse_unified_diff()` - 32 edges
5. `SandboxWorkspace` - 31 edges
6. `RunnerStateStore` - 31 edges
7. `invoke_chat()` - 30 edges
8. `HierarchicalRateLimiter` - 27 edges
9. `fix_generator_node()` - 25 edges
10. `run_docker_job()` - 25 edges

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

## Communities (104 total, 27 thin omitted)

### Community 0 - "Layout"
Cohesion: 0.19
Nodes (14): isSafeHttpUrl(), AgentTimeline(), StatusIcon(), STEPS, Layout(), LogViewer(), RunnerStatusBadge(), STATUS_META (+6 more)

### Community 1 - "security.py"
Cohesion: 0.15
Nodes (10): auth_logout(), auth_me(), github_callback(), github_login(), _assert_allowlisted_session(), cookie_kwargs(), delete_cookie_kwargs(), encrypt_token() (+2 more)

### Community 2 - "logging"
Cohesion: 0.10
Nodes (14): Settings, configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, test_mask_secrets_redacts_json_and_quoted_values_with_spaces(), _base_env_kwargs(), test_config_enforces_production_secret_lengths() (+6 more)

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
Cohesion: 0.16
Nodes (14): HierarchicalRateLimiter, ModelSpec, _make_fake_pool(), test_gateway_401_fails_fast_without_retry(), test_gateway_429_falls_back_to_nvidia_without_sleeping(), test_gateway_all_providers_429_exhausts_retry_budget_and_cools_down(), test_gateway_embed_texts_empty_and_success(), test_gateway_timeout_is_transient_and_falls_back() (+6 more)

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
Cohesion: 0.16
Nodes (15): build_main_graph(), _combined_diff(), confirm_pr_node(), _route_after_approval(), _route_after_confirm_pr(), _route_after_static_scan(), _route_after_tests(), _route_approval() (+7 more)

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

### Community 17 - "AppError"
Cohesion: 0.12
Nodes (12): parse_uuid(), AppError, approve_run_changes(), _call_mcp_tool(), create_or_replace_pending_approval(), _extract_mcp_payload(), revoke_run_approval(), _split_repo() (+4 more)

### Community 18 - "fix_generator.py"
Cohesion: 0.07
Nodes (34): _build_unified_diff_from_edits(), _compact_findings_for_prompt(), _finding_priority(), fix_generator_node(), _normalize_hunk_headers(), _wrap_untrusted(), FileEdit, FindingDraft (+26 more)

### Community 19 - "test_hardening_fixes.py"
Cohesion: 0.13
Nodes (6): _fake_pool_returning(), test_broadcast_ui_sends_concurrently_and_drops_dead_sockets(), test_gateway_retry_budget_caps_total_sleep(), test_job_result_body_rejects_oversized_result_json(), test_reconcile_orphaned_runs_updates_running_rows(), _conn_with_tx()

### Community 21 - "test_db.py"
Cohesion: 0.14
Nodes (7): init_pool(), _safe_close(), test_acquire_thread_lock_serializes_same_thread(), worker(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes()

### Community 22 - "steps"
Cohesion: 0.10
Nodes (26): defaults, runs-on, steps, run, defaults, runs-on, steps, jobs (+18 more)

### Community 23 - "test_executor.py"
Cohesion: 0.13
Nodes (13): ContainerResult, _load_trusted_image(), run_docker_job(), _make_complex_python_source(), test_create_timeout_attempts_container_cleanup(), test_invalid_timeout_rejected(), test_load_trusted_image_rejects_non_dict_and_flag_like_values(), test_load_trusted_image_requires_pinned_file_in_production() (+5 more)

### Community 25 - "container_manager.py"
Cohesion: 0.10
Nodes (21): check_docker_available(), execute_container_lifecycle(), inspect_container_state(), _is_daemon_unavailable(), _is_daemon_unavailable_error(), _is_image_missing_error(), _parse_exit_code(), _read_stream_bounded() (+13 more)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.20
Nodes (11): Query Input (From codebase_node or user prompt), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF) (+3 more)

### Community 30 - "test_rag_indexer_retriever.py"
Cohesion: 0.22
Nodes (14): index_chunks(), validate_and_format_vector(), _make_chunk(), _mock_pool(), test_hybrid_search_falls_back_to_symbol_and_lexical_when_embedding_fails(), test_hybrid_search_handles_empty_embedding_list_gracefully(), test_hybrid_search_runs_symbol_lookup_when_query_is_blank(), test_hybrid_search_validation_and_deduplicated_rrf() (+6 more)

### Community 31 - "test_phase8_graph.py"
Cohesion: 0.13
Nodes (7): ApprovalDecisionRequest, compute_verification_status(), test_approval_decision_request_validates_branch_and_title(), test_cancelled_run_short_circuits_after_static_scan_and_in_agents(), test_compute_verification_status_distinguishes_all_outcomes(), test_route_after_tests_respects_max_iters_and_offline_and_timeout(), test_run_testing_cycle_propagates_cancelled_flag()

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.22
Nodes (11): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+3 more)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "RunnerStateStore"
Cohesion: 0.18
Nodes (7): RunnerStateStore, test_state_store_equal_fencing_token_does_not_overwrite_uploaded(), test_state_store_prevents_late_result_overwriting_dropped_and_stale_restart(), test_build_sync_payload_classifies_recovered_containers(), test_state_store_persists_across_restart(), test_upload_pending_result_keeps_outbox_when_backend_down(), test_state_store_clears_result_json_and_prunes_old_rows()

### Community 36 - "build_sync_payload"
Cohesion: 0.22
Nodes (4): build_sync_payload(), is_docker_healthy(), _heartbeat(), LocalJobRecord

### Community 37 - "github_read.py"
Cohesion: 0.18
Nodes (15): get_repo_archive_files(), get_repo_tree(), _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry, GitHubTreeResponse (+7 more)

### Community 39 - "AppError"
Cohesion: 0.16
Nodes (3): _FakeConn, _FakeCursor, _FakePool

### Community 40 - "parse_unified_diff"
Cohesion: 0.12
Nodes (18): apply_file_patch(), FilePatch, _normalize_lines(), parse_unified_diff(), PatchHunk, _split_preserving_meta(), _strip_diff_prefix(), test_apply_file_patch_pure_insertion_after_line_n() (+10 more)

### Community 41 - "App.jsx"
Cohesion: 0.20
Nodes (14): getLoginUrl(), getWsBaseUrl(), App(), ProtectedRoute(), AuthContext, AuthProvider(), useAuth(), RunnerStatusProvider() (+6 more)

### Community 43 - "app/main.py"
Cohesion: 0.08
Nodes (11): reconcile_orphaned_runs(), configure_langsmith_tracing(), check_db_health(), _extract_client_ip(), health(), health_ready(), _is_trusted_http_origin(), lifespan() (+3 more)

### Community 44 - "human_approval_node"
Cohesion: 0.07
Nodes (9): create_pr_node(), human_approval_node(), _apply_with_client(), build_files_to_commit_from_diff(), test_build_files_pins_fetch_to_expected_commit_sha(), test_build_files_rejects_missing_or_stale_commit_sha(), test_create_pr_node_pushes_real_updated_files(), test_human_approval_does_not_fallback_to_mutable_last_indexed_sha() (+1 more)

### Community 45 - "apiRequest"
Cohesion: 0.18
Nodes (11): API_BASE, apiRequest(), formatErrorDetail(), INDEX_BADGE, RepoCard(), load(), handleSubmit(), ReposPage() (+3 more)

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 48 - "internal.py"
Cohesion: 0.24
Nodes (10): plan_task_node(), verify_repo_ownership(), get_store(), lessons_namespace(), prefs_namespace(), repo_context_namespace(), build_internal_tools(), read_repo_memory() (+2 more)

### Community 49 - "runner/main.py"
Cohesion: 0.17
Nodes (9): _execute_claimed_job(), fetch_job_workspace(), _flush_outbox(), _handle_sync_ack(), _parse_json_dict(), _recover_existing_job(), RunnerSettings, upload_pending_result() (+1 more)

### Community 50 - "test_github_write_guard.py"
Cohesion: 0.13
Nodes (13): claim_approved_run_for_write(), compute_changeset_digest(), create_branch_commit_and_pr(), _mcp_headers(), _set_approval_status(), test_claim_approved_run_detects_digest_mismatch(), test_claim_approved_run_rejects_wrong_user_and_expired_and_consumed(), test_compute_changeset_digest_is_canonical_and_tamper_sensitive() (+5 more)

### Community 51 - "rules"
Cohesion: 0.17
Nodes (12): pattern, pattern, pattern-either, pattern-not, rules, id, languages, message (+4 more)

### Community 52 - "get_pool"
Cohesion: 0.26
Nodes (10): runner_status(), cancel_run(), decide_approval(), get_approval(), get_report(), get_run(), list_runs(), get_current_session() (+2 more)

### Community 53 - "manager.py"
Cohesion: 0.16
Nodes (11): aggregate_report_node(), _classify_finding(), estimate_message_tokens(), _extract_message_text(), _finding_dedup_key(), _format_untrusted_memory(), trim_conversation_history(), sanitize_memory_text() (+3 more)

### Community 54 - "classify_python_source"
Cohesion: 0.16
Nodes (13): classify_python_file(), classify_python_source(), test_branch_cap_boundary_10_eligible_11_skipped(), test_branch_cap_boundary_values(), test_branch_cap_property_based_hypothesis(), check_invariant(), test_match_case_and_comprehension_and_boolop_counted(), test_negative_cap_rejected() (+5 more)

### Community 55 - "runner.py"
Cohesion: 0.09
Nodes (22): claim_job(), _compute_infra_retry_delay(), JobResultBody, JobStartBody, mark_job_running(), reconcile_runner_sync(), RunnerSyncBody, submit_result() (+14 more)

### Community 56 - "AppError"
Cohesion: 0.16
Nodes (9): _load_base_files_for_state(), _get_github_token(), get_repos(), _run_indexing_job(), _fetch_and_chunk(), trigger_index(), get_job_workspace(), decrypt_token() (+1 more)

### Community 57 - "test_github_and_repos.py"
Cohesion: 0.17
Nodes (12): get_branch_head_sha(), get_file_content(), _auth_cookie(), _mock_response(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check(), test_get_repo_tree_preserves_truncated_flag() (+4 more)

### Community 58 - "build_result_submission"
Cohesion: 0.11
Nodes (10): build_result_submission(), _serialized_byte_len(), _trim_result_json_to_budget(), _trim_text_to_drop_bytes(), sweep_orphaned_sandboxes(), test_result_mapper_rejects_bool_exit_code(), test_workspace_fetch_transient_maps_to_retryable_infra_error(), test_result_mapper_separates_completed_from_infra_errors() (+2 more)

### Community 60 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 61 - "backend/tests/test_full_audit_invariants.py"
Cohesion: 0.14
Nodes (11): pack_context_chunks(), documentation_node(), _validate_repo_full_name(), test_compute_retrieval_metrics_rejects_non_positive_top_k(), test_finding_dedup_key_preserves_distinct_verified_failures(), test_interpret_completed_job_fails_closed_on_malformed_fields_with_passed_true(), test_mask_secrets_redacts_postgres_url_password(), test_new_file_patch_rejects_existing_path() (+3 more)

### Community 62 - "Phase 13: Security & Hardening Self-Audit"
Cohesion: 0.22
Nodes (8): 1. Static Analysis Summary, 2. Test Suite Verification, 3. Dependency Vulnerability Audits, 4. Secret & `.env` Hygiene, 5. Reviewed `#nosec` Annotations, 6. Phase 13 Completion Checklist, Backend `pip-audit` Findings (Deferred Major-Version Upgrades), Phase 13: Security & Hardening Self-Audit

### Community 63 - "gateway.py"
Cohesion: 0.13
Nodes (13): _build_client(), _build_embedder(), _classify_error(), clear_client_cache(), embed_texts(), _extract_tokens(), _get_provider_key(), invoke_chat() (+5 more)

### Community 64 - "json"
Cohesion: 0.18
Nodes (10): bug_detection_node(), _format_static_findings(), _wrap_untrusted(), code_review_node(), _format_static_findings(), _wrap_untrusted(), pack_context_batches(), FindingItem (+2 more)

### Community 65 - "backend/tests/test_audit_fixes.py"
Cohesion: 0.11
Nodes (12): _parse_next_link(), ConnectionHub, test_cookie_kwargs_production_case_insensitive(), test_devpilot_state_declares_gateway_meta(), test_gateway_excludes_non_retryable_and_surfaces_client_build_error(), test_gateway_falls_back_on_single_model_404_non_retryable(), test_get_file_content_allows_valid_empty_file(), test_hub_clear_runner_returns_false_for_stale_socket() (+4 more)

### Community 66 - "backend/tests/test_review_regressions.py"
Cohesion: 0.16
Nodes (8): build_chat_registry(), select_candidates(), _interpret_completed_job(), test_interpret_completed_job_preserves_stdout_tail_when_stderr_present(), test_interpret_completed_job_handles_benign_skips_honestly(), test_build_chat_registry_and_select_candidates(), test_interpret_completed_job_separates_execution_from_test_outcome(), test_interpret_completed_job_preserves_summary_with_long_tails()

### Community 68 - "test_e2e_smoke.py"
Cohesion: 0.36
Nodes (4): test_cross_origin_state_change_rejected_with_csrf_error(), test_health_liveness_is_ok(), test_security_headers_attached_to_responses(), test_unauthenticated_protected_route_returns_401()

### Community 69 - "pytest"
Cohesion: 0.20
Nodes (7): SandboxWorkspace, test_context_manager_cleans_up_on_exception(), test_prepare_files_writes_safely_inside_sandbox(), test_resolve_safe_path_blocks_symlink_escape(), test_resolve_safe_path_blocks_traversal_and_absolute_paths(), test_root_property_is_immutable(), test_validate_root_rejects_cleaned_workspace()

### Community 70 - "errors.py"
Cohesion: 0.16
Nodes (5): register_exception_handlers(), request_validation_error_handler(), validation_error_handler(), _sanitize_validation_errors(), test_validation_error_handler_sanitizes_non_serializable_ctx()

### Community 71 - "test_security_and_perf_fixes.py"
Cohesion: 0.19
Nodes (4): _match_rate_limit_rule(), test_get_repo_archive_files_filters_symlinks_and_tracks_truncation(), test_github_write_sanitizes_internal_exception_message(), test_match_rate_limit_rule_covers_index_and_approval_routes()

### Community 74 - "runs.py"
Cohesion: 0.13
Nodes (17): create_run(), CreateRunRequest, _emit_node_update(), _execute_run(), _mark_run_failed(), _resume_run(), _set_step_status(), _stream_graph_and_get_state() (+9 more)

### Community 75 - "runner.py"
Cohesion: 0.11
Nodes (11): _is_allowed_ws_origin(), _normalize_origin(), _parse_valid_uuids(), _renew_owned_leases(), _sanitize_job_log_event(), _upsert_runner_state(), ws_runner(), ws_ui() (+3 more)

### Community 76 - "langgraph_memory.py"
Cohesion: 0.22
Nodes (3): get_checkpointer(), setup_langgraph_tables(), test_langgraph_checkpointer_and_store_share_app_pool()

### Community 78 - "phase1.test.jsx"
Cohesion: 0.80
Nodes (3): RepoSelector(), NewRunPage(), react-router-dom

### Community 82 - "chunker.py"
Cohesion: 0.21
Nodes (6): walk(), CodeChunk, _extract_symbol_name(), _hash(), _line_fallback(), _emit_chunk()

### Community 83 - "chunk_source"
Cohesion: 0.23
Nodes (10): chunk_source(), should_index_file(), test_chunk_source_caps_minified_single_line_file_to_max_chunk_chars(), test_chunk_source_preserves_top_level_code_alongside_symbols(), test_chunk_source_js_arrow_functions(), test_chunk_source_python_function_and_class_methods(), test_chunk_source_rejects_binary_nul_bytes(), test_chunk_source_splits_oversized_ast_symbol_and_captures_nested_functions() (+2 more)

### Community 84 - "react-hot-toast"
Cohesion: 0.25
Nodes (8): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, react-dom, react-hot-toast

### Community 85 - "run_eval.py"
Cohesion: 0.08
Nodes (21): redact_text(), _sanitize_trace_dict(), sanitize_trace_payload(), traceable_redacted(), close_pool(), compare_with_baseline(), compute_retrieval_metrics(), evaluate() (+13 more)

### Community 86 - "scripts"
Cohesion: 0.29
Nodes (7): scripts, build, dev, lint, preview, test, test:watch

### Community 87 - "typing"
Cohesion: 0.24
Nodes (4): codebase_node(), _deduplicate_contained_chunks(), hybrid_search(), test_deduplicate_contained_chunks_removes_nested_overlap()

### Community 89 - "executor.py"
Cohesion: 0.12
Nodes (4): count_function_branches(), build_create_args(), JobSpec, validate_timeout()

### Community 90 - "criticalFlows.test.jsx"
Cohesion: 0.31
Nodes (6): DiffViewer(), downloadFullDiff(), MAX_DIFF_LINES, ApprovalPage(), submitDecision(), subscribers

### Community 91 - "local-runner/tests/test_full_audit_invariants.py"
Cohesion: 0.27
Nodes (4): _collect_concolic_admission(), test_concolic_counterexamples_count_matches_output(), test_concolic_does_not_target_mixed_file_with_skipped_function(), test_concolic_skips_container_when_no_python_functions()

### Community 92 - "test_auth.py"
Cohesion: 0.33
Nodes (5): sign_payload(), test_callback_allowlisted_user_success(), test_callback_forbidden_non_allowlisted_user(), test_callback_state_mismatch(), test_me_unauthenticated_and_authenticated_and_logout()

### Community 93 - "run_forever"
Cohesion: 0.31
Nodes (6): _safe_container_name(), run_forever(), _claim_serialized(), _listen(), _send_job_log(), test_safe_container_name_avoids_collisions()

### Community 95 - "asyncio"
Cohesion: 0.32
Nodes (4): test_create_pr_node_returns_existing_pr_url_idempotently(), test_fix_generator_prioritizes_newest_verified_failure_over_older_findings(), fake_invoke(), test_resume_run_marks_failed_when_create_pr_returns_errors()

### Community 97 - "ReviewReportPage.jsx"
Cohesion: 0.48
Nodes (5): cleanFixText(), FindingCard(), ReviewReportPage(), SEVERITY_ORDER, sortFindingsBySeverity()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 564 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **27 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `security.py`, `ModelSpec`, `main_graph.py`, `fix_generator.py`, `test_hardening_fixes.py`, `test_rag_indexer_retriever.py`, `test_phase8_graph.py`, `github_read.py`, `parse_unified_diff`, `human_approval_node`, `internal.py`, `test_github_write_guard.py`, `get_pool`, `runner.py`, `AppError`, `test_github_and_repos.py`, `backend/tests/test_full_audit_invariants.py`, `gateway.py`, `backend/tests/test_audit_fixes.py`, `errors.py`, `test_security_and_perf_fixes.py`, `runs.py`, `runner.py`, `typing`, `test_decide_approval_confirm_pr_rejects_concurrent_duplicate`, `indexer.py`?**
  _High betweenness centrality (0.101) - this node is a cross-community bridge._
- **Are the 37 inferred relationships involving `AppError` (e.g. with `documentation_node()` and `fix_generator_node()`) actually correct?**
  _`AppError` has 37 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `logging` be split into smaller, more focused modules?**
  _Cohesion score 0.10420168067226891 - nodes in this community are weakly interconnected._
- **Why does `get_pool()` connect `get_pool` to `security.py`, `ModelSpec`, `main_graph.py`, `AppError`, `fix_generator.py`, `test_db.py`, `test_rag_indexer_retriever.py`, `app/main.py`, `human_approval_node`, `internal.py`, `test_github_write_guard.py`, `runner.py`, `AppError`, `rate_limiter.py`, `runs.py`, `runner.py`, `langgraph_memory.py`, `typing`, `test_prune_old_checkpoints_cleans_blobs_and_writes`, `indexer.py`?**
  _High betweenness centrality (0.024) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `ModelSpec` (e.g. with `_build_client()` and `HierarchicalRateLimiter`) actually correct?**
  _`ModelSpec` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Frontend Packages & Tooling` be split into smaller, more focused modules?**
  _Cohesion score 0.0989247311827957 - nodes in this community are weakly interconnected._