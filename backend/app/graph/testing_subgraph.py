import asyncio
import hashlib
import re
from pathlib import PurePosixPath
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from psycopg.types.json import Jsonb

from app.db.pool import get_pool
from app.graph.state import DevPilotState
from app.ws.hub import hub

MAX_TESTING_ITERS = 3
POLL_MAX_ATTEMPTS = 60
POLL_INTERVAL_SECONDS = 2.0
FALLBACK_POLL_INTERVAL_SECONDS = 10.0
_MISSING_MODULE_RE = re.compile(
    r"modulenotfounderror:\s+no module named ['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)

# In-process wake-up events signaled by /api/runner/jobs/{job_id}/result and /cancel
# so polling loops wake immediately instead of burning Neon queries every 2s.
_run_wake_events: dict[str, asyncio.Event] = {}


def signal_run_jobs_updated(run_id: str) -> None:
    """Wake any active job-polling coroutine for ``run_id``."""
    event = _run_wake_events.get(run_id)
    if event is not None:
        event.set()


def _get_or_create_wake_event(run_id: str) -> asyncio.Event:
    event = _run_wake_events.get(run_id)
    if event is None:
        event = asyncio.Event()
        _run_wake_events[run_id] = event
    return event

# Map execution job types to canonical tool names accepted by manager.py::_classify_finding()
_JOB_TOOL_MAP: dict[str, tuple[str, str, bool]] = {
    "python_static": ("static_finding", "ruff", False),
    "python_test": ("verified_failure", "pytest", True),
    "python_concolic": ("verified_failure", "crosshair", True),
    "js_static": ("static_finding", "eslint", False),
    "semgrep_scan": ("static_finding", "semgrep", False),
}
_CHUNK_FILE_RE = re.compile(r"^FILE:\s+([^:\s]+):\d+-\d+", re.MULTILINE)
_JS_EXTENSIONS = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"})


def _detect_context_extensions(state: DevPilotState) -> set[str]:
    exts: set[str] = set()
    raw_chunks = state.get("retrieved_chunks")
    text_sources: list[str] = []
    if isinstance(raw_chunks, list):
        text_sources.extend(str(c) for c in raw_chunks if c)
    summary = state.get("retrieved_context_summary")
    if isinstance(summary, str) and summary.strip():
        text_sources.append(summary)
    for text in text_sources:
        for rel_path in _CHUNK_FILE_RE.findall(text):
            suffix = PurePosixPath(rel_path).suffix.lower()
            if suffix:
                exts.add(suffix)
    return exts


def _select_language_jobs(state: DevPilotState, *, include_tests: bool) -> list[str]:
    """Pick Docker job types matching the file languages present in retrieved context."""
    exts = _detect_context_extensions(state)
    if not exts:
        # Fallback preserves legacy Python-default behavior when context has no FILE headers.
        if include_tests:
            jobs = ["python_static", "python_test"]
            if state.get("run_concolic", True):
                jobs.append("python_concolic")
            return jobs
        return ["python_static"]

    jobs = []
    has_py = ".py" in exts
    has_js = bool(exts & _JS_EXTENSIONS)
    if has_py:
        jobs.append("python_static")
        if include_tests:
            jobs.append("python_test")
            if state.get("run_concolic", True):
                jobs.append("python_concolic")
    if has_js:
        jobs.append("js_static")
    if not has_py or not include_tests or has_js:
        jobs.append("semgrep_scan")
    return jobs or ["semgrep_scan"]

TERMINAL_JOB_STATUSES = frozenset({"completed", "failed", "cancelled", "expired"})
VerificationStatus = Literal["verified", "failed", "incomplete", "not_run"]


def compute_patch_hash(patch_diff: str) -> str:
    """Short deterministic SHA-256 hash so replayed iterations with a new patch get a new job key."""
    return hashlib.sha256((patch_diff or "").encode("utf-8")).hexdigest()[:12]


def compute_verification_status(
    *,
    requested: int,
    executed: int,
    failed: int,
    skipped: int,
    timed_out: bool,
    infra_errors: int,
) -> VerificationStatus:
    """Explicitly separate verified passing runs from failed, incomplete, or not-run verification."""
    if requested <= 0 or executed == 0:
        return "not_run"
    if failed > 0:
        return "failed"
    if timed_out or skipped > 0 or infra_errors > 0 or executed < requested:
        return "incomplete"
    return "verified"


def _interpret_completed_job(
    job_id: str,
    job_type: str,
    result_data: dict[str, Any],
    iteration: int | None,
) -> tuple[str, dict[str, Any] | None]:
    """Distinguish a completed Docker job's execution status from its actual test/lint outcome.

    Returns `(outcome, optional_finding)` where `outcome` is `"passed"`, `"failed"`, or `"invalid"`.
    Fails closed when required outcome fields are missing or wrongly typed.
    """
    passed_flag = result_data.get("passed")
    exit_code = result_data.get("exit_code")
    failed_count = result_data.get("failed_count")
    has_valid_exit_code = isinstance(exit_code, int) and not isinstance(exit_code, bool)
    has_valid_failed_count = isinstance(failed_count, int) and not isinstance(failed_count, bool)

    has_failure = (
        passed_flag is False
        or (has_valid_exit_code and exit_code != 0)
        or (isinstance(failed_count, int) and not isinstance(failed_count, bool) and failed_count > 0)
    )
    if has_failure:
        combined_err = f"{result_data.get('stdout') or ''}\n{result_data.get('stderr') or ''}".lower()
        if job_type == "python_test" and exit_code == 5:
            return "skipped", {
                "limitation": "No pytest tests were collected; dynamic test verification was skipped."
            }
        if job_type == "python_test" and exit_code == 2 and "during collection" in combined_err:
            missing_match = _MISSING_MODULE_RE.search(combined_err)
            if missing_match:
                missing_mod = missing_match.group(1)
                return "skipped", {
                    "limitation": (
                        f"pytest skipped during collection: module '{missing_mod}' is not installed "
                        "in the offline sandbox."
                    )
                }
        if job_type == "js_static" and exit_code == 2 and "couldn't find an eslint.config" in combined_err:
            return "skipped", {
                "limitation": "ESLint skipped: target repository does not provide an eslint.config file."
            }
        if job_type == "python_concolic" and exit_code == 2 and "could not import your code" in combined_err:
            return "skipped", {
                "limitation": "CrossHair skipped: target Python module could not be imported inside the offline sandbox."
            }

    if not has_failure:
        fields_well_typed = (
            (exit_code is None or (has_valid_exit_code and exit_code == 0))
            and (failed_count is None or (has_valid_failed_count and failed_count == 0))
        )
        explicit_pass = fields_well_typed and (
            passed_flag is True or (has_valid_exit_code and exit_code == 0)
        )
        if explicit_pass:
            return "passed", None
        return "invalid", None

    category, default_tool, default_verified = _JOB_TOOL_MAP.get(
        job_type, ("llm_hypothesis", job_type, False)
    )
    tool_name = str(result_data.get("tool") or default_tool).strip().lower()
    summary = str(result_data.get("summary") or "").strip()
    stdout_tail = str(result_data.get("stdout") or "").strip()[-400:]
    stderr_tail = str(result_data.get("stderr") or "").strip()[-400:]
    max_evidence_chars = 500
    if summary:
        head = summary[:max_evidence_chars]
        remaining_budget = max_evidence_chars - len(head) - 1
        tail_parts = [p for p in (stdout_tail, stderr_tail) if p]
        if tail_parts and remaining_budget > 0:
            combined_tail = "\n".join(tail_parts)
            evidence = f"{head}\n{combined_tail[-remaining_budget:]}"
        else:
            evidence = head
    else:
        tail_parts = [p for p in (stdout_tail, stderr_tail) if p]
        evidence = "\n".join(tail_parts)[-max_evidence_chars:] if tail_parts else ""
    finding: dict[str, Any] = {
        "id": f"{job_id}:{tool_name}",
        "category": category,
        "severity": "high" if category == "verified_failure" else "medium",
        "title": str(result_data.get("title") or f"{job_type} reported failures"),
        "file_path": str(result_data.get("file_path") or ""),
        "line_start": result_data.get("line_start") if isinstance(result_data.get("line_start"), int) else None,
        "source_tool": tool_name,
        "rule_id": result_data.get("rule_id"),
        "evidence": evidence,
        "evidence_verified": default_verified,
        "suggested_fix": None,
    }
    if iteration is not None:
        finding["iteration"] = iteration
    return "failed", finding


async def _is_run_cancelled(run_id: str) -> bool:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute("SELECT status FROM runs WHERE id = %s;", (run_id,))
        row = await cur.fetchone()
    return row is not None and row[0] == "cancelled"


async def _enqueue_and_poll_jobs(
    state: DevPilotState,
    job_types: list[str],
    key_prefix: str,
    patch_diff: str,
    iteration: int | None = None,
) -> dict[str, Any]:
    """Enqueue idempotent Docker jobs in Neon, always re-SELECT all IDs, and poll with timeout tracking."""
    run_id = state["run_id"]
    patch_hash = compute_patch_hash(patch_diff)
    idempotency_keys = [f"{run_id}:{key_prefix}:{jt}:{patch_hash}" for jt in job_types]
    payload = {
        "full_name": state.get("full_name", ""),
        "commit_sha": state.get("commit_sha", ""),
        "patch_diff": patch_diff,
        "patch_hash": patch_hash,
    }

    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        for jt, idem in zip(job_types, idempotency_keys, strict=True):
            await cur.execute(
                """
                INSERT INTO execution_jobs (run_id, idempotency_key, job_type, payload_json)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (idempotency_key) DO NOTHING;
                """,
                (run_id, idem, jt, Jsonb(payload)),
            )
        # Always fetch ALL requested job IDs (fixes partial idempotency conflicts)
        await cur.execute(
            "SELECT id FROM execution_jobs WHERE run_id = %s AND idempotency_key = ANY(%s);",
            (run_id, idempotency_keys),
        )
        job_ids = [str(r[0]) for r in await cur.fetchall()]

    requested = len(job_types)
    if not job_ids:
        return {
            "findings": [],
            "errors": [{"code": "JOB_ENQUEUE_FAILED", "message": f"No jobs found for {key_prefix}."}],
            "limitations": [f"Failed to enqueue {key_prefix} Docker jobs."],
            "executed": 0,
            "passed": 0,
            "failed": 0,
            "skipped": requested,
            "timed_out": False,
            "infra_errors": requested,
            "cancelled": False,
            "verification_status": "not_run",
        }

    runner_online = await hub.notify_runner({"type": "job.available", "run_id": run_id})
    if not runner_online:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = 'cancelled', updated_at = NOW()
                WHERE run_id = %s AND id = ANY(%s::uuid[]) AND status = 'pending';
                """,
                (run_id, job_ids),
            )
        return {
            "findings": [],
            "errors": [],
            "limitations": [f"Local Docker runner is offline; {key_prefix} checks skipped."],
            "executed": 0,
            "passed": 0,
            "failed": 0,
            "skipped": requested,
            "timed_out": False,
            "infra_errors": 0,
            "cancelled": False,
            "verification_status": "not_run",
        }

    rows: list[tuple[Any, ...]] = []
    timed_out = True
    cancelled = False
    deadline = asyncio.get_running_loop().time() + (POLL_MAX_ATTEMPTS * POLL_INTERVAL_SECONDS)
    wake_event = _get_or_create_wake_event(run_id)
    try:
        while True:
            wake_event.clear()
            async with get_pool().connection() as conn, conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT r.status, j.id, j.job_type, j.status, j.result_json, j.error_code
                    FROM runs r
                    LEFT JOIN execution_jobs j
                        ON j.run_id = r.id AND j.id = ANY(%s::uuid[])
                    WHERE r.id = %s;
                    """,
                    (job_ids, run_id),
                )
                combined_rows = await cur.fetchall()
            if combined_rows and combined_rows[0][0] == "cancelled":
                cancelled = True
                timed_out = False
                break
            rows = [r[1:] for r in combined_rows if r[1] is not None]
            if len(rows) == len(job_ids) and all(r[2] in TERMINAL_JOB_STATUSES for r in rows):
                timed_out = False
                break
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                break
            try:
                await asyncio.wait_for(
                    wake_event.wait(),
                    timeout=min(FALLBACK_POLL_INTERVAL_SECONDS, remaining),
                )
            except TimeoutError:
                pass
    finally:
        _run_wake_events.pop(run_id, None)

    findings: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    limitations: list[str] = []
    executed = passed = failed = skipped_tool = infra_errors = 0

    if cancelled:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = 'cancelled', updated_at = NOW()
                WHERE run_id = %s
                  AND id = ANY(%s::uuid[])
                  AND status IN ('pending', 'leased', 'running');
                """,
                (run_id, job_ids),
            )
        limitations.append(f"Run cancelled during {key_prefix} execution polling.")
        return {
            "findings": [],
            "errors": [],
            "limitations": limitations,
            "executed": 0,
            "passed": 0,
            "failed": 0,
            "skipped": requested,
            "timed_out": False,
            "infra_errors": 0,
            "cancelled": True,
            "verification_status": "incomplete",
        }

    concolic_summary: dict[str, Any] = {}
    workspace_truncated = False
    for row in rows:
        job_id, job_type, job_status, result_json, error_code = row
        if job_status == "completed":
            executed += 1
            result_data = result_json if isinstance(result_json, dict) else {}
            if result_data.get("workspace_truncated") is True:
                workspace_truncated = True
            if job_type == "python_concolic" and isinstance(result_data.get("concolic_summary"), dict):
                concolic_summary = dict(result_data["concolic_summary"])
            elif job_type == "python_concolic" and result_data:
                concolic_summary = {
                    k: result_data[k]
                    for k in ("targets_explored", "counterexamples_found", "skipped_branch_cap")
                    if k in result_data
                }
            outcome_state, finding = _interpret_completed_job(str(job_id), str(job_type), result_data, iteration)
            if outcome_state == "passed":
                passed += 1
            elif outcome_state == "skipped":
                executed -= 1
                skipped_tool += 1
                if isinstance(finding, dict) and finding.get("limitation"):
                    limitations.append(str(finding["limitation"]))
            elif outcome_state == "failed":
                failed += 1
                if finding is not None:
                    findings.append(finding)
            else:
                infra_errors += 1
                msg = f"Execution job '{job_type}' returned malformed or incomplete result payload."
                errors.append({"code": "INVALID_JOB_RESULT", "message": msg, "job_id": str(job_id), "job_type": str(job_type)})
                limitations.append(msg)
        elif job_status in {"failed", "expired", "cancelled"}:
            # Infrastructure failure is NOT a code defect finding
            infra_errors += 1
            code = str(error_code or f"JOB_{str(job_status).upper()}")
            msg = f"Execution job '{job_type}' ended with status '{job_status}' ({code})."
            errors.append({"code": code, "message": msg, "job_id": str(job_id), "job_type": str(job_type)})
            limitations.append(msg)

    if workspace_truncated:
        limitations.append(
            f"Workspace snapshot was truncated for {key_prefix} (repository exceeded file or size limit); checks ran on a partial snapshot."
        )

    unresolved = max(0, len(job_ids) - executed - infra_errors)
    if timed_out:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = 'expired', updated_at = NOW()
                WHERE run_id = %s AND id = ANY(%s::uuid[])
                  AND status IN ('pending', 'leased', 'running');
                """,
                (run_id, job_ids),
            )
        limitations.append(
            f"Execution polling timed out for {key_prefix}; {unresolved} job(s) expired."
        )

    skipped = max(skipped_tool, requested - executed)
    status = compute_verification_status(
        requested=requested,
        executed=executed,
        failed=failed,
        skipped=skipped,
        timed_out=timed_out,
        infra_errors=infra_errors,
    )
    return {
        "findings": findings,
        "errors": errors,
        "limitations": limitations,
        "executed": executed,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "timed_out": timed_out,
        "infra_errors": infra_errors,
        "cancelled": False,
        "concolic_summary": concolic_summary,
        "verification_status": status,
    }


async def static_scan_job_node(state: DevPilotState) -> dict[str, Any]:
    """Run deterministic Docker static analysis BEFORE bug_detection & code_review (architecture.md)."""
    outcome = await _enqueue_and_poll_jobs(
        state=state,
        job_types=_select_language_jobs(state, include_tests=False),
        key_prefix="pre-scan",
        patch_diff="",
        iteration=0,
    )
    out: dict[str, Any] = {"findings": outcome["findings"]}
    if outcome.get("cancelled"):
        out["cancelled"] = True
    if outcome["limitations"]:
        out["execution_limitations"] = outcome["limitations"]
    if outcome["errors"]:
        out["errors"] = outcome["errors"]
    return out


async def run_testing_cycle(state: DevPilotState) -> dict[str, Any]:
    """Re-run static, dynamic, and optional concolic checks on the patched code in Docker."""
    current = dict(state.get("test_summary") or {})
    iteration = int(current.get("iteration", 0)) + 1
    job_types = _select_language_jobs(state, include_tests=True)

    outcome = await _enqueue_and_poll_jobs(
        state=state,
        job_types=job_types,
        key_prefix=f"iter-{iteration}",
        patch_diff=state.get("proposed_patch_diff", ""),
        iteration=iteration,
    )
    current.update(
        {
            "executed": outcome["executed"],
            "passed": outcome["passed"],
            "failed": outcome["failed"],
            "skipped": outcome["skipped"],
            "infra_errors": outcome["infra_errors"],
            "timed_out": outcome["timed_out"],
            "verification_status": outcome["verification_status"],
            "iteration": iteration,
        }
    )
    out: dict[str, Any] = {
        "test_summary": current,
        "verification_status": outcome["verification_status"],
        "findings": outcome["findings"],
    }
    if outcome.get("concolic_summary"):
        out["concolic_summary"] = outcome["concolic_summary"]
    if outcome.get("cancelled"):
        out["cancelled"] = True
    if outcome["limitations"]:
        out["execution_limitations"] = outcome["limitations"]
    if outcome["errors"]:
        out["errors"] = outcome["errors"]
    return out


def build_testing_subgraph():
    builder = StateGraph(DevPilotState)
    builder.add_node("run_testing_cycle", run_testing_cycle)
    builder.add_edge(START, "run_testing_cycle")
    builder.add_edge("run_testing_cycle", END)
    return builder.compile()
