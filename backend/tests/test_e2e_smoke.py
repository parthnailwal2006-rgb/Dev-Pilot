"""End-to-end API smoke tests (no external GitHub/Neon/LLM network calls)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.e2e
def test_health_liveness_is_ok() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json().get("status") == "ok"


@pytest.mark.e2e
def test_unauthenticated_protected_route_returns_401() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/api/repos")
    assert resp.status_code == 401
    body = resp.json()
    assert "error" in body
    assert body["error"]["code"]


@pytest.mark.e2e
def test_cross_origin_state_change_rejected_with_csrf_error() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.post(
        "/api/runs",
        json={"repo_id": "00000000-0000-0000-0000-000000000001", "user_request": "check"},
        headers={"Origin": "https://evil.example"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "CSRF_ORIGIN_MISMATCH"


@pytest.mark.e2e
def test_security_headers_attached_to_responses() -> None:
    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/health")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
