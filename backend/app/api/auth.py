import hmac
import secrets
from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Cookie, Depends, Response
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import (
    OAUTH_STATE_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    WS_TICKET_MAX_AGE_SECONDS,
    cookie_kwargs,
    delete_cookie_kwargs,
    encrypt_token,
    get_current_session,
    sign_payload,
    verify_payload,
)
from app.db.pool import get_pool

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/login")
async def github_login() -> RedirectResponse:
    state = secrets.token_urlsafe(32)
    signed_state = sign_payload({"state": state})
    params = urlencode(
        {
            "client_id": settings.github_client_id,
            "redirect_uri": settings.github_oauth_redirect_uri,
            "scope": "repo read:user",
            "state": state,
        }
    )
    response = RedirectResponse(url=f"https://github.com/login/oauth/authorize?{params}", status_code=302)
    response.set_cookie(key=OAUTH_STATE_COOKIE_NAME, value=signed_state, **cookie_kwargs(600))
    return response


@router.get("/callback")
async def github_callback(
    code: str | None = None,
    state: str | None = None,
    saved_state: str | None = Cookie(default=None, alias=OAUTH_STATE_COOKIE_NAME),
) -> RedirectResponse:
    login_base = f"{settings.frontend_origin}/login"
    if not code or not state or not saved_state:
        return RedirectResponse(url=f"{login_base}?error=oauth_failed", status_code=302)

    try:
        expected = verify_payload(saved_state, max_age=600).get("state")
    except AppError:
        return RedirectResponse(url=f"{login_base}?error=state_mismatch", status_code=302)

    if not isinstance(expected, str) or not expected or not hmac.compare_digest(state, expected):
        return RedirectResponse(url=f"{login_base}?error=state_mismatch", status_code=302)

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token_resp = await client.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={
                    "client_id": settings.github_client_id,
                    "client_secret": settings.github_client_secret,
                    "code": code,
                    "redirect_uri": settings.github_oauth_redirect_uri,
                },
            )
            if token_resp.status_code != 200:
                return RedirectResponse(url=f"{login_base}?error=oauth_failed", status_code=302)
            token_json = token_resp.json()
            access_token = token_json.get("access_token") if isinstance(token_json, dict) else None
            if not access_token:
                return RedirectResponse(url=f"{login_base}?error=oauth_failed", status_code=302)

            user_resp = await client.get(
                "https://api.github.com/user",
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"},
            )
            if user_resp.status_code != 200:
                return RedirectResponse(url=f"{login_base}?error=oauth_failed", status_code=302)
            gh_user = user_resp.json()
            gh_id = int(gh_user["id"])
            if not gh_user.get("login"):
                return RedirectResponse(url=f"{login_base}?error=oauth_failed", status_code=302)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return RedirectResponse(url=f"{login_base}?error=oauth_failed", status_code=302)
    if gh_id != settings.allowed_github_user_id:
        resp = RedirectResponse(url=f"{login_base}?error=forbidden", status_code=302)
        resp.delete_cookie(OAUTH_STATE_COOKIE_NAME, **delete_cookie_kwargs())
        return resp

    encrypted = encrypt_token(access_token)
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute(
            """
            INSERT INTO users (github_user_id, github_login, avatar_url, encrypted_github_token)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (github_user_id) DO UPDATE SET
                github_login = EXCLUDED.github_login,
                avatar_url = EXCLUDED.avatar_url,
                encrypted_github_token = EXCLUDED.encrypted_github_token,
                updated_at = NOW()
            RETURNING id;
            """,
            (gh_id, gh_user["login"], gh_user.get("avatar_url"), encrypted),
        )
        user_row = await cur.fetchone()
        await conn.commit()
    if user_row is None:
        raise RuntimeError("Failed to upsert user record.")

    session_token = sign_payload(
        {
            "user_id": str(user_row[0]),
            "github_user_id": gh_id,
            "github_login": gh_user["login"],
            "avatar_url": gh_user.get("avatar_url"),
        }
    )
    redirect = RedirectResponse(url=f"{settings.frontend_origin}/", status_code=302)
    redirect.delete_cookie(OAUTH_STATE_COOKIE_NAME, **delete_cookie_kwargs())
    redirect.set_cookie(key=SESSION_COOKIE_NAME, value=session_token, **cookie_kwargs(SESSION_MAX_AGE_SECONDS))
    return redirect


@router.get("/me")
async def auth_me(session: Annotated[dict, Depends(get_current_session)]) -> dict:
    return {
        "id": session["user_id"],
        "github_login": session["github_login"],
        "avatar_url": session.get("avatar_url"),
    }


@router.post("/ws-ticket")
async def create_ws_ticket(session: Annotated[dict, Depends(get_current_session)]) -> dict:
    """Issue a short-lived signed ticket for cross-origin WebSocket (/ws/ui) authentication."""
    ticket = sign_payload(
        {
            "purpose": "ws_ui",
            "user_id": session["user_id"],
            "github_user_id": session["github_user_id"],
            "github_login": session["github_login"],
        }
    )
    return {"ticket": ticket, "expires_in": WS_TICKET_MAX_AGE_SECONDS}


@router.post("/logout", status_code=204)
async def auth_logout() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE_NAME, **delete_cookie_kwargs())
    return response
