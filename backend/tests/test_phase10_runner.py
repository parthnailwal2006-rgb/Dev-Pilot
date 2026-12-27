"""Unit tests for Phase 10 backend runner API, fencing tokens, retry policy, and reconciliation."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Self
from unittest.mock import patch
from uuid import uuid4

import pytest

from app.api.runner import (
    JobResultBody,
    RunnerSyncBody,
    SyncJobItem,
    _parse_valid_uuids,
    reconcile_runner_sync,
    submit_result,
)


class _FakeCursor:
    def __init__(self, fetchone_seq: list[tuple[Any, ...] | None] | None = None) -> None:
        self.fetchone_seq = list(fetchone_seq or [])
        self.executed: list[tuple[str, Any]] = []
        self.rowcount = 1

    async def execute(self, sql: str, params: Any = None) -> None:
        self.executed.append((sql, params))

    async def fetchone(self) -> tuple[Any, ...] | None:
        if not self.fetchone_seq:
            return None
        return self.fetchone_seq.pop(0)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


class _FakeConn:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._cursor = cursor

    def cursor(self) -> _FakeCursor:
        return self._cursor

    @asynccontextmanager
    async def transaction(self):
        yield self

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


class _FakePool:
    def __init__(self, cursor: _FakeCursor) -> None:
        self._conn = _FakeConn(cursor)

    def connection(self) -> _FakeConn:
        return self._conn


def test_parse_valid_uuids_ignores_malformed_values() -> None:
    good = str(uuid4())
    result = _parse_valid_uuids([good, "not-a-uuid", "", "1234"])
    assert result == [good]


@pytest.mark.asyncio
async def test_submit_result_rejects_stale_fencing_token() -> None:
    job_id = uuid4()
    cur = _FakeCursor(
        fetchone_seq=[
            # run_id, status, idempotency_key, lease_owner, fencing_token, attempt_count, max_attempts
            (str(uuid4()), "running", "idem-1", "runner-2", 2, 2, 3),
        ]
    )
    body = JobResultBody(
        idempotency_key="idem-1",
        fencing_token=1,  # stale!
        status="completed",
        exit_code=0,
        result_json={"passed": True},
    )
    with (
        patch("app.api.runner.verify_runner_bearer", return_value=True),
        patch("app.api.runner.get_pool", return_value=_FakePool(cur)),
    ):
        resp = await submit_result(job_id=job_id, body=body, authorization="Bearer ok", x_runner_id="runner-1")

    assert resp["applied"] is False
    assert resp["reason"] == "stale_fencing_token"


@pytest.mark.asyncio
async def test_submit_result_handles_duplicate_terminal_idempotently() -> None:
    job_id = uuid4()
    cur = _FakeCursor(
        fetchone_seq=[
            (str(uuid4()), "completed", "idem-1", None, 1, 1, 2),
        ]
    )
    body = JobResultBody(
        idempotency_key="idem-1",
        fencing_token=1,
        status="completed",
        exit_code=0,
    )
    with (
        patch("app.api.runner.verify_runner_bearer", return_value=True),
        patch("app.api.runner.get_pool", return_value=_FakePool(cur)),
    ):
        resp = await submit_result(job_id=job_id, body=body, authorization="Bearer ok", x_runner_id="runner-1")

    assert resp["applied"] is False
    assert resp["duplicate"] is True
    assert resp["reason"] == "already_completed"


@pytest.mark.asyncio
async def test_submit_result_requeues_retryable_infra_error() -> None:
    job_id = uuid4()
    cur = _FakeCursor(
        fetchone_seq=[
            (str(uuid4()), "running", "idem-1", "runner-1", 1, 1, 3),
        ]
    )
    body = JobResultBody(
        idempotency_key="idem-1",
        fencing_token=1,
        status="infra_error",
        exit_code=-1,
        error_code="DOCKER_UNAVAILABLE",
        error_message="daemon crashed",
        retryable=True,
    )
    with (
        patch("app.api.runner.verify_runner_bearer", return_value=True),
        patch("app.api.runner.get_pool", return_value=_FakePool(cur)),
    ):
        resp = await submit_result(job_id=job_id, body=body, authorization="Bearer ok", x_runner_id="runner-1")

    assert resp["applied"] is True
    assert resp["requeued"] is True
    assert resp["retry_after_seconds"] == 15
    assert any("SET status = 'pending'" in sql for sql, _ in cur.executed)


@pytest.mark.asyncio
async def test_submit_result_fails_retryable_infra_error_when_exhausted() -> None:
    job_id = uuid4()
    cur = _FakeCursor(
        fetchone_seq=[
            (str(uuid4()), "running", "idem-1", "runner-1", 2, 2, 2),
        ]
    )
    body = JobResultBody(
        idempotency_key="idem-1",
        fencing_token=2,
        status="infra_error",
        exit_code=-1,
        error_code="DOCKER_UNAVAILABLE",
        retryable=True,
    )
    with (
        patch("app.api.runner.verify_runner_bearer", return_value=True),
        patch("app.api.runner.get_pool", return_value=_FakePool(cur)),
    ):
        resp = await submit_result(job_id=job_id, body=body, authorization="Bearer ok", x_runner_id="runner-1")

    assert resp["applied"] is True
    assert resp["requeued"] is False
    assert resp["final_status"] == "failed"


@pytest.mark.asyncio
async def test_reconcile_runner_sync_decisions() -> None:
    j_keep = str(uuid4())
    j_submit = str(uuid4())
    j_stale = str(uuid4())
    j_cancelled = str(uuid4())
    j_missing = str(uuid4())

    cur = _FakeCursor(
        fetchone_seq=[
            # j_keep: matching token & owner -> keep
            ("running", "k1", "r1", 1, 1, 2),
            # j_submit: completed locally, still running in DB -> submit_result
            ("running", "k2", "r1", 3, 1, 2),
            # j_stale: token mismatch -> stop
            ("running", "k3", "r2", 5, 2, 3),
            # j_cancelled: terminal -> stop
            ("cancelled", "k4", None, 1, 1, 2),
            # j_missing: container vanished with retry left -> drop (requeued)
            ("running", "k5", "r1", 1, 1, 3),
        ]
    )
    payload = RunnerSyncBody(
        runner_id="r1",
        docker_healthy=True,
        active_job_ids=[j_keep, j_submit, j_stale, j_cancelled, j_missing],
        jobs=[
            SyncJobItem(job_id=j_keep, idempotency_key="k1", fencing_token=1, state="running"),
            SyncJobItem(job_id=j_submit, idempotency_key="k2", fencing_token=3, state="completed_pending_upload"),
            SyncJobItem(job_id=j_stale, idempotency_key="k3", fencing_token=4, state="running"),
            SyncJobItem(job_id=j_cancelled, idempotency_key="k4", fencing_token=1, state="running"),
            SyncJobItem(job_id=j_missing, idempotency_key="k5", fencing_token=1, state="missing_container"),
        ],
    )
    with patch("app.api.runner.get_pool", return_value=_FakePool(cur)):
        ack = await reconcile_runner_sync(payload)

    by_id = {d["job_id"]: d for d in ack["decisions"]}
    assert by_id[j_keep]["action"] == "keep"
    assert by_id[j_submit]["action"] == "submit_result"
    assert by_id[j_stale] == {"job_id": j_stale, "action": "stop", "reason": "stale_fencing_token"}
    assert by_id[j_cancelled] == {"job_id": j_cancelled, "action": "stop", "reason": "terminal_cancelled"}
    assert by_id[j_missing] == {"job_id": j_missing, "action": "drop", "reason": "requeued"}
