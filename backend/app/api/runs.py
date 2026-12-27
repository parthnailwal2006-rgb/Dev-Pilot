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
from app.mcp.github_write import (
    PROTECTED_BRANCHES,
    approve_run_changes,
    revoke_run_approval,
)

router = APIRouter(prefix="/api/runs", tags=["runs"])
logger = logging.getLogger("devpilot.runs")

_GIT_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/\-]+$")


class CreateRunRequest(BaseModel):
    repo_id: uuid.UUID
    prompt: str = Field(min_length=10, max_length=4000)
    include_docs: bool = False
    run_concolic: bool = True


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    stage: Literal["confirm_pr", "pr_approval"] = "pr_approval"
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


async def _mark_run_failed(run_id: str, code: str, message: str) -> None:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "UPDATE runs SET status = 'failed', error_json = %s, updated_at = NOW() WHERE id = %s AND status <> 'cancelled';",
            (Jsonb({"code": code, "message": message[:500]}), run_id),
        )


async def _execute_run(initial_state: dict, thread_id: str) -> None:
    run_id = initial_state["run_id"]
    try:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE runs SET status = 'running', updated_at = NOW() WHERE id = %s AND status = 'queued';",
                (run_id,),
            )
        async with acquire_thread_lock(thread_id):
            graph = get_compiled_graph()
            result = await graph.ainvoke(
                initial_state,
                config={"configurable": {"thread_id": thread_id}, "recursion_limit": 25},
            )
        final_report = result.get("final_report")
        if final_report:
            async with get_pool().connection() as conn, conn.cursor() as cur:
                await cur.execute(
                    "UPDATE runs SET report_json = %s, updated_at = NOW() WHERE id = %s;",
                    (Jsonb(final_report), run_id),
                )
        if not result.get("__interrupt__"):
            if result.get("errors") and (result.get("pr_approval_status") == "not_requested" or not (result.get("proposed_patch_diff") or "").strip()):
                last_err = result["errors"][-1] if isinstance(result["errors"][-1], dict) else {}
                await _mark_run_failed(
                    run_id,
                    str(last_err.get("code") or "RUN_EXECUTION_ERROR"),
                    str(last_err.get("message") or "Run exited with errors."),
                )
            elif not (result.get("proposed_patch_diff") or "").strip():
                async with get_pool().connection() as conn, conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE runs SET status = 'completed', updated_at = NOW() WHERE id = %s AND status NOT IN ('cancelled', 'failed', 'completed');",
                        (run_id,),
                    )
            elif result.get("errors"):
                last_err = result["errors"][-1] if isinstance(result["errors"][-1], dict) else {}
                await _mark_run_failed(
                    run_id,
                    str(last_err.get("code") or "RUN_EXECUTION_ERROR"),
                    str(last_err.get("message") or "Run exited with errors."),
                )
            else:
                async with get_pool().connection() as conn, conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE runs SET status = 'completed', updated_at = NOW() WHERE id = %s AND status NOT IN ('cancelled', 'failed', 'completed', 'awaiting_approval', 'awaiting_doc_consent');",
                        (run_id,),
                    )
    except Exception as exc:
        logger.exception("Run execution failed for run_id=%s", run_id)
        await _mark_run_failed(run_id, "RUN_EXECUTION_ERROR", str(exc))


async def _resume_run(run_id: str, thread_id: str, decision: str) -> None:
    try:
        async with acquire_thread_lock(thread_id):
            graph = get_compiled_graph()
            result = await graph.ainvoke(
                Command(resume={"decision": decision}),
                config={"configurable": {"thread_id": thread_id}, "recursion_limit": 25},
            )
        if not result.get("__interrupt__"):
            if decision == "reject":
                async with get_pool().connection() as conn, conn.cursor() as cur:
                    await cur.execute(
                        "UPDATE runs SET status = 'completed', updated_at = NOW() WHERE id = %s AND status NOT IN ('cancelled', 'failed');",
                        (run_id,),
                    )
            elif not result.get("pr_url") and result.get("errors"):
                last_err = result["errors"][-1] if isinstance(result["errors"][-1], dict) else {}
                await _mark_run_failed(
                    run_id,
                    str(last_err.get("code") or "PR_CREATION_FAILED"),
                    str(last_err.get("message") or "Pull Request creation did not complete."),
                )
    except Exception as exc:
        logger.exception("Run resume failed for run_id=%s", run_id)
        await _mark_run_failed(run_id, "RUN_RESUME_ERROR", str(exc))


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
        "commit_sha": repo_row[3] or "",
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
            "SELECT id, prompt, status, pr_url, report_json, error_json FROM runs WHERE id = %s AND user_id = %s;",
            (str(run_id), session["user_id"]),
        )
        row = await cur.fetchone()
    if row is None:
        raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
    return {
        "id": str(row[0]),
        "prompt": row[1],
        "status": row[2],
        "pr_url": row[3],
        "report": row[4],
        "error": row[5],
        "step_statuses": {},
    }


@router.post("/{run_id}/cancel")
async def cancel_run(run_id: uuid.UUID, session: Annotated[dict, Depends(get_current_session)]) -> dict:
    run_id_str = str(run_id)
    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            "UPDATE runs SET status = 'cancelled', updated_at = NOW() WHERE id = %s AND user_id = %s RETURNING id;",
            (run_id_str, session["user_id"]),
        )
        if await cur.fetchone() is None:
            raise AppError("RUN_NOT_FOUND", "Run not found.", 404)
        await cur.execute(
            "UPDATE execution_jobs SET status = 'cancelled', updated_at = NOW() WHERE run_id = %s AND status IN ('pending','leased','running');",
            (run_id_str,),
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
                "UPDATE runs SET status = %s, updated_at = NOW() WHERE id = %s AND status = 'awaiting_doc_consent' RETURNING id;",
                (new_run_status, run_id_str),
            )
            if await cur.fetchone() is None:
                raise AppError("INVALID_STAGE", "Run is no longer awaiting PR/doc confirmation.", 409)
        background_tasks.add_task(_resume_run, run_id_str, str(thread_id), body.decision)
        return {"run_id": run_id_str, "stage": "confirm_pr", "doc_pr_consent": "approved" if body.decision == "approve" else "rejected"}

    # Step 2 (or single-step when include_docs=False): authoritative PR approval
    if run_status != "awaiting_approval":
        raise AppError("INVALID_STAGE", "Run is not awaiting PR approval.", 409)
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT a.approved_changeset_sha256, a.status
            FROM approvals a
            JOIN runs r ON r.id = a.run_id
            WHERE a.run_id = %s AND r.user_id = %s;
            """,
            (run_id_str, user_id),
        )
        approval_row = await cur.fetchone()
    if approval_row is None or approval_row[1] != "pending":
        raise AppError("APPROVAL_NOT_PENDING", "No pending approval available to update.", 409)

    expected_digest = str(approval_row[0] or "")
    if body.decision == "approve":
        await approve_run_changes(
            run_id=run_id_str,
            user_id=user_id,
            expected_digest=expected_digest,
            decision_comment=body.comment or "",
        )
        if body.branch_name or body.pr_title:
            async with get_pool().connection() as conn, conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE approvals
                    SET proposed_branch = COALESCE(%s, proposed_branch),
                        proposed_pr_title = COALESCE(%s, proposed_pr_title)
                    WHERE run_id = %s AND status = 'approved';
                    """,
                    (body.branch_name, body.pr_title, run_id_str),
                )
        new_status = "approved"
        next_run_status = "running"
    else:
        await revoke_run_approval(
            run_id=run_id_str,
            user_id=user_id,
            decision_comment=body.comment or "",
        )
        new_status = "rejected"
        next_run_status = "completed"

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "UPDATE runs SET status = %s, updated_at = NOW() WHERE id = %s AND status <> 'cancelled' RETURNING id;",
            (next_run_status, run_id_str),
        )
        if await cur.fetchone() is None:
            raise AppError("RUN_CANCELLED", "Run was cancelled before resuming.", 409)
    background_tasks.add_task(_resume_run, run_id_str, str(thread_id), body.decision)
    return {"run_id": run_id_str, "stage": "pr_approval", "approval_status": new_status}
