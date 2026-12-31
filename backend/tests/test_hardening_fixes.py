"""Regression tests for security headers, CSRF origin check, rate limits,
orphaned-run recovery, result_json size cap, retry budget, and concurrent WS broadcast.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api import runner as runner_api
from app.api import runs as runs_api
from app.core.config import settings
from app.core.errors import AppError
from app.core.rate_limit import api_rate_limiter
from app.gateway import gateway
from app.gateway.rate_limiter import HierarchicalRateLimiter
from app.gateway.registry import ModelSpec
from app.main import app
from app.ws.hub import ConnectionHub


def _fake_pool_returning(rowcount: int = 0):
    cur = AsyncMock()
    cur.rowcount = rowcount
    conn = MagicMock()

    @asynccontextmanager
    async def _cursor():
        yield cur

    conn.cursor = _cursor

    @asynccontextmanager
    async def _connection():
        yield conn

    pool = MagicMock()
    pool.connection = _connection
    return pool, cur


def test_security_headers_present_on_health():
    api_rate_limiter.reset()
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert resp.headers.get("permissions-policy") is not None


def test_csrf_middleware_blocks_cross_origin_post():
    api_rate_limiter.reset()
    client = TestClient(app)
    resp = client.post("/api/runs", headers={"Origin": "https://evil.example.com"}, json={})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"


def test_csrf_middleware_skips_runner_bearer_routes():
    api_rate_limiter.reset()
    client = TestClient(app)
    resp = client.post(
        "/api/runner/jobs/claim",
        headers={"Origin": "https://evil.example.com"},
    )
    # Reaches route auth check (401) rather than browser CSRF block (403).
    assert resp.status_code == 401


def test_rate_limit_blocks_excess_login_requests():
    api_rate_limiter.reset()
    client = TestClient(app)
    statuses = [client.get("/api/auth/login", follow_redirects=False).status_code for _ in range(21)]
    assert statuses[-1] == 429
    api_rate_limiter.reset()


def test_job_result_body_rejects_oversized_result_json():
    with pytest.raises(ValidationError, match="maximum allowed size"):
        runner_api.JobResultBody(
            idempotency_key="idem-1",
            fencing_token=1,
            status="completed",
            exit_code=0,
            result_json={"blob": "x" * (runner_api.MAX_RESULT_JSON_BYTES + 10)},
        )


@pytest.mark.asyncio
async def test_reconcile_orphaned_runs_updates_running_rows():
    pool, cur = _fake_pool_returning(rowcount=2)
    cur.fetchall = AsyncMock(return_value=[("00000000-0000-0000-0000-000000000001",), ("00000000-0000-0000-0000-000000000002",)])
    conn = pool.connection
    with patch("app.api.runs.get_pool", return_value=pool):
        # Provide async context manager for conn.transaction()
        orig_conn = conn

        @asynccontextmanager
        async def _conn_with_tx():
            async with orig_conn() as c:
                @asynccontextmanager
                async def _tx():
                    yield
                c.transaction = _tx
                yield c

        pool.connection = _conn_with_tx
        swept = await runs_api.reconcile_orphaned_runs()
    assert swept == 2
    assert cur.execute.await_count == 2
    first_sql = cur.execute.await_args_list[0].args[0]
    second_sql = cur.execute.await_args_list[1].args[0]
    assert "WHERE status IN ('queued', 'running')" in first_sql
    assert "UPDATE execution_jobs" in second_sql


@pytest.mark.asyncio
async def test_stream_graph_flags_aget_state_failure():
    class BrokenSnapshotGraph:
        async def astream(self, graph_input, config, stream_mode):
            yield {"plan": {"step": "ok"}}

        async def aget_state(self, config):
            raise RuntimeError("db timeout")

    values, has_interrupt = await runs_api._stream_graph_and_get_state(
        BrokenSnapshotGraph(),
        {"run_id": "r1"},
        {"configurable": {"thread_id": "t1"}},
        "r1",
        user_id="user-1",
    )
    assert has_interrupt is False
    assert values.get(runs_api._SNAPSHOT_ERROR_KEY) == "Unable to verify final workflow state."


@pytest.mark.asyncio
async def test_gateway_retry_budget_caps_total_sleep():
    spec = ModelSpec(
        provider="groq",
        model_id="llama-3.3-70b-versatile",
        role_tier="reasoning",
        capabilities=frozenset({"tool_calling"}),
        account_group="groq_default",
        account_rpm_limit=30,
        model_rpm_limit=30,
        priority=10,
    )

    class RateErr(Exception):
        status_code = 429

    client = MagicMock()
    client.ainvoke = AsyncMock(side_effect=RateErr("rate limit"))
    limiter = HierarchicalRateLimiter()
    limiter.is_daily_exhausted = AsyncMock(return_value=False)  # type: ignore[method-assign]

    slept: list[float] = []

    async def fake_sleep(delay: float) -> None:
        slept.append(delay)

    with (
        patch.object(settings, "llm_max_retry_seconds", 0.5),
        patch("app.gateway.gateway.select_candidates", return_value=[spec]),
        patch("app.gateway.gateway.rate_limiter", limiter),
        patch("app.gateway.gateway._build_client", return_value=client),
        patch("app.gateway.gateway.asyncio.sleep", side_effect=fake_sleep),
        pytest.raises(AppError),
    ):
        await gateway.invoke_chat(["hi"])

    assert slept
    assert max(slept) <= 0.5


@pytest.mark.asyncio
async def test_broadcast_ui_sends_concurrently_and_drops_dead_sockets():
    test_hub = ConnectionHub()
    good_ws = AsyncMock()
    bad_ws = AsyncMock()
    other_user_ws = AsyncMock()
    bad_ws.send_json = AsyncMock(side_effect=RuntimeError("closed"))
    test_hub.add_ui_socket("user-a", good_ws)
    test_hub.add_ui_socket("user-a", bad_ws)
    test_hub.add_ui_socket("user-b", other_user_ws)

    await test_hub.broadcast_ui({"type": "ping"}, user_id="user-a")
    good_ws.send_json.assert_awaited_once_with({"type": "ping"})
    other_user_ws.send_json.assert_not_awaited()
    assert good_ws in test_hub.ui_sockets["user-a"]
    assert bad_ws not in test_hub.ui_sockets["user-a"]

    test_hub.remove_ui_socket("user-a", good_ws)
    assert "user-a" not in test_hub.ui_sockets

    await test_hub.broadcast_all_ui({"type": "runner.status", "status": "online"})
    other_user_ws.send_json.assert_awaited_once_with({"type": "runner.status", "status": "online"})
