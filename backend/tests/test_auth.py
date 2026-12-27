from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import OAUTH_STATE_COOKIE_NAME, SESSION_COOKIE_NAME, sign_payload
from app.main import app


def test_login_redirects_and_sets_state_cookie():
    client = TestClient(app)
    resp = client.get("/api/auth/login", follow_redirects=False)
    assert resp.status_code == 302
    assert "github.com/login/oauth/authorize" in resp.headers["location"]
    assert OAUTH_STATE_COOKIE_NAME in resp.cookies


def test_callback_state_mismatch():
    client = TestClient(app)
    signed_state = sign_payload({"state": "expected-state"})
    client.cookies.set(OAUTH_STATE_COOKIE_NAME, signed_state)
    resp = client.get("/api/auth/callback?code=abc&state=wrong-state", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"].endswith("/login?error=state_mismatch")


def test_callback_forbidden_non_allowlisted_user():
    client = TestClient(app)
    state = "valid-state-token"
    client.cookies.set(OAUTH_STATE_COOKIE_NAME, sign_payload({"state": state}))

    token_resp = MagicMock()
    token_resp.status_code = 200
    token_resp.json.return_value = {"access_token": "gho_testtoken123456"}
    user_resp = MagicMock()
    user_resp.status_code = 200
    user_resp.json.return_value = {
        "id": settings.allowed_github_user_id + 1,
        "login": "intruder",
        "avatar_url": None,
    }

    mock_client = AsyncMock()
    mock_client.post.return_value = token_resp
    mock_client.get.return_value = user_resp
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    with patch("app.api.auth.httpx.AsyncClient", return_value=mock_client):
        resp = client.get(f"/api/auth/callback?code=abc&state={state}", follow_redirects=False)

    assert resp.status_code == 302
    assert resp.headers["location"].endswith("/login?error=forbidden")


def test_callback_allowlisted_user_success():
    client = TestClient(app)
    state = "valid-state-token"
    client.cookies.set(OAUTH_STATE_COOKIE_NAME, sign_payload({"state": state}))

    token_resp = MagicMock()
    token_resp.status_code = 200
    token_resp.json.return_value = {"access_token": "gho_testtoken123456"}
    user_resp = MagicMock()
    user_resp.status_code = 200
    user_resp.json.return_value = {
        "id": settings.allowed_github_user_id,
        "login": "owner-dev",
        "avatar_url": "https://avatars.githubusercontent.com/u/1",
    }

    mock_client = AsyncMock()
    mock_client.post.return_value = token_resp
    mock_client.get.return_value = user_resp
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = None

    mock_cursor = AsyncMock()
    mock_cursor.fetchone.return_value = ("00000000-0000-0000-0000-000000000001",)
    mock_conn = AsyncMock()
    mock_conn.cursor = MagicMock(
        return_value=AsyncMock(__aenter__=AsyncMock(return_value=mock_cursor), __aexit__=AsyncMock(return_value=None))
    )

    @asynccontextmanager
    async def fake_connection():
        yield mock_conn

    mock_pool = MagicMock()
    mock_pool.connection = fake_connection

    with patch("app.api.auth.httpx.AsyncClient", return_value=mock_client), patch(
        "app.api.auth.get_pool", return_value=mock_pool
    ):
        resp = client.get(f"/api/auth/callback?code=abc&state={state}", follow_redirects=False)

    assert resp.status_code == 302
    assert resp.headers["location"] == f"{settings.frontend_origin}/"
    assert SESSION_COOKIE_NAME in resp.cookies


def test_me_unauthenticated_and_authenticated_and_logout():
    client = TestClient(app)
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401
    assert unauth.json()["error"]["code"] == "UNAUTHENTICATED"

    session_cookie = sign_payload(
        {
            "user_id": "00000000-0000-0000-0000-000000000001",
            "github_user_id": settings.allowed_github_user_id,
            "github_login": "owner-dev",
            "avatar_url": None,
        }
    )
    client.cookies.set(SESSION_COOKIE_NAME, session_cookie)
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["github_login"] == "owner-dev"

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204
