import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.store.postgres.aio import AsyncPostgresStore

from app.db.pool import close_pool, get_pool, init_pool

_thread_locks: dict[str, tuple[asyncio.Lock, int]] = {}
_thread_locks_guard = asyncio.Lock()


@asynccontextmanager
async def acquire_thread_lock(thread_id: str) -> AsyncIterator[None]:
    """Serialize concurrent graph/state operations targeting the same thread_id."""
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

    async with _thread_locks_guard:
        lock, waiters = _thread_locks.get(thread_id, (asyncio.Lock(), 0))
        _thread_locks[thread_id] = (lock, waiters + 1)

    try:
        async with lock:
            yield
    finally:
        async with _thread_locks_guard:
            current_lock, waiters = _thread_locks[thread_id]
            if waiters <= 1 and not current_lock.locked():
                _thread_locks.pop(thread_id, None)
            else:
                _thread_locks[thread_id] = (current_lock, waiters - 1)


def get_checkpointer() -> AsyncPostgresSaver:
    """Return an AsyncPostgresSaver backed by the shared application pool."""
    # Explicitly disable pickle fallback; langgraph-checkpoint 2.1.2 does not yet accept allowed_objects.
    return AsyncPostgresSaver(
        conn=cast(Any, get_pool()),
        serde=JsonPlusSerializer(pickle_fallback=False),
    )


def get_store() -> AsyncPostgresStore:
    """Return an AsyncPostgresStore backed by the shared application pool."""
    return AsyncPostgresStore(conn=cast(Any, get_pool()))


async def setup_langgraph_tables() -> None:
    """One-time idempotent creation of LangGraph checkpoint & store tables in Neon."""
    await init_pool()
    try:
        store = get_store()
        checkpointer = get_checkpointer()
        await store.setup()
        await checkpointer.setup()
        print("LangGraph checkpoint and store tables ready.")
    finally:
        await close_pool()


def prefs_namespace(user_id: str) -> tuple[str, str]:
    return ("prefs", user_id)


def repo_context_namespace(user_id: str, repo_id: str) -> tuple[str, str, str]:
    return ("repo_context", user_id, repo_id)


def lessons_namespace(user_id: str, repo_id: str) -> tuple[str, str, str]:
    return ("lessons", user_id, repo_id)


async def prune_old_checkpoints(days: int = 30) -> int:
    """Delete checkpoints and orphaned blobs/writes older than `days`."""
    if days < 1:
        raise ValueError("days must be at least 1.")
    cutoff = datetime.now(UTC) - timedelta(days=days)
    async with get_pool().connection() as conn, conn.transaction(), conn.cursor() as cur:
        await cur.execute(
            r"""
            WITH expired AS (
                SELECT thread_id, checkpoint_ns, checkpoint_id
                FROM checkpoints
                WHERE (checkpoint->>'ts') ~ '^\d{4}-\d{2}-\d{2}T'
                  AND (checkpoint->>'ts')::timestamptz < %s
            )
            DELETE FROM checkpoint_writes w
            USING expired e
            WHERE w.thread_id = e.thread_id
              AND w.checkpoint_ns = e.checkpoint_ns
              AND w.checkpoint_id = e.checkpoint_id;
            """,
            (cutoff,),
        )
        await cur.execute(
            r"""
            DELETE FROM checkpoints
            WHERE (checkpoint->>'ts') ~ '^\d{4}-\d{2}-\d{2}T'
              AND (checkpoint->>'ts')::timestamptz < %s;
            """,
            (cutoff,),
        )
        deleted = cur.rowcount or 0
        await cur.execute(
            """
            DELETE FROM checkpoint_blobs b
            WHERE NOT EXISTS (
                SELECT 1 FROM checkpoints c
                WHERE c.thread_id = b.thread_id
                  AND c.checkpoint_ns = b.checkpoint_ns
            );
            """
        )
    return deleted


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(setup_langgraph_tables(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(setup_langgraph_tables())
