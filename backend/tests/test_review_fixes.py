"""Regression tests for security, performance, and correctness review fixes."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.runner import _is_allowed_ws_origin, _sanitize_job_log_event
from app.core.config import settings
from app.core.errors import AppError
from app.graph.testing_subgraph import (
    _get_or_create_wake_event,
    signal_run_jobs_updated,
)
from app.main import app


def test_ws_origin_validation_blocks_missing_and_cross_origin() -> None:
    assert _is_allowed_ws_origin(None) is False
    assert _is_allowed_ws_origin("") is False
    assert _is_allowed_ws_origin("https://evil.example") is False
    assert _is_allowed_ws_origin("http://localhost:9999") is False
    assert _is_allowed_ws_origin(settings.frontend_origin) is True
    assert _is_allowed_ws_origin(settings.frontend_origin.rstrip("/") + "/") is True


def test_ws_ui_rejects_missing_or_wrong_origin_with_4403() -> None:
    client = TestClient(app)
    with (
        pytest.raises(Exception) as exc_info,
        client.websocket_connect("/ws/ui", headers={"origin": "https://attacker.example"}),
    ):
        pass
    assert getattr(exc_info.value, "code", None) == 4403


def test_sanitize_job_log_event_validates_schema_and_caps_size() -> None:
    assert _sanitize_job_log_event({}) is None
    assert _sanitize_job_log_event({"type": "job.log", "run_id": "", "line": "hi"}) is None
    assert _sanitize_job_log_event({"type": "job.log", "run_id": "run-1"}) is None

    oversized = "x" * 10_000
    sanitized = _sanitize_job_log_event(
        {
            "type": "job.log",
            "run_id": "run-1",
            "line": oversized,
            "stream": "stdout",
            "unexpected": "drop-me",
        }
    )
    assert sanitized is not None
    assert sanitized["type"] == "job.log"
    assert sanitized["run_id"] == "run-1"
    assert sanitized["truncated"] is True
    assert len(sanitized["line"].encode("utf-8")) <= 8192
    assert sanitized["stream"] == "stdout"
    assert "unexpected" not in sanitized


@pytest.mark.asyncio
async def test_signal_run_jobs_updated_wakes_polling_event() -> None:
    run_id = f"run-{uuid4()}"
    event = _get_or_create_wake_event(run_id)
    assert not event.is_set()
    signal_run_jobs_updated(run_id)
    await asyncio.wait_for(event.wait(), timeout=0.5)
    assert event.is_set()


@pytest.mark.asyncio
async def test_create_run_rejects_unindexed_repository() -> None:
    from app.api.runs import CreateRunRequest, create_run

    cur = MagicMock()
    cur.execute = AsyncMock()
    cur.fetchone = AsyncMock(return_value=(12345, "owner/repo", "main", None))

    cur_cm = MagicMock()
    cur_cm.__aenter__ = AsyncMock(return_value=cur)
    cur_cm.__aexit__ = AsyncMock(return_value=False)

    conn = MagicMock()
    conn.cursor.return_value = cur_cm

    conn_cm = MagicMock()
    conn_cm.__aenter__ = AsyncMock(return_value=conn)
    conn_cm.__aexit__ = AsyncMock(return_value=False)

    pool = MagicMock()
    pool.connection.return_value = conn_cm

    bg = MagicMock()
    req = CreateRunRequest(repo_id=uuid4(), prompt="Find and fix bugs in this repository.")
    with patch("app.api.runs.get_pool", return_value=pool), pytest.raises(AppError) as exc_info:
        await create_run(req, bg, {"user_id": str(uuid4())})
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "REPO_NOT_INDEXED"
    bg.add_task.assert_not_called()
