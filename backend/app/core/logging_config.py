import json
import logging
import re

_KV_SECRET_PATTERN = re.compile(
    r"""(?i)\b(api[_-]?key|token|secret|password|authorization)["']?\s*[:=]\s*(?:"(?:Bearer\s+)?[^"]*"|'(?:Bearer\s+)?[^']*'|["']?(?:Bearer\s+)?[^\s,;\"']+)"""
)
_BEARER_PATTERN = re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]{6,}")
_KNOWN_TOKEN_PATTERN = re.compile(
    r"\b(?:gh[pousr]_[A-Za-z0-9_]{10,}|github_pat_[A-Za-z0-9_]{10,}|gsk_[A-Za-z0-9]{10,}|nvapi-[A-Za-z0-9_-]{10,}|AIza[0-9A-Za-z_-]{20,})"
)
_DB_URL_CREDS_PATTERN = re.compile(r"(postgres(?:ql)?://[^:\s/@]+:)([^@\s]+)(@)")


def mask_secrets(text: str) -> str:
    """Redact credentials, Bearer tokens, DB URL passwords, and known provider token prefixes."""
    masked = _KV_SECRET_PATTERN.sub(r"\1=[REDACTED]", text)
    masked = _BEARER_PATTERN.sub("Bearer [REDACTED]", masked)
    masked = _KNOWN_TOKEN_PATTERN.sub("[REDACTED]", masked)
    masked = _DB_URL_CREDS_PATTERN.sub(r"\1[REDACTED]\3", masked)
    return masked


class SecretMaskingFilter(logging.Filter):
    """Fail-closed filter that redacts secrets from formatted log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            record.msg = mask_secrets(rendered)
            record.args = ()
        except Exception:  # noqa: BLE001 - fail-closed safety net for arbitrary LogRecord formatting errors
            record.msg = "[LOG_MASKING_ERROR: message redacted]"
            record.args = ()
        return True


class JsonFormatter(logging.Formatter):
    """Formats log records as valid single-line JSON with masked exception tracebacks."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, str] = {
            "ts": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "msg": mask_secrets(record.getMessage()),
        }
        if record.exc_info:
            payload["exc"] = mask_secrets(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    root = logging.getLogger()
    root.setLevel(level)

    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        handler.addFilter(SecretMaskingFilter())
        root.addHandler(handler)
    else:
        for existing_handler in root.handlers:
            if not any(isinstance(f, SecretMaskingFilter) for f in existing_handler.filters):
                existing_handler.addFilter(SecretMaskingFilter())

    return logging.getLogger("devpilot")
