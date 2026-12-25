import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.db import langgraph_memory, pool
from app.main import app


@pytest.fixture(autouse=True)
def _reset_pool_state():
    pool._pool = None
    yield
    pool._pool = None


@pytest.mark.asyncio
async def test_init_pool_concurrency_creates_single_pool():
    created_pools = []

    class FakePool:
        def __init__(self, **kwargs):
            created_pools.append(self)
            self.open = AsyncMock(side_effect=self._delayed_open)
            self.close = AsyncMock()

        async def _delayed_open(self, **kwargs):
            await asyncio.sleep(0.02)

    with patch("app.db.pool.AsyncConnectionPool", FakePool):
        p1, p2 = await asyncio.gather(pool.init_pool(), pool.init_pool())

    assert p1 is p2
    assert len(created_pools) == 1
    created_pools[0].open.assert_awaited_once()


@pytest.mark.asyncio
async def test_init_pool_failure_resets_global_pool_and_closes():
    created_pools = []

    class FailingPool:
        def __init__(self, **kwargs):
            created_pools.append(self)
            self.open = AsyncMock(side_effect=psycopg.OperationalError("neon down"))
            self.close = AsyncMock()

    sleep_calls = []

    async def fake_sleep(delay: float) -> None:
        sleep_calls.append(delay)

    with (
        patch("app.db.pool.AsyncConnectionPool", FailingPool),
        patch("app.db.pool.asyncio.sleep", side_effect=fake_sleep),
        pytest.raises(RuntimeError, match="Failed to connect"),
    ):
        await pool.init_pool()

    assert pool._pool is None
    assert len(created_pools) == 1
    created_pools[0].close.assert_awaited_once()
    # 3 attempts => only 2 sleeps (no sleep after final failed attempt)
    assert len(sleep_calls) == pool.MAX_OPEN_ATTEMPTS - 1


@pytest.mark.asyncio
async def test_init_pool_does_not_retry_permanent_error():
    created_pools = []

    class BadConfigPool:
        def __init__(self, **kwargs):
            created_pools.append(self)
            self.open = AsyncMock(side_effect=ValueError("invalid dsn"))
            self.close = AsyncMock()

    with (
        patch("app.db.pool.AsyncConnectionPool", BadConfigPool),
        patch("app.db.pool.asyncio.sleep") as mock_sleep,
        pytest.raises(ValueError, match="invalid dsn"),
    ):
        await pool.init_pool()

    assert pool._pool is None
    created_pools[0].open.assert_awaited_once()
    created_pools[0].close.assert_awaited_once()
    mock_sleep.assert_not_awaited()


def test_health_liveness_does_not_query_db():
    client = TestClient(app)
    with patch("app.main.check_db_health") as mock_check:
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    mock_check.assert_not_called()


def test_health_ready_returns_200_and_503():
    client = TestClient(app)
    with patch("app.main.check_db_health", AsyncMock(return_value=True)):
        ok_resp = client.get("/health/ready")
    assert ok_resp.status_code == 200
    assert ok_resp.json()["db"] == "connected"

    with patch("app.main.check_db_health", AsyncMock(side_effect=RuntimeError("db down"))):
        err_resp = client.get("/health/ready")
    assert err_resp.status_code == 503
    assert err_resp.json()["status"] == "degraded"
    assert err_resp.json()["db"] == "error"


@pytest.mark.asyncio
async def test_langgraph_checkpointer_and_store_share_app_pool():
    fake_pool = MagicMock()
    pool._pool = fake_pool
    saver = langgraph_memory.get_checkpointer()
    store = langgraph_memory.get_store()
    assert saver.conn is fake_pool
    assert store.conn is fake_pool


@pytest.mark.asyncio
async def test_acquire_thread_lock_serializes_same_thread():
    events: list[str] = []

    async def worker(name: str, tid: str) -> None:
        async with langgraph_memory.acquire_thread_lock(tid):
            events.append(f"start:{name}")
            await asyncio.sleep(0.02)
            events.append(f"end:{name}")

    await asyncio.gather(worker("a", "thread-1"), worker("b", "thread-1"))
    assert events in (
        ["start:a", "end:a", "start:b", "end:b"],
        ["start:b", "end:b", "start:a", "end:a"],
    )
    assert "thread-1" not in langgraph_memory._thread_locks


@pytest.mark.asyncio
async def test_prune_old_checkpoints_cleans_blobs_and_writes():
    from contextlib import asynccontextmanager

    cur = AsyncMock()
    cur.execute = AsyncMock()
    cur.rowcount = 3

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

    fake_pool = MagicMock()
    fake_pool.connection = _connection

    with patch("app.db.langgraph_memory.get_pool", return_value=fake_pool):
        deleted = await langgraph_memory.prune_old_checkpoints(days=30)

    assert deleted == 3
    executed_sql = " ".join(call.args[0].lower() for call in cur.execute.await_args_list)
    assert "checkpoint_writes" in executed_sql
    assert "checkpoints" in executed_sql
    assert "checkpoint_blobs" in executed_sql
