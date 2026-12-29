import asyncio
import hashlib
import json
import logging
import os
import re
from datetime import UTC, datetime, timedelta
from pathlib import PureWindowsPath
from typing import Any

from mcp import ClientSession, types
from mcp.client.streamable_http import streamablehttp_client

from app.core.authz import parse_uuid
from app.core.errors import AppError
from app.db.pool import get_pool

PROTECTED_BRANCHES = {"main", "master"}
DEFAULT_GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/"
REQUIRED_WRITE_MCP_TOOLS = ("create_branch", "push_files", "create_pull_request")
WRITE_MCP_TOOLS = ",".join(REQUIRED_WRITE_MCP_TOOLS)
DEFAULT_APPROVAL_TTL_HOURS = 24
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
logger = logging.getLogger("devpilot.github_write")


def _validate_commit_paths(files_to_commit: dict[str, str]) -> None:
    """Reject unsafe, traversal, absolute, Windows-style, or .git paths before hashing or pushing."""
    for raw_path in files_to_commit:
        if not isinstance(raw_path, str) or not raw_path or raw_path != raw_path.strip():
            raise AppError("INVALID_FILE_PATH", "Commit file paths must be non-empty trimmed strings.", 400)
        if _CONTROL_CHAR_RE.search(raw_path) or "\\" in raw_path:
            raise AppError("INVALID_FILE_PATH", f"Unsafe characters in commit path '{raw_path}'.", 400)
        if raw_path.startswith("/") or raw_path.endswith("/") or "//" in raw_path:
            raise AppError("INVALID_FILE_PATH", f"Invalid commit path format '{raw_path}'.", 400)
        if PureWindowsPath(raw_path).drive:
            raise AppError("INVALID_FILE_PATH", f"Absolute drive path is forbidden: '{raw_path}'.", 400)
        parts = raw_path.split("/")
        if any(part in {"", ".", ".."} for part in parts):
            raise AppError("INVALID_FILE_PATH", f"Path traversal is forbidden in commit path '{raw_path}'.", 400)
        if parts[0].lower() == ".git":
            raise AppError("INVALID_FILE_PATH", f"Direct writes to '.git' are forbidden: '{raw_path}'.", 400)


def compute_changeset_digest(files_to_commit: dict[str, str]) -> str:
    """Compute a deterministic SHA-256 digest binding an approval to exact file paths & contents."""
    canonical = json.dumps(
        sorted(files_to_commit.items(), key=lambda item: item[0]),
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _split_repo(full_name: str) -> tuple[str, str]:
    """Validate and split 'owner/repo' into (owner, repo)."""
    parts = [p.strip() for p in full_name.strip().split("/")]
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise AppError("INVALID_REPO", "Repository name must be in 'owner/repo' format.", 400)
    return parts[0], parts[1]


async def create_or_replace_pending_approval(
    *,
    run_id: str,
    user_id: str,
    proposed_branch: str,
    proposed_pr_title: str,
    proposed_patch_diff: str,
    files_to_commit: dict[str, str],
    expires_in_hours: int = DEFAULT_APPROVAL_TTL_HOURS,
) -> dict[str, Any]:
    """Persist a pending approval bound to the run owner, canonical GitHub repo ID, and change digest."""
    if not files_to_commit:
        raise AppError("EMPTY_COMMIT", "At least one file is required to create an approval request.", 400)
    _validate_commit_paths(files_to_commit)
    if expires_in_hours < 1:
        raise ValueError("expires_in_hours must be at least 1.")

    rid = parse_uuid(run_id, code="INVALID_RUN_ID", label="run ID")
    uid = parse_uuid(user_id, code="INVALID_USER_ID", label="user ID")
    digest = compute_changeset_digest(files_to_commit)
    expires_at = datetime.now(UTC) + timedelta(hours=expires_in_hours)

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT repo.github_repo_id
            FROM runs r
            JOIN repositories repo ON repo.id = r.repo_id
            WHERE r.id = %s AND r.user_id = %s AND repo.user_id = %s;
            """,
            (rid, uid, uid),
        )
        repo_row = await cur.fetchone()
        if repo_row is None:
            raise AppError("RUN_NOT_FOUND", "Run not found or access denied.", 404)
        github_repo_id = int(repo_row[0])

        await cur.execute(
            """
            INSERT INTO approvals (
                run_id,
                status,
                proposed_branch,
                proposed_pr_title,
                proposed_patch_diff,
                approved_changeset_sha256,
                approved_github_repo_id,
                approved_by_user_id,
                expires_at,
                decided_at,
                consumed_at,
                revoked_at
            )
            VALUES (%s, 'pending', %s, %s, %s, %s, %s, NULL, %s, NULL, NULL, NULL)
            ON CONFLICT (run_id) DO UPDATE SET
                status = 'pending',
                proposed_branch = EXCLUDED.proposed_branch,
                proposed_pr_title = EXCLUDED.proposed_pr_title,
                proposed_patch_diff = EXCLUDED.proposed_patch_diff,
                approved_changeset_sha256 = EXCLUDED.approved_changeset_sha256,
                approved_github_repo_id = EXCLUDED.approved_github_repo_id,
                approved_by_user_id = NULL,
                expires_at = EXCLUDED.expires_at,
                decided_at = NULL,
                consumed_at = NULL,
                revoked_at = NULL
            WHERE approvals.status IN ('pending', 'rejected', 'revoked', 'failed')
            RETURNING id, status, approved_changeset_sha256, expires_at;
            """,
            (rid, proposed_branch, proposed_pr_title, proposed_patch_diff, digest, github_repo_id, expires_at),
        )
        row = await cur.fetchone()

    if row is None:
        raise AppError(
            "APPROVAL_LOCKED",
            "Approval is already active, being consumed, or consumed and cannot be replaced.",
            409,
        )
    return {
        "id": str(row[0]),
        "status": str(row[1]),
        "changeset_sha256": str(row[2]),
        "github_repo_id": github_repo_id,
        "expires_at": row[3].isoformat() if row[3] is not None else None,
    }


async def approve_run_changes(
    *,
    run_id: str,
    user_id: str,
    expected_digest: str,
    decision_comment: str = "",
    expires_in_hours: int = DEFAULT_APPROVAL_TTL_HOURS,
) -> dict[str, Any]:
    """Transition a pending approval to 'approved' for the exact reviewed change-set digest."""
    if expires_in_hours < 1:
        raise ValueError("expires_in_hours must be at least 1.")
    rid = parse_uuid(run_id, code="INVALID_RUN_ID", label="run ID")
    uid = parse_uuid(user_id, code="INVALID_USER_ID", label="user ID")
    expires_at = datetime.now(UTC) + timedelta(hours=expires_in_hours)

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE approvals a
            SET status = 'approved',
                approved_by_user_id = %s,
                decision_comment = %s,
                decided_at = NOW(),
                expires_at = %s
            FROM runs r
            JOIN repositories repo ON repo.id = r.repo_id
            WHERE a.run_id = %s
              AND r.id = a.run_id
              AND r.user_id = %s
              AND repo.user_id = %s
              AND a.status = 'pending'
              AND a.approved_changeset_sha256 = %s
            RETURNING a.id, a.status, a.expires_at;
            """,
            (uid, decision_comment, expires_at, rid, uid, uid, expected_digest),
        )
        row = await cur.fetchone()

    if row is None:
        raise AppError(
            "APPROVAL_UPDATE_FAILED",
            "Approval could not be granted (missing run, wrong owner, invalid state, or digest mismatch).",
            409,
        )
    return {
        "id": str(row[0]),
        "status": str(row[1]),
        "expires_at": row[2].isoformat() if row[2] is not None else None,
    }


async def revoke_run_approval(
    *,
    run_id: str,
    user_id: str,
    decision_comment: str = "",
) -> dict[str, Any]:
    """Revoke a pending or approved (not yet consuming/consumed) approval."""
    rid = parse_uuid(run_id, code="INVALID_RUN_ID", label="run ID")
    uid = parse_uuid(user_id, code="INVALID_USER_ID", label="user ID")

    async with get_pool().connection() as conn, conn.cursor() as cur:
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
            RETURNING a.id, a.status;
            """,
            (decision_comment, rid, uid, uid),
        )
        row = await cur.fetchone()

    if row is None:
        raise AppError(
            "APPROVAL_REVOKE_FAILED",
            "Approval cannot be revoked (not found, wrong owner, or already being consumed/consumed).",
            409,
        )
    return {"id": str(row[0]), "status": str(row[1])}


async def claim_approved_run_for_write(
    *,
    run_id: str,
    user_id: str,
    full_name: str,
    expected_digest: str,
    expected_github_repo_id: int | None = None,
    expected_branch: str | None = None,
) -> dict[str, Any]:
    """Atomically claim an approved run for GitHub write (TOCTOU-safe).

    Verifies:
    - Authenticated user owns both the run and repository.
    - Approval status is 'approved' and not expired.
    - Stored SHA-256 change-set digest matches `expected_digest`.
    - Canonical GitHub repo ID matches (when supplied or recorded on approval).
    - Target repository `full_name` matches.
    - Target branch matches `proposed_branch` (when supplied).
    """
    rid = parse_uuid(run_id, code="INVALID_RUN_ID", label="run ID")
    uid = parse_uuid(user_id, code="INVALID_USER_ID", label="user ID")
    normalized_expected_branch = (
        expected_branch.strip().removeprefix("refs/heads/") if expected_branch is not None else None
    )

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE approvals a
            SET status = 'consuming',
                consumed_at = NOW()
            FROM runs r
            JOIN repositories repo ON repo.id = r.repo_id
            WHERE a.run_id = %s
              AND r.id = a.run_id
              AND r.user_id = %s
              AND repo.user_id = %s
              AND repo.full_name = %s
              AND (a.approved_by_user_id IS NULL OR a.approved_by_user_id = %s)
              AND (a.approved_github_repo_id IS NULL OR a.approved_github_repo_id = repo.github_repo_id)
              AND (%s::BIGINT IS NULL OR repo.github_repo_id = %s::BIGINT)
              AND (%s::TEXT IS NULL OR a.proposed_branch = %s::TEXT)
              AND a.status = 'approved'
              AND r.status <> 'cancelled'
              AND (a.expires_at IS NULL OR a.expires_at > NOW())
              AND a.approved_changeset_sha256 = %s
            RETURNING a.id, repo.github_repo_id, repo.full_name;
            """,
            (
                rid,
                uid,
                uid,
                full_name,
                uid,
                expected_github_repo_id,
                expected_github_repo_id,
                normalized_expected_branch,
                normalized_expected_branch,
                expected_digest,
            ),
        )
        claimed = await cur.fetchone()
        if claimed is not None:
            return {
                "approval_id": str(claimed[0]),
                "github_repo_id": int(claimed[1]),
                "full_name": str(claimed[2]),
            }

        # Diagnostic query to return an accurate failure reason
        await cur.execute(
            """
            SELECT a.status,
                   a.approved_changeset_sha256,
                   a.approved_github_repo_id,
                   a.approved_by_user_id,
                   a.expires_at,
                   r.user_id,
                   repo.user_id,
                   repo.github_repo_id,
                   repo.full_name,
                   a.proposed_branch,
                   r.status
            FROM approvals a
            JOIN runs r ON r.id = a.run_id
            JOIN repositories repo ON repo.id = r.repo_id
            WHERE a.run_id = %s;
            """,
            (rid,),
        )
        existing = await cur.fetchone()

    if existing is None:
        raise AppError("APPROVAL_REQUIRED", "Run must be explicitly approved before writing to GitHub.", 403)

    (
        status,
        stored_digest,
        approved_gh_id,
        approved_by,
        expires_at,
        run_owner,
        repo_owner,
        repo_gh_id,
        repo_full_name,
        proposed_branch,
        run_status,
    ) = existing

    if str(run_owner) != uid or str(repo_owner) != uid or (approved_by is not None and str(approved_by) != uid):
        raise AppError("USER_FORBIDDEN", "Authenticated user does not own this approved run.", 403)
    if (
        repo_full_name != full_name
        or (approved_gh_id is not None and int(approved_gh_id) != int(repo_gh_id))
        or (expected_github_repo_id is not None and int(repo_gh_id) != int(expected_github_repo_id))
    ):
        raise AppError("REPO_MISMATCH", "Approved run does not match target repository identity.", 403)
    if run_status == "cancelled":
        raise AppError("RUN_CANCELLED", "Run was cancelled before writing to GitHub.", 409)
    if status in ("consuming", "consumed"):
        raise AppError("APPROVAL_ALREADY_CONSUMED", "This approval has already been consumed.", 409)
    if status != "approved":
        raise AppError("APPROVAL_REQUIRED", "Run must be explicitly approved before writing to GitHub.", 403)
    if expires_at is not None and expires_at <= datetime.now(UTC):
        raise AppError("APPROVAL_EXPIRED", "Approval has expired. Please review and approve again.", 403)
    if normalized_expected_branch is not None and str(proposed_branch or "") != normalized_expected_branch:
        raise AppError(
            "APPROVAL_BRANCH_MISMATCH",
            "Target branch does not match the branch approved by the user.",
            403,
        )
    if stored_digest != expected_digest:
        raise AppError(
            "APPROVAL_DIGEST_MISMATCH",
            "Files to commit do not match the exact change-set approved by the user.",
            403,
        )
    raise AppError("APPROVAL_REQUIRED", "Run approval could not be claimed.", 403)


async def _set_approval_status(approval_id: str, status: str) -> None:
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE approvals
            SET status = %s,
                consumed_at = CASE WHEN %s = 'approved' THEN NULL ELSE consumed_at END
            WHERE id = %s
              AND status = 'consuming';
            """,
            (status, status, approval_id),
        )


def _extract_mcp_payload(tool_name: str, result: Any) -> dict[str, Any]:
    """Check MCP tool error flag and extract JSON dict from structuredContent or TextContent."""
    text_parts = [
        block.text for block in (getattr(result, "content", None) or []) if isinstance(block, types.TextContent)
    ]
    raw_text = "\n".join(text_parts).strip()

    if getattr(result, "isError", False) or getattr(result, "is_error", False):
        detail = raw_text[:300] or f"MCP tool '{tool_name}' reported an error."
        raise AppError("GITHUB_MCP_ERROR", detail, 502)

    structured = getattr(result, "structuredContent", None) or getattr(result, "structured_content", None)
    if isinstance(structured, dict):
        return structured

    if raw_text:
        try:
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    return {"raw": raw_text}


def _mcp_headers(token: str) -> dict[str, str]:
    """Least-privilege headers for GitHub's remote MCP server (only PR write tools enabled)."""
    return {
        "Authorization": f"Bearer {token}",
        "X-MCP-Toolsets": "repos,pull_requests",
        "X-MCP-Tools": WRITE_MCP_TOOLS,
    }


async def _validate_required_tools(session: ClientSession) -> None:
    """Validate via session.list_tools() that all required write tools are exposed before calling them."""
    tools_resp = await session.list_tools()
    available = {t.name for t in (getattr(tools_resp, "tools", None) or [])}
    missing = [name for name in REQUIRED_WRITE_MCP_TOOLS if name not in available]
    if missing:
        raise AppError(
            "GITHUB_MCP_TOOL_UNAVAILABLE",
            f"GitHub MCP server is missing required tool(s): {', '.join(missing)}.",
            502,
        )


async def _call_mcp_tool(session: ClientSession, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Invoke a single MCP tool and fail loudly if isError is set."""
    result = await session.call_tool(tool_name, arguments)
    return _extract_mcp_payload(tool_name, result)


async def create_branch_commit_and_pr(
    run_id: str,
    user_id: str,
    token: str,
    full_name: str,
    base_branch: str,
    new_branch: str,
    pr_title: str,
    pr_body: str,
    files_to_commit: dict[str, str],
    github_repo_id: int | None = None,
) -> str:
    """Create a branch, push approved files atomically, and open a PR via GitHub Remote MCP."""
    if not token or not token.strip():
        raise AppError("GITHUB_AUTH_MISSING", "Missing GitHub access token for MCP write.", 401)

    owner, repo = _split_repo(full_name)
    normalized_base = base_branch.strip().removeprefix("refs/heads/")
    normalized_branch = new_branch.strip().removeprefix("refs/heads/")
    if not normalized_base or not normalized_branch:
        raise AppError("INVALID_BRANCH", "Base and target branch names must not be empty.", 400)
    if (
        normalized_branch.startswith("-")
        or normalized_branch.endswith(("/", ".", ".lock"))
        or ".." in normalized_branch
        or "@{" in normalized_branch
        or any(ch.isspace() or ord(ch) < 32 or ch in "~^:?*[\\" for ch in normalized_branch)
    ):
        raise AppError("INVALID_BRANCH", "Target branch name contains invalid Git ref characters.", 400)
    if normalized_branch.lower() in PROTECTED_BRANCHES or normalized_branch.lower() == normalized_base.lower():
        raise AppError("PROTECTED_BRANCH", "Direct writes to protected/default branches are forbidden.", 400)
    if not files_to_commit:
        raise AppError("EMPTY_COMMIT", "At least one file is required to open a PR.", 400)
    _validate_commit_paths(files_to_commit)

    mcp_url = os.getenv("GITHUB_MCP_URL", DEFAULT_GITHUB_MCP_URL).strip()
    if not mcp_url.startswith("https://"):
        raise AppError("INVALID_MCP_URL", "GITHUB_MCP_URL must use https://.", 500)

    digest = compute_changeset_digest(files_to_commit)
    claimed = await claim_approved_run_for_write(
        run_id=run_id,
        user_id=user_id,
        full_name=full_name,
        expected_digest=digest,
        expected_github_repo_id=github_repo_id,
        expected_branch=normalized_branch,
    )
    approval_id = claimed["approval_id"]
    files_payload = [{"path": path, "content": content} for path, content in files_to_commit.items()]
    write_started = False

    try:
        async with (
            streamablehttp_client(
                mcp_url,
                headers=_mcp_headers(token),
                timeout=30.0,
            ) as (read_stream, write_stream, _),
            ClientSession(read_stream, write_stream) as session,
        ):
            await session.initialize()
            await _validate_required_tools(session)

            # 1. Create a brand-new branch from base_branch
            write_started = True
            await _call_mcp_tool(
                session,
                "create_branch",
                {
                    "owner": owner,
                    "repo": repo,
                    "branch": normalized_branch,
                    "from_branch": normalized_base,
                },
            )

            # 2. Push all approved file edits in one atomic commit (no base64 needed)
            await _call_mcp_tool(
                session,
                "push_files",
                {
                    "owner": owner,
                    "repo": repo,
                    "branch": normalized_branch,
                    "files": files_payload,
                    "message": f"devpilot: apply approved changes for run {run_id[:8]}",
                },
            )

            # 3. Open the Pull Request
            pr_payload = await _call_mcp_tool(
                session,
                "create_pull_request",
                {
                    "owner": owner,
                    "repo": repo,
                    "title": pr_title.strip() or f"DevPilot AI PR ({normalized_branch})",
                    "body": pr_body,
                    "head": normalized_branch,
                    "base": normalized_base,
                },
            )
    except AppError:
        await _set_approval_status(approval_id, "failed" if write_started else "approved")
        raise
    except Exception as exc:
        logger.exception("GitHub MCP write session failed for run_id=%s", run_id)
        await _set_approval_status(approval_id, "failed" if write_started else "approved")
        raise AppError(
            "GITHUB_MCP_CONNECTION_ERROR",
            "GitHub MCP write session failed. Please retry shortly.",
            502,
        ) from exc
    except BaseException:
        try:
            await asyncio.shield(_set_approval_status(approval_id, "failed" if write_started else "approved"))
        except BaseException:  # noqa: BLE001 - preserve original cancellation/exception
            logger.warning(
                "Failed to roll back approval %s during cancellation cleanup.",
                approval_id,
            )
        raise

    pr_url = pr_payload.get("html_url") or pr_payload.get("url")
    if not isinstance(pr_url, str) or not pr_url.startswith("https://"):
        await _set_approval_status(approval_id, "failed")
        raise AppError("GITHUB_PR_ERROR", "GitHub MCP did not return a valid Pull Request URL.", 502)

    await _set_approval_status(approval_id, "consumed")
    return pr_url
