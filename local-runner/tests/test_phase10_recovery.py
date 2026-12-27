"""Tests for Phase 10 local runner crash recovery, outbox persistence, and infra error mapping."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from runner.main import RunnerSettings, build_sync_payload, upload_pending_result
from runner.result_mapper import build_result_submission
from runner.state_store import RunnerStateStore


def test_state_store_persists_across_restart(tmp_path: Path) -> None:
    db_file = tmp_path / "runner_state.db"
    store1 = RunnerStateStore(db_file)
    store1.record_job_started(
        job_id="j1",
        run_id="r1",
        idempotency_key="idem-1",
        fencing_token=3,
        job_type="python_test",
        container_name="devpilot-j1",
    )
    store1.save_pending_result(
        "j1",
        {
            "idempotency_key": "idem-1",
            "fencing_token": 3,
            "status": "completed",
            "exit_code": 0,
            "result_json": {"passed": True},
        },
    )
    store1.close()

    # Simulate process restart opening the same SQLite file.
    store2 = RunnerStateStore(db_file)
    try:
        pending = store2.list_pending_uploads()
        assert len(pending) == 1
        assert pending[0].job_id == "j1"
        assert pending[0].fencing_token == 3
        assert pending[0].idempotency_key == "idem-1"
        assert pending[0].result_payload is not None
        assert pending[0].result_payload["status"] == "completed"
    finally:
        store2.close()


def test_result_mapper_separates_completed_from_infra_errors() -> None:
    # Application/test failure inside a healthy container stays status="completed" with exit_code=1.
    app_fail = build_result_submission(
        idempotency_key="k1",
        fencing_token=1,
        raw_result={"status": "completed", "exit_code": 1, "passed": False, "stderr": "AssertionError"},
    )
    assert app_fail["status"] == "completed"
    assert app_fail["exit_code"] == 1
    assert app_fail["retryable"] is False

    # Transient Docker daemon failure becomes retryable infra_error.
    docker_down = build_result_submission(
        idempotency_key="k2",
        fencing_token=2,
        raw_result={
            "status": "docker_unavailable",
            "exit_code": -1,
            "error_code": "DOCKER_UNAVAILABLE",
            "stderr": "cannot connect to docker daemon",
        },
    )
    assert docker_down["status"] == "infra_error"
    assert docker_down["retryable"] is True
    assert docker_down["error_code"] == "DOCKER_UNAVAILABLE"

    # Timeout is non-retryable infra_error.
    timeout_res = build_result_submission(
        idempotency_key="k3",
        fencing_token=3,
        raw_result={"status": "timeout", "exit_code": -1, "error_code": "TIMEOUT", "stderr": "timed out"},
    )
    assert timeout_res["status"] == "infra_error"
    assert timeout_res["retryable"] is False


@pytest.mark.asyncio
async def test_build_sync_payload_classifies_recovered_containers(tmp_path: Path) -> None:
    cfg = RunnerSettings(runner_auth_token="test-token", runner_id="r1")
    store = RunnerStateStore(tmp_path / "state.db")
    try:
        store.record_job_started(
            job_id="j-running",
            run_id="run-1",
            idempotency_key="k-run",
            fencing_token=1,
            job_type="python_test",
            container_name="devpilot-j-running",
        )
        store.record_job_started(
            job_id="j-missing",
            run_id="run-1",
            idempotency_key="k-miss",
            fencing_token=2,
            job_type="python_static",
            container_name="devpilot-j-missing",
        )
        store.record_job_started(
            job_id="j-pending",
            run_id="run-1",
            idempotency_key="k-pend",
            fencing_token=3,
            job_type="python_test",
            container_name="devpilot-j-pending",
        )
        store.save_pending_result("j-pending", {"idempotency_key": "k-pend", "fencing_token": 3, "status": "completed"})

        def _fake_inspect(name: str):
            if name == "devpilot-j-running":
                return "running", None
            return "missing", None

        with (
            patch("runner.main.is_docker_healthy", return_value=True),
            patch("runner.main.inspect_container_state", side_effect=_fake_inspect),
        ):
            payload, reattach = await build_sync_payload(cfg, store, active_ids=set())

        by_id = {j["job_id"]: j for j in payload["jobs"]}
        assert by_id["j-running"]["state"] == "running"
        assert by_id["j-missing"]["state"] == "missing_container"
        assert by_id["j-pending"]["state"] == "completed_pending_upload"
        assert [r.job_id for r in reattach] == ["j-running"]
    finally:
        store.close()


@pytest.mark.asyncio
async def test_upload_pending_result_keeps_outbox_when_backend_down(tmp_path: Path) -> None:
    cfg = RunnerSettings(runner_auth_token="test-token", runner_id="r1")
    store = RunnerStateStore(tmp_path / "state.db")
    try:
        store.record_job_started(
            job_id="j1",
            run_id="run-1",
            idempotency_key="k1",
            fencing_token=1,
            job_type="python_test",
            container_name="devpilot-j1",
        )
        store.save_pending_result("j1", {"idempotency_key": "k1", "fencing_token": 1, "status": "completed"})
        rec = store.get_job("j1")
        assert rec is not None

        client = AsyncMock(spec=httpx.AsyncClient)
        client.post.side_effect = httpx.ConnectError("backend down")
        ok = await upload_pending_result(client, cfg, {"Authorization": "Bearer t"}, store, rec)
        assert ok is False
        assert store.get_job("j1") is not None
        assert store.get_job("j1").state == "completed_pending_upload"  # type: ignore[union-attr]

        # Once backend comes back, replay succeeds and marks uploaded.
        client.post.side_effect = None
        client.post.return_value = httpx.Response(200, json={"applied": True})
        ok2 = await upload_pending_result(client, cfg, {"Authorization": "Bearer t"}, store, rec)
        assert ok2 is True
        assert store.get_job("j1").state == "uploaded"  # type: ignore[union-attr]
    finally:
        store.close()
