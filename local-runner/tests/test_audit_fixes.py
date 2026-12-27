"""Regression / invariant tests for local-runner adversarial audit fixes."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from runner.container_manager import (
    _safe_container_name,
    inspect_container_state,
    wait_and_collect_existing_container,
)
from runner.result_mapper import build_result_submission
from runner.state_store import RunnerStateStore


def test_safe_container_name_avoids_collisions() -> None:
    assert _safe_container_name("job:1") != _safe_container_name("job/1")
    assert _safe_container_name("a" * 80 + "1") != _safe_container_name("a" * 80 + "2")


def test_inspect_container_state_returns_unknown_on_timeout() -> None:
    with patch(
        "runner.container_manager._run_control_command",
        return_value=(-1, "", "Control command timed out after 10s."),
    ):
        state, code = inspect_container_state("devpilot-j1")
    assert state == "unknown"
    assert code is None


def test_log_collection_failure_does_not_report_passed() -> None:
    with (
        patch("runner.container_manager.inspect_container_state", return_value=("exited", 0)),
        patch(
            "runner.container_manager._run_bounded",
            return_value=(1, "", "No such container", False, False),
        ),
        patch("runner.container_manager._remove_container"),
    ):
        res = wait_and_collect_existing_container(
            job_id="j1",
            container_name="devpilot-j1",
            timeout_s=10,
        )
    assert res.passed is False
    assert res.error_code == "LOG_COLLECTION_FAILED"


def test_state_store_prevents_late_result_overwriting_dropped_and_stale_restart(tmp_path: Path) -> None:
    store = RunnerStateStore(tmp_path / "state.db")
    try:
        store.record_job_started(
            job_id="j1",
            run_id="r1",
            idempotency_key="k1",
            fencing_token=2,
            job_type="python_test",
            container_name="devpilot-j1",
        )
        store.mark_dropped("j1")
        store.save_pending_result("j1", {"status": "completed"})
        rec = store.get_job("j1")
        assert rec is not None
        assert rec.state == "dropped"
        assert store.list_pending_uploads() == []

        store.record_job_started(
            job_id="j2",
            run_id="r1",
            idempotency_key="k2",
            fencing_token=2,
            job_type="python_test",
            container_name="devpilot-j2",
        )
        store.save_pending_result("j2", {"status": "completed"})
        store.record_job_started(
            job_id="j2",
            run_id="r1",
            idempotency_key="k2",
            fencing_token=1,
            job_type="python_test",
            container_name="devpilot-j2",
        )
        rec2 = store.get_job("j2")
        assert rec2 is not None
        assert rec2.state == "completed_pending_upload"
        assert rec2.result_payload == {"status": "completed"}
    finally:
        store.close()


def test_result_mapper_rejects_bool_exit_code() -> None:
    body = build_result_submission(
        idempotency_key="k",
        fencing_token=1,
        raw_result={"status": "completed", "exit_code": False},
    )
    assert body["exit_code"] == -1


def test_state_store_equal_fencing_token_does_not_overwrite_uploaded(tmp_path: Path) -> None:
    store = RunnerStateStore(tmp_path / "state.db")
    try:
        store.record_job_started(
            job_id="j-up",
            run_id="r1",
            idempotency_key="k1",
            fencing_token=3,
            job_type="python_test",
            container_name="devpilot-j-up",
        )
        store.save_pending_result("j-up", {"status": "completed"})
        store.mark_uploaded("j-up")
        store.record_job_started(
            job_id="j-up",
            run_id="r1",
            idempotency_key="k1",
            fencing_token=3,
            job_type="python_test",
            container_name="devpilot-j-up",
        )
        rec = store.get_job("j-up")
        assert rec is not None
        assert rec.state == "uploaded"
        assert rec.result_payload == {"status": "completed"}
    finally:
        store.close()


def test_wait_and_collect_does_not_remove_container_on_wait_daemon_error() -> None:
    with (
        patch("runner.container_manager.inspect_container_state", return_value=("running", None)),
        patch(
            "runner.container_manager._run_bounded",
            return_value=(1, "", "Cannot connect to the Docker daemon", False, False),
        ),
        patch("runner.container_manager._remove_container") as mock_rm,
    ):
        res = wait_and_collect_existing_container(
            job_id="j1",
            container_name="devpilot-j1",
            timeout_s=30,
        )
    assert res.status == "docker_unavailable"
    mock_rm.assert_not_called()
