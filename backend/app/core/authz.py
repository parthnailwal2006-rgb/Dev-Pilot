from typing import Any
from uuid import UUID

from app.core.errors import AppError
from app.db.pool import get_pool


def parse_uuid(value: str, code: str = "INVALID_ID", label: str = "ID") -> str:
    """Validate and normalize a UUID string."""
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise AppError(code, f"Invalid {label} format.", 400) from exc


async def verify_repo_ownership(user_id: str, repo_id: str) -> dict[str, Any]:
    """Verify in Neon that `repo_id` exists and belongs to `user_id`."""
    uid = parse_uuid(user_id, code="INVALID_USER_ID", label="user ID")
    rid = parse_uuid(repo_id, code="INVALID_REPO_ID", label="repository ID")

    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT id, github_repo_id, full_name, default_branch
            FROM repositories
            WHERE id = %s AND user_id = %s;
            """,
            (rid, uid),
        )
        row = await cur.fetchone()

    if row is None:
        raise AppError("REPO_NOT_FOUND", "Repository not found or access denied.", 404)

    return {
        "id": str(row[0]),
        "github_repo_id": int(row[1]),
        "full_name": str(row[2]),
        "default_branch": str(row[3]),
    }
