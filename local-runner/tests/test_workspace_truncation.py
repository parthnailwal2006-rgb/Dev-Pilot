"""Regression tests for workspace truncation propagation and runner workspace fetching."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from runner.main import RunnerSettings, fetch_job_workspace


@pytest.mark.asyncio
async def test_fetch_job_workspace_returns_truncated_flag() -> None:
    cfg = RunnerSettings(
        backend_base_url="http://localhost:8000",
        backend_ws_url="ws://localhost:8000/ws/runner",
        runner_auth_token="test-token",
    )
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = {
        "files": {"app/main.py": "print('hi')\n"},
        "truncated": True,
    }
    client = MagicMock()
    client.get = AsyncMock(return_value=resp)

    files, truncated = await fetch_job_workspace(client, cfg, {"Authorization": "Bearer test"}, "job-1", 1)
    assert files == {"app/main.py": "print('hi')\n"}
    assert truncated is True
