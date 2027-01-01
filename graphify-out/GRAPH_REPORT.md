# Graph Report - DevPilot  (2027-01-01)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1678 nodes · 4176 edges · 103 communities (78 shown, 25 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 274 edges (avg confidence: 0.88)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `fe497335`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- phase1.test.jsx
- security.py
- test_core.py
- Frontend Packages & Tooling
- 5. Docker Run (Allowlisted exec array, --network none, RO, 120s)
- Backend & Frontend Dependencies
- pytest
- DevPilot AI Project Memory & Progress
- analyze_failures (Classify & Retry if iter < 3)
- content_hash (SHA check in Neon)
- testing_subgraph.py
- GitHub OAuth Login Flow
- HITL Approval & PR Gate
- Core Documentation & Contracts
- steps
- Runner WebSocket Auth Channel
- AppError
- test_fix_and_routing_regressions.py
- main_graph.py
- test_db.py
- backend/tests/test_audit_fixes.py
- test_executor.py
- container_manager.py
- LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)
- Backend Dev & Test Tools
- test_rag_indexer_retriever.py
- test_phase8_graph.py
- Provider API Call (Gemini, Groq, NVIDIA)
- Local Execution Agent (Python, Windows 11)
- RunnerStateStore
- 001_init.sql
- apiRequest
- github_read.py
- test_agent_nodes.py
- fix_generator.py
- parse_unified_diff
- App.jsx
- get_file_content
- app/main.py
- test_create_pr_node_pushes_real_updated_files
- patch_applier.py
- Query Router (Symbol/path vs conceptual)
- _ScopedBranchVisitor
- typing
- runner/main.py
- test_github_write_guard.py
- RunDetailPage.jsx
- get_pool
- manager.py
- classify_python_file
- test_phase10_runner.py
- repos.py
- test_github_and_repos.py
- json
- classify_python_source
- generate_tests (pytest/hypothesis or vitest/jest)
- backend/tests/test_full_audit_invariants.py
- Phase 13: Security & Hardening Self-Audit
- gateway.py
- documentation.py
- ConnectionHub
- backend/tests/test_review_regressions.py
- test_decide_approval_confirm_pr_rejects_concurrent_duplicate
- fastapi_testclient
- SandboxWorkspace
- register_exception_handlers
- rules
- tracing.py
- test_get_repos_endpoint_syncs_and_returns_chunk_count
- runner.py
- migrate.py
- langgraph_memory.py
- _FakeCursor
- SlidingWindowRateLimiter
- test_human_approval_does_not_fallback_to_mutable_last_indexed_sha
- claim_approved_run_for_write
- test_human_approval_node_fails_cleanly_on_stale_commit
- chunker.py
- ReviewReportPage.jsx
- dependencies
- run_eval.py
- scripts
- test_completed_nonzero_exit_separates_status_from_passed
- sandbox.py
- branch_counter.py
- _normalize_hunk_headers
- run_docker_job
- _build_path_filter_sql
- run_forever
- vercel.json
- eslint.config.mjs

## God Nodes (most connected - your core abstractions)
1. `AppError` - 125 edges
2. `get_pool()` - 66 edges
3. `ModelSpec` - 35 edges
4. `parse_unified_diff()` - 35 edges
5. `SandboxWorkspace` - 31 edges
6. `RunnerStateStore` - 31 edges
7. `invoke_chat()` - 30 edges
8. `HierarchicalRateLimiter` - 30 edges
9. `apiRequest()` - 27 edges
10. `fix_generator_node()` - 26 edges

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

## Communities (103 total, 25 thin omitted)

### Community 0 - "phase1.test.jsx"
Cohesion: 0.25
Nodes (10): DiffViewer(), downloadFullDiff(), MAX_DIFF_LINES, RepoSelector(), RunnerStatusBadge(), STATUS_META, RUN_BADGE, lucide-react (+2 more)

### Community 1 - "security.py"
Cohesion: 0.09
Nodes (18): auth_logout(), auth_me(), create_ws_ticket(), github_callback(), github_login(), _assert_allowlisted_session(), cookie_kwargs(), delete_cookie_kwargs() (+10 more)

### Community 2 - "test_core.py"
Cohesion: 0.07
Nodes (17): Settings, configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, clear_client_cache(), _reset_gateway_client_cache(), test_mask_secrets_redacts_json_and_quoted_values_with_spaces() (+9 more)

### Community 3 - "Frontend Packages & Tooling"
Cohesion: 0.10
Nodes (27): devDependencies, eslint@^9.17.0, @eslint/js@^9.39.5, eslint-plugin-react-hooks@^7.1.1, eslint-plugin-react-refresh@^0.5.8, globals@^17.15.0, jsdom@^31.3.0, @testing-library/jest-dom@^8.0.0 (+19 more)

### Community 4 - "5. Docker Run (Allowlisted exec array, --network none, RO, 120s)"
Cohesion: 0.22
Nodes (9): 3. Atomic Claim (POST /runner/jobs/claim FOR UPDATE SKIP LOCKED), 5. Docker Run (Allowlisted exec array, --network none, RO, 120s), Heartbeat Loop (Every 15s, renews 60s Neon lease), Idempotent Result Write (job.result guarded by idempotency_key), Live Log Streaming (WSS job.log -> UI /ws/ui), 1. Persist Job (execution_jobs row, idempotency_key), 4. Pre-Flight (realpath check + AST branch counter), Reconnect & Cancel (runner.sync, job.cancel, RUNNER_OFFLINE) (+1 more)

### Community 5 - "Backend & Frontend Dependencies"
Cohesion: 0.06
Nodes (28): FastAPI + Uvicorn + Pydantic Dependencies, LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith, psycopg + pgvector Dependencies, tree-sitter AST Parser Dependencies, Frontend HTML Entrypoint (index.html), /src/main.jsx Entry Script, Atomic Job Claiming (FOR UPDATE SKIP LOCKED), Deterministic 10-Branch AST Gate for CrossHair (+20 more)

### Community 6 - "pytest"
Cohesion: 0.05
Nodes (37): _build_client(), _classify_error(), _extract_tokens(), _get_provider_key(), invoke_chat(), HierarchicalRateLimiter, build_chat_registry(), ModelSpec (+29 more)

### Community 7 - "DevPilot AI Project Memory & Progress"
Cohesion: 0.39
Nodes (8): ADR-001: Defer Redis in v1 (PostgreSQL + In-Process Coordination), ADR-002: Hybrid Neon-Backed Job Queue + Outbound WS & Docker Sandbox, ADR-003: Unified Neon PostgreSQL Memory & Hybrid AST-Aware pgvector RAG, ADR-004: Centralized Hierarchical LLM Gateway (Gemini, Groq, NVIDIA), ADR-005: Single LangGraph StateGraph, Testing Subgraph, and Split MCP Boundary, ADR-006: Three-Tier Testing (Static, Concolic w/ 10-Branch Cap, Dynamic) & LangSmith, DevPilot AI Project Memory & Progress, DevPilot AI Setup & Documentation Map

### Community 8 - "analyze_failures (Classify & Retry if iter < 3)"
Cohesion: 0.24
Nodes (10): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), AST Branch Counter (<= 10 branches gate), create_branch_and_pr (Write-Gated GitHub MCP), dispatch_docker_job (Isolated --network none), documentation_node (Conditional), END (PR URL or Report only), human_approval (LangGraph interrupt & PostgresSaver) (+2 more)

### Community 9 - "content_hash (SHA check in Neon)"
Cohesion: 0.33
Nodes (7): content_hash (SHA check in Neon), File Filtering (Skip binaries, node_modules, lockfiles), Gemini Embed (Via LLM Gateway), GitHub MCP (Read-only Adapter), Metadata Extract (symbol_name/type, imports, file_path), Neon PostgreSQL code_chunks Table (pgvector HNSW + tsvector GIN + B-Tree), tree-sitter AST (Python, JS/JSX, TS, SQL chunks)

### Community 10 - "testing_subgraph.py"
Cohesion: 0.11
Nodes (12): compute_patch_hash(), compute_verification_status(), _detect_context_extensions(), _enqueue_and_poll_jobs(), _get_or_create_wake_event(), _is_run_cancelled(), run_testing_cycle(), _select_language_jobs() (+4 more)

### Community 12 - "GitHub OAuth Login Flow"
Cohesion: 0.40
Nodes (5): Allowlist Gate (ALLOWED_GITHUB_USER_ID), GitHub Callback (Verify CSRF & Exchange Token), Owner Clicks Login (GET /api/auth/login), Persist & Encrypt Token in Neon PostgreSQL, Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)

### Community 13 - "HITL Approval & PR Gate"
Cohesion: 0.40
Nodes (5): API Updates DB (POST /runs/:id/approval), GitHub PR (New Branch Only, Never Main), Graph Pauses (LangGraph interrupt & Neon Checkpoint), MCP Double-Check (Write-Gated Tool Verifies DB Approval), Owner Reviews Diff (ApprovalPage UI)

### Community 14 - "Core Documentation & Contracts"
Cohesion: 0.40
Nodes (5): DevPilot AI Platform, docs/diagrams/system-architecture.svg, architecture.md, decisions.md, Three-Bucket Finding Honesty Contract

### Community 15 - "steps"
Cohesion: 0.10
Nodes (26): defaults, runs-on, steps, run, defaults, runs-on, steps, jobs (+18 more)

### Community 16 - "Runner WebSocket Auth Channel"
Cohesion: 0.67
Nodes (3): Constant-Time Verify (hmac.compare_digest), Trusted Job Channel (runner.sync, heartbeat, job.log, job.result), Windows 11 Runner (WSS /ws/runner Bearer RUNNER_AUTH_TOKEN)

### Community 17 - "AppError"
Cohesion: 0.20
Nodes (6): AppError, _parse_next_link(), _validate_repo_full_name(), test_parse_next_link_rejects_untrusted_host(), test_validate_repo_full_name_rejects_url_metacharacters(), test_github_write_sanitizes_internal_exception_message()

### Community 18 - "test_fix_and_routing_regressions.py"
Cohesion: 0.09
Nodes (13): _build_unified_diff_from_edits(), FileEdit, _interpret_completed_job(), test_interpret_completed_job_preserves_stdout_tail_when_stderr_present(), test_aggregate_report_deduplicates_execution_limitations(), test_build_unified_diff_from_edits_catches_truncated_jsx(), test_build_unified_diff_from_edits_is_deterministic_and_strict(), test_build_unified_diff_preserves_trailing_blank_context_lines() (+5 more)

### Community 19 - "main_graph.py"
Cohesion: 0.17
Nodes (14): build_main_graph(), _combined_diff(), confirm_pr_node(), create_pr_node(), get_compiled_graph(), human_approval_node(), _route_after_approval(), _route_after_confirm_pr() (+6 more)

### Community 21 - "test_db.py"
Cohesion: 0.11
Nodes (9): prune_old_checkpoints(), _reset_pool_state(), test_acquire_thread_lock_serializes_same_thread(), worker(), test_init_pool_concurrency_creates_single_pool(), test_init_pool_does_not_retry_permanent_error(), test_init_pool_failure_resets_global_pool_and_closes(), test_langgraph_checkpointer_and_store_share_app_pool() (+1 more)

### Community 22 - "backend/tests/test_audit_fixes.py"
Cohesion: 0.13
Nodes (17): chunk_source(), should_index_file(), test_bug_detection_sorts_static_findings_by_severity(), test_chunk_source_caps_minified_single_line_file_to_max_chunk_chars(), test_chunk_source_preserves_top_level_code_alongside_symbols(), test_cookie_kwargs_production_case_insensitive(), test_devpilot_state_declares_gateway_meta(), test_get_file_content_allows_valid_empty_file() (+9 more)

### Community 23 - "test_executor.py"
Cohesion: 0.14
Nodes (11): _load_trusted_image(), _make_complex_python_source(), test_create_timeout_attempts_container_cleanup(), test_invalid_timeout_rejected(), test_load_trusted_image_rejects_non_dict_and_flag_like_values(), test_load_trusted_image_requires_pinned_file_in_production(), test_python_concolic_filters_targets_and_reports_skipped_functions(), test_python_concolic_skips_docker_when_all_functions_exceed_branch_cap() (+3 more)

### Community 25 - "container_manager.py"
Cohesion: 0.09
Nodes (21): check_docker_available(), execute_container_lifecycle(), inspect_container_state(), _is_daemon_unavailable(), _is_daemon_unavailable_error(), _is_image_missing_error(), _parse_exit_code(), _read_stream_bounded() (+13 more)

### Community 27 - "LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)"
Cohesion: 0.20
Nodes (11): Query Input (From codebase_node or user prompt), AsyncPostgresSaver (LangGraph Checkpoints), AsyncPostgresStore (Long-Term Memory Namespaces), Centralized LLM Gateway (Token Buckets & Fallback), External Services (GitHub, Groq, NVIDIA, Gemini, LangSmith), FastAPI REST API (Render Cloud), GitHub MCP Adapter (Read-only & Write-gated), Hybrid RAG Service (tree-sitter + Exact SQL + RRF) (+3 more)

### Community 30 - "test_rag_indexer_retriever.py"
Cohesion: 0.17
Nodes (16): CodeChunk, _activate_generation(), index_chunks(), validate_and_format_vector(), _make_chunk(), _mock_pool(), test_hybrid_search_falls_back_to_symbol_and_lexical_when_embedding_fails(), test_hybrid_search_handles_empty_embedding_list_gracefully() (+8 more)

### Community 31 - "test_phase8_graph.py"
Cohesion: 0.05
Nodes (14): _FakePool, test_cancelled_run_short_circuits_after_static_scan_and_in_agents(), test_create_pr_node_returns_existing_pr_url_idempotently(), test_enqueue_and_poll_cancels_pending_jobs_when_runner_offline(), test_execute_run_marks_whitespace_only_patch_completed(), test_fix_generator_prioritizes_newest_verified_failure_over_older_findings(), fake_invoke(), test_interpret_completed_job_separates_execution_from_test_outcome() (+6 more)

### Community 32 - "Provider API Call (Gemini, Groq, NVIDIA)"
Cohesion: 0.22
Nodes (11): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+3 more)

### Community 33 - "Local Execution Agent (Python, Windows 11)"
Cohesion: 0.40
Nodes (5): Docker Desktop Sandbox (Isolated Untrusted Execution), Local Execution Agent (Python, Windows 11), Owner Browser (Allowlisted GitHub OAuth), React 18 + Vite 6 SPA (Vercel), WebSocket Hub (In-Memory: /ws/ui & /ws/runner)

### Community 34 - "RunnerStateStore"
Cohesion: 0.14
Nodes (8): LocalJobRecord, RunnerStateStore, test_state_store_equal_fencing_token_does_not_overwrite_uploaded(), test_state_store_prevents_late_result_overwriting_dropped_and_stale_restart(), test_build_sync_payload_classifies_recovered_containers(), test_state_store_persists_across_restart(), test_upload_pending_result_keeps_outbox_when_backend_down(), test_state_store_clears_result_json_and_prunes_old_rows()

### Community 35 - "001_init.sql"
Cohesion: 0.17
Nodes (17): approvals, code_chunks, execution_jobs, idx_chunks_embedding, idx_chunks_fts, idx_chunks_repo_hash, idx_chunks_symbol, idx_jobs_claimable (+9 more)

### Community 36 - "apiRequest"
Cohesion: 0.16
Nodes (15): apiRequest(), INDEX_BADGE, RepoCard(), AuthProvider(), ApprovalPage(), pollForStep2(), submitDecision(), handleSubmit() (+7 more)

### Community 37 - "github_read.py"
Cohesion: 0.14
Nodes (13): get_repo_archive_files(), _github_get(), _GitHubRefObject, GitHubRefResponse, GitHubRepoItem, GitHubTreeEntry, GitHubTreeResponse, _headers() (+5 more)

### Community 38 - "test_agent_nodes.py"
Cohesion: 0.25
Nodes (14): FindingDraft, Subtask, TaskPlanOutput, test_aggregate_report_node_deduplicates_findings_safely(), test_aggregate_report_node_downgrades_spoofed_verified_failures(), test_bug_and_review_nodes_generate_ids_and_force_hypothesis(), test_codebase_node_verifies_ownership_and_handles_none_query(), test_documentation_node_generates_summary_doc_when_llm_returns_no_changes() (+6 more)

### Community 39 - "fix_generator.py"
Cohesion: 0.21
Nodes (7): pack_context_chunks(), _compact_findings_for_prompt(), _extract_paths_from_findings(), _finding_priority(), fix_generator_node(), _wrap_untrusted(), test_fix_generator_preserves_static_finding_evidence_and_paths()

### Community 40 - "parse_unified_diff"
Cohesion: 0.18
Nodes (13): apply_file_patch(), parse_unified_diff(), test_apply_file_patch_pure_insertion_after_line_n(), test_apply_adds_trailing_newline_when_patch_transitions_from_no_eof_nl(), test_apply_multi_hunk_same_file(), test_apply_preserves_crlf_line_endings(), test_apply_realigns_only_unique_verbatim_hunk_match(), test_apply_rejects_context_and_deletion_mismatch() (+5 more)

### Community 41 - "App.jsx"
Cohesion: 0.17
Nodes (15): API_BASE, formatErrorDetail(), getLoginUrl(), getWsBaseUrl(), App(), ProtectedRoute(), AuthContext, useAuth() (+7 more)

### Community 42 - "get_file_content"
Cohesion: 0.17
Nodes (8): _load_base_files_for_state(), _fetch_and_chunk(), get_job_workspace(), create_github_client(), get_file_content(), get_repo_tree(), list_user_repos(), _use_client()

### Community 43 - "app/main.py"
Cohesion: 0.10
Nodes (10): check_db_health(), _extract_client_ip(), health(), health_ready(), _is_trusted_http_origin(), _match_rate_limit_rule(), _normalize_origin(), security_and_rate_limit_middleware() (+2 more)

### Community 44 - "test_create_pr_node_pushes_real_updated_files"
Cohesion: 0.22
Nodes (3): test_build_files_pins_fetch_to_expected_commit_sha(), test_build_files_rejects_missing_or_stale_commit_sha(), test_create_pr_node_pushes_real_updated_files()

### Community 45 - "patch_applier.py"
Cohesion: 0.15
Nodes (8): _validate_commit_paths(), _apply_with_client(), build_files_to_commit_from_diff(), FilePatch, _normalize_lines(), PatchHunk, _split_preserving_meta(), _strip_diff_prefix()

### Community 46 - "Query Router (Symbol/path vs conceptual)"
Cohesion: 0.38
Nodes (7): Context Build (Format chunks + file_path:start-end), Exact SQL Lookup (repo_id + symbol_name / file_path), Graph State (retrieved_chunk_ids + summary), pgvector HNSW Search (Cosine Similarity), Postgres FTS (GIN tsvector keyword match), Query Router (Symbol/path vs conceptual), RRF Fusion (Merge + deduplicate rank scores)

### Community 48 - "typing"
Cohesion: 0.12
Nodes (17): codebase_node(), _deduplicate_contained_chunks(), _extract_path_filter(), plan_task_node(), parse_uuid(), verify_repo_ownership(), get_store(), lessons_namespace() (+9 more)

### Community 49 - "runner/main.py"
Cohesion: 0.12
Nodes (10): build_sync_payload(), _execute_claimed_job(), fetch_job_workspace(), _flush_outbox(), _handle_sync_ack(), _parse_json_dict(), _recover_existing_job(), RunnerSettings (+2 more)

### Community 50 - "test_github_write_guard.py"
Cohesion: 0.06
Nodes (21): _call_mcp_tool(), compute_changeset_digest(), create_branch_commit_and_pr(), _extract_mcp_payload(), _mcp_headers(), _split_repo(), _validate_required_tools(), _FakeConn (+13 more)

### Community 51 - "RunDetailPage.jsx"
Cohesion: 0.22
Nodes (12): isSafeHttpUrl(), AgentTimeline(), StatusIcon(), STEPS, Layout(), LogViewer(), useRunnerStatus(), DashboardPage() (+4 more)

### Community 52 - "get_pool"
Cohesion: 0.17
Nodes (20): cancel_run(), create_run(), CreateRunRequest, decide_approval(), _emit_node_update(), _execute_run(), get_approval(), get_report() (+12 more)

### Community 53 - "manager.py"
Cohesion: 0.24
Nodes (7): estimate_message_tokens(), _extract_message_text(), _format_untrusted_memory(), trim_conversation_history(), sanitize_memory_text(), test_estimate_message_tokens_counts_characters_not_messages(), test_trim_conversation_history_respects_token_budget()

### Community 55 - "test_phase10_runner.py"
Cohesion: 0.13
Nodes (11): JobResultBody, SyncJobItem, _FakeConn, _FakeCursor, _FakePool, test_parse_valid_uuids_ignores_malformed_values(), test_reconcile_runner_sync_decisions(), test_submit_result_fails_retryable_infra_error_when_exhausted() (+3 more)

### Community 56 - "repos.py"
Cohesion: 0.20
Nodes (8): _can_skip_unchanged_index(), _get_github_token(), get_repo_index_status(), get_repos(), _mark_index_unchanged_complete(), _run_indexing_job(), trigger_index(), decrypt_token()

### Community 57 - "test_github_and_repos.py"
Cohesion: 0.17
Nodes (11): get_branch_head_sha(), _mock_response(), test_can_skip_unchanged_index_rejects_stale_model_or_missing_generation(), test_get_branch_head_sha_retries_transient_503_and_maps_401(), test_get_branch_head_sha_timeout_maps_to_504(), test_get_file_content_strict_utf8_and_encoding_check(), test_get_repo_tree_preserves_truncated_flag(), test_github_read_rejects_repo_and_path_traversal_before_http_call() (+3 more)

### Community 58 - "json"
Cohesion: 0.15
Nodes (9): build_result_submission(), _serialized_byte_len(), _trim_result_json_to_budget(), _trim_text_to_drop_bytes(), sweep_orphaned_sandboxes(), test_result_mapper_rejects_bool_exit_code(), test_result_mapper_separates_completed_from_infra_errors(), test_result_mapper_trims_escaped_output_under_backend_cap() (+1 more)

### Community 59 - "classify_python_source"
Cohesion: 0.23
Nodes (11): classify_python_source(), test_branch_cap_boundary_10_eligible_11_skipped(), test_branch_cap_boundary_values(), test_branch_cap_property_based_hypothesis(), check_invariant(), test_match_case_and_comprehension_and_boolop_counted(), test_negative_cap_rejected(), test_nested_class_and_lambda_excluded_from_outer() (+3 more)

### Community 60 - "generate_tests (pytest/hypothesis or vitest/jest)"
Cohesion: 0.33
Nodes (7): bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), generate_tests (pytest/hypothesis or vitest/jest), plan_task (Manager), START (User prompt + repo_id), static_scan_job (Docker: ruff, mypy, bandit, eslint, semgrep)

### Community 61 - "backend/tests/test_full_audit_invariants.py"
Cohesion: 0.19
Nodes (10): aggregate_report_node(), _classify_finding(), _finding_dedup_key(), test_compute_retrieval_metrics_rejects_non_positive_top_k(), test_finding_dedup_key_preserves_distinct_verified_failures(), test_interpret_completed_job_fails_closed_on_malformed_fields_with_passed_true(), test_mask_secrets_redacts_postgres_url_password(), test_new_file_patch_rejects_existing_path() (+2 more)

### Community 62 - "Phase 13: Security & Hardening Self-Audit"
Cohesion: 0.22
Nodes (8): 1. Static Analysis Summary, 2. Test Suite Verification, 3. Dependency Vulnerability Audits, 4. Secret & `.env` Hygiene, 5. Reviewed `#nosec` Annotations, 6. Phase 13 Completion Checklist, Backend `pip-audit` Findings (Deferred Major-Version Upgrades), Phase 13: Security & Hardening Self-Audit

### Community 63 - "gateway.py"
Cohesion: 0.13
Nodes (6): _build_embedder(), _embed_batch(), embed_texts(), _jitter(), _key_fingerprint(), _cleanup_failed_generation()

### Community 64 - "documentation.py"
Cohesion: 0.24
Nodes (4): _build_change_summary_doc_diff(), _build_new_file_unified_diff(), documentation_node(), _format_findings_section()

### Community 65 - "ConnectionHub"
Cohesion: 0.17
Nodes (4): ConnectionHub, test_hub_clear_runner_returns_false_for_stale_socket(), test_notify_runner_does_not_clear_replacement_socket(), test_broadcast_ui_sends_concurrently_and_drops_dead_sockets()

### Community 66 - "backend/tests/test_review_regressions.py"
Cohesion: 0.21
Nodes (13): bug_detection_node(), _format_static_findings(), _wrap_untrusted(), code_review_node(), _format_static_findings(), _wrap_untrusted(), pack_context_batches(), FindingItem (+5 more)

### Community 67 - "test_decide_approval_confirm_pr_rejects_concurrent_duplicate"
Cohesion: 0.15
Nodes (3): ApprovalDecisionRequest, test_approval_decision_request_validates_branch_and_title(), test_decide_approval_confirm_pr_rejects_concurrent_duplicate()

### Community 68 - "fastapi_testclient"
Cohesion: 0.36
Nodes (4): test_cross_origin_state_change_rejected_with_csrf_error(), test_health_liveness_is_ok(), test_security_headers_attached_to_responses(), test_unauthenticated_protected_route_returns_401()

### Community 69 - "SandboxWorkspace"
Cohesion: 0.18
Nodes (7): SandboxWorkspace, test_context_manager_cleans_up_on_exception(), test_prepare_files_writes_safely_inside_sandbox(), test_resolve_safe_path_blocks_symlink_escape(), test_resolve_safe_path_blocks_traversal_and_absolute_paths(), test_root_property_is_immutable(), test_validate_root_rejects_cleaned_workspace()

### Community 70 - "register_exception_handlers"
Cohesion: 0.18
Nodes (5): register_exception_handlers(), request_validation_error_handler(), validation_error_handler(), _sanitize_validation_errors(), test_validation_error_handler_sanitizes_non_serializable_ctx()

### Community 71 - "rules"
Cohesion: 0.17
Nodes (12): pattern, pattern, pattern-either, pattern-not, rules, id, languages, message (+4 more)

### Community 72 - "tracing.py"
Cohesion: 0.24
Nodes (3): _sanitize_trace_dict(), sanitize_trace_payload(), traceable_redacted()

### Community 73 - "test_get_repos_endpoint_syncs_and_returns_chunk_count"
Cohesion: 0.18
Nodes (4): _auth_cookie(), test_get_repo_index_status_is_db_only_and_reports_stale_flag(), test_get_repos_endpoint_syncs_and_returns_chunk_count(), test_trigger_index_returns_202_and_409_on_conflict()

### Community 74 - "runner.py"
Cohesion: 0.10
Nodes (23): claim_job(), _compute_infra_retry_delay(), _get_run_owner_id(), _is_allowed_ws_origin(), JobStartBody, mark_job_running(), _normalize_origin(), _parse_valid_uuids() (+15 more)

### Community 76 - "langgraph_memory.py"
Cohesion: 0.14
Nodes (6): get_checkpointer(), setup_langgraph_tables(), close_pool(), init_pool(), _safe_close(), lifespan()

### Community 80 - "claim_approved_run_for_write"
Cohesion: 0.29
Nodes (3): approve_run_changes(), claim_approved_run_for_write(), revoke_run_approval()

### Community 82 - "chunker.py"
Cohesion: 0.21
Nodes (5): walk(), _extract_symbol_name(), _hash(), _line_fallback(), _emit_chunk()

### Community 83 - "ReviewReportPage.jsx"
Cohesion: 0.48
Nodes (5): cleanFixText(), FindingCard(), ReviewReportPage(), SEVERITY_ORDER, sortFindingsBySeverity()

### Community 84 - "dependencies"
Cohesion: 0.29
Nodes (7): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, react-dom

### Community 85 - "run_eval.py"
Cohesion: 0.11
Nodes (16): configure_langsmith_tracing(), redact_text(), compare_with_baseline(), compute_retrieval_metrics(), evaluate(), main(), _normalize_path(), _print_summary() (+8 more)

### Community 86 - "scripts"
Cohesion: 0.29
Nodes (7): scripts, build, dev, lint, preview, test, test:watch

### Community 90 - "_normalize_hunk_headers"
Cohesion: 0.50
Nodes (3): _normalize_hunk_headers(), test_normalize_hunk_headers_fixes_off_by_one_counts_without_weakening_validation(), test_normalize_hunk_headers_preserves_invalid_lines_for_strict_rejection()

### Community 91 - "run_docker_job"
Cohesion: 0.12
Nodes (10): ContainerResult, build_create_args(), _collect_concolic_admission(), JobSpec, run_docker_job(), validate_timeout(), test_concolic_counterexamples_count_matches_output(), test_concolic_does_not_target_mixed_file_with_skipped_function() (+2 more)

### Community 92 - "_build_path_filter_sql"
Cohesion: 0.50
Nodes (3): _build_path_filter_sql(), _escape_like(), test_build_path_filter_sql_escapes_wildcards_and_rejects_traversal()

### Community 93 - "run_forever"
Cohesion: 0.21
Nodes (8): _safe_container_name(), is_docker_healthy(), run_forever(), _claim_serialized(), _heartbeat(), _listen(), _send_job_log(), test_safe_container_name_avoids_collisions()

## Knowledge Gaps
- **43 isolated node(s):** `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)`, `Graph Pauses (LangGraph interrupt & Neon Checkpoint)`, `Three-Bucket Finding Honesty Contract` (+38 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 589 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **25 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `AppError` connect `AppError` to `security.py`, `pytest`, `test_fix_and_routing_regressions.py`, `main_graph.py`, `backend/tests/test_audit_fixes.py`, `test_rag_indexer_retriever.py`, `test_phase8_graph.py`, `github_read.py`, `fix_generator.py`, `parse_unified_diff`, `get_file_content`, `test_create_pr_node_pushes_real_updated_files`, `patch_applier.py`, `typing`, `test_github_write_guard.py`, `get_pool`, `repos.py`, `test_github_and_repos.py`, `backend/tests/test_full_audit_invariants.py`, `gateway.py`, `documentation.py`, `test_decide_approval_confirm_pr_rejects_concurrent_duplicate`, `runner.py`, `claim_approved_run_for_write`, `test_human_approval_node_fails_cleanly_on_stale_commit`, `_normalize_hunk_headers`?**
  _High betweenness centrality (0.104) - this node is a cross-community bridge._
- **Are the 39 inferred relationships involving `AppError` (e.g. with `_build_change_summary_doc_diff()` and `documentation_node()`) actually correct?**
  _`AppError` has 39 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Owner Clicks Login (GET /api/auth/login)`, `Session Cookie (HttpOnly, Secure, SameSite=Lax -> Vercel SPA)`, `GitHub PR (New Branch Only, Never Main)` to the rest of the system?**
  _43 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `security.py` be split into smaller, more focused modules?**
  _Cohesion score 0.09446693657219973 - nodes in this community are weakly interconnected._
- **Why does `get_pool()` connect `get_pool` to `security.py`, `pytest`, `testing_subgraph.py`, `main_graph.py`, `test_db.py`, `test_rag_indexer_retriever.py`, `fix_generator.py`, `get_file_content`, `app/main.py`, `typing`, `repos.py`, `gateway.py`, `runner.py`, `langgraph_memory.py`, `claim_approved_run_for_write`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `ModelSpec` (e.g. with `_build_client()` and `_embed_batch()`) actually correct?**
  _`ModelSpec` has 3 INFERRED edges - model-reasoned connections that need verification._
- **Should `test_core.py` be split into smaller, more focused modules?**
  _Cohesion score 0.07188160676532769 - nodes in this community are weakly interconnected._