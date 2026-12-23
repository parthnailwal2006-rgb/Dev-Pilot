# Graph Report - DevPilot  (2026-12-21)

## Corpus Check
- 64 files · ~67,836 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 446 nodes · 726 edges · 41 communities (18 shown, 23 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 17 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Frontend Pages & API Client
- Backend Auth & OAuth
- Backend Config, Logging & Errors
- Frontend Packages & Tooling
- LLM Gateway & Quota Protection
- Backend & Frontend Dependencies
- ADRs, Agents & Backend Design
- High-Level System Architecture
- LangGraph Agent Orchestration
- AST Chunking & Hybrid RAG
- Local Docker Runner & Testing
- WebSocket Bridge & Session ADRs
- GitHub OAuth Login Flow
- HITL Approval & PR Gate
- Core Documentation & Contracts
- Neon Pool & Memory Checkpointing
- Runner WebSocket Auth Channel
- Design & Planning Docs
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

## God Nodes (most connected - your core abstractions)
1. `apiRequest()` - 21 edges
2. `Layout()` - 17 edges
3. `react-router-dom` - 14 edges
4. `react` - 13 edges
5. `react-hot-toast` - 13 edges
6. `App()` - 12 edges
7. `github_callback()` - 11 edges
8. `Settings` - 11 edges
9. `AppError` - 11 edges
10. `lucide-react` - 11 edges

## Surprising Connections (you probably didn't know these)
- `FastAPI + Uvicorn + Pydantic Dependencies` --implements--> `FastAPI Backend (Render)`  [INFERRED]
  backend/requirements.txt → interview.md
- `LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith` --implements--> `LangGraph Orchestrator (StateGraph)`  [INFERRED]
  backend/requirements.txt → interview.md
- `tree-sitter AST Parser Dependencies` --implements--> `Hybrid AST-Aware RAG Service`  [INFERRED]
  backend/requirements.txt → interview.md
- `Local Runner Dependencies (websockets, httpx, pydantic, docker, pytest)` --implements--> `Local Execution Agent (Windows 11)`  [INFERRED]
  local-runner/requirements.txt → interview.md
- `LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith` --implements--> `Centralized Hierarchical LLM Gateway`  [INFERRED]
  backend/requirements.txt → interview.md

## Import Cycles
- None detected.

## Communities (41 total, 23 thin omitted)

### Community 0 - "Frontend Pages & API Client"
Cohesion: 0.08
Nodes (51): API_BASE, apiRequest(), getLoginUrl(), getWsBaseUrl(), App(), AgentTimeline(), StatusIcon(), STEPS (+43 more)

### Community 1 - "Backend Auth & OAuth"
Cohesion: 0.06
Nodes (19): auth_logout(), auth_me(), github_callback(), github_login(), AppError, register_exception_handlers(), cookie_kwargs(), decrypt_token() (+11 more)

### Community 2 - "Backend Config, Logging & Errors"
Cohesion: 0.08
Nodes (15): Settings, configure_logging(), JsonFormatter, mask_secrets(), SecretMaskingFilter, health(), lifespan(), _base_env_kwargs() (+7 more)

### Community 3 - "Frontend Packages & Tooling"
Cohesion: 0.06
Nodes (41): dependencies, lucide-react@^0.469.0, react@^18.3.1, react-dom@^18.3.1, react-hot-toast@^2.6.1, react-router-dom@^7.1.1, devDependencies, eslint@^9.17.0 (+33 more)

### Community 4 - "LLM Gateway & Quota Protection"
Cohesion: 0.06
Nodes (36): Agent / RAG Request (gateway.invoke / gateway.embed), Capability Filter (tool_calling, json_mode, structured_output), 429 Daily (RPD/TPD exhausted_until in Neon), Fail Fast (No Eligible Model or Quotas Exhausted), Model Registry (Env: provider, model_id, tier, limits), Neon quota_usage (Persisted Daily RPD/TPD), 401 / 400 / Schema Error (Fail Immediately), Provider API Call (Gemini, Groq, NVIDIA) (+28 more)

### Community 5 - "Backend & Frontend Dependencies"
Cohesion: 0.06
Nodes (28): FastAPI + Uvicorn + Pydantic Dependencies, LangChain + LangGraph + Checkpoint Postgres + Providers + LangSmith, psycopg + pgvector Dependencies, tree-sitter AST Parser Dependencies, Frontend HTML Entrypoint (index.html), /src/main.jsx Entry Script, Atomic Job Claiming (FOR UPDATE SKIP LOCKED), Deterministic 10-Branch AST Gate for CrossHair (+20 more)

### Community 6 - "ADRs, Agents & Backend Design"
Cohesion: 0.08
Nodes (27): AppError & Exception Handlers (errors.py), Bug Detection Agent (bug_detection_node), Code Review Agent (code_review_node), Codebase Agent (codebase_node), DevPilotState (state.py), Documentation Agent (documentation_node), LLM Gateway invoke_chat & embed_texts (gateway.py), GitHub Read-Only MCP & /api/repos (github_read.py, repos.py) (+19 more)

### Community 7 - "High-Level System Architecture"
Cohesion: 0.11
Nodes (28): Backend FastAPI Server (Render Single Instance), Isolated Docker Desktop Sandbox (--network none), Frontend React Vite SPA (Vercel), GitHub MCP (Read-Only and Write-Gated), DevPilot AI High-Level Architecture, Hybrid RAG Service (Exact SQL + pgvector + tsvector RRF), LangGraph Multi-Agent StateGraph & Testing Subgraph, Centralized Hierarchical LLM Gateway (+20 more)

### Community 8 - "LangGraph Agent Orchestration"
Cohesion: 0.15
Nodes (17): aggregate_report (Verified/Static/Hypotheses), analyze_failures (Classify & Retry if iter < 3), AST Branch Counter (<= 10 branches gate), bug_detection_node (Parallel), code_review_node (Parallel), codebase_node (Exact SQL + Hybrid RRF RAG), create_branch_and_pr (Write-Gated GitHub MCP), dispatch_docker_job (Isolated --network none) (+9 more)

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

## Knowledge Gaps
- **76 isolated node(s):** `ConnectionHub (backend/app/ws/hub.py)`, `Local Runner Outbound WSS Client (local-runner/runner/main.py)`, `Phase 14: Integration & Production Deployment`, `Three-Bucket Finding Honesty Contract`, `architecture.md` (+71 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 153 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `LangGraph Orchestrator (StateGraph + Testing Subgraph + HITL)` connect `LLM Gateway & Quota Protection` to `LangGraph Agent Orchestration`?**
  _High betweenness centrality (0.017) - this node is a cross-community bridge._
- **What connects `ConnectionHub (backend/app/ws/hub.py)`, `Local Runner Outbound WSS Client (local-runner/runner/main.py)`, `Phase 14: Integration & Production Deployment` to the rest of the system?**
  _76 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Frontend Pages & API Client` be split into smaller, more focused modules?**
  _Cohesion score 0.08202323991797676 - nodes in this community are weakly interconnected._
- **Why does `react` connect `Frontend Pages & API Client` to `Frontend Packages & Tooling`?**
  _High betweenness centrality (0.010) - this node is a cross-community bridge._
- **Should `Backend Auth & OAuth` be split into smaller, more focused modules?**
  _Cohesion score 0.06233766233766234 - nodes in this community are weakly interconnected._
- **Why does `react-hot-toast` connect `Frontend Pages & API Client` to `Frontend Packages & Tooling`?**
  _High betweenness centrality (0.009) - this node is a cross-community bridge._
- **Should `Backend Config, Logging & Errors` be split into smaller, more focused modules?**
  _Cohesion score 0.08115942028985507 - nodes in this community are weakly interconnected._