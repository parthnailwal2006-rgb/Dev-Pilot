"""Unit tests for executor allowlisting and container_manager lifecycle."""

from __future__ import annotations

import inspect
import io
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from runner.container_manager import (
    _read_stream_bounded,
    execute_container_lifecycle,
)
from runner.executor import JOB_CONFIG, run_docker_job
from runner.sandbox import SandboxWorkspace


def test_run_docker_job_has_no_image_parameter() -> None:
    params = inspect.signature(run_docker_job).parameters
    assert "image" not in params


def test_unsupported_job_type_rejected(tmp_path: Path) -> None:
    with (
        SandboxWorkspace(base_dir=tmp_path) as ws,
        pytest.raises(ValueError, match="non-allowlisted job_type"),
    ):
        run_docker_job("arbitrary_shell", ws)


@pytest.mark.parametrize(
    ("bad_timeout", "expected_exc"),
    [
        (0, ValueError),
        (-5, ValueError),
        (601, ValueError),
        (True, TypeError),
    ],
)
def test_invalid_timeout_rejected(
    tmp_path: Path,
    bad_timeout: int,
    expected_exc: type[Exception],
) -> None:
    with (
        SandboxWorkspace(base_dir=tmp_path) as ws,
        pytest.raises(expected_exc, match="timeout_s"),
    ):
        run_docker_job("python_test", ws, timeout_s=bad_timeout)


def test_all_job_specs_have_trusted_image_and_command() -> None:
    assert "python_static" in JOB_CONFIG
    assert "python_concolic" in JOB_CONFIG
    assert "python_test" in JOB_CONFIG
    assert "semgrep_scan" in JOB_CONFIG
    assert "js_static" in JOB_CONFIG
    assert "js_test" in JOB_CONFIG
    for spec in JOB_CONFIG.values():
        assert len(spec.command) >= 2
        assert spec.default_image


def test_bounded_stream_caps_output_and_flags_truncation() -> None:
    data = b"A" * 5000
    captured, truncated = _read_stream_bounded(io.BytesIO(data), max_bytes=1024)
    assert len(captured) == 1024
    assert truncated is True


def test_docker_unavailable_returns_structured_error() -> None:
    with patch(
        "runner.container_manager.check_docker_available",
        return_value=(False, "Cannot connect to the Docker daemon"),
    ):
        result = execute_container_lifecycle(
            job_id="job-1",
            create_args=["--network", "none"],
            image="devpilot-py-runner:phase9",
            command=["pytest"],
            timeout_s=10,
        )
    assert result.status == "docker_unavailable"
    assert result.error_code == "DOCKER_UNAVAILABLE"
    assert result.passed is False


def test_image_not_found_returns_structured_error() -> None:
    with (
        patch("runner.container_manager.check_docker_available", return_value=(True, "29.0.0")),
        patch(
            "runner.container_manager._run_control_command",
            return_value=(1, "", "Unable to find image 'devpilot-py-runner:phase9' locally"),
        ),
    ):
        result = execute_container_lifecycle(
            job_id="job-2",
            create_args=["--network", "none"],
            image="devpilot-py-runner:phase9",
            command=["pytest"],
            timeout_s=10,
        )
    assert result.status == "image_not_found"
    assert result.error_code == "IMAGE_NOT_FOUND"
    assert result.passed is False


def test_completed_nonzero_exit_separates_status_from_passed() -> None:
    calls: list[list[str]] = []

    def fake_control(cmd: list[str], timeout_s: float = 15) -> tuple[int, str, str]:
        calls.append(cmd)
        return 0, "", ""

    def fake_bounded(
        cmd: list[str],
        timeout_s: float,
        max_output_bytes: int = 1024,
    ) -> tuple[int, str, str, bool, bool]:
        calls.append(cmd)
        if cmd[1] == "wait":
            return 0, "1\n", "", False, False
        if cmd[1] == "logs":
            return 0, "1 failed\n", "", False, False
        return 0, "", "", False, False

    with (
        patch("runner.container_manager.check_docker_available", return_value=(True, "29.0.0")),
        patch("runner.container_manager._run_control_command", side_effect=fake_control),
        patch("runner.container_manager._run_bounded", side_effect=fake_bounded),
    ):
        result = execute_container_lifecycle(
            job_id="job-3",
            create_args=["--network", "none"],
            image="devpilot-py-runner:phase9",
            command=["pytest"],
            timeout_s=10,
        )

    assert result.status == "completed"
    assert result.exit_code == 1
    assert result.passed is False
    assert result.error_code is None
    assert any(cmd[:3] == ["docker", "rm", "-f"] for cmd in calls)


def test_timeout_explicitly_stops_and_removes_container() -> None:
    calls: list[list[str]] = []

    def fake_control(cmd: list[str], timeout_s: float = 15) -> tuple[int, str, str]:
        calls.append(cmd)
        return 0, "", ""

    def fake_bounded(
        cmd: list[str],
        timeout_s: float,
        max_output_bytes: int = 1024,
    ) -> tuple[int, str, str, bool, bool]:
        calls.append(cmd)
        if cmd[1] == "wait":
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=timeout_s)
        if cmd[1] == "logs":
            return 0, "partial output", "", False, False
        return 0, "", "", False, False

    with (
        patch("runner.container_manager.check_docker_available", return_value=(True, "29.0.0")),
        patch("runner.container_manager._run_control_command", side_effect=fake_control),
        patch("runner.container_manager._run_bounded", side_effect=fake_bounded),
    ):
        result = execute_container_lifecycle(
            job_id="job-timeout",
            create_args=["--network", "none"],
            image="devpilot-py-runner:phase9",
            command=["pytest"],
            timeout_s=5,
        )

    assert result.status == "timeout"
    assert result.error_code == "TIMEOUT"
    assert result.exit_code == -1
    assert any(cmd[:2] == ["docker", "stop"] for cmd in calls)
    assert any(cmd[:3] == ["docker", "rm", "-f"] for cmd in calls)


def test_create_timeout_attempts_container_cleanup() -> None:
    calls: list[list[str]] = []

    def fake_control(cmd: list[str], timeout_s: float = 15) -> tuple[int, str, str]:
        calls.append(cmd)
        if cmd[:2] == ["docker", "create"]:
            return -1, "", "Control command timed out after 30s."
        return 0, "", ""

    with (
        patch("runner.container_manager.check_docker_available", return_value=(True, "29.0.0")),
        patch("runner.container_manager._run_control_command", side_effect=fake_control),
    ):
        result = execute_container_lifecycle(
            job_id="job-create-timeout",
            create_args=["--network", "none"],
            image="devpilot-py-runner:phase9",
            command=["pytest"],
            timeout_s=5,
        )

    assert result.status == "container_create_failed"
    assert any(cmd[:3] == ["docker", "rm", "-f"] for cmd in calls)


def test_load_trusted_image_rejects_non_dict_and_flag_like_values(tmp_path: Path) -> None:
    from runner.executor import JOB_CONFIG, _load_trusted_image

    spec = JOB_CONFIG["python_static"]
    bad_json = tmp_path / "pinned_images.json"
    bad_json.write_text('["not", "an", "object"]', encoding="utf-8")
    with (
        patch("runner.executor._PINNED_IMAGES_FILE", bad_json),
        pytest.raises(ValueError, match="JSON object"),
    ):
        _load_trusted_image(spec)

    flag_json = tmp_path / "pinned_images.json"
    flag_json.write_text(
        '{"python": "--privileged @sha256:' + "a" * 64 + '"}',
        encoding="utf-8",
    )
    with (
        patch("runner.executor._PINNED_IMAGES_FILE", flag_json),
        pytest.raises(ValueError, match="Missing or invalid pinned digest"),
    ):
        _load_trusted_image(spec)


def test_load_trusted_image_requires_pinned_file_in_production(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from runner.executor import JOB_CONFIG, _load_trusted_image

    spec = JOB_CONFIG["python_static"]
    missing = tmp_path / "does_not_exist.json"
    monkeypatch.setenv("APP_ENV", "production")
    with (
        patch("runner.executor._PINNED_IMAGES_FILE", missing),
        pytest.raises(ValueError, match="required in production"),
    ):
        _load_trusted_image(spec)


def _make_complex_python_source(fn_name: str = "too_many_branches") -> str:
    ifs = "\n".join(f"    if x == {i}:\n        return {i}" for i in range(12))
    return f"def {fn_name}(x: int) -> int:\n{ifs}\n    return -1\n"


def test_python_concolic_skips_docker_when_all_functions_exceed_branch_cap(
    tmp_path: Path,
) -> None:
    with SandboxWorkspace(base_dir=tmp_path) as ws:
        ws.prepare_files({"complex.py": _make_complex_python_source()})
        with patch("runner.executor.execute_container_lifecycle") as mock_exec:
            result = run_docker_job("python_concolic", ws)

    mock_exec.assert_not_called()
    assert result["status"] == "completed"
    assert result["exit_code"] == 0
    assert result["passed"] is True
    summary = result["concolic_summary"]
    assert isinstance(summary, dict)
    assert summary["targets_explored"] == 0
    skipped = summary["skipped_branch_cap"]
    assert len(skipped) == 1
    assert skipped[0]["name"] == "complex.py:too_many_branches"
    assert skipped[0]["branches"] == 12
    assert "exceeds_branch_cap" in skipped[0]["reason"]
    assert result["skipped_branch_cap"] == skipped


def test_python_concolic_filters_targets_and_reports_skipped_functions(
    tmp_path: Path,
) -> None:
    from runner.container_manager import ContainerResult

    fake_result = ContainerResult(
        job_id="job-concolic",
        container_name="devpilot-job-concolic",
        status="completed",
        exit_code=0,
        stdout="ok",
        stderr="",
        duration_ms=10,
    )
    with SandboxWorkspace(base_dir=tmp_path) as ws:
        ws.prepare_files(
            {
                "simple.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
                "complex.py": _make_complex_python_source("heavy_router"),
            }
        )
        with patch(
            "runner.executor.execute_container_lifecycle",
            return_value=fake_result,
        ) as mock_exec:
            result = run_docker_job("python_concolic", ws)

    mock_exec.assert_called_once()
    called_cmd = mock_exec.call_args.kwargs["command"]
    assert "/workspace/simple.py" in called_cmd
    assert "/workspace/complex.py" not in called_cmd
    assert "/workspace" not in called_cmd
    summary = result["concolic_summary"]
    assert isinstance(summary, dict)
    assert summary["targets_explored"] == 1
    assert summary["skipped_branch_cap"][0]["name"] == "complex.py:heavy_router"


def test_python_static_and_test_ignore_branch_cap(tmp_path: Path) -> None:
    from runner.container_manager import ContainerResult

    fake_result = ContainerResult(
        job_id="job-other",
        container_name="devpilot-job-other",
        status="completed",
        exit_code=0,
        stdout="",
        stderr="",
        duration_ms=5,
    )
    with SandboxWorkspace(base_dir=tmp_path) as ws:
        ws.prepare_files({"complex.py": _make_complex_python_source()})
        with patch(
            "runner.executor.execute_container_lifecycle",
            return_value=fake_result,
        ) as mock_exec:
            static_res = run_docker_job("python_static", ws)
            test_res = run_docker_job("python_test", ws)

    assert mock_exec.call_count == 2
    assert "concolic_summary" not in static_res
    assert "concolic_summary" not in test_res

