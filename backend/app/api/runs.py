import logging
import re
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends
from langgraph.types import Command
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from app.core.errors import AppError
from app.core.security import get_current_session
from app.db.langgraph_memory import acquire_thread_lock
from app.db.pool import get_pool
from app.graph.main_graph import get_compiled_graph
from app.graph.testing_subgraph import signal_run_jobs_updated
from app.mcp.github_write import PROTECTED_BRANCHES
from app.ws.hub import hub

router = APIRouter(prefix="/api/runs", tags=["runs"])
logger = logging.getLogger("devpilot.runs")

_GIT_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/\-]+$")
_MAX_CACHED_RUN_TIMELINES = 100
_run_step_statuses: dict[str, dict[str, str]] = {}
_SNAPSHOT_ERROR_KEY = "__snapshot_error__"


async def reconcile_orphaned_runs() -> int:
    """Mark runs stranded in 'queued' or 'running' state after a restart as failed."""
    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE runs
            SET status = 'failed',
                error_json = %s,
                updated_at = NOW()
            WHERE status IN ('queued', 'running')
            RETURNING id;
            """,
            (
                Jsonb(
                    {
                        "code": "SERVER_RESTARTED",
                        "message": "Server restarted before this run finished executing.",
                    }
                ),
            ),
        )
        rows = await cur.fetchall()
        run_ids = [str(r[0]) for r in rows]
        if run_ids:
            await cur.execute(
                """
                UPDATE execution_jobs
                SET status = 'cancelled',
                    updated_at = NOW()
                WHERE run_id = ANY(%s::uuid[])
                  AND status IN ('pending', 'leased', 'running');
                """,
                (run_ids,),
            )
        return len(run_ids)


def _set_step_status(run_id: str, node_name: str, status: str) -> None:
    if run_id not in _run_step_statuses and len(_run_step_statuses) >= _MAX_CACHED_RUN_TIMELINES:
        oldest_key = next(iter(_run_step_statuses))
        _run_step_statuses.pop(oldest_key, None)
    _run_step_statuses.setdefault(run_id, {})[node_name] = status


async def _emit_node_update(run_id: str, node_name: str, status: str = "completed", *, user_id: str) -> None:
    _set_step_status(run_id, node_name, status)
    await hub.broadcast_ui(
        {
            "type": "run.node_update",
            "run_id": run_id,
            "node": node_name,
            "status": status,
        },
        user_id=user_id,
    )
    await hub.broadcast_ui(
        {
            "type": "job.log",
            "run_id": run_id,
            "stream": "system",
            "line": f"[workflow] {node_name} -> {status}",
            "message": f"[workflow] {node_name} -> {status}",
        },
        user_id=user_id,
    )


async def _stream_graph_and_get_state(
    graph,
    graph_input,
    config: dict,
    run_id: str,
    *,
    user_id: str,
) -> tuple[dict, bool]:
    """Stream node updates to UI sockets owned by `user_id` and return (final_state_values, has_interrupt)."""
    merged_values: dict = dict(graph_input) if isinstance(graph_input, dict) else {}
    has_interrupt = False
    async for update in graph.astream(graph_input, config=config, stream_mode="updates"):
        if not isinstance(update, dict):
            continue
        for node_name, node_output in update.items():
            if node_name == "__interrupt__":
                has_interrupt = True
                interrupt_stage = "pr_approval"
                if isinstance(node_output, (list, tuple)) and node_output:
                    first = node_output[0]
                    val = getattr(first, "value", first)
                    if isinstance(val, dict) and isinstance(val.get("stage"), str):
                        interrupt_stage = val["stage"]
                await hub.broadcast_ui(
                    {
                        "type": "run.approval_required",
                        "run_id": run_id,
                        "stage": interrupt_stage,
                    },
                    user_id=user_id,
                )
                continue
            if isinstance(node_output, dict):
                merged_values.update(node_output)
            await _emit_node_update(run_id, node_name, "completed", user_id=user_id)

    aget_state = getattr(graph, "aget_state", None)
    if callable(aget_state):
        try:
            snapshot = await aget_state(config)
            snap_values = getattr(snapshot, "values", None)
            if isinstance(snap_values, dict):
                merged_values = dict(snap_values)
            if getattr(snapshot, "tasks", None):
                for task in snapshot.tasks:
                    if getattr(task, "interrupts", None):
                        has_interrupt = True
                        break
        except Exception as exc:
            logger.warning(
                "Could not read final graph state snapshot for run_id=%s: %s",
                run_id,
                type(exc).__name__,
                exc_info=True,
            )
            merged_values[_SNAPSHOT_ERROR_KEY] = "Unable to verify final workflow state."

    return merged_values, has_interrupt


class CreateRunRequest(BaseModel):
    repo_id: uuid.UUID
    prompt: str = Field(min_length=10, max_length=4000)
    include_docs: bool = False
    run_concolic: bool = True


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    stage: Literal["confirm_pr", "pr_approval"] = "pr_approval"
    include_docs: bool = True
    branch_name: str | None = Field(default=None, max_length=100)
    pr_title: str | None = Field(default=None, max_length=120)
    comment: str | None = Field(default=None, max_length=500)

    @field_validator("branch_name")
    @classmethod
    def validate_branch_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().removeprefix("refs/heads/")
        if not cleaned:
            raise ValueError("Branch name must not be empty or whitespace.")
        if cleaned.startswith("/") or cleaned.endswith("/") or "//" in cleaned or ".." in cleaned:
            raise ValueError("Branch name contains invalid Git path sequences.")
        if cleaned.endswith(".lock") or not _GIT_BRANCH_RE.match(cleaned):
            raise ValueError("Branch name contains invalid characters.")
        if cleaned.lower() in PROTECTED_BRANCHES:
            raise ValueError("Protected branch names ('main', 'master') are forbidden.")
        return cleaned

    @field_validator("pr_title")
    @classmethod
    def validate_pr_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("PR title must not be empty or whitespace.")
        return cleaned


async def _mark_run_failed(
    run_id: str,
    code: str,
    message: str,
    report_json: dict | None = None,
    *,
    user_id: str | None = None,
) -> None:
    resolved_user_id = user_id
    async with get_pool().connection() as conn, conn.cursor() as cur:
        if report_json is not None:
            await cur.execute(
                "UPDATE runs SET status = 'failed', error_json = %s, report_json = %s, updated_at = NOW() WHERE id = %s AND status <> 'cancelled' RETURNING user_id;",
                (Jsonb({"code": code, "message": message[:500]}), Jsonb(report_json), run_id),
            )
        else:
            await cur.execute(
                "UPDATE runs SET status = 'failed', error_json = %s, updated_at = NOW() WHERE id = %s AND status <> 'cancelled' RETURNING user_id;",
                (Jsonb({"code": code, "message": message[:500]}), run_id),
            )
        row = await cur.fetchone()
        if resolved_user_id is None and row is not None and row[0]:
            resolved_user_id = str(row[0])
    if resolved_user_id:
        await hub.broadcast_ui({"type": "run.completed", "run_id": run_id, "status": "failed"}, user_id=resolved_user_id)


async def _execute_run(initial_state: dict, thread_id: str) -> None:
    run_id = initial_state["run_id"]
    user_id = str(initial_state["user_id"])
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}
    try:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE runs SET status = 'running', updated_at = NOW() WHERE id = %s AND status = 'queued' RETURNING id;",
                (run_id,),
            )
            if await cur.fetchone() is None:
                logger.info("Skipping _execute_run for run_id=%s because it is no longer queued.", run_id)
                return
        async with acquire_thread_lock(thread_id):
            graph = get_compiled_graph()
            result, has_interrupt = await _stream_graph_and_get_state(
                graph,
                initial_state,
                config,
                run_id,
                user_id=user_id,
            )
        snapshot_error = result.pop(_SNAPSHOT_ERROR_KEY, None)
        final_report = result.get("final_report")
        if has_interrupt:
            if final_report:
                async with get_pool().connection() as conn, conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE runs SET report_json = %s, updated_at = NOW() WHERE id = %s;",
                        (Jsonb(final_report), run_id),
                    )
            return

        if snapshot_error is not None:
            await _mark_run_failed(
                run_id,
                "STATE_SNAPSHOT_FAILED",
                f"Could not verify final run state: {snapshot_error}",
                report_json=final_report,
                user_id=user_id,
            )
            return

        errors = result.get("errors")
        if errors:
            last_err = errors[-1] if isinstance(errors[-1], dict) else {}
            await _mark_run_failed(
                run_id,
                str(last_err.get("code") or "RUN_EXECUTION_ERROR"),
                str(last_err.get("message") or "Run exited with errors."),
                report_json=final_report,
                user_id=user_id,
            )
            return

        async with get_pool().connection() as conn, conn.cursor() as cur:
            if final_report:
                await cur.execute(
                    """
                    UPDATE runs
                    SET status = 'completed',
                        report_json = %s,
                        updated_at = NOW()
                    WHERE id = %s
                      AND status NOT IN ('cancelled', 'failed', 'completed', 'awaiting_approval', 'awaiting_doc_consent');
                    """,
                    (Jsonb(final_report), run_id),
                )
            else:
                await cur.execute(
                    """
                    UPDATE runs
                    SET status = 'completed',
                        updated_at = NOW()
                    WHERE id = %s
                      AND status NOT IN ('cancelled', 'failed', 'completed', 'awaiting_approval', 'awaiting_doc_consent');
                    """,
                    (run_id,),
                )
        await hub.broadcast_ui({"type": "run.completed", "run_id": run_id, "status": "completed"}, user_id=user_id)
    except Exception:
        logger.exception("Run execution failed for run_id=%s", run_id)
        await _mark_run_failed(
            run_id,
            "RUN_EXECUTION_ERROR",
            "An internal error occurred while executing the run.",
            user_id=user_id,
        )


async def _resume_run(
    run_id: str,
    thread_id: str,
    decision: str,
    stage: str = "pr_approval",
    *,
    user_id: str,
    include_docs: bool = True,
) -> None:
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}
    try:
        async with acquire_thread_lock(thread_id):
            graph = get_compiled_graph()
            result, has_interrupt = await _stream_graph_and_get_state(
                graph,
                Command(resume={"decision": decision, "stage": stage, "include_docs": include_docs}),
                config,
                run_id,
                user_id=user_id,
            )
        snapshot_error = result.pop(_SNAPSHOT_ERROR_KEY, None)
        if not has_interrupt:
            if snapshot_error is not None:
                await _mark_run_failed(
                    run_id,
                    "STATE_SNAPSHOT_FAILED",
                    f"Could not verify final run state: {snapshot_error}",
                    user_id=user_id,
                )
            elif decision == "reject":
                async with get_pool().connection() as conn, conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE runs SET status = 'completed', updated_at = NOW() WHERE id = %s AND status NOT IN ('cancelled', 'failed');",
                        (run_id,),
                    )
                await hub.broadcast_ui({"type": "run.completed", "run_id": run_id, "status": "completed"}, user_id=user_id)
            elif not result.get("pr_url") and result.get("errors"):
                last_err = result["errors"][-1] if isinstance(result["errors"][-1], dict) else {}
                await _mark_run_failed(
                    run_id,
                    str(last_err.get("code") or "PR_CREATION_FAILED"),
                    str(last_err.get("message") or "Pull Request creation did not complete."),
                    user_id=user_id,
                )
            else:
                async with get_pool().connection() as conn, conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE runs SET status = 'completed', updated_at = NOW() WHERE id = %s AND status = 'running';",
                        (run_id,),
                    )
                await hub.broadcast_ui({"type": "run.completed", "run_id": run_id, "status": "completed"}, user_id=user_id)
    except Exception:
        logger.exception("Run resume failed for run_id=%s", run_id)
        await _mark_run_failed(
            run_id,
            "RUN_RESUME_ERROR",
            "An internal error occurred while resuming the run.",
            user_id=user_id,
        )


@router.post("", status_code=201)
async def create_run(
    body: CreateRunRequest,
    background_tasks: BackgroundTasks,
    session: Annotated[dict, Depends(get_current_session)],
) -> dict:
    user_id = session["user_id"]
    repo_id_str = str(body.repo_id)
    thread_id = f"thread-{uuid.uuid4()}"
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT github_repo_id, full_name, default_branch, last_indexed_sha
            FROM repositories
            WHERE id = %s AND user_id = %s;
            """,
            (repo_id_str, user_id),
        )
        repo_row = await cur.fetchone()
        if repo_row is None:
            raise AppError("REPO_NOT_FOUND", "Repository not found.", 404)
        indexed_sha = str(repo_row[3] or "").strip()
        if not indexed_sha:
            raise AppError(
                "REPO_NOT_INDEXED",
                "Repository must be indexed before starting a run.",
                409,
            )
        await cur.execute(
            """
            INSERT INTO runs (user_id, repo_id, thread_id, prompt, status)
            VALUES (%s, %s, %s, %s, 'queued')
            RETURNING id, thread_id, status;
            """,
            (user_id, repo_id_str, thread_id, body.prompt.strip()),
        )
        row = await cur.fetchone()
    if row is None:
        raise AppError("RUN_CREATE_FAILED", "Failed to create run.", 500)

    run_id_str = str(row[0])
    initial_state = {
        "run_id": run_id_str,
        "thread_id": thread_id,
        "user_id": user_id,
        "repo_id": repo_id_str,
        "github_repo_id": int(repo_row[0]),
        "full_name": repo_row[1],
        "default_branch": repo_row[2],
        "commit_sha": indexed_sha,
        "user_request": body.prompt.strip(),
        "include_docs": body.include_docs,
        "run_concolic": body.run_concolic,
        "doc_pr_consent": "pending" if body.include_docs else "not_needed",
        "pr_approval_status": "not_requested",
        "cancelled": False,
    }
    background_tasks.add_task(_execute_run, initial_state, thread_id)
    return {"run_id": run_id_str, "thread_id": row[1], "status": row[2]}


@router.get("")
async def list_runs(session: Annotated[dict, Depends(get_current_session)]) -> dict:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "SELECT id, prompt, status, pr_url, created_at FROM runs WHERE user_id = %s ORDER BY created_at DESC LIMIT 50;",
            (session["user_id"],),
        )
        rows = await cur.fetchall()
    return {
        "runs": [
            {
                "id": str(r[0]),
                "prompt": r[1],
                "status": r[2],
                "pr_url": r[3],
                "created_at": r[4].isoformat(),
            }
            for r in rows
        ]
    }


@router.get("/{run_id}")
async def get_run(run_id: uuid.UUID, session: Annotated[dict, Depends(get_current_session)]) -> dict:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "SELECT id, repo_id, prompt, status, pr_url, report_json, error_json FROM runs WHERE id = %s AND user_id = %s;",
            (str(run_id), session["user_id"]),
        )
        row = await cur.fetchone()
        if row is None:
            raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
        await cur.execute(
            """
            SELECT job_type, status, error_code, result_json, updated_at
            FROM execution_jobs
            WHERE run_id = %s
            ORDER BY created_at ASC, id ASC;
            """,
            (str(run_id),),
        )
        job_rows = await cur.fetchall()

    job_logs: list[dict[str, str]] = []
    for job_type, job_status, error_code, result_json, _updated_at in job_rows:
        rj = result_json if isinstance(result_json, dict) else {}
        exit_code = rj.get("exit_code")
        summary = f"[docker] {job_type} -> {job_status}"
        if exit_code is not None:
            summary += f" (exit_code={exit_code})"
        if error_code:
            summary += f" [{error_code}]"
        job_logs.append({"stream": "system", "line": summary, "message": summary})
        for key, stream in (("stdout", "stdout"), ("stderr", "stderr")):
            raw_out = str(rj.get(key) or "").strip()
            if raw_out:
                snippet = raw_out[:600]
                job_logs.append({"stream": stream, "line": snippet, "message": snippet})

    return {
        "id": str(row[0]),
        "repo_id": str(row[1]),
        "prompt": row[2],
        "status": row[3],
        "pr_url": row[4],
        "report": row[5],
        "error": row[6],
        "step_statuses": dict(_run_step_statuses.get(str(row[0]), {})),
        "job_logs": job_logs,
    }


@router.post("/{run_id}/cancel")
async def cancel_run(run_id: uuid.UUID, session: Annotated[dict, Depends(get_current_session)]) -> dict:
    run_id_str = str(run_id)
    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE runs
            SET status = 'cancelled', updated_at = NOW()
            WHERE id = %s
              AND user_id = %s
              AND status IN ('queued', 'running', 'awaiting_approval', 'awaiting_doc_consent')
            RETURNING id;
            """,
            (run_id_str, session["user_id"]),
        )
        if await cur.fetchone() is None:
            await cur.execute(
                "SELECT status FROM runs WHERE id = %s AND user_id = %s;",
                (run_id_str, session["user_id"]),
            )
            existing = await cur.fetchone()
            if existing is None:
                raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
            raise AppError("RUN_ALREADY_TERMINAL", f"Run is already '{existing[0]}' and cannot be cancelled.", 409)
        await cur.execute(
            """
            UPDATE execution_jobs
            SET status = 'cancelled', updated_at = NOW()
            WHERE run_id = %s AND status IN ('pending','leased','running')
            RETURNING id;
            """,
            (run_id_str,),
        )
        cancelled_rows = await cur.fetchall()
        cancelled_job_ids = [str(r[0]) for r in cancelled_rows if r and r[0] is not None]
    signal_run_jobs_updated(run_id_str)
    if cancelled_job_ids:
        await hub.notify_runner(
            {
                "type": "job.cancel",
                "run_id": run_id_str,
                "job_ids": cancelled_job_ids,
            }
        )
    await hub.broadcast_ui(
        {"type": "run.completed", "run_id": run_id_str, "status": "cancelled"},
        user_id=session["user_id"],
    )
    return {"run_id": run_id_str, "status": "cancelled"}


@router.get("/{run_id}/report")
async def get_report(run_id: uuid.UUID, session: Annotated[dict, Depends(get_current_session)]) -> dict:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "SELECT report_json FROM runs WHERE id = %s AND user_id = %s;",
            (str(run_id), session["user_id"]),
        )
        row = await cur.fetchone()
    if row is None:
        raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
    return row[0] or {
        "verification_status": "not_run",
        "verified_failures": [],
        "static_findings": [],
        "llm_hypotheses": [],
        "test_summary": {},
        "concolic_summary": {},
        "execution_limitations": [],
        "remaining_risks": [],
    }


@router.get("/{run_id}/approval")
async def get_approval(run_id: uuid.UUID, session: Annotated[dict, Depends(get_current_session)]) -> dict:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT a.status, a.proposed_branch, a.proposed_pr_title, a.proposed_patch_diff, a.approved_changeset_sha256, a.expires_at
            FROM approvals a
            JOIN runs r ON r.id = a.run_id
            WHERE a.run_id = %s AND r.user_id = %s;
            """,
            (str(run_id), session["user_id"]),
        )
        row = await cur.fetchone()
    if row is None:
        raise AppError("APPROVAL_NOT_FOUND", "No pending approval found.", 404)
    return {
        "approval_status": row[0],
        "proposed_branch": row[1],
        "proposed_pr_title": row[2],
        "diffs": row[3],
        "changeset_sha256": row[4],
        "expires_at": row[5].isoformat() if row[5] is not None else None,
    }


@router.post("/{run_id}/approval")
async def decide_approval(
    run_id: uuid.UUID,
    body: ApprovalDecisionRequest,
    background_tasks: BackgroundTasks,
    session: Annotated[dict, Depends(get_current_session)],
) -> dict:
    run_id_str = str(run_id)
    user_id = session["user_id"]

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT r.thread_id, r.status, r.pr_url, repo.default_branch
            FROM runs r
            JOIN repositories repo ON repo.id = r.repo_id
            WHERE r.id = %s AND r.user_id = %s;
            """,
            (run_id_str, user_id),
        )
        run_row = await cur.fetchone()

    if run_row is None:
        raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
    thread_id, run_status, pr_url, default_branch = run_row
    if run_status == "cancelled":
        raise AppError("RUN_CANCELLED", "Cannot approve or resume a cancelled run.", 409)
    if pr_url:
        raise AppError("PR_ALREADY_EXISTS", "A Pull Request has already been created for this run.", 409)
    if body.branch_name and body.branch_name.lower() == str(default_branch).lower():
        raise AppError("PROTECTED_BRANCH", "Target branch cannot match the repository default branch.", 400)

    # Step 1 of 2-step HITL flow: confirm whether to generate docs & prepare a PR
    if body.stage == "confirm_pr":
        if run_status != "awaiting_doc_consent":
            raise AppError("INVALID_STAGE", "Run is not awaiting PR/doc confirmation.", 409)
        new_run_status = "running" if body.decision == "approve" else "completed"
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE runs
                SET status = %s, updated_at = NOW()
                WHERE id = %s
                  AND status = 'awaiting_doc_consent'
                  AND NOT EXISTS (SELECT 1 FROM approvals WHERE run_id = %s)
                RETURNING id;
                """,
                (new_run_status, run_id_str, run_id_str),
            )
            if await cur.fetchone() is None:
                raise AppError("INVALID_STAGE", "Run is no longer awaiting PR/doc confirmation.", 409)
        background_tasks.add_task(
            _resume_run,
            run_id_str,
            str(thread_id),
            body.decision,
            "confirm_pr",
            user_id=user_id,
            include_docs=body.include_docs,
        )
        return {
            "run_id": run_id_str,
            "stage": "confirm_pr",
            "doc_pr_consent": "approved" if body.decision == "approve" else "rejected",
            "include_docs": body.decision == "approve" and body.include_docs,
        }

    # Step 2 (or single-step when include_docs=False): authoritative PR approval
    if run_status != "awaiting_approval":
        raise AppError("INVALID_STAGE", "Run is not awaiting PR approval.", 409)

    from datetime import UTC, datetime, timedelta

    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            "SELECT status FROM runs WHERE id = %s AND user_id = %s FOR UPDATE;",
            (run_id_str, user_id),
        )
        locked_run = await cur.fetchone()
        if locked_run is None:
            raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
        if locked_run[0] == "cancelled":
            raise AppError("RUN_CANCELLED", "Cannot approve or resume a cancelled run.", 409)
        if locked_run[0] != "awaiting_approval":
            raise AppError("INVALID_STAGE", "Run is not awaiting PR approval.", 409)

        await cur.execute(
            """
            SELECT a.approved_changeset_sha256, a.status
            FROM approvals a
            JOIN runs r ON r.id = a.run_id
            WHERE a.run_id = %s AND r.user_id = %s
            FOR UPDATE;
            """,
            (run_id_str, user_id),
        )
        approval_row = await cur.fetchone()
        if approval_row is None or approval_row[1] != "pending":
            raise AppError("APPROVAL_NOT_PENDING", "No pending approval available to update.", 409)

        expected_digest = str(approval_row[0] or "")
        if body.decision == "approve":
            expires_at = datetime.now(UTC) + timedelta(hours=24)
            await cur.execute(
                """
                UPDATE approvals a
                SET status = 'approved',
                    approved_by_user_id = %s,
                    decision_comment = %s,
                    decided_at = NOW(),
                    expires_at = %s,
                    proposed_branch = COALESCE(%s, a.proposed_branch),
                    proposed_pr_title = COALESCE(%s, a.proposed_pr_title)
                FROM runs r
                JOIN repositories repo ON repo.id = r.repo_id
                WHERE a.run_id = %s
                  AND r.id = a.run_id
                  AND r.user_id = %s
                  AND repo.user_id = %s
                  AND a.status = 'pending'
                  AND a.approved_changeset_sha256 = %s
                RETURNING a.id;
                """,
                (
                    user_id,
                    body.comment or "",
                    expires_at,
                    body.branch_name,
                    body.pr_title,
                    run_id_str,
                    user_id,
                    user_id,
                    expected_digest,
                ),
            )
            if await cur.fetchone() is None:
                raise AppError(
                    "APPROVAL_UPDATE_FAILED",
                    "Approval could not be granted (missing run, wrong owner, invalid state, or digest mismatch).",
                    409,
                )
            new_status = "approved"
            next_run_status = "running"
        else:
            await cur.execute(
                """
                UPDATE approvals a
                SET status = 'revoked',
                    decision_comment = %s,
                    revoked_at = NOW()
                FROM runs r
                JOIN repositories repo ON repo.id = r.repo_id
                WHERE a.run_id = %s
                  AND r.id = a.run_id
                  AND r.user_id = %s
                  AND repo.user_id = %s
                  AND a.status IN ('pending', 'approved')
                RETURNING a.id;
                """,
                (body.comment or "", run_id_str, user_id, user_id),
            )
            if await cur.fetchone() is None:
                raise AppError(
                    "APPROVAL_REVOKE_FAILED",
                    "Approval cannot be revoked (not found, wrong owner, or already being consumed/consumed).",
                    409,
                )
            new_status = "rejected"
            next_run_status = "completed"

        await cur.execute(
            "UPDATE runs SET status = %s, updated_at = NOW() WHERE id = %s AND status = 'awaiting_approval' RETURNING id;",
            (next_run_status, run_id_str),
        )
        if await cur.fetchone() is None:
            raise AppError("RUN_CANCELLED", "Run was cancelled before resuming.", 409)
    background_tasks.add_task(_resume_run, run_id_str, str(thread_id), body.decision, "pr_approval", user_id=user_id)
    return {"run_id": run_id_str, "stage": "pr_approval", "approval_status": new_status}
