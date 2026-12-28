"""Regression tests for High/Medium runner fixes."""

from __future__ import annotations

import json
import time
from pathlib import Path

from runner.result_mapper import MAX_RESULT_JSON_BYTES, build_result_submission
from runner.sandbox import sweep_orphaned_sandboxes
from runner.state_store import RunnerStateStore


def test_result_mapper_trims_escaped_output_under_backend_cap() -> None:
    # 256 KiB of quotes + backslashes expands far past 1 MiB when JSON-encoded.
    noisy_stdout = ('"\\\n' * 90_000)[: 256 * 1024]
    noisy_stderr = ('"\\\n' * 90_000)[: 256 * 1024]
    submission = build_result_submission(
        idempotency_key="idem-1",
        fencing_token=1,
        raw_result={
            "status": "completed",
            "exit_code": 1,
            "stdout": noisy_stdout,
            "stderr": noisy_stderr,
            "stdout_truncated": False,
            "stderr_truncated": False,
        },
    )
    result_json = submission["result_json"]
    encoded_size = len(json.dumps(result_json, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    assert encoded_size <= MAX_RESULT_JSON_BYTES
    assert result_json["stdout_truncated"] is True or result_json["stderr_truncated"] is True


def test_state_store_clears_result_json_and_prunes_old_rows(tmp_path: Path) -> None:
    store = RunnerStateStore(tmp_path / "state.db")
    try:
        store.record_job_started(
            job_id="j-old",
            run_id="r1",
            idempotency_key="k1",
            fencing_token=1,
            job_type="python_test",
            container_name="devpilot-j-old",
        )
        store.save_pending_result("j-old", {"status": "completed", "stdout": "big"})
        store.mark_dropped("j-old")
        rec = store.get_job("j-old")
        assert rec is not None
        assert rec.state == "dropped"
        assert rec.result_payload is None

        # Backdate updated_at by 10 days and verify pruning removes it.
        with store._lock, store._conn:
            store._conn.execute(
                "UPDATE local_jobs SET updated_at = ? WHERE job_id = ?;",
                (time.time() - (10 * 86_400), "j-old"),
            )
        assert store.prune_old_records(max_age_days=7) == 1
        assert store.get_job("j-old") is None
    finally:
        store.close()


def test_sweep_orphaned_sandboxes_removes_only_inactive_prefixed_dirs(tmp_path: Path) -> None:
    stale = tmp_path / "devpilot-job-stale"
    active = tmp_path / "devpilot-job-active"
    other = tmp_path / "unrelated-dir"
    stale.mkdir()
    active.mkdir()
    other.mkdir()

    removed = sweep_orphaned_sandboxes(active_names={"devpilot-job-active"}, base_dir=tmp_path)
    assert removed == 1
    assert not stale.exists()
    assert active.exists()
    assert other.exists()
