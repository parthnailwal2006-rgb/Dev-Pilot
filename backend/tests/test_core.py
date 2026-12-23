import json
import logging

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.logging_config import (
    JsonFormatter,
    SecretMaskingFilter,
    configure_logging,
    mask_secrets,
)
from app.main import app


def _base_env_kwargs() -> dict:
    return {
        "app_env": "development",
        "database_url": "postgresql://user:pass@localhost:5432/devpilot",
        "session_secret": "dev-secret",
        "token_encryption_key": Fernet.generate_key().decode("utf-8"),
        "github_client_id": "client-id",
        "github_client_secret": "client-secret",
        "allowed_github_user_id": 12345,
        "runner_auth_token": "dev-runner-token",
    }


def test_health_endpoint():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_config_rejects_bad_database_scheme():
    kwargs = _base_env_kwargs()
    kwargs["database_url"] = "mysql://user:pass@localhost/db"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **kwargs)


def test_config_rejects_bad_fernet_key():
    kwargs = _base_env_kwargs()
    kwargs["token_encryption_key"] = "not-a-valid-fernet-key"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **kwargs)


def test_config_enforces_production_secret_lengths():
    kwargs = _base_env_kwargs()
    kwargs["app_env"] = "production"
    kwargs["session_secret"] = "too-short"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **kwargs)


def test_mask_secrets_redacts_bearer_and_provider_tokens():
    sample = 'Authorization: Bearer abc123secret ghp_supersecret123456 token="xyz987"'
    masked = mask_secrets(sample)
    assert "abc123secret" not in masked
    assert "ghp_supersecret123456" not in masked
    assert "xyz987" not in masked


def test_secret_masking_filter_is_fail_closed():
    class BrokenRecord(logging.LogRecord):
        def getMessage(self) -> str:
            raise ValueError("boom secret=my_secret_value")

    record = BrokenRecord("test", logging.ERROR, __file__, 1, "raw secret=my_secret_value", (), None)
    assert SecretMaskingFilter().filter(record) is True
    assert "my_secret_value" not in str(record.msg)
    assert "LOG_MASKING_ERROR" in str(record.msg)


def test_json_formatter_escapes_and_masks_exceptions():
    formatter = JsonFormatter()
    try:
        raise RuntimeError('Failed with "quote" and Authorization: Bearer supersecret999')
    except RuntimeError:
        import sys
        record = logging.LogRecord(
            "test", logging.ERROR, __file__, 1, 'hello\n"world"', (), sys.exc_info()
        )
    formatted = formatter.format(record)
    parsed = json.loads(formatted)
    assert parsed["msg"] == 'hello\n"world"'
    assert "supersecret999" not in parsed["exc"]


def test_configure_logging_attaches_filter_to_existing_handlers():
    root = logging.getLogger()
    existing_handler = logging.StreamHandler()
    root.addHandler(existing_handler)
    try:
        configure_logging()
        assert any(isinstance(f, SecretMaskingFilter) for f in existing_handler.filters)
    finally:
        root.removeHandler(existing_handler)
