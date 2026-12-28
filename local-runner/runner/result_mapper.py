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

import json
from typing import Any

# Stay comfortably under the backend's 1 MiB (1_048_576 byte) result_json cap
# so JSON escaping of quotes, backslashes, newlines, or unicode never triggers HTTP 422.
MAX_RESULT_JSON_BYTES = 900 * 1024

RETRYABLE_INFRA_STATUSES = frozenset(
    {
        "docker_unavailable",
        "container_create_failed",
        "container_start_failed",
        "workspace_fetch_transient",
    }
)


def _serialized_byte_len(payload: dict[str, Any]) -> int:
    return len(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))


def _trim_text_to_drop_bytes(text: str, bytes_to_drop: int) -> str:
    """Drop at least ``bytes_to_drop`` UTF-8 bytes from the end without splitting code points."""
    if not text or bytes_to_drop <= 0:
        return text
    encoded = text.encode("utf-8")
    target_len = max(0, len(encoded) - bytes_to_drop)
    return encoded[:target_len].decode("utf-8", errors="ignore")


def _trim_result_json_to_budget(
    raw_result: dict[str, Any],
    max_bytes: int = MAX_RESULT_JSON_BYTES,
) -> dict[str, Any]:
    """Ensure serialized ``result_json`` fits within ``max_bytes`` UTF-8 bytes."""
    result = dict(raw_result)
    if _serialized_byte_len(result) <= max_bytes:
        return result

    for _ in range(16):
        current_size = _serialized_byte_len(result)
        overflow = current_size - max_bytes
        if overflow <= 0:
            break

        stdout = result.get("stdout") if isinstance(result.get("stdout"), str) else ""
        stderr = result.get("stderr") if isinstance(result.get("stderr"), str) else ""
        stdout_len = len(stdout.encode("utf-8"))
        stderr_len = len(stderr.encode("utf-8"))

        if stdout_len == 0 and stderr_len == 0:
            break

        # Trim slightly more than raw overflow because JSON escaping can amplify byte count.
        drop_budget = overflow + 1024
        if stdout_len >= stderr_len and stdout_len > 0:
            trim_amount = min(stdout_len, drop_budget)
            result["stdout"] = _trim_text_to_drop_bytes(stdout, trim_amount)
            result["stdout_truncated"] = True
        elif stderr_len > 0:
            trim_amount = min(stderr_len, drop_budget)
            result["stderr"] = _trim_text_to_drop_bytes(stderr, trim_amount)
            result["stderr_truncated"] = True

    return result


def build_result_submission(
    *,
    idempotency_key: str,
    fencing_token: int,
    raw_result: dict[str, Any],
) -> dict[str, Any]:
    """Build a JSON body guaranteed to match backend ``JobResultBody``."""
    safe_result = _trim_result_json_to_budget(raw_result)
    raw_status = str(safe_result.get("status") or "failed")
    exit_code_raw = safe_result.get("exit_code", -1)
    exit_code = int(exit_code_raw) if isinstance(exit_code_raw, int) and not isinstance(exit_code_raw, bool) else -1
    error_code = str(safe_result["error_code"]) if safe_result.get("error_code") else None
    stderr_msg = str(safe_result.get("stderr") or "").strip()[:1000] or None

    if raw_status == "completed":
        return {
            "idempotency_key": idempotency_key,
            "fencing_token": fencing_token,
            "status": "completed",
            "exit_code": exit_code,
            "result_json": safe_result,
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
        "result_json": safe_result,
        "error_code": error_code or f"DOCKER_{raw_status.upper()}",
        "error_message": stderr_msg,
        "retryable": retryable,
    }
