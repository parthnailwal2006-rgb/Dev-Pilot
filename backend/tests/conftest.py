"""Shared pytest fixtures and test environment isolation for backend tests."""

from __future__ import annotations

import os

import pytest
from cryptography.fernet import Fernet

# Ensure deterministic, isolated test defaults before any app module imports `settings`.
# Never rely on a developer's real `.env` (Neon, GitHub OAuth, LLM keys) during unit tests.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/devpilot_test")
os.environ.setdefault("SESSION_SECRET", "test-session-secret-not-for-production-0000")
os.environ.setdefault("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
os.environ.setdefault("GITHUB_CLIENT_ID", "test-github-client-id")
os.environ.setdefault("GITHUB_CLIENT_SECRET", "test-github-client-secret")
os.environ.setdefault("ALLOWED_GITHUB_USER_ID", "123456")
os.environ.setdefault("RUNNER_AUTH_TOKEN", "test-runner-auth-token-not-for-production-00")
os.environ.setdefault("LANGSMITH_TRACING", "false")


@pytest.fixture(autouse=True)
def _reset_gateway_client_cache() -> None:
    """Prevent cached LLM clients from leaking across unit tests."""
    from app.gateway.gateway import clear_client_cache

    clear_client_cache()
