"""Invariant regression tests from the full-codebase Audit.md pass (2026-12-28)."""

from __future__ import annotations

from pathlib import Path

from runner.container_manager import ContainerResult
from runner.executor import _collect_concolic_admission, run_docker_job
from runner.result_mapper import build_result_submission
from runner.sandbox import SandboxWorkspace


def test_concolic_does_not_target_mixed_file_with_skipped_function(tmp_path: Path) -> None:
    (tmp_path / "mixed.py").write_text(
        "def ok(): return 1\n"
        "def big(x):\n" + "".join(f"    if x == {i}: return {i}\n" for i in range(15)),
        encoding="utf-8",
    )
    admission = _collect_concolic_admission(tmp_path, cap=10)
    assert any("big" in str(s["name"]) for s in admission["skipped"])
    assert "/workspace/mixed.py" not in admission["eligible_targets"]


def test_concolic_counterexamples_count_matches_output(monkeypatch, tmp_path: Path) -> None:
    with SandboxWorkspace(base_dir=tmp_path) as ws:
        ws.prepare_files({"m.py": "def f(x: int) -> int:\n    return x\n"})
        fake_res = ContainerResult(
            job_id="j1",
            container_name="devpilot-j1",
            status="completed",
            exit_code=1,
            stdout="m.py:1: error: false when calling f(x = 0)\n",
            stderr="",
        )
        monkeypatch.setattr("runner.executor.execute_container_lifecycle", lambda **_: fake_res)
        out = run_docker_job("python_concolic", ws)
        assert out["concolic_summary"]["counterexamples_found"] == 1


def test_concolic_skips_container_when_no_python_functions(monkeypatch, tmp_path: Path) -> None:
    called = False

    def fail_if_called(**_kwargs):
        nonlocal called
        called = True
        raise AssertionError("Docker should not be invoked when no eligible Python files exist")

    monkeypatch.setattr("runner.executor.execute_container_lifecycle", fail_if_called)
    with SandboxWorkspace(base_dir=tmp_path) as ws:
        ws.prepare_files({"index.js": "export const x = 1;\n"})
        out = run_docker_job("python_concolic", ws)
    assert out["status"] == "completed"
    assert not called


def test_workspace_fetch_transient_maps_to_retryable_infra_error() -> None:
    sub = build_result_submission(
        idempotency_key="idem-1",
        fencing_token=1,
        raw_result={
            "status": "workspace_fetch_transient",
            "exit_code": -1,
            "error_code": "WORKSPACE_FETCH_TRANSIENT",
            "stderr": "503 Service Unavailable",
        },
    )
    assert sub["status"] == "infra_error"
    assert sub["retryable"] is True
