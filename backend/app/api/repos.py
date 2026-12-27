import asyncio
import logging
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends

from app.core.errors import AppError
from app.core.security import decrypt_token, get_current_session
from app.db.pool import get_pool
from app.mcp.github_read import (
    create_github_client,
    get_branch_head_sha,
    get_file_content,
    get_repo_tree,
    list_user_repos,
)
from app.rag.chunker import CodeChunk, chunk_source, should_index_file
from app.rag.indexer import index_chunks

router = APIRouter(prefix="/api/repos", tags=["repos"])
logger = logging.getLogger("devpilot.repos")

MAX_CONCURRENT_FILE_FETCHES = 10
_SYMLINK_GIT_MODE = "120000"


async def _get_github_token(user_id: str) -> str:
    async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute("SELECT encrypted_github_token FROM users WHERE id = %s;", (user_id,))
            row = await cur.fetchone()
    if row is None:
        raise AppError("USER_NOT_FOUND", "User record not found.", 404)
    return decrypt_token(row[0])


@router.get("")
async def get_repos(session: Annotated[dict, Depends(get_current_session)]) -> dict:
    user_id = session["user_id"]
    token = await _get_github_token(user_id)
    gh_repos = await list_user_repos(token)

    upsert_params = [
        (user_id, r["id"], r["full_name"], r.get("default_branch") or "main", r.get("language"))
        for r in gh_repos
    ]
    accessible_github_ids = [r["id"] for r in gh_repos]

    async with get_pool().connection() as conn:
        async with conn.transaction(), conn.cursor() as cur:
                if upsert_params:
                    await cur.executemany(
                        """
                        INSERT INTO repositories (
                            user_id, github_repo_id, full_name, default_branch, primary_language, is_accessible
                        )
                        VALUES (%s, %s, %s, %s, %s, TRUE)
                        ON CONFLICT (github_repo_id) DO UPDATE SET
                            full_name = EXCLUDED.full_name,
                            default_branch = EXCLUDED.default_branch,
                            primary_language = EXCLUDED.primary_language,
                            is_accessible = TRUE,
                            updated_at = CASE
                                WHEN repositories.index_status = 'indexing' THEN repositories.updated_at
                                ELSE NOW()
                            END
                        WHERE repositories.user_id = EXCLUDED.user_id;
                        """,
                        upsert_params,
                    )
                if accessible_github_ids:
                    await cur.execute(
                        """
                        UPDATE repositories
                        SET is_accessible = FALSE, updated_at = NOW()
                        WHERE user_id = %s AND NOT (github_repo_id = ANY(%s)) AND is_accessible = TRUE;
                        """,
                        (user_id, accessible_github_ids),
                    )
                else:
                    await cur.execute(
                        """
                        UPDATE repositories
                        SET is_accessible = FALSE, updated_at = NOW()
                        WHERE user_id = %s AND is_accessible = TRUE;
                        """,
                        (user_id,),
                    )

        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT r.id, r.full_name, r.default_branch, r.primary_language,
                       r.last_indexed_sha, r.index_status,
                       (SELECT COUNT(*) FROM code_chunks c
                        WHERE c.repo_id = r.id
                          AND (r.active_generation_id IS NULL OR c.generation_id = r.active_generation_id)
                       ) AS chunk_count
                FROM repositories r
                WHERE r.user_id = %s AND r.is_accessible = TRUE
                ORDER BY r.updated_at DESC;
                """,
                (user_id,),
            )
            rows = await cur.fetchall()

    return {
        "repos": [
            {
                "id": str(row[0]),
                "full_name": row[1],
                "default_branch": row[2],
                "primary_language": row[3],
                "last_indexed_sha": row[4],
                "index_status": row[5],
                "chunk_count": int(row[6] or 0),
            }
            for row in rows
        ]
    }


async def _run_indexing_job(
    user_id: str,
    repo_id: str,
    full_name: str,
    default_branch: str,
    claim_ts: datetime | None = None,
) -> None:
    try:
        token = await _get_github_token(user_id)
        async with create_github_client() as client:
            sha = await get_branch_head_sha(token, full_name, default_branch, client=client)
            tree_resp = await get_repo_tree(token, full_name, sha, client=client)
            if tree_resp.truncated:
                raise AppError(
                    "GITHUB_TREE_TRUNCATED",
                    f"Repository tree for '{full_name}' was truncated by GitHub; cannot build complete index.",
                    502,
                )

            eligible_paths = [
                entry.path
                for entry in tree_resp.tree
                if entry.type == "blob"
                and entry.mode != _SYMLINK_GIT_MODE
                and should_index_file(entry.path, entry.size)
            ]

            sem = asyncio.Semaphore(MAX_CONCURRENT_FILE_FETCHES)

            async def _fetch_and_chunk(path: str) -> list[CodeChunk]:
                async with sem:
                    try:
                        source = await get_file_content(token, full_name, path, sha, client=client)
                    except AppError as exc:
                        if exc.code in {"GITHUB_INVALID_ENCODING", "GITHUB_FILE_UNSUPPORTED"}:
                            logger.warning("Skipping file '%s' in '%s': %s", path, full_name, exc.message)
                            return []
                        raise
                    return chunk_source(path, source)

            chunk_lists = await asyncio.gather(*(_fetch_and_chunk(p) for p in eligible_paths))
            all_chunks = [chunk for sub in chunk_lists for chunk in sub]

        await index_chunks(repo_id, sha, all_chunks, expected_claim_ts=claim_ts)
        if claim_ts is None:
            async with get_pool().connection() as conn, conn.cursor() as cur:
                await cur.execute(
                    "UPDATE repositories SET index_status = 'indexed', updated_at = NOW() WHERE id = %s;",
                    (repo_id,),
                )
    except AppError as exc:
        if exc.code == "STALE_INDEXING_JOB":
            logger.warning("Discarding stale indexing job for repo_id=%s", repo_id)
            return
        logger.exception("Indexing job failed for repo_id=%s", repo_id)
        try:
            async with get_pool().connection() as conn, conn.cursor() as cur:
                if claim_ts is None:
                    await cur.execute(
                        "UPDATE repositories SET index_status = 'failed', updated_at = NOW() WHERE id = %s;",
                        (repo_id,),
                    )
                else:
                    await cur.execute(
                        "UPDATE repositories SET index_status = 'failed', updated_at = NOW() WHERE id = %s AND index_status = 'indexing' AND updated_at = %s;",
                        (repo_id, claim_ts),
                    )
        except Exception:
            logger.exception("Failed to mark index_status='failed' for repo_id=%s", repo_id)
    except Exception:
        logger.exception("Indexing job failed for repo_id=%s", repo_id)
        try:
            async with get_pool().connection() as conn, conn.cursor() as cur:
                if claim_ts is None:
                    await cur.execute(
                        "UPDATE repositories SET index_status = 'failed', updated_at = NOW() WHERE id = %s;",
                        (repo_id,),
                    )
                else:
                    await cur.execute(
                        "UPDATE repositories SET index_status = 'failed', updated_at = NOW() WHERE id = %s AND index_status = 'indexing' AND updated_at = %s;",
                        (repo_id, claim_ts),
                    )
        except Exception:
            logger.exception("Failed to mark index_status='failed' for repo_id=%s", repo_id)


@router.post("/{repo_id}/index", status_code=202)
async def trigger_index(
    repo_id: UUID,
    background_tasks: BackgroundTasks,
    session: Annotated[dict, Depends(get_current_session)],
) -> dict:
    user_id = session["user_id"]
    repo_id_str = str(repo_id)
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            UPDATE repositories
            SET index_status = 'indexing', updated_at = NOW()
            WHERE id = %s
              AND user_id = %s
              AND (
                  index_status IN ('idle', 'pending', 'indexed', 'failed')
                  OR (index_status = 'indexing' AND updated_at < NOW() - INTERVAL '15 minutes')
              )
            RETURNING full_name, default_branch, updated_at;
            """,
            (repo_id_str, user_id),
        )
        row = await cur.fetchone()
        if row is None:
            await cur.execute(
                "SELECT index_status FROM repositories WHERE id = %s AND user_id = %s;",
                (repo_id_str, user_id),
            )
            existing = await cur.fetchone()
            if existing is None:
                raise AppError("REPO_NOT_FOUND", "Repository not found.", 404)
            raise AppError("INDEXING_IN_PROGRESS", "Repository indexing is already running.", 409)

    background_tasks.add_task(_run_indexing_job, user_id, repo_id_str, row[0], row[1], row[2])
    return {"repo_id": repo_id_str, "status": "indexing"}
