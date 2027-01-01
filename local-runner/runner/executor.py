"""Allowlisted Docker job executor (Phase 9).

Security controls:
1. ``job_type`` selects BOTH the trusted Docker image AND the exact command
   array from ``JOB_CONFIG``. Callers cannot supply arbitrary images or
   shell commands.
2. All executions use ``shell=False`` list-based subprocess invocation
   with fixed, non-interpolated tool arguments (preventing both shell
   injection and caller-driven argument injection).
3. ``workspace.validate_root()`` is enforced immediately before mounting
   the read-only workspace into the container.
4. Hardened Docker flags: ``--network none``, ``--user 1000:1000``,
   ``--read-only``, ``--tmpfs /tmp``, ``--cap-drop ALL``,
   ``--security-opt no-new-privileges``, CPU/memory/PID limits, and
   read-only bind mount ``/workspace:ro``.
5. Container creation, timeout termination, bounded output collection,
   and removal are delegated to ``runner.container_manager``.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from runner.branch_counter import BRANCH_CAP, classify_python_file
from runner.container_manager import (
    MAX_OUTPUT_BYTES,
    ContainerResult,
    execute_container_lifecycle,
)
from runner.sandbox import SandboxWorkspace

_SKIP_DIRS: Final[frozenset[str]] = frozenset(
    {".git", "__pycache__", ".venv", "venv", "node_modules", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
)

MIN_TIMEOUT_S: Final[int] = 1
MAX_TIMEOUT_S: Final[int] = 600
DEFAULT_TIMEOUT_S: Final[int] = 120

_PINNED_IMAGES_FILE: Final[Path] = (
    Path(__file__).resolve().parents[1] / "docker" / "pinned_images.json"
)
_PINNED_IMAGE_RE: Final[re.Pattern[str]] = re.compile(
    r"^(?:sha256:[0-9a-f]{64}|[a-zA-Z0-9][a-zA-Z0-9._/:@-]*@sha256:[0-9a-f]{64})$"
)


@dataclass(frozen=True)
class JobSpec:
    """Immutable allowlisted job definition."""

    image_key: str
    default_image: str
    command: tuple[str, ...]
    memory_limit: str
    cpus: str = "1.0"
    pids_limit: int = 128


JOB_CONFIG: Final[dict[str, JobSpec]] = {
    "python_static": JobSpec(
        image_key="python",
        default_image="devpilot-py-runner:phase9",
        command=("ruff", "check", "--cache-dir", "/tmp/.ruff_cache", "/workspace"),  # nosec B108
        memory_limit="512m",
    ),
    "python_concolic": JobSpec(
        image_key="python",
        default_image="devpilot-py-runner:phase9",
        command=("crosshair", "check", "--per_condition_timeout=10", "/workspace"),
        memory_limit="512m",
    ),
    "python_test": JobSpec(
        image_key="python",
        default_image="devpilot-py-runner:phase9",
        command=("pytest", "-q", "-o", "cache_dir=/tmp/.pytest_cache", "/workspace"),
        memory_limit="512m",
    ),
    "semgrep_scan": JobSpec(
        image_key="python",
        default_image="devpilot-py-runner:phase9",
        command=(
            "semgrep",
            "--config",
            "/opt/semgrep-rules",
            "--metrics=off",
            "--quiet",
            "/workspace",
        ),
        memory_limit="512m",
    ),
    "js_static": JobSpec(
        image_key="js",
        default_image="devpilot-js-runner:phase9",
        # Prefer the repository's own ESLint v9 flat config when present; otherwise
        # fall back to DevPilot's offline default config baked into the image.
        command=(
            "sh",
            "-c",
            (
                "if [ -f /workspace/eslint.config.js ] || [ -f /workspace/eslint.config.mjs ] "
                "|| [ -f /workspace/eslint.config.cjs ]; then "
                "exec eslint /workspace; "
                "else exec eslint --config /opt/eslint.config.mjs /workspace; fi"
            ),
        ),
        memory_limit="1g",
    ),
    "js_test": JobSpec(
        image_key="js",
        default_image="devpilot-js-runner:phase9",
        command=("vitest", "run", "--root", "/workspace"),
        memory_limit="1g",
    ),
}


def _load_trusted_image(spec: JobSpec) -> str:
    """Resolve the trusted image reference for ``spec``.

    If ``docker/pinned_images.json`` defines an immutable image ID/digest
    (``sha256:...`` or ``repo@sha256:...``) for ``spec.image_key``, use that
    pinned value; otherwise fall back to ``spec.default_image``.
    """
    if _PINNED_IMAGES_FILE.is_file():
        try:
            data = json.loads(_PINNED_IMAGES_FILE.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict):
                raise TypeError("pinned_images.json must contain a JSON object.")
            pinned = data.get(spec.image_key)
            if not isinstance(pinned, str) or not _PINNED_IMAGE_RE.match(pinned):
                raise ValueError(
                    f"Missing or invalid pinned digest for '{spec.image_key}' in {_PINNED_IMAGES_FILE}."
                )
            return pinned
        except (OSError, ValueError, TypeError) as exc:
            raise ValueError(
                f"Failed to load trusted pinned image config from {_PINNED_IMAGES_FILE}: {exc}"
            ) from exc
    require_pinned = os.environ.get("APP_ENV", "").strip().lower() == "production" or os.environ.get(
        "RUNNER_REQUIRE_PINNED_IMAGES", ""
    ).strip().lower() in {"1", "true", "yes"}
    if require_pinned:
        raise ValueError(
            f"Pinned image config {_PINNED_IMAGES_FILE} is required in production; "
            f"refusing mutable fallback tag '{spec.default_image}'."
        )
    return spec.default_image


def validate_timeout(timeout_s: int) -> int:
    """Validate execution timeout bounds."""
    if isinstance(timeout_s, bool) or not isinstance(timeout_s, int):
        raise TypeError(f"timeout_s must be an integer, got {type(timeout_s).__name__}.")
    if timeout_s < MIN_TIMEOUT_S or timeout_s > MAX_TIMEOUT_S:
        raise ValueError(
            f"timeout_s must be between {MIN_TIMEOUT_S} and {MAX_TIMEOUT_S}, got {timeout_s}."
        )
    return timeout_s


def build_create_args(spec: JobSpec, workspace_root: Path) -> list[str]:
    """Construct hardened ``docker create`` security flags."""
    return [
        "--network",
        "none",
        "--user",
        "1000:1000",
        "--read-only",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=128m",  # nosec B108
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--cpus",
        spec.cpus,
        "--memory",
        spec.memory_limit,
        "--pids-limit",
        str(spec.pids_limit),
        "-v",
        f"{workspace_root.as_posix()}:/workspace:ro",
    ]


def _collect_concolic_admission(
    workspace_root: Path,
    cap: int = BRANCH_CAP,
) -> dict[str, Any]:
    """Classify Python files under ``workspace_root`` for CrossHair admission gating."""
    resolved_root = workspace_root.resolve()
    eligible: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    eligible_targets: list[str] = []

    for py_file in sorted(workspace_root.rglob("*.py")):
        if py_file.is_symlink():
            continue
        try:
            resolved_file = py_file.resolve()
            if not resolved_file.is_relative_to(resolved_root):
                continue
            rel_parts = resolved_file.relative_to(resolved_root).parts
        except (OSError, ValueError):
            continue
        if any(part in _SKIP_DIRS for part in rel_parts):
            continue

        rel_posix = "/".join(rel_parts)
        classified = classify_python_file(resolved_file, cap=cap)
        file_eligible = classified["eligible"]
        file_skipped = classified["skipped"]

        for entry in file_eligible:
            eligible.append({**entry, "name": f"{rel_posix}:{entry['name']}"})
        for entry in file_skipped:
            label = str(entry.get("name") or py_file.name)
            qualified = rel_posix if label == py_file.name else f"{rel_posix}:{label}"
            skipped.append({**entry, "name": qualified})

        if file_eligible and not file_skipped:
            eligible_targets.append(f"/workspace/{rel_posix}")

    return {
        "branch_cap": cap,
        "eligible": eligible,
        "skipped": skipped,
        "eligible_targets": eligible_targets,
    }


def run_docker_job(
    job_type: str,
    workspace: SandboxWorkspace,
    timeout_s: int = DEFAULT_TIMEOUT_S,
    job_id: str | None = None,
    max_output_bytes: int = MAX_OUTPUT_BYTES,
) -> dict[str, object]:
    """Validate ``job_type`` and execute it in a hardened isolated container.

    Note: The container image is intentionally NOT a parameter. Both the
    trusted image and the allowlisted command are derived strictly from
    ``JOB_CONFIG[job_type]``.
    """
    if job_type not in JOB_CONFIG:
        raise ValueError(f"Rejected non-allowlisted job_type: {job_type!r}")

    validated_timeout = validate_timeout(timeout_s)
    validated_root = workspace.validate_root()
    resolved_job_id = job_id or uuid.uuid4().hex[:16]
    spec = JOB_CONFIG[job_type]
    image = _load_trusted_image(spec)
    command = list(spec.command)
    concolic_summary: dict[str, Any] | None = None

    if job_type == "python_concolic":
        admission = _collect_concolic_admission(validated_root, cap=BRANCH_CAP)
        skipped_entries: list[dict[str, Any]] = admission["skipped"]
        eligible_entries: list[dict[str, Any]] = admission["eligible"]
        eligible_targets: list[str] = admission["eligible_targets"]
        concolic_summary = {
            "targets_explored": len(eligible_entries),
            "counterexamples_found": 0,
            "skipped_branch_cap": skipped_entries,
        }
        if not eligible_targets:
            msg = (
                "CrossHair skipped: no fully eligible Python files within AST branch cap."
                if skipped_entries
                else "CrossHair skipped: no Python functions found to explore."
            )
            skipped_payload = ContainerResult(
                job_id=resolved_job_id,
                container_name="",
                status="completed",
                exit_code=0,
                stdout=msg,
                stderr="",
            ).to_dict()
            skipped_payload["job_type"] = job_type
            skipped_payload["image"] = image
            skipped_payload["concolic_summary"] = concolic_summary
            skipped_payload["skipped_branch_cap"] = skipped_entries
            return skipped_payload
        if skipped_entries and eligible_targets:
            # Replace the broad "/workspace" target with only files containing eligible functions.
            command = [*spec.command[:-1], *eligible_targets]

    create_args = build_create_args(spec, validated_root)
    result = execute_container_lifecycle(
        job_id=resolved_job_id,
        create_args=create_args,
        image=image,
        command=command,
        timeout_s=validated_timeout,
        max_output_bytes=max_output_bytes,
    )
    payload = result.to_dict()
    payload["job_type"] = job_type
    payload["image"] = image
    if concolic_summary is not None:
        if result.status == "completed":
            ce_count = len(re.findall(r":\d+:\s*error:\s*", result.stdout or "", flags=re.IGNORECASE))
            concolic_summary["counterexamples_found"] = ce_count
        else:
            concolic_summary["counterexamples_found"] = None
        payload["concolic_summary"] = concolic_summary
        payload["skipped_branch_cap"] = concolic_summary["skipped_branch_cap"]
    return payload
