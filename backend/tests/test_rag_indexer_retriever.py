from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.rag.chunker import CodeChunk
from app.rag.indexer import (
    EXPECTED_EMBEDDING_DIM,
    index_chunks,
    validate_and_format_vector,
)
from app.rag.retriever import MAX_TOP_K, hybrid_search


def _make_chunk(file_path: str, symbol: str, content_hash: str, start_line: int = 1) -> CodeChunk:
    return CodeChunk(
        file_path=file_path,
        language="python",
        symbol_name=symbol,
        symbol_type="function_definition",
        start_line=start_line,
        end_line=start_line + 2,
        content=f"def {symbol}():\n    return 1\n",
        content_hash=content_hash,
    )


def _mock_pool(fetchall_side_effect=None):
    cur = AsyncMock()
    cur.fetchall = AsyncMock(side_effect=fetchall_side_effect or [[]])
    cur.execute = AsyncMock()
    cur.executemany = AsyncMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    @asynccontextmanager
    async def _transaction():
        yield

    conn = MagicMock()
    conn.cursor = _cursor
    conn.transaction = _transaction

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection
    return pool, cur


def test_validate_and_format_vector_checks_dim_and_finiteness():
    with pytest.raises(ValueError, match="dimension"):
        validate_and_format_vector([0.1, 0.2])

    bad = [0.1] * EXPECTED_EMBEDDING_DIM
    bad[5] = float("nan")
    with pytest.raises(ValueError, match="non-finite"):
        validate_and_format_vector(bad)

    good = [0.1234567890123] * EXPECTED_EMBEDDING_DIM
    formatted = validate_and_format_vector(good)
    assert formatted.startswith("[0.1234567890123,")


@pytest.mark.asyncio
async def test_index_chunks_rejects_non_positive_batch_size():
    with pytest.raises(ValueError, match="batch_size"):
        await index_chunks("repo-1", "sha-1", [], batch_size=0)


@pytest.mark.asyncio
async def test_index_chunks_reuses_moved_file_and_embeds_new():
    pool, cur = _mock_pool(fetchall_side_effect=[[("hash-moved", "[0.1,0.2]")]])
    chunks = [
        _make_chunk("security.py", "login", "hash-moved"),
        _make_chunk("billing.py", "charge", "hash-new"),
    ]
    vec = [0.25] * EXPECTED_EMBEDDING_DIM

    with (
        patch("app.rag.indexer.get_pool", return_value=pool),
        patch("app.rag.indexer.embed_texts", AsyncMock(return_value=[vec])) as mock_embed,
    ):
        stats = await index_chunks("repo-1", "sha-2", chunks, batch_size=10)

    assert stats == {"total": 2, "embedded": 1, "reused": 1}
    mock_embed.assert_awaited_once_with(["def charge():\n    return 1\n"])
    assert cur.executemany.await_count == 2  # 1 reused batch + 1 embedded batch


@pytest.mark.asyncio
async def test_index_chunks_cleans_up_staged_generation_on_embed_failure():
    pool, cur = _mock_pool(fetchall_side_effect=[[]])
    chunks = [_make_chunk("a.py", "fn_a", "hash-a")]

    with (
        patch("app.rag.indexer.get_pool", return_value=pool),
        patch("app.rag.indexer.embed_texts", AsyncMock(side_effect=RuntimeError("API down"))),
        pytest.raises(RuntimeError, match="API down"),
    ):
        await index_chunks("repo-1", "sha-2", chunks, batch_size=10)

    executed_sql = [call.args[0] for call in cur.execute.await_args_list]
    assert any("DELETE FROM code_chunks WHERE repo_id = %s AND generation_id = %s" in s for s in executed_sql)
    assert not any("active_generation_id" in s for s in executed_sql)


@pytest.mark.asyncio
async def test_index_chunks_empty_repo_clears_stale_chunks():
    pool, cur = _mock_pool()
    with patch("app.rag.indexer.get_pool", return_value=pool):
        stats = await index_chunks("repo-1", "sha-empty", [])

    assert stats == {"total": 0, "embedded": 0, "reused": 0}
    executed_sql = [call.args[0] for call in cur.execute.await_args_list]
    assert any("active_generation_id" in s for s in executed_sql)
    assert any("DELETE FROM code_chunks" in s for s in executed_sql)


@pytest.mark.asyncio
async def test_hybrid_search_validation_and_deduplicated_rrf():
    with pytest.raises(ValueError, match="top_k"):
        await hybrid_search("repo-1", "login", top_k=0)
    with pytest.raises(ValueError, match="top_k"):
        await hybrid_search("repo-1", "login", top_k=MAX_TOP_K + 1)

    assert await hybrid_search("repo-1", "   ") == []

    dup_row = ("chunk-1", "auth.py", "python", "login", 1, 5, "def login(): pass")
    other_row = ("chunk-2", "user.py", "python", "get_user", 10, 15, "def get_user(): pass")
    pool, _ = _mock_pool(
        fetchall_side_effect=[
            [dup_row, dup_row],  # symbol strategy returns duplicate; second must be ignored
            [other_row],  # lexical strategy
            [dup_row],  # semantic strategy
        ]
    )
    vec = [0.5] * EXPECTED_EMBEDDING_DIM

    with (
        patch("app.rag.retriever.get_pool", return_value=pool),
        patch("app.rag.retriever.embed_texts", AsyncMock(return_value=[vec])),
    ):
        results = await hybrid_search("repo-1", "login", symbol_hint="login", top_k=5)

    assert len(results) == 2
    assert results[0]["id"] == "chunk-1"
    # Only counted once in symbol (rank 1, weight 1.5) + once in semantic (rank 1, weight 1.0)
    expected_score = round(1.5 / 61.0 + 1.0 / 61.0, 5)
    assert results[0]["rrf_score"] == expected_score
    assert results[0]["symbol_rank"] == 1
    assert results[0]["semantic_rank"] == 1
    assert results[0]["lexical_rank"] is None


@pytest.mark.asyncio
async def test_index_chunks_stale_lease_rolls_back_without_overwriting_active_generation():
    from datetime import UTC, datetime

    from app.core.errors import AppError

    pool, cur = _mock_pool(fetchall_side_effect=[[]])
    cur.fetchone = AsyncMock(return_value=None)  # Simulate lease reclaimed by newer job
    chunks = [_make_chunk("a.py", "fn_a", "hash-a")]
    vec = [0.25] * EXPECTED_EMBEDDING_DIM

    with (
        patch("app.rag.indexer.get_pool", return_value=pool),
        patch("app.rag.indexer.embed_texts", AsyncMock(return_value=[vec])),
        pytest.raises(AppError) as exc_info,
    ):
        await index_chunks(
            "repo-1",
            "sha-stale",
            chunks,
            batch_size=10,
            expected_claim_ts=datetime(2026, 1, 1, tzinfo=UTC),
        )

    assert exc_info.value.code == "STALE_INDEXING_JOB"
    executed_sql = [call.args[0] for call in cur.execute.await_args_list]
    assert not any("generation_id <> %s" in s for s in executed_sql)
    assert any("DELETE FROM code_chunks WHERE repo_id = %s AND generation_id = %s" in s for s in executed_sql)


@pytest.mark.asyncio
async def test_hybrid_search_runs_symbol_lookup_when_query_is_blank():
    row = ("chunk-1", "auth.py", "python", "UserAuth", 1, 5, "class UserAuth: pass")
    pool, _ = _mock_pool(fetchall_side_effect=[[row]])
    embed_mock = AsyncMock(side_effect=AssertionError("should not embed blank query"))

    with (
        patch("app.rag.retriever.get_pool", return_value=pool),
        patch("app.rag.retriever.embed_texts", embed_mock),
    ):
        results = await hybrid_search("repo-1", "   ", symbol_hint="UserAuth", top_k=5)

    assert len(results) == 1
    assert results[0]["symbol_name"] == "UserAuth"
    assert results[0]["symbol_rank"] == 1
    assert results[0]["lexical_rank"] is None
    assert results[0]["semantic_rank"] is None


@pytest.mark.asyncio
async def test_hybrid_search_falls_back_to_symbol_and_lexical_when_embedding_fails():
    from app.core.errors import AppError

    sym_row = ("chunk-sym", "auth.py", "python", "login", 1, 5, "def login(): pass")
    lex_row = ("chunk-lex", "session.py", "python", "check_login", 10, 15, "def check_login(): pass")
    pool, _ = _mock_pool(fetchall_side_effect=[[sym_row], [lex_row]])

    with (
        patch("app.rag.retriever.get_pool", return_value=pool),
        patch(
            "app.rag.retriever.embed_texts",
            AsyncMock(side_effect=AppError("EMBEDDING_QUOTA_EXHAUSTED", "quota hit", 503)),
        ),
    ):
        results = await hybrid_search("repo-1", "login flow", symbol_hint="login", top_k=5)

    assert [r["id"] for r in results] == ["chunk-sym", "chunk-lex"]
    assert results[0]["symbol_rank"] == 1
    assert results[0]["semantic_rank"] is None
    assert results[1]["lexical_rank"] == 1
    assert results[1]["semantic_rank"] is None


@pytest.mark.asyncio
async def test_hybrid_search_handles_empty_embedding_list_gracefully():
    lex_row = ("chunk-lex", "session.py", "python", "verify", 1, 5, "def verify(): pass")
    pool, _ = _mock_pool(fetchall_side_effect=[[lex_row]])

    with (
        patch("app.rag.retriever.get_pool", return_value=pool),
        patch("app.rag.retriever.embed_texts", AsyncMock(return_value=[])),
    ):
        results = await hybrid_search("repo-1", "verify", top_k=5)

    assert [r["id"] for r in results] == ["chunk-lex"]
    assert results[0]["lexical_rank"] == 1
    assert results[0]["semantic_rank"] is None


def test_build_path_filter_sql_escapes_wildcards_and_rejects_traversal() -> None:
    from app.rag.retriever import _build_path_filter_sql

    sql, params = _build_path_filter_sql("backend/app/rag")
    assert "ILIKE" in sql
    assert params == ("%/backend/app/rag/%", "backend/app/rag/%", "%/backend/app/rag")

    sql2, params2 = _build_path_filter_sql("my_dir%1")
    assert params2 == ("%/my\\_dir\\%1/%", "my\\_dir\\%1/%", "%/my\\_dir\\%1")
    assert "ESCAPE" in sql2

    assert _build_path_filter_sql("../secret") == ("", ())
    assert _build_path_filter_sql("has spaces") == ("", ())
    assert _build_path_filter_sql(None) == ("", ())
