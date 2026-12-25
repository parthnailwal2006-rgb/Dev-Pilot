# Architecture Decision Records (ADRs) — DevPilot AI

All significant architectural decisions are recorded here **only after** scoring `>= 8/10` and receiving mutual acceptance from both user and architect mentor.

---

## ADR-001: Defer Redis in v1 (Use PostgreSQL + In-Process Coordination)

1. **ADR ID and Title:** `ADR-001` — Defer Redis in v1
2. **Status:** Accepted *(Score: 9.3 / 10)*
3. **Context:** DevPilot AI is a single-user portfolio/interview platform deployed with a React/Vite frontend on Vercel, a single-instance FastAPI backend on Render, Neon PostgreSQL (free tier, SSL), and a local Docker Desktop execution agent on Windows 11. Redis was proposed for 8 potential use cases: LLM response caching, embedding caching, distributed rate limiting, agent coordination, temporary task state, WebSocket connection management, distributed locks, and job queues.
4. **Decision:** Do **not** introduce Redis in v1. Handle all 8 concerns with existing components:
   - **LLM response caching:** Optional Postgres table (hash-keyed) only if needed.
   - **Embedding caching:** Postgres keyed by `(content_hash, commit_sha)`.
   - **Rate limiting:** In-process `asyncio` token bucket per `(provider, model)` + persisted daily quota counters in Neon to survive Render restarts.
   - **Agent coordination & task state:** LangGraph typed state + `PostgresSaver` + `execution_jobs` table.
   - **WebSocket connection management:** In-memory `runner_id -> WebSocket` map on the single Render backend instance + `last_heartbeat_at` timestamp in Postgres.
   - **Distributed locks & job queues:** Postgres `SELECT ... FOR UPDATE SKIP LOCKED` and advisory locks (`pg_advisory_lock`) with job leases.
   - **User session:** Signed HTTP-only JWT/session cookie (with encrypted GitHub OAuth tokens stored in Postgres if needed).
   - Keep caching and rate-limiting behind clean Python interfaces so Redis can be added as an optional adapter later without rewriting agents.
5. **Alternatives Considered:**
   - **Managed Redis (Upstash / Render Redis free tier):** Adds extra network hops, credentials, TTL/eviction rules, outage behavior, and vendor free-tier limits for no measurable gain on a single-user, single-instance backend.
   - **Redis for sessions only:** Unnecessary because signed HTTP-only cookies / Postgres sessions survive Render restarts cleanly.
6. **Reasons for Choosing Selected Approach:** Eliminates an entire infrastructure dependency while keeping Neon PostgreSQL as the single durable source of truth and fully satisfying single-user reliability and concurrency needs.
7. **Advantages:**
   - Lower operational complexity and zero extra hosting/free-tier maintenance.
   - Smaller security surface (no extra Redis credentials/TLS config).
   - Stronger durability for embedding cache, job queues, and daily quota tracking.
   - Textbook YAGNI trade-off for technical interviews.
8. **Disadvantages and Trade-offs:**
   - Render restarts reset in-memory RPM/TPM rate-limit buckets (mitigated by persisting daily RPD counters and honoring `Retry-After` headers).
   - Single-instance WebSocket map cannot fan out across multiple Render workers (explicit trigger to add Redis Pub/Sub only if horizontally scaling).
   - Slightly higher latency on Postgres-backed job polling/locks compared to in-memory Redis (negligible at single-user scale).
9. **Consequences for Other Components:**
   - `LLM Gateway` must expose a clean rate-limiter interface (in-process + Postgres daily counter).
   - `Execution Jobs` schema in Neon must include `status`, `lease_expires_at`, `attempt_count`, and idempotency keys.
   - `WebSocket Hub` must track active runner connections in memory while mirroring heartbeat/status in Postgres.
10. **Relevant Constraints and Assumptions:**
    - Single-user v1 scope (user's allowlisted GitHub account).
    - Single FastAPI instance on Render.
    - Re-evaluate this ADR only if horizontal scaling (2+ backend workers) or high multi-user concurrency is added.

---

## ADR-002: Hybrid Neon-Backed Job Queue + Outbound WebSocket & Allowlisted Docker Sandbox

1. **ADR ID and Title:** `ADR-002` — Hybrid Neon-Backed Job Queue + Outbound WebSocket & Allowlisted Docker Sandbox
2. **Status:** Accepted *(Score: 9.4 / 10)*
3. **Context:** Render cannot initiate inbound connections to Docker Desktop on the user's Windows 11 laptop. Untrusted target repository code and LLM-triggered test/analysis actions must execute reliably despite Wi-Fi drops, laptop sleep, or Render restarts, without risking command injection or host compromise.
4. **Decision:**
   - **Neon-first job durability:** Every execution request is persisted in `execution_jobs` (`id`, `run_id`, `idempotency_key` unique, allowlisted `job_type`, validated `payload_json`, `status`, `lease_owner`, `lease_expires_at`, `attempt_count`, `result_json`, `error_code`, timestamps).
   - **Outbound authenticated WebSocket:** Local Execution Agent connects via `wss://<render>/ws/runner` using a dedicated `RUNNER_AUTH_TOKEN` (separate from GitHub OAuth/user JWT, verified with `hmac.compare_digest`). Backend sends `job.available` wakeup pings; runner sends `runner.sync` on reconnect to claim missed/expired jobs atomically via `FOR UPDATE SKIP LOCKED`.
   - **Heartbeats, leases, and reconnect:** `15s` heartbeat (`active_job_ids`, `docker_healthy`) renews `60s` job leases; `45s` silence marks runner Offline in UI; expired leases retry up to `max_attempts = 2` before failing with `RUNNER_OFFLINE`. Reconnect uses exponential backoff (`2s -> 30s` cap + jitter).
   - **Idempotency & streaming:** `job.log` chunks stream over WS; final `job.result` submissions are idempotent (guarded by `idempotency_key` and terminal status).
   - **Allowlisted execution (no raw shell):** Runner exposes a strict `job_type` registry (`python_static`, `python_concolic`, `python_test`, `js_static`, `js_test`, `semgrep_scan`), validates `target_paths` with `realpath` containment, and runs exec arrays—never `bash -c`.
   - **Docker hardening:** Pre-built pinned images, `--network none` during untrusted execution (approved commit fetched beforehand outside container), non-root user, `--read-only` rootfs + bounded `--tmpfs /tmp`, `--cap-drop ALL`, `--security-opt no-new-privileges`, no `--privileged`, no Docker socket mount, `--cpus 1.0`, `--memory 512m` (`1g` for JS/Vitest), `--pids-limit 128`, `120s` timeout, zero host secrets injected, unconditional temp workspace cleanup in `finally`.
5. **Alternatives Considered:**
   - **Pure WebSocket push (no DB queue):** Drops jobs during brief disconnects or Render restarts.
   - **Raw shell commands inside Docker:** High risk of command injection and accidental dangerous operations from LLM output.
   - **HTTP long-polling only (no WS):** Loses real-time log streaming and instant job dispatch.
6. **Reasons for Choosing Selected Approach:** Combines Postgres durability/idempotency with WebSocket responsiveness while eliminating arbitrary shell execution and isolating untrusted target repos from the Windows host.
7. **Advantages:**
   - Survives Wi-Fi drops, Render restarts, and duplicate deliveries.
   - Clear UI feedback when runner is offline or Docker Desktop is stopped.
   - Strong defense-in-depth against command injection, path traversal, and network exfiltration.
8. **Disadvantages and Trade-offs:**
   - Slightly more state management (heartbeats, leases, sync messages).
   - Local laptop sleep pauses/interrupts active runs until wake (acceptable for single-user v1).
   - Pre-fetching approved commits outside the container requires careful git sanitization before mounting read-only/isolated into the job workspace.
9. **Consequences for Other Components:**
   - Testing Agent and LangGraph nodes must emit typed `job_type` requests, never shell strings.
   - Frontend must display Runner Online / Offline / Docker Unhealthy states and stream `job.log` events.
   - Backend must expose runner WS endpoint, atomic job-claim/heartbeat/result endpoints, and `job.cancel` propagation.
10. **Relevant Constraints and Assumptions:**
    - Single local runner paired to the single-user account.
    - Docker Desktop is installed locally on Windows 11.
    - Ephemeral DB sidecar containers (Postgres/MySQL/Mongo) are deferred to post-v1.

---

## ADR-003: Unified Neon PostgreSQL Memory & Hybrid AST-Aware `pgvector` RAG

1. **ADR ID and Title:** `ADR-003` — Unified Neon PostgreSQL Memory & Hybrid AST-Aware `pgvector` RAG
2. **Status:** Accepted *(Score: 9.2 / 10)*
3. **Context:** DevPilot AI needs persistent app tables, short-term LangGraph checkpoints (`PostgresSaver`), long-term cross-run memory (`PostgresStore`), and repository code retrieval across MERN + Python/FastAPI + Postgres/MySQL repositories—while staying on Neon's free tier and respecting free-tier embedding quotas.
4. **Decision:** Keep all persistence inside **Neon PostgreSQL** with **5 strictly separated layers**:
   - **App tables:** `users`, `repos`, `runs`, `execution_jobs`, `approvals`, `quota_usage` (permanent SQL audit trail).
   - **Short-term checkpoints:** LangGraph `PostgresSaver` keyed by `thread_id` (pause/resume, HITL interrupts, crash recovery, retention cleanup).
   - **Conversation history:** Trimmed/summarized `messages` inside checkpointed graph state.
   - **Long-term memory:** LangGraph `PostgresStore` namespaced by `(user_id, repo_id, category)` for conventions, preferences, and recurring lessons.
   - **Repository RAG (`code_chunks`):** **No separate vector DB.** Use **`pgvector` (HNSW cosine index) + Postgres `tsvector` (GIN index) + exact AST symbol/path SQL lookup**, merged via **Reciprocal Rank Fusion (RRF)** and filtered by `(repo_id, commit_sha, language, file_path)`.
   - **AST-aware chunking (`tree-sitter`):** Parse Python, JS/JSX, TS, and SQL into function/class/route/schema chunks (excluding binaries, `node_modules`, lockfiles, build artifacts), with line-based fallback for unsupported/unparseable files.
   - **Incremental indexing:** Deduplicate by `(repo_id, content_hash)` so unchanged files reuse existing embeddings across commits.
   - **Neon hygiene:** `sslmode=require`, conservative connection pool sizing, reconnect retries, schema migrations, and checkpoint retention policy.
5. **Alternatives Considered:**
   - **Separate vector DB (Pinecone/Qdrant/Chroma):** Adds another hosted vendor, network hops, credentials, and sync bugs between metadata and vectors.
   - **No vector RAG (pure symbol/keyword search):** Simpler and faster for exact lookups, but weaker on conceptual natural-language queries across unfamiliar modules and removes the portfolio RAG/eval showcase.
   - **Naive paragraph/fixed-size chunking:** Breaks functions/classes mid-body and degrades retrieval accuracy on source code.
6. **Reasons for Choosing Selected Approach:** Balances interview-grade AST-aware hybrid RAG with deterministic exact-lookup precision inside a single SSL PostgreSQL database.
7. **Advantages:**
   - Single database, single backup, atomic metadata + vector filtering via SQL joins.
   - Content-hash deduplication protects free-tier embedding quotas.
   - Clear architectural distinction between checkpoints, conversation state, long-term memory, app records, and code vectors.
8. **Disadvantages and Trade-offs:**
   - Neon free-tier storage/compute limits require chunk exclusion rules and periodic checkpoint pruning.
   - `pgvector` HNSW indexes add modest write/memory overhead compared to flat tables (negligible at single-user portfolio scale).
   - `tree-sitter` grammars require bundling/maintenance for Python, JS/TS, and SQL.
9. **Consequences for Other Components:**
   - `Codebase Agent` must prefer exact SQL/symbol lookup for known names and hybrid RRF retrieval for conceptual queries.
   - `Embedding Provider` must route through the centralized LLM Gateway (respecting rate limits).
   - Database migrations must enable `pgvector` extension (`CREATE EXTENSION IF NOT EXISTS vector`).
10. **Relevant Constraints and Assumptions:**
    - Target repositories are primarily small-to-medium portfolio apps (tens to several hundred files).
    - Re-evaluate a dedicated vector DB only if multi-million-chunk scale exceeds Neon free-tier storage/RAM.

---

## ADR-004: Centralized Hierarchical LLM Gateway (Gemini Embeddings, Groq & NVIDIA Agents)

1. **ADR ID and Title:** `ADR-004` — Centralized Hierarchical LLM Gateway
2. **Status:** Accepted *(Score: 9.4 / 10)*
3. **Context:** DevPilot AI relies exclusively on free-tier APIs (Google Gemini, NVIDIA, Groq). Account-level and per-model quotas are shared across all agents, and naive retries (30s+60s+120s+240s = 7.5 min) on a single provider would stall live workflows when healthy alternatives exist.
4. **Decision:**
   - **Single centralized gateway:** Agents never import provider SDKs or hardcode model names. All LLM/embedding calls go through one gateway backed by an env/config model registry declaring `provider`, `model_id`, `role_tier`, `capabilities` (`tool_calling`, `structured_output`, `json_mode`), `account_group`, and quota limits.
   - **Provider roles (single API key per provider):**
     - **Embeddings:** Gemini embedding model (paired with `content_hash` caching from `ADR-003`).
     - **Primary agents:** Groq (multiple models sharing ~30 RPM account cap) + NVIDIA (3 models sharing ~40 RPM account cap, soft-capped at ~13–15 RPM each).
     - **Optional chat fallback:** Gemini chat model if configured in env vars.
   - **Hierarchical rate limiter (`ADR-001` compliant):** In-process two-level `asyncio` token buckets (account-level cap + per-model soft cap) combined with Neon `quota_usage` table for persisted daily RPD/TPD tracking across Render restarts.
   - **Retry & fallback policy:**
     - **Transient RPM/TPM/CPM (`429`):** Mark `(provider, model)` in cooldown (`Retry-After` or `30s -> 60s -> 120s -> 240s` + jitter) and **immediately fall back** to a healthy capability-matched model/provider. Only wait through up to 4 retries (30s, 60s, 120s, 240s + jitter) if *all* capability-matched candidates are cooling down.
     - **Daily RPD/TPD exhausted:** Persist exhaustion state in Neon until reset; **do not retry**; immediately switch to another capability-matched model/provider.
     - **Non-retryable (`401`, `400`, invalid model, validation errors):** Fail fast with structured error; never retry.
   - **Strict capability guard & safe logging:** Never silently downgrade to a model lacking required features (`tool_calling`, `structured_output`, `json_mode`). Log provider, model, latency, tokens, retry attempts, and error class without secrets.
5. **Alternatives Considered:**
   - **Direct provider calls inside each agent:** Agents bypass shared rate limits and duplicate retry/error logic.
   - **Retry-first (sleep 7.5 min before fallback):** Unacceptable latency during live demos and Render workflows.
   - **Multiple free accounts per provider for rate-limit rotation:** Rejected due to ToS compliance risk and unnecessary secret complexity.
6. **Reasons for Choosing Selected Approach:** Coordinates all agents under real shared quotas, avoids long stalls via fallback-first cooldowns, protects against silent capability downgrades, and keeps model swaps purely configuration-driven.
7. **Advantages:**
   - Zero hardcoded model names in agent logic.
   - Prevents account-wide 429 storms and model starvation.
   - Survives Render restarts cleanly for daily quota tracking.
   - Interview-safe, ToS-compliant multi-provider architecture.
8. **Disadvantages and Trade-offs:**
   - In-process RPM/TPM buckets reset on Render restart (mitigated by `Retry-After` handling and persisted RPD/TPD counters).
   - If all configured providers hit daily quotas simultaneously, tasks must fail clearly and wait for quota reset.
9. **Consequences for Other Components:**
   - All LangGraph nodes and RAG embedding pipelines must call the gateway interface with explicit `required_capabilities`.
   - LangSmith traces should record `provider`, `model`, `retry_count`, and `fallback_reason`.
   - Neon schema must include a `quota_usage` table.
10. **Relevant Constraints and Assumptions:**
    - Free-tier API quotas may change over time and must remain env-configurable.
    - Single Render backend instance (`ADR-001`).

---

## ADR-005: Single LangGraph `StateGraph`, Testing Subgraph (`max_iters=3`), and Split MCP Boundary

1. **ADR ID and Title:** `ADR-005` — Single LangGraph `StateGraph`, Testing Subgraph, and Split MCP Boundary
2. **Status:** Accepted *(Score: 9.4 / 10)*
3. **Context:** DevPilot AI coordinates 6 conceptual engineering roles (Manager, Codebase, Bug Detection, Code Review, Testing, Documentation) plus external GitHub and local Docker execution tools under strict free-tier LLM quotas and safety constraints.
4. **Decision:**
   - **Topology (avoid 6 separate graphs):** Use **1 main `StateGraph`** with deterministic routing:
     - **Manager Agent:** Orchestrator/router nodes (`plan_task` -> conditional edges -> `aggregate_report`).
     - **Codebase Agent:** Node performing exact symbol/path lookup + hybrid RRF RAG (`ADR-003`).
     - **Bug Detection & Code Review Agents:** **Parallel fan-out nodes** sharing the same retrieved context and static-analysis findings (no duplicate retrieval calls).
     - **Testing Agent:** **Subgraph** (`generate_tests` -> `dispatch_docker_job` -> `analyze_failures`) with bounded loop **`max_iters = 3`**.
     - **Documentation Agent:** Conditional node (runs only when docs/README are requested or affected).
   - **Lean Graph State:** Store compact typed metadata (plan, statuses, references/IDs, findings, proposed patch diffs, approval status, errors) in `StateGraph`; persist large logs, full code chunks, and raw test output in Neon.
   - **Human-in-the-Loop (`interrupt()`):** Mandatory pause before **branch creation, committing patches, or opening a PR**. Docker execution does *not* require pre-approval because containers run isolated (`--network none`, non-root, read-only rootfs, zero secrets per `ADR-002`). Resume cleanly from `PostgresSaver`.
   - **MCP vs. Native LangChain Tools:**
     - **GitHub REST (`httpx`, read-only):** list repos, fetch commit SHAs, and bulk-read file trees/contents for incremental AST-aware RAG indexing.
     - **GitHub Remote MCP client (write-gated):** connects via `mcp` Python SDK (`streamablehttp_client`) to `https://api.githubcopilot.com/mcp/` with `X-MCP-Tools: create_branch,push_files,create_pull_request` — structurally unreachable before `human_approval` + server-side DB approval verification.
     - **Local Runner MCP facade (optional):** wraps the `ADR-002` allowlisted job API (never exposes raw host filesystem or terminal).
     - **Native Python LangChain tools:** internal Neon hybrid RAG queries, `PostgresStore` helpers, and diff/patch formatters.
5. **Alternatives Considered:**
   - **6 independent LangGraph graphs:** Excessive LLM handoff overhead, higher token usage, harder checkpoint recovery.
   - **Pure ReAct supervisor loop for all agents:** Less predictable routing and higher risk of runaway free-tier RPM/TPM burn.
   - **Wrapping internal RAG/memory in MCP:** Unnecessary protocol overhead for in-process DB functions.
6. **Reasons for Choosing Selected Approach:** Minimizes LLM calls and complexity while preserving clean specialization, parallelism, iterative testing, and structural write-safety.
7. **Advantages:**
   - Faster execution and lower free-tier token usage via parallel shared-context fan-out.
   - Clear separation between read-only and write-gated MCP tools.
   - Deterministic routing + bounded `max_iters = 3` prevents runaway loops.
   - Seamless pause/resume across Render restarts via `PostgresSaver`.
8. **Disadvantages and Trade-offs:**
   - Single main graph requires careful typed state design and reducers to avoid concurrent parallel-node overwrite bugs.
   - Optional Runner MCP facade is extra glue if native typed calls already cover internal dispatch.
9. **Consequences for Other Components:**
   - Define Pydantic/TypedDict state schemas with explicit reducers for parallel fan-out outputs (`issues`, `errors`, `agent_outputs`).
   - Backend must expose an approval endpoint that resumes the paused `thread_id` via LangGraph `Command(resume=...)`.
   - Write-gated GitHub MCP credentials/tools must enforce server-side approval state checks (defense-in-depth, not prompt-only).
10. **Relevant Constraints and Assumptions:**
    - `ADR-001` (no Redis), `ADR-002` (sandboxed Docker), `ADR-003` (Neon `PostgresSaver`/`PostgresStore`/RAG), `ADR-004` (LLM Gateway).
    - Enforce a global graph `recursion_limit` alongside Testing Agent `max_iters = 3`.

---

## ADR-006: Three-Tier Testing (Static, Concolic w/ 10-Branch Cap, Dynamic) & LangSmith Evaluation

1. **ADR ID and Title:** `ADR-006` — Three-Tier Testing Architecture & LangSmith Evaluation
2. **Status:** Accepted *(Score: 9.5 / 10)*
3. **Context:** DevPilot AI targets MERN + Python/FastAPI + PostgreSQL/MySQL repositories and must demonstrate rigorous, honest verification without confusing static warnings, symbolic exploration, dynamic test execution, or LLM hypotheses—and without triggering symbolic path explosion.
4. **Decision:**
   - **Three distinct testing tiers** (all target-repo runs execute inside isolated `--network none` Docker jobs per `ADR-002`):
     - **Static testing:** Python (`ruff`, `mypy`, `bandit`, `pip-audit`), JS/MERN (`eslint`, `npm audit`), cross-stack/SQL (`semgrep` incl. SQL injection/ORM rules), secret scanning (`gitleaks`/patterns), and Dockerfile checks.
     - **Concolic testing (Python deterministic logic only):** **`CrossHair`** (Z3-backed) gated by a **deterministic Python AST branch counter**:
       - **`<= 10 branches`:** Eligible for CrossHair with strict `--per_condition_timeout` and `--per_path_timeout`.
       - **`> 10 branches`:** Skipped automatically to prevent **path explosion**; recorded under `execution_limitations` as `exceeds_branch_cap (N > 10)` with fallback to `Hypothesis` + `pytest` and refactoring suggestion.
     - **Dynamic testing:** Target repos (`pytest`, `hypothesis`; `vitest`/`jest` with mocked/in-memory DBs in v1); DevPilot platform itself (`pytest`, `httpx`, `playwright`, Docker runner integration tests). Ephemeral live DB sidecars remain a post-v1 stretch goal.
   - **Strict Finding Taxonomy:** Every report separates:
     1. **Verified failure** (reproduced by failing dynamic test or CrossHair counterexample).
     2. **Static finding** (tool + rule ID + severity; potential false positives possible).
     3. **LLM hypothesis** (lower-confidence suggestion until reproduced).
   - **Mandatory Report Metadata:** Tests executed/passed/failed/skipped, coverage (where available), static findings, concolic findings & skipped functions, **execution limitations**, and **remaining risks**. Never claim passing tests prove absence of bugs.
   - **LangSmith Observability & Evaluation:** Trace every run (node timings, `provider`, `model`, tokens, `retry_count`, `fallback_reason`, tool calls, errors — zero secrets). Evaluate RAG (relevance, precision, recall, citations), Agents (tool selection, decomposition, handoffs, completion, recovery), and Code/Tests (**deterministic tests first**; LLM-as-a-judge only as a secondary rubric).
5. **Alternatives Considered:**
   - **Unbounded CrossHair runs:** Causes severe path explosion and timeouts on complex functions.
   - **Dynamic tests only:** Misses static security anti-patterns, vulnerable dependencies, and symbolic edge cases.
   - **LLM-as-a-judge only for code correctness:** Unreliable and cannot substitute for deterministic execution.
6. **Reasons for Choosing Selected Approach:** Separates deterministic verification from heuristic suggestions while directly guarding against symbolic path explosion and respecting v1 hardware/time limits.
7. **Advantages:**
   - Honest, interview-grade reporting that distinguishes verified bugs from hypotheses.
   - Deterministic 10-branch AST gate eliminates CrossHair runaway runs.
   - Clean 1:1 mapping from testing tiers to allowlisted `ADR-002` Docker `job_type`s.
8. **Disadvantages and Trade-offs:**
   - Concolic testing applies only to deterministic Python functions (not JS/React, live DBs, or LLMs).
   - Functions over 10 branches fall back to property-based/dynamic tests instead of symbolic proof.
   - v1 target unit tests use mocked/in-memory DBs rather than live Mongo/Postgres/MySQL containers.
9. **Consequences for Other Components:**
   - `Testing Agent` subgraph (`ADR-005`) must run AST branch counting before dispatching `python_concolic` jobs.
   - Report schemas and Frontend UI must visually distinguish **Verified failure**, **Static finding**, and **LLM hypothesis**.
   - Local Runner Docker images must pin `ruff`, `mypy`, `bandit`, `pip-audit`, `crosshair-tool`, `pytest`, `hypothesis`, `eslint`, `vitest`/`jest`, and `semgrep`.
10. **Relevant Constraints and Assumptions:**
    - `ADR-002` (allowlisted Docker sandbox), `ADR-004` (LLM Gateway trace metadata), `ADR-005` (`Testing Agent` `max_iters = 3`).
    - LangSmith tracing uses env-configured `LANGSMITH_API_KEY` on backend only (never exposed to frontend or containers).
