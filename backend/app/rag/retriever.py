import logging

from app.core.config import settings
from app.core.errors import AppError
from app.db.pool import get_pool
from app.gateway.gateway import embed_texts
from app.rag.indexer import validate_and_format_vector

logger = logging.getLogger("devpilot.rag.retriever")

MAX_TOP_K = 50
RRF_K = 60.0
SYMBOL_WEIGHT = 1.5
LEXICAL_WEIGHT = 1.0
SEMANTIC_WEIGHT = 1.0


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _build_path_filter_sql(path_filter: str | None) -> tuple[str, tuple[str, ...]]:
    """Build a parameterized SQL clause restricting results to a folder or file path."""
    if not path_filter:
        return "", ()
    clean = path_filter.strip().replace("\\", "/").strip("/")
    if not clean or ".." in clean.split("/") or any(ch.isspace() for ch in clean):
        return "", ()
    escaped = _escape_like(clean)
    clause = (
        " AND (c.file_path ILIKE %s ESCAPE '\\'"
        " OR c.file_path ILIKE %s ESCAPE '\\'"
        " OR c.file_path ILIKE %s ESCAPE '\\')"
    )
    return clause, (f"%/{escaped}/%", f"{escaped}/%", f"%/{escaped}")


async def hybrid_search(
    repo_id: str,
    query: str,
    symbol_hint: str | None = None,
    top_k: int = 8,
    path_filter: str | None = None,
) -> list[dict]:
    """Run 3-way hybrid search (exact symbol, tsvector lexical, pgvector cosine) merged via RRF.

    Note: ``symbol_hint`` performs case-insensitive exact identifier matching.
    ``path_filter`` optionally scopes retrieval to a repo folder or relative path.
    """
    if not 1 <= top_k <= MAX_TOP_K:
        raise ValueError(f"top_k must be between 1 and {MAX_TOP_K}")
    has_query = bool(query and query.strip())
    has_symbol = bool(symbol_hint and symbol_hint.strip())
    if not has_query and not has_symbol:
        return []

    path_sql, path_params = _build_path_filter_sql(path_filter)

    vec_str: str | None = None
    if has_query:
        try:
            vectors = await embed_texts([query])
            if not vectors:
                raise ValueError("Embedding provider returned an empty vector list.")
            vec_str = validate_and_format_vector(vectors[0])
        except (AppError, ValueError, IndexError) as exc:
            logger.warning("Falling back to symbol/lexical search (embedding unavailable): %s", exc)
    embedding_model = settings.gemini_embedding_model.removeprefix("models/")

    results: dict[str, dict] = {}
    scores: dict[str, float] = {}

    def add_rank(rows: list[tuple], weight: float, strategy: str) -> None:
        seen_ids: set[str] = set()
        for rank, row in enumerate(rows, start=1):
            cid = str(row[0])
            if cid in seen_ids:
                continue
            seen_ids.add(cid)
            entry = results.setdefault(
                cid,
                {
                    "id": cid,
                    "file_path": row[1],
                    "language": row[2],
                    "symbol_name": row[3],
                    "start_line": row[4],
                    "end_line": row[5],
                    "content": row[6],
                    "symbol_rank": None,
                    "lexical_rank": None,
                    "semantic_rank": None,
                },
            )
            entry[f"{strategy}_rank"] = rank
            scores[cid] = scores.get(cid, 0.0) + weight * (1.0 / (RRF_K + rank))

    async with get_pool().connection() as conn, conn.cursor() as cur:
            if symbol_hint and symbol_hint.strip():
                await cur.execute(
                    f"""
                    SELECT c.id, c.file_path, c.language, c.symbol_name, c.start_line, c.end_line, c.content
                    FROM code_chunks c
                    JOIN repositories r ON r.id = c.repo_id
                    WHERE c.repo_id = %s
                      AND c.generation_id = r.active_generation_id
                      AND lower(c.symbol_name) = lower(%s){path_sql}
                    ORDER BY c.file_path ASC, c.start_line ASC, c.id ASC
                    LIMIT %s;
                    """,
                    (repo_id, symbol_hint.strip(), *path_params, top_k),
                )
                add_rank(await cur.fetchall(), weight=SYMBOL_WEIGHT, strategy="symbol")

            if has_query:
                await cur.execute(
                    f"""
                    WITH q AS (SELECT plainto_tsquery('english', %s) AS tsq)
                    SELECT c.id, c.file_path, c.language, c.symbol_name, c.start_line, c.end_line, c.content
                    FROM code_chunks c
                    JOIN repositories r ON r.id = c.repo_id
                    CROSS JOIN q
                    WHERE c.repo_id = %s
                      AND c.generation_id = r.active_generation_id
                      AND c.search_vector @@ q.tsq{path_sql}
                    ORDER BY ts_rank(c.search_vector, q.tsq) DESC, c.id ASC
                    LIMIT %s;
                    """,
                    (query, repo_id, *path_params, top_k),
                )
                add_rank(await cur.fetchall(), weight=LEXICAL_WEIGHT, strategy="lexical")

                if vec_str is not None:
                    await cur.execute(
                        f"""
                        SELECT c.id, c.file_path, c.language, c.symbol_name, c.start_line, c.end_line, c.content
                        FROM code_chunks c
                        JOIN repositories r ON r.id = c.repo_id
                        WHERE c.repo_id = %s
                          AND c.generation_id = r.active_generation_id
                          AND c.embedding IS NOT NULL
                          AND c.embedding_model = %s{path_sql}
                        ORDER BY c.embedding <=> %s::vector ASC, c.id ASC
                        LIMIT %s;
                        """,
                        (repo_id, embedding_model, *path_params, vec_str, top_k),
                    )
                    add_rank(await cur.fetchall(), weight=SEMANTIC_WEIGHT, strategy="semantic")

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    return [{**results[cid], "rrf_score": round(score, 5)} for cid, score in ranked]
