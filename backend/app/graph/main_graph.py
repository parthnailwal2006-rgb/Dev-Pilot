from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from psycopg.types.json import Jsonb

from app.agents.bug_detection import bug_detection_node
from app.agents.code_review import code_review_node
from app.agents.codebase import codebase_node
from app.agents.documentation import documentation_node
from app.agents.fix_generator import fix_generator_node
from app.agents.manager import aggregate_report_node, plan_task_node
from app.core.errors import AppError
from app.core.security import decrypt_token
from app.db.langgraph_memory import get_checkpointer, get_store
from app.db.pool import get_pool
from app.graph.state import DevPilotState
from app.graph.testing_subgraph import (
    MAX_TESTING_ITERS,
    build_testing_subgraph,
    static_scan_job_node,
)
from app.mcp.github_write import (
    create_branch_commit_and_pr,
    create_or_replace_pending_approval,
)
from app.mcp.patch_applier import build_files_to_commit_from_diff


def _combined_diff(state: DevPilotState) -> str:
    parts = [
        p.strip("\r\n")
        for p in (state.get("proposed_patch_diff") or "", state.get("doc_patch_diff") or "")
        if p and p.strip()
    ]
    return "\n".join(parts)


async def confirm_pr_node(state: DevPilotState) -> dict[str, Any]:
    """Pause 1: ask if user wants docs + a PR BEFORE running documentation_node."""
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE runs
            SET status = 'awaiting_doc_consent', updated_at = NOW()
            WHERE id = %s
              AND status <> 'cancelled'
              AND NOT EXISTS (SELECT 1 FROM approvals WHERE run_id = %s)
            RETURNING id;
            """,
            (state["run_id"], state["run_id"]),
        )
        row = await cur.fetchone()
        if row is None:
            await cur.execute("SELECT status FROM runs WHERE id = %s;", (state["run_id"],))
            st_row = await cur.fetchone()
            if st_row is not None and st_row[0] == "cancelled":
                return {"cancelled": True, "doc_pr_consent": "rejected"}

    decision = interrupt(
        {
            "stage": "confirm_pr",
            "run_id": state["run_id"],
            "message": "Analysis and code fixes are ready. Do you want to generate docs and prepare a PR?",
        }
    )
    wants_pr = isinstance(decision, dict) and decision.get("decision") == "approve"
    include_docs = bool(decision.get("include_docs", True)) if isinstance(decision, dict) else True
    return {
        "doc_pr_consent": "approved" if wants_pr else "rejected",
        "include_docs": wants_pr and include_docs,
    }


async def human_approval_node(state: DevPilotState) -> dict[str, Any]:
    """Validate base `commit_sha`, apply diff in memory, persist SHA-256-bound approval, and pause."""
    diff = _combined_diff(state)
    if not diff:
        return {"pr_approval_status": "not_requested"}

    run_id = state["run_id"]
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT status, proposed_branch, proposed_pr_title, approved_changeset_sha256
            FROM approvals
            WHERE run_id = %s;
            """,
            (run_id,),
        )
        existing_approval = await cur.fetchone()

    # LangGraph re-executes the node from line 1 when resuming from interrupt().
    # If the user already decided this approval in DB, jump straight to interrupt()
    # to receive the resumed Command value without replacing the decided record.
    if existing_approval is not None and existing_approval[0] in (
        "approved",
        "rejected",
        "revoked",
        "consuming",
        "consumed",
    ):
        decision = interrupt(
            {
                "stage": "pr_approval",
                "run_id": run_id,
                "diffs": diff,
                "base_commit_sha": str(state.get("commit_sha") or "").strip(),
                "proposed_branch": existing_approval[1],
                "proposed_pr_title": existing_approval[2],
                "changeset_sha256": existing_approval[3],
            }
        )
        approved = (
            isinstance(decision, dict)
            and decision.get("decision") == "approve"
            and decision.get("stage", "pr_approval") == "pr_approval"
        )
        return {"pr_approval_status": "approved" if approved else "rejected"}

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT u.encrypted_github_token,
                   r.full_name,
                   r.default_branch,
                   r.last_indexed_sha
            FROM runs rn
            JOIN users u ON u.id = rn.user_id
            JOIN repositories r ON r.id = rn.repo_id
            WHERE rn.id = %s AND rn.user_id = %s;
            """,
            (run_id, state["user_id"]),
        )
        repo_row = await cur.fetchone()

    if repo_row is None:
        msg = "Missing repository context for patch application."
        return {
            "pr_approval_status": "not_requested",
            "errors": [{"code": "PR_CONTEXT_MISSING", "message": msg}],
            "execution_limitations": [msg],
        }

    encrypted_token, full_name, default_branch, _last_indexed_sha = repo_row
    base_commit_sha = str(state.get("commit_sha") or "").strip()

    try:
        token = decrypt_token(encrypted_token)
        files_to_commit = await build_files_to_commit_from_diff(
            diff_text=diff,
            token=token,
            full_name=str(full_name),
            default_branch=str(default_branch),
            expected_commit_sha=base_commit_sha,
        )
    except AppError as exc:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE runs SET status = 'failed', error_json = %s, updated_at = NOW() WHERE id = %s AND status <> 'cancelled';",
                (Jsonb({"code": exc.code, "message": exc.message}), run_id),
            )
        return {
            "pr_approval_status": "not_requested",
            "errors": [{"code": exc.code, "message": exc.message}],
            "execution_limitations": [exc.message],
        }

    proposed_branch = f"devpilot/run-{run_id[:8]}"
    proposed_pr_title = f"DevPilot AI: {state['user_request'][:60].strip()}"

    approval_meta = await create_or_replace_pending_approval(
        run_id=run_id,
        user_id=state["user_id"],
        proposed_branch=proposed_branch,
        proposed_pr_title=proposed_pr_title,
        proposed_patch_diff=diff,
        files_to_commit=files_to_commit,
    )
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            "UPDATE runs SET status = 'awaiting_approval', updated_at = NOW() WHERE id = %s AND status <> 'cancelled' RETURNING id;",
            (run_id,),
        )
        if await cur.fetchone() is None:
            return {"cancelled": True, "pr_approval_status": "not_requested"}

    decision = interrupt(
        {
            "stage": "pr_approval",
            "run_id": run_id,
            "diffs": diff,
            "target_files": sorted(files_to_commit.keys()),
            "base_commit_sha": base_commit_sha,
            "proposed_branch": proposed_branch,
            "proposed_pr_title": proposed_pr_title,
            "changeset_sha256": approval_meta["changeset_sha256"],
        }
    )
    approved = (
        isinstance(decision, dict)
        and decision.get("decision") == "approve"
        and decision.get("stage", "pr_approval") == "pr_approval"
    )
    return {"pr_approval_status": "approved" if approved else "rejected"}


async def create_pr_node(state: DevPilotState) -> dict[str, Any]:
    """Re-verify `commit_sha`, re-apply approved diff, and execute write-gated GitHub PR creation."""
    if state.get("pr_approval_status") != "approved":
        return {}

    run_id = state["run_id"]
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT rn.status,
                   rn.pr_url,
                   rn.user_id,
                   u.encrypted_github_token,
                   r.github_repo_id,
                   r.full_name,
                   r.default_branch,
                   r.last_indexed_sha,
                   a.status,
                   a.proposed_branch,
                   a.proposed_pr_title,
                   a.proposed_patch_diff
            FROM runs rn
            JOIN users u ON u.id = rn.user_id
            JOIN repositories r ON r.id = rn.repo_id
            JOIN approvals a ON a.run_id = rn.id
            WHERE rn.id = %s;
            """,
            (run_id,),
        )
        row = await cur.fetchone()

    if row is None:
        return {"errors": [{"code": "PR_CONTEXT_MISSING", "message": "Missing run/approval context."}]}

    (
        run_status,
        existing_pr_url,
        user_id,
        encrypted_token,
        github_repo_id,
        full_name,
        default_branch,
        _last_indexed_sha,
        approval_db_status,
        proposed_branch,
        proposed_pr_title,
        patch_diff_raw,
    ) = row

    # Idempotent fast return if PR was already created and persisted
    if existing_pr_url:
        return {"pr_url": str(existing_pr_url)}
    if run_status == "cancelled":
        return {"execution_limitations": ["PR creation skipped because run was cancelled."]}
    if approval_db_status != "approved":
        return {
            "errors": [
                {
                    "code": "APPROVAL_NOT_ACTIVE",
                    "message": f"Expected DB approval status 'approved', found '{approval_db_status}'.",
                }
            ]
        }

    patch_diff = (patch_diff_raw or "").strip()
    if not patch_diff:
        return {"errors": [{"code": "EMPTY_PATCH", "message": "No patch diff to commit."}]}

    base_commit_sha = str(state.get("commit_sha") or "").strip()
    try:
        token = decrypt_token(encrypted_token)
        files_to_commit = await build_files_to_commit_from_diff(
            diff_text=patch_diff,
            token=token,
            full_name=str(full_name),
            default_branch=str(default_branch),
            expected_commit_sha=base_commit_sha,
        )
        pr_url = await create_branch_commit_and_pr(
            run_id=run_id,
            user_id=str(user_id),
            token=token,
            full_name=str(full_name),
            base_branch=str(default_branch),
            new_branch=str(proposed_branch or f"devpilot/run-{run_id[:8]}"),
            pr_title=str(proposed_pr_title or f"DevPilot AI PR ({run_id[:8]})"),
            pr_body=f"Automated PR from DevPilot AI run `{run_id}` (base `{base_commit_sha[:8]}`).",
            files_to_commit=files_to_commit,
            github_repo_id=int(github_repo_id) if github_repo_id is not None else None,
        )
    except AppError as exc:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE runs SET status = 'failed', error_json = %s, updated_at = NOW() WHERE id = %s AND status <> 'cancelled';",
                (Jsonb({"code": exc.code, "message": exc.message}), run_id),
            )
        return {"errors": [{"code": exc.code, "message": exc.message}]}

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE runs
            SET pr_url = %s,
                status = CASE WHEN status <> 'cancelled' THEN 'completed' ELSE status END,
                updated_at = NOW()
            WHERE id = %s;
            """,
            (pr_url, run_id),
        )
    return {"pr_url": pr_url}


def _route_after_static_scan(state: DevPilotState) -> list[str] | str:
    """Stop immediately if the run was cancelled during static_scan_job to avoid burning LLM calls."""
    if state.get("cancelled"):
        return END
    return ["bug_detection_node", "code_review_node"]


def _route_after_tests(state: DevPilotState) -> str:
    """Self-healing loop: retry fix_generator only on real executed test failures up to MAX_TESTING_ITERS."""
    if state.get("cancelled"):
        return "aggregate_report"
    if state.get("proposed_patch_status") != "patch_generated" or not (state.get("proposed_patch_diff") or "").strip():
        return "aggregate_report"
    summary = state.get("test_summary") or {}
    executed = int(summary.get("executed", 0))
    failed = int(summary.get("failed", 0))
    iteration = int(summary.get("iteration", 0))
    timed_out = bool(summary.get("timed_out", False))
    if executed > 0 and failed > 0 and not timed_out and iteration < MAX_TESTING_ITERS:
        return "fix_generator_node"
    return "aggregate_report"


def _route_approval(state: DevPilotState) -> str:
    if state.get("cancelled"):
        return END
    has_patch = bool((state.get("proposed_patch_diff") or "").strip())
    if not has_patch:
        return END
    # Always ask in HITL (Step 1: confirm_pr) before drafting docs or opening a PR.
    return "confirm_pr"


def _route_after_confirm_pr(state: DevPilotState) -> str:
    if state.get("doc_pr_consent") != "approved":
        return END
    return "documentation_node" if state.get("include_docs", True) else "human_approval"


def _route_after_approval(state: DevPilotState) -> str:
    return "create_pr" if state.get("pr_approval_status") == "approved" else END


def build_main_graph(checkpointer=None, store=None):
    builder = StateGraph(DevPilotState)
    builder.add_node("plan_task", plan_task_node)
    builder.add_node("codebase_node", codebase_node)
    builder.add_node("static_scan_job", static_scan_job_node)
    builder.add_node("bug_detection_node", bug_detection_node)
    builder.add_node("code_review_node", code_review_node)
    builder.add_node("fix_generator_node", fix_generator_node)
    builder.add_node("testing_subgraph", build_testing_subgraph())
    builder.add_node("documentation_node", documentation_node)
    builder.add_node("aggregate_report", aggregate_report_node)
    builder.add_node("confirm_pr", confirm_pr_node)
    builder.add_node("human_approval", human_approval_node)
    builder.add_node("create_pr", create_pr_node)

    builder.add_edge(START, "plan_task")
    builder.add_edge("plan_task", "codebase_node")
    # Run deterministic static analysis BEFORE parallel LLM review/bug detection (architecture.md)
    builder.add_edge("codebase_node", "static_scan_job")
    # Parallel fan-out sharing retrieved context + static scan findings (no duplicate RAG calls);
    # short-circuit directly to END if cancelled during static_scan_job.
    builder.add_conditional_edges(
        "static_scan_job",
        _route_after_static_scan,
        ["bug_detection_node", "code_review_node", END],
    )
    builder.add_edge("bug_detection_node", "fix_generator_node")
    builder.add_edge("code_review_node", "fix_generator_node")
    builder.add_edge("fix_generator_node", "testing_subgraph")
    builder.add_conditional_edges(
        "testing_subgraph",
        _route_after_tests,
        ["fix_generator_node", "aggregate_report"],
    )
    builder.add_conditional_edges("aggregate_report", _route_approval, ["confirm_pr", "human_approval", END])
    builder.add_conditional_edges(
        "confirm_pr",
        _route_after_confirm_pr,
        ["documentation_node", "human_approval", END],
    )
    builder.add_edge("documentation_node", "human_approval")
    builder.add_conditional_edges("human_approval", _route_after_approval, ["create_pr", END])
    builder.add_edge("create_pr", END)

    return builder.compile(checkpointer=checkpointer, store=store)


def get_compiled_graph():
    """Return the main StateGraph compiled with the shared Neon checkpointer and store."""
    return build_main_graph(checkpointer=get_checkpointer(), store=get_store())
