import hmac

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Cookie
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from starlette.requests import HTTPConnection

from app.core.config import settings
from app.core.errors import AppError

SESSION_COOKIE_NAME = "devpilot_session"
OAUTH_STATE_COOKIE_NAME = "devpilot_oauth_state"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 24 * 7  # 7 days
WS_TICKET_MAX_AGE_SECONDS = 60

_serializer = URLSafeTimedSerializer(settings.session_secret, salt="devpilot-auth")
_fernet = Fernet(settings.token_encryption_key.encode("utf-8"))


def encrypt_token(plain_token: str) -> str:
    return _fernet.encrypt(plain_token.encode("utf-8")).decode("utf-8")


def decrypt_token(cipher_token: str) -> str:
    try:
        return _fernet.decrypt(cipher_token.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise AppError("INVALID_ENCRYPTED_TOKEN", "Stored GitHub token could not be decrypted.", 500) from exc


def sign_payload(payload: dict) -> str:
    return _serializer.dumps(payload)


def verify_payload(token: str, max_age: int = SESSION_MAX_AGE_SECONDS) -> dict:
    try:
        return _serializer.loads(token, max_age=max_age)
    except SignatureExpired as exc:
        raise AppError("SESSION_EXPIRED", "Your session has expired. Please sign in again.", 401) from exc
    except BadSignature as exc:
        raise AppError("SESSION_INVALID", "Invalid session signature.", 401) from exc


def verify_runner_bearer(authorization_header: str | None) -> bool:
    """Constant-time check for the Local Execution Agent bearer token (ADR-002)."""
    if not settings.runner_auth_token or not settings.runner_auth_token.strip():
        return False
    if not authorization_header or not authorization_header.startswith("Bearer "):
        return False
    provided = authorization_header.removeprefix("Bearer ").strip()
    if not provided:
        return False
    return hmac.compare_digest(
        provided.encode("utf-8"),
        settings.runner_auth_token.encode("utf-8"),
    )


def _assert_allowlisted_session(data: object) -> dict:
    if not isinstance(data, dict):
        raise AppError("UNAUTHENTICATED", "Malformed session payload.", 401)
    raw_id = data.get("github_user_id", -1)
    try:
        user_id = int(raw_id)
    except (TypeError, ValueError) as exc:
        raise AppError("UNAUTHENTICATED", "Malformed session payload.", 401) from exc
    if user_id != settings.allowed_github_user_id:
        raise AppError("FORBIDDEN", "Account is not allowlisted.", 403)
    return data


def get_current_session(
    devpilot_session: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
) -> dict:
    if not devpilot_session:
        raise AppError("UNAUTHENTICATED", "Authentication required.", 401)
    data = verify_payload(devpilot_session)
    if data.get("purpose") is not None:
        raise AppError("UNAUTHENTICATED", "Invalid session token purpose.", 401)
    return _assert_allowlisted_session(data)


def cookie_kwargs(max_age: int) -> dict:
    is_prod = settings.app_env.lower() == "production"
    return {
        "httponly": True,
        "secure": is_prod,
        "samesite": "none" if is_prod else "lax",
        "max_age": max_age,
        "path": "/",
    }


def delete_cookie_kwargs() -> dict:
    is_prod = settings.app_env.lower() == "production"
    return {
        "httponly": True,
        "secure": is_prod,
        "samesite": "none" if is_prod else "lax",
        "path": "/",
    }


def extract_session_from_ws(request_or_ws: HTTPConnection) -> dict:
    ticket = request_or_ws.query_params.get("ticket")
    if ticket:
        data = verify_payload(ticket, max_age=WS_TICKET_MAX_AGE_SECONDS)
        if data.get("purpose") != "ws_ui":
            raise AppError("UNAUTHENTICATED", "Invalid WebSocket ticket purpose.", 401)
        return _assert_allowlisted_session(data)
    token = request_or_ws.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise AppError("UNAUTHENTICATED", "Missing session cookie.", 401)
    data = verify_payload(token)
    if data.get("purpose") is not None:
        raise AppError("UNAUTHENTICATED", "Invalid session token purpose.", 401)
    return _assert_allowlisted_session(data)
