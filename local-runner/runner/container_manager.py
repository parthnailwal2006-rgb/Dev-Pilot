"""Explicit Docker container lifecycle management with bounded output capture.

Separates container lifetime control (create, start, wait, stop/kill on
timeout, bounded log collection, unconditional removal) from job policy
decisions (which live in ``runner.executor``).

Why this module exists:
    Killing a ``docker run`` CLI process on timeout does NOT guarantee that
    the container managed by the Docker daemon has stopped. Creating each
    container with a unique deterministic name (``devpilot-<job_id>``) lets
    us explicitly stop, kill, collect bounded logs, and remove it in a
    ``finally`` block regardless of success, timeout, or error.
"""

from __future__ import annotations

import hashlib
import logging
import re
import subprocess  # nosec B404
import threading
import time
from dataclasses import dataclass
from typing import Literal

logger = logging.getLogger(__name__)

MAX_OUTPUT_BYTES = 256 * 1024  # 256 KiB per stream (stdout / stderr)
CONTAINER_NAME_RE = re.compile(r"^devpilot-[a-zA-Z0-9_.-]{1,64}$")
CONTROL_TIMEOUT_S = 15

ExecutionStatus = Literal[
    "completed",
    "timeout",
    "docker_unavailable",
    "image_not_found",
    "container_create_failed",
    "container_start_failed",
    "failed",
]


@dataclass(frozen=True)
class ContainerResult:
    """Structured outcome of running a single isolated container."""

    job_id: str
    container_name: str
    status: ExecutionStatus
    exit_code: int
    stdout: str
    stderr: str
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    error_code: str | None = None
    duration_ms: int = 0

    @property
    def passed(self) -> bool:
        """True only when the container ran to completion and exited with 0."""
        return self.status == "completed" and self.exit_code == 0

    def to_dict(self) -> dict[str, object]:
        return {
            "job_id": self.job_id,
            "container_name": self.container_name,
            "status": self.status,
            "exit_code": self.exit_code,
            "passed": self.passed,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "stdout_truncated": self.stdout_truncated,
            "stderr_truncated": self.stderr_truncated,
            "error_code": self.error_code,
            "duration_ms": self.duration_ms,
        }


_EXIT_CODE_RE = re.compile(r"^-?\d+$")


def _parse_exit_code(raw: str) -> int | None:
    text = raw.strip()
    if _EXIT_CODE_RE.match(text):
        return int(text)
    return None


def _is_daemon_unavailable(stderr: str) -> bool:
    low = stderr.lower()
    return (
        "cannot connect to the docker daemon" in low
        or "error during connect" in low
        or "is the docker daemon running" in low
    )


def _safe_container_name(job_id: str) -> str:
    """Build a validated Docker container name from ``job_id``."""
    sanitized = re.sub(r"[^a-zA-Z0-9_.-]", "-", job_id)[:64].strip("-")
    if not sanitized or not re.search(r"[a-zA-Z0-9]", sanitized):
        raise ValueError("job_id must contain at least one alphanumeric character.")
    if sanitized != job_id:
        digest = hashlib.sha256(job_id.encode("utf-8")).hexdigest()[:8]
        sanitized = f"{sanitized[:55].rstrip('-')}-{digest}"
    name = f"devpilot-{sanitized}"
    if not CONTAINER_NAME_RE.match(name):
        raise ValueError(f"Invalid container name derived from job_id: {job_id!r}")
    return name


def _read_stream_bounded(stream: object, max_bytes: int) -> tuple[bytes, bool]:
    """Read from a binary stream up to ``max_bytes``, draining any remainder.

    Draining prevents the child process from blocking on a full pipe buffer
    while capping host memory usage at ``max_bytes``.
    """
    chunks: list[bytes] = []
    total = 0
    truncated = False
    read_fn = getattr(stream, "read", None)
    if read_fn is None:
        return b"", False

    while True:
        chunk = read_fn(8192)
        if not chunk:
            break
        if total < max_bytes:
            remaining = max_bytes - total
            if len(chunk) <= remaining:
                chunks.append(chunk)
                total += len(chunk)
            else:
                chunks.append(chunk[:remaining])
                total += remaining
                truncated = True
        else:
            truncated = True
    return b"".join(chunks), truncated


def _run_bounded(
    cmd: list[str],
    timeout_s: float,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
) -> tuple[int, str, str, bool, bool]:
    """Run a subprocess with ``shell=False``, deadline, and bounded output."""
    proc = subprocess.Popen(  # nosec B603
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
    )

    out_result: list[tuple[bytes, bool]] = [(b"", False)]
    err_result: list[tuple[bytes, bool]] = [(b"", False)]

    def _collect_stdout() -> None:
        out_result[0] = _read_stream_bounded(proc.stdout, max_output_bytes)

    def _collect_stderr() -> None:
        err_result[0] = _read_stream_bounded(proc.stderr, max_output_bytes)

    t_out = threading.Thread(target=_collect_stdout, daemon=True)
    t_err = threading.Thread(target=_collect_stderr, daemon=True)
    t_out.start()
    t_err.start()

    try:
        exit_code = proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)
        t_out.join(timeout=2)
        t_err.join(timeout=2)
        raise

    t_out.join(timeout=5)
    t_err.join(timeout=5)

    stdout_bytes, stdout_truncated = out_result[0]
    stderr_bytes, stderr_truncated = err_result[0]
    return (
        exit_code,
        stdout_bytes.decode("utf-8", errors="replace"),
        stderr_bytes.decode("utf-8", errors="replace"),
        stdout_truncated,
        stderr_truncated,
    )


def _run_control_command(cmd: list[str], timeout_s: float = CONTROL_TIMEOUT_S) -> tuple[int, str, str]:
    """Run a short Docker CLI control command (never raises on non-zero exit)."""
    try:
        code, stdout, stderr, _, _ = _run_bounded(cmd, timeout_s=timeout_s, max_output_bytes=32 * 1024)
        return code, stdout, stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"Control command timed out after {timeout_s}s."
    except FileNotFoundError:
        return -1, "", "Docker CLI executable not found."
    except OSError as exc:
        return -1, "", f"OS error running Docker CLI: {exc}"


def check_docker_available(timeout_s: float = 10.0) -> tuple[bool, str]:
    """Verify the Docker CLI and daemon are reachable."""
    code, stdout, stderr = _run_control_command(
        ["docker", "info", "--format", "{{.ServerVersion}}"],
        timeout_s=timeout_s,
    )
    if code == 0 and stdout.strip():
        return True, stdout.strip()
    return False, (stderr.strip() or stdout.strip() or "Docker daemon unavailable.")


def _stop_and_kill_container(container_name: str) -> None:
    """Explicitly stop a running container, escalating to kill if needed."""
    stop_code, _, _ = _run_control_command(
        ["docker", "stop", "-t", "2", container_name],
        timeout_s=10,
    )
    if stop_code != 0:
        _run_control_command(["docker", "kill", container_name], timeout_s=10)


def _remove_container(container_name: str) -> None:
    """Force-remove the container so stopped/timed-out containers never leak."""
    code, _, stderr = _run_control_command(
        ["docker", "rm", "-f", container_name],
        timeout_s=15,
    )
    if code != 0 and "no such container" not in stderr.lower():
        logger.warning("Failed to remove container %s: %s", container_name, stderr.strip())


def _is_image_missing_error(stderr: str) -> bool:
    lowered = stderr.lower()
    return (
        "unable to find image" in lowered
        or "no such image" in lowered
        or "pull access denied" in lowered
        or "manifest unknown" in lowered
    )


def _is_daemon_unavailable_error(stderr: str) -> bool:
    lowered = stderr.lower()
    return (
        "cannot connect to the docker daemon" in lowered
        or "is the docker daemon running" in lowered
        or "error during connect" in lowered
        or "docker cli executable not found" in lowered
    )


def inspect_container_state(container_name: str) -> tuple[Literal["running", "exited", "missing", "unknown"], int | None]:
    """Inspect an existing container's state without modifying or removing it.

    Used during startup reconciliation (Scenario 1) to discover whether a
    container launched before a runner crash is still running, already exited,
    or no longer exists.
    """
    code, stdout, stderr = _run_control_command(
        [
            "docker",
            "inspect",
            "--format",
            "{{.State.Status}}|{{.State.ExitCode}}",
            container_name,
        ],
        timeout_s=10,
    )
    if code != 0:
        if "no such object" in stderr.lower() or "no such container" in stderr.lower():
            return "missing", None
        return "unknown", None

    parts = stdout.strip().split("|", 1)
    status_str = parts[0].strip().lower()
    exit_code: int | None = _parse_exit_code(parts[1]) if len(parts) == 2 else None

    if status_str in {"running", "created", "restarting", "paused"}:
        return "running", None
    return "exited", exit_code


def wait_and_collect_existing_container(
    *,
    job_id: str,
    container_name: str,
    timeout_s: int,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
) -> ContainerResult:
    """Attach to an existing container (running or exited), collect logs, and clean up.

    Enables Scenario 1 recovery: when the runner restarts while Docker is
    still executing (or has already finished) J1, we collect the real outcome
    instead of running J1 a second time.
    """
    started_at = time.monotonic()

    def _elapsed_ms() -> int:
        return int((time.monotonic() - started_at) * 1000)

    state, inspected_exit = inspect_container_state(container_name)
    if state == "unknown":
        return ContainerResult(
            job_id=job_id,
            container_name=container_name,
            status="docker_unavailable",
            exit_code=-1,
            stdout="",
            stderr="Unable to inspect container state due to Docker error.",
            error_code="DOCKER_UNAVAILABLE",
            duration_ms=_elapsed_ms(),
        )
    if state == "missing":
        return ContainerResult(
            job_id=job_id,
            container_name=container_name,
            status="failed",
            exit_code=-1,
            stdout="",
            stderr="Container no longer exists during reconciliation.",
            error_code="CONTAINER_MISSING",
            duration_ms=_elapsed_ms(),
        )

    timed_out = False
    should_remove = True
    exit_code = inspected_exit if inspected_exit is not None else -1
    try:
        if state == "running":
            try:
                wait_code, wait_stdout, wait_stderr, _, _ = _run_bounded(
                    ["docker", "wait", container_name],
                    timeout_s=float(timeout_s),
                    max_output_bytes=4096,
                )
                parsed_wait_exit = _parse_exit_code(wait_stdout) if wait_code == 0 else None
                if parsed_wait_exit is not None:
                    exit_code = parsed_wait_exit
                else:
                    daemon_down = _is_daemon_unavailable(wait_stderr)
                    should_remove = False
                    return ContainerResult(
                        job_id=job_id,
                        container_name=container_name,
                        status="docker_unavailable" if daemon_down else "failed",
                        exit_code=wait_code,
                        stdout="",
                        stderr=wait_stderr.strip() or "Failed to read container exit status.",
                        error_code="DOCKER_UNAVAILABLE" if daemon_down else "EXECUTION_ERROR",
                        duration_ms=_elapsed_ms(),
                    )
            except subprocess.TimeoutExpired:
                timed_out = True
                _stop_and_kill_container(container_name)

        stdout_text = ""
        stderr_text = ""
        stdout_truncated = False
        stderr_truncated = False
        logs_failed = False
        try:
            logs_code, stdout_text, stderr_text, stdout_truncated, stderr_truncated = _run_bounded(
                ["docker", "logs", container_name],
                timeout_s=15.0,
                max_output_bytes=max_output_bytes,
            )
            if logs_code != 0:
                logs_failed = True
        except (subprocess.TimeoutExpired, OSError) as exc:
            logs_failed = True
            stderr_text = f"Failed to collect container logs: {exc}"

        if timed_out:
            timeout_note = f"Recovered container timed out after {timeout_s}s; terminated."
            return ContainerResult(
                job_id=job_id,
                container_name=container_name,
                status="timeout",
                exit_code=-1,
                stdout=stdout_text,
                stderr=f"{timeout_note}\n{stderr_text}".strip(),
                stdout_truncated=stdout_truncated,
                stderr_truncated=stderr_truncated,
                error_code="TIMEOUT",
                duration_ms=_elapsed_ms(),
            )

        if logs_failed:
            return ContainerResult(
                job_id=job_id,
                container_name=container_name,
                status="failed",
                exit_code=exit_code,
                stdout=stdout_text,
                stderr=stderr_text or "Failed to collect container logs.",
                stdout_truncated=stdout_truncated,
                stderr_truncated=stderr_truncated,
                error_code="LOG_COLLECTION_FAILED",
                duration_ms=_elapsed_ms(),
            )

        return ContainerResult(
            job_id=job_id,
            container_name=container_name,
            status="completed",
            exit_code=exit_code,
            stdout=stdout_text,
            stderr=stderr_text,
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
            error_code=None,
            duration_ms=_elapsed_ms(),
        )
    finally:
        if should_remove:
            _remove_container(container_name)


def execute_container_lifecycle(
    *,
    job_id: str,
    create_args: list[str],
    image: str,
    command: list[str],
    timeout_s: int,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
) -> ContainerResult:
    """Execute a container with explicit create/start/wait/stop/logs/rm lifecycle."""
    container_name = _safe_container_name(job_id)
    started_at = time.monotonic()

    def _elapsed_ms() -> int:
        return int((time.monotonic() - started_at) * 1000)

    docker_ok, docker_detail = check_docker_available()
    if not docker_ok:
        return ContainerResult(
            job_id=job_id,
            container_name=container_name,
            status="docker_unavailable",
            exit_code=-1,
            stdout="",
            stderr=docker_detail,
            error_code="DOCKER_UNAVAILABLE",
            duration_ms=_elapsed_ms(),
        )

    create_cmd = [
        "docker",
        "create",
        "--name",
        container_name,
        "--label",
        f"devpilot.job_id={job_id}",
        *create_args,
        image,
        *command,
    ]

    may_exist = False
    try:
        # 1. CREATE
        try:
            create_code, _, create_stderr = _run_control_command(create_cmd, timeout_s=30)
        except Exception:
            may_exist = True
            raise
        if create_code != 0:
            if "timed out" in create_stderr.lower():
                may_exist = True
            if _is_daemon_unavailable_error(create_stderr):
                return ContainerResult(
                    job_id=job_id,
                    container_name=container_name,
                    status="docker_unavailable",
                    exit_code=-1,
                    stdout="",
                    stderr=create_stderr.strip(),
                    error_code="DOCKER_UNAVAILABLE",
                    duration_ms=_elapsed_ms(),
                )
            if _is_image_missing_error(create_stderr):
                return ContainerResult(
                    job_id=job_id,
                    container_name=container_name,
                    status="image_not_found",
                    exit_code=-1,
                    stdout="",
                    stderr=create_stderr.strip(),
                    error_code="IMAGE_NOT_FOUND",
                    duration_ms=_elapsed_ms(),
                )
            return ContainerResult(
                job_id=job_id,
                container_name=container_name,
                status="container_create_failed",
                exit_code=create_code,
                stdout="",
                stderr=create_stderr.strip(),
                error_code="CONTAINER_CREATE_FAILED",
                duration_ms=_elapsed_ms(),
            )
        may_exist = True

        # 2. START
        start_code, _, start_stderr = _run_control_command(
            ["docker", "start", container_name],
            timeout_s=20,
        )
        if start_code != 0:
            return ContainerResult(
                job_id=job_id,
                container_name=container_name,
                status="container_start_failed",
                exit_code=start_code,
                stdout="",
                stderr=start_stderr.strip(),
                error_code="CONTAINER_START_FAILED",
                duration_ms=_elapsed_ms(),
            )

        # 3. WAIT within deadline
        timed_out = False
        exit_code = -1
        try:
            wait_code, wait_stdout, wait_stderr, _, _ = _run_bounded(
                ["docker", "wait", container_name],
                timeout_s=float(timeout_s),
                max_output_bytes=4096,
            )
            parsed_wait_exit = _parse_exit_code(wait_stdout) if wait_code == 0 else None
            if parsed_wait_exit is not None:
                exit_code = parsed_wait_exit
            else:
                daemon_down = _is_daemon_unavailable(wait_stderr)
                return ContainerResult(
                    job_id=job_id,
                    container_name=container_name,
                    status="docker_unavailable" if daemon_down else "failed",
                    exit_code=wait_code,
                    stdout="",
                    stderr=wait_stderr.strip() or "Failed to read container exit status.",
                    error_code="DOCKER_UNAVAILABLE" if daemon_down else "EXECUTION_ERROR",
                    duration_ms=_elapsed_ms(),
                )
        except subprocess.TimeoutExpired:
            # 4. STOP / KILL explicitly on timeout
            timed_out = True
            _stop_and_kill_container(container_name)

        # 5. COLLECT bounded stdout/stderr
        stdout_text = ""
        stderr_text = ""
        stdout_truncated = False
        stderr_truncated = False
        logs_failed = False
        try:
            logs_code, stdout_text, stderr_text, stdout_truncated, stderr_truncated = _run_bounded(
                ["docker", "logs", container_name],
                timeout_s=15.0,
                max_output_bytes=max_output_bytes,
            )
            if logs_code != 0:
                logs_failed = True
        except (subprocess.TimeoutExpired, OSError) as exc:
            logs_failed = True
            stderr_text = f"Failed to collect container logs: {exc}"

        if timed_out:
            timeout_note = f"Execution timed out after {timeout_s}s; container terminated."
            combined_stderr = f"{timeout_note}\n{stderr_text}".strip()
            return ContainerResult(
                job_id=job_id,
                container_name=container_name,
                status="timeout",
                exit_code=-1,
                stdout=stdout_text,
                stderr=combined_stderr,
                stdout_truncated=stdout_truncated,
                stderr_truncated=stderr_truncated,
                error_code="TIMEOUT",
                duration_ms=_elapsed_ms(),
            )

        if logs_failed:
            return ContainerResult(
                job_id=job_id,
                container_name=container_name,
                status="failed",
                exit_code=exit_code,
                stdout=stdout_text,
                stderr=stderr_text or "Failed to collect container logs.",
                stdout_truncated=stdout_truncated,
                stderr_truncated=stderr_truncated,
                error_code="LOG_COLLECTION_FAILED",
                duration_ms=_elapsed_ms(),
            )

        return ContainerResult(
            job_id=job_id,
            container_name=container_name,
            status="completed",
            exit_code=exit_code,
            stdout=stdout_text,
            stderr=stderr_text,
            stdout_truncated=stdout_truncated,
            stderr_truncated=stderr_truncated,
            error_code=None,
            duration_ms=_elapsed_ms(),
        )
    except Exception as exc:
        logger.exception("Unexpected error during container lifecycle for job %s", job_id)
        return ContainerResult(
            job_id=job_id,
            container_name=container_name,
            status="failed",
            exit_code=-1,
            stdout="",
            stderr=f"{type(exc).__name__}: {exc}",
            error_code="EXECUTION_ERROR",
            duration_ms=_elapsed_ms(),
        )
    finally:
        # 6. REMOVE unconditionally if container creation succeeded or may have.
        if may_exist:
            _remove_container(container_name)
