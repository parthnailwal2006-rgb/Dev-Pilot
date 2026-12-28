"""Secret-redacted LangSmith tracing utilities (Phase 12, backend only).

Reuses ``mask_secrets`` from ``logging_config`` and adds database URL
credential redaction so tokens, API keys, passwords, and connection strings
are stripped before trace payloads leave the backend.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Callable
from typing import Any, TypeVar

from app.core.config import settings
from app.core.logging_config import mask_secrets

logger = logging.getLogger("devpilot.tracing")

_DB_URL_CREDS_PATTERN = re.compile(
    r"""(?i)\b(postgres(?:ql)?://)([^:/@\s]+):([^@\s]+)@"""
)
_OPENAI_OR_LANGSMITH_PATTERN = re.compile(
    r"""\b(?:sk-[A-Za-z0-9_-]{16,}|lsv2_[A-Za-z0-9_-]{16,})"""
)
_SENSITIVE_KEY_NAMES = frozenset(
    {
        "token",
        "access_token",
        "github_token",
        "api_key",
        "secret",
        "password",
        "authorization",
        "database_url",
        "dsn",
        "cookie",
        "set-cookie",
    }
)

_MAX_RECURSION_DEPTH = 10
_F = TypeVar("_F", bound=Callable[..., Any])


def redact_text(text: str) -> str:
    """Redact credentials, Bearer tokens, provider keys, and DB URL passwords."""
    cleaned = mask_secrets(text)
    cleaned = _DB_URL_CREDS_PATTERN.sub(r"\1\2:[REDACTED]@", cleaned)
    cleaned = _OPENAI_OR_LANGSMITH_PATTERN.sub("[REDACTED]", cleaned)
    return cleaned


def sanitize_trace_payload(value: Any, _depth: int = 0) -> Any:
    """Recursively redact secrets from nested dicts, lists, tuples, and strings."""
    if _depth >= _MAX_RECURSION_DEPTH:
        return "[MAX_DEPTH_TRUNCATED]"
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for k, v in value.items():
            key_str = str(k)
            if key_str.strip().lower() in _SENSITIVE_KEY_NAMES:
                sanitized[key_str] = "[REDACTED]"
            else:
                sanitized[key_str] = sanitize_trace_payload(v, _depth + 1)
        return sanitized
    if isinstance(value, list):
        return [sanitize_trace_payload(item, _depth + 1) for item in value]
    if isinstance(value, tuple):
        return tuple(sanitize_trace_payload(item, _depth + 1) for item in value)
    return value


def configure_langsmith_tracing() -> bool:
    """Configure backend-only LangSmith tracing env vars safely.

    Returns ``True`` if tracing is active, ``False`` if disabled or unconfigured.
    Never raises if the API key is missing while tracing is disabled.
    """
    if not settings.langsmith_tracing:
        os.environ["LANGSMITH_TRACING"] = "false"
        return False

    api_key = (settings.langsmith_api_key or "").strip()
    if not api_key:
        logger.warning("LANGSMITH_TRACING=true but LANGSMITH_API_KEY is empty; disabling tracing.")
        os.environ["LANGSMITH_TRACING"] = "false"
        return False

    project = (settings.langsmith_project or "devpilot-backend").strip() or "devpilot-backend"
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = api_key
    os.environ["LANGSMITH_PROJECT"] = project
    return True


def _sanitize_trace_dict(payload: Any) -> dict[Any, Any]:
    sanitized = sanitize_trace_payload(payload)
    if isinstance(sanitized, dict):
        return sanitized
    return {"output": sanitized}


def traceable_redacted(
    name: str,
    run_type: str = "chain",
) -> Callable[[_F], _F]:
    """Wrap a function with LangSmith tracing and secret redaction when available."""
    try:
        from langsmith import traceable
    except ImportError:

        def _noop(fn: _F) -> _F:
            return fn

        return _noop

    return traceable(  # type: ignore[call-overload,no-any-return]
        name=name,
        run_type=run_type,
        process_inputs=_sanitize_trace_dict,
        process_outputs=_sanitize_trace_dict,
    )
