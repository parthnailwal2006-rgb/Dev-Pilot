import logging
import math
import uuid
from datetime import datetime

from app.core.config import settings
from app.core.errors import AppError
from app.db.pool import get_pool
from app.gateway.gateway import embed_texts
from app.rag.chunker import CodeChunk

logger = logging.getLogger("devpilot.rag.indexer")

EXPECTED_EMBEDDING_DIM = 768

_UPSERT_CHUNK_SQL = """
INSERT INTO code_chunks (
    repo_id, generation_id, commit_sha, file_path, language, symbol_name, symbol_type,
    start_line, end_line, content, content_hash, embedding, embedding_model
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s)
ON CONFLICT (repo_id, generation_id, file_path, symbol_name, start_line, content_hash)
DO UPDATE SET
    commit_sha = EXCLUDED.commit_sha,
    end_line = EXCLUDED.end_line,
    symbol_type = EXCLUDED.symbol_type,
    language = EXCLUDED.language,
    embedding = EXCLUDED.embedding,
    embedding_model = EXCLUDED.embedding_model;
"""


def validate_and_format_vector(vec: list[float], expected_dim: int = EXPECTED_EMBEDDING_DIM) -> str:
    """Validate embedding dimension and finiteness, preserving full floating-point precision."""
    if len(vec) != expected_dim:
        raise ValueError(f"Invalid embedding dimension: expected {expected_dim}, got {len(vec)}")
    if not all(math.isfinite(x) for x in vec):
        raise ValueError("Embedding vector contains non-finite values (NaN or Inf)")
    return "[" + ",".join(repr(float(x)) for x in vec) + "]"


async def _cleanup_failed_generation(repo_id: str, generation_id: str) -> None:
    """Best-effort cleanup of staged rows if an indexing run fails before activation."""
    try:
        async with get_pool().connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM code_chunks WHERE repo_id = %s AND generation_id = %s;",
                (repo_id, generation_id),
            )
    except Exception:
        logger.exception("Failed to clean up staged chunks for repo_id=%s generation_id=%s", repo_id, generation_id)


async def _activate_generation(
    cur,
    repo_id: str,
    generation_id: str,
    commit_sha: str,
    expected_claim_ts: datetime | None,
) -> None:
    """Atomically swap active_generation_id, enforcing lease ownership when claim_ts is provided."""
    if expected_claim_ts is None:
        await cur.execute(
            """
            UPDATE repositories
            SET active_generation_id = %s, last_indexed_sha = %s, updated_at = NOW()
            WHERE id = %s;
            """,
            (generation_id, commit_sha, repo_id),
        )
    else:
        await cur.execute(
            """
            UPDATE repositories
            SET active_generation_id = %s, last_indexed_sha = %s, index_status = 'indexed', updated_at = NOW()
            WHERE id = %s AND index_status = 'indexing' AND updated_at = %s
            RETURNING id;
            """,
            (generation_id, commit_sha, repo_id, expected_claim_ts),
        )
        if await cur.fetchone() is None:
            raise AppError("STALE_INDEXING_JOB", "Indexing lease was reclaimed by a newer job.", 409)

    await cur.execute(
        "DELETE FROM code_chunks WHERE repo_id = %s AND (generation_id IS NULL OR generation_id <> %s);",
        (repo_id, generation_id),
    )


async def index_chunks(
    repo_id: str,
    commit_sha: str,
    chunks: list[CodeChunk],
    batch_size: int = 32,
    expected_claim_ts: datetime | None = None,
) -> dict[str, int]:
    """Index code chunks using generation-based staging and content-hash embedding reuse."""
    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero")

    embedding_model = settings.gemini_embedding_model.removeprefix("models/")
    generation_id = str(uuid.uuid4())

    if not chunks:
        try:
            async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
                await _activate_generation(cur, repo_id, generation_id, commit_sha, expected_claim_ts)
        except Exception:
            await _cleanup_failed_generation(repo_id, generation_id)
            raise
        return {"total": 0, "embedded": 0, "reused": 0}

    hashes = list({c.content_hash for c in chunks})
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            SELECT DISTINCT ON (content_hash) content_hash, embedding::text
            FROM code_chunks
            WHERE repo_id = %s
              AND embedding_model = %s
              AND embedding IS NOT NULL
              AND content_hash = ANY(%s)
            ORDER BY content_hash, start_line ASC;
            """,
            (repo_id, embedding_model, hashes),
        )
        reusable_embeddings: dict[str, str] = {row[0]: row[1] for row in await cur.fetchall()}

    reused = [c for c in chunks if c.content_hash in reusable_embeddings]
    to_embed = [c for c in chunks if c.content_hash not in reusable_embeddings]

    try:
        if reused:
            reused_params = [
                (
                    repo_id,
                    generation_id,
                    commit_sha,
                    c.file_path,
                    c.language,
                    c.symbol_name or "",
                    c.symbol_type,
                    c.start_line,
                    c.end_line,
                    c.content,
                    c.content_hash,
                    reusable_embeddings[c.content_hash],
                    embedding_model,
                )
                for c in reused
            ]
            async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
                await cur.executemany(_UPSERT_CHUNK_SQL, reused_params)

        for i in range(0, len(to_embed), batch_size):
            batch = to_embed[i : i + batch_size]
            vectors = await embed_texts([c.content for c in batch])
            formatted_vectors = [validate_and_format_vector(vec) for vec in vectors]
            batch_params = [
                (
                    repo_id,
                    generation_id,
                    commit_sha,
                    chunk.file_path,
                    chunk.language,
                    chunk.symbol_name or "",
                    chunk.symbol_type,
                    chunk.start_line,
                    chunk.end_line,
                    chunk.content,
                    chunk.content_hash,
                    vec_str,
                    embedding_model,
                )
                for chunk, vec_str in zip(batch, formatted_vectors, strict=True)
            ]
            async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
                await cur.executemany(_UPSERT_CHUNK_SQL, batch_params)

        async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
            await _activate_generation(cur, repo_id, generation_id, commit_sha, expected_claim_ts)
    except Exception:
        await _cleanup_failed_generation(repo_id, generation_id)
        raise

    return {"total": len(chunks), "embedded": len(to_embed), "reused": len(reused)}
