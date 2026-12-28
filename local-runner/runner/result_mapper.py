"""Maps Docker executor outcomes into the backend JobResultBody API contract.

Separates application/test outcomes from Docker infrastructure failures:
- ``completed`` -> backend ``status="completed"`` (actual pass/fail lives in
  ``exit_code`` and ``result_json["passed"]``).
- ``docker_unavailable``, ``container_create_failed``, ``container_start_failed``
  -> backend ``status="infra_error"`` with ``retryable=True`` so transient Docker
  crashes requeue the job instead of marking it permanently failed.
- ``timeout``, ``image_not_found``, ``failed`` -> backend ``status="infra_error"``
  with ``retryable=False`` (terminal infrastructure/execution error).
"""

from __future__ import annotations

from typing import Any

RETRYABLE_INFRA_STATUSES = frozenset(
    {
        "docker_unavailable",
        "container_create_failed",
        "container_start_failed",
        "workspace_fetch_transient",
    }
)


def build_result_submission(
    *,
    idempotency_key: str,
    fencing_token: int,
    raw_result: dict[str, Any],
) -> dict[str, Any]:
    """Build a JSON body guaranteed to match backend ``JobResultBody``."""
    raw_status = str(raw_result.get("status") or "failed")
    exit_code_raw = raw_result.get("exit_code", -1)
    exit_code = int(exit_code_raw) if isinstance(exit_code_raw, int) and not isinstance(exit_code_raw, bool) else -1
    error_code = str(raw_result["error_code"]) if raw_result.get("error_code") else None
    stderr_msg = str(raw_result.get("stderr") or "").strip()[:1000] or None

    if raw_status == "completed":
        return {
            "idempotency_key": idempotency_key,
            "fencing_token": fencing_token,
            "status": "completed",
            "exit_code": exit_code,
            "result_json": raw_result,
            "error_code": None,
            "error_message": None,
            "retryable": False,
        }

    retryable = raw_status in RETRYABLE_INFRA_STATUSES
    return {
        "idempotency_key": idempotency_key,
        "fencing_token": fencing_token,
        "status": "infra_error",
        "exit_code": exit_code,
        "result_json": raw_result,
        "error_code": error_code or f"DOCKER_{raw_status.upper()}",
        "error_message": stderr_msg,
        "retryable": retryable,
    }
