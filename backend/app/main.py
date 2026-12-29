import ipaddress
import re
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.repos import router as repos_router
from app.api.runner import router as runner_router
from app.api.runs import reconcile_orphaned_runs
from app.api.runs import router as runs_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging_config import configure_logging
from app.core.rate_limit import api_rate_limiter
from app.core.tracing import configure_langsmith_tracing
from app.db.pool import check_db_health, close_pool, init_pool

logger = configure_logging()

_STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_RATE_LIMIT_RULES: dict[tuple[str, str], tuple[int, float]] = {
    ("GET", "/api/auth/login"): (20, 60.0),
    ("GET", "/api/auth/callback"): (20, 60.0),
    ("POST", "/api/auth/logout"): (30, 60.0),
    ("POST", "/api/runs"): (20, 60.0),
}
_PATTERN_RATE_LIMIT_RULES: tuple[tuple[str, re.Pattern[str], str, int, float], ...] = (
    ("POST", re.compile(r"^/api/repos/[^/]+/index$"), "POST:/api/repos/{repo_id}/index", 10, 60.0),
    ("POST", re.compile(r"^/api/runs/[^/]+/approval$"), "POST:/api/runs/{run_id}/approval", 20, 60.0),
)


def _match_rate_limit_rule(method: str, path: str) -> tuple[str, int, float] | None:
    exact = _RATE_LIMIT_RULES.get((method, path))
    if exact is not None:
        return f"{method}:{path}", exact[0], exact[1]
    for rule_method, pattern, bucket, limit, window_seconds in _PATTERN_RATE_LIMIT_RULES:
        if method == rule_method and pattern.match(path):
            return bucket, limit, window_seconds
    return None


def _extract_client_ip(request: Request) -> str:
    """Resolve client IP from trusted proxy headers using rightmost trusted hop selection.

    Behind an appending reverse proxy (e.g. Render, nginx, ALB), callers can spoof leftmost
    `X-Forwarded-For` values. Selecting the hop `trusted_proxy_hops` from the right prevents
    rate-limit bucket rotation.
    """
    if settings.trust_proxy_headers or settings.app_env.lower() == "production":
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            parts = [part.strip() for part in forwarded_for.split(",") if part.strip()]
            if parts:
                raw_hops = getattr(settings, "trusted_proxy_hops", 1)
                hops = raw_hops if isinstance(raw_hops, int) and raw_hops >= 1 else 1
                idx = max(0, len(parts) - hops)
                candidate = parts[idx]
                try:
                    return str(ipaddress.ip_address(candidate))
                except ValueError:
                    pass
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            candidate = real_ip.strip()
            try:
                return str(ipaddress.ip_address(candidate))
            except ValueError:
                pass
    return request.client.host if request.client is not None else "unknown"


def _normalize_origin(raw: str | None) -> tuple[str, str, int] | None:
    if not raw or not isinstance(raw, str):
        return None
    parsed = urlparse(raw.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    port = parsed.port if parsed.port is not None else (443 if parsed.scheme == "https" else 80)
    return (parsed.scheme.lower(), parsed.hostname.lower(), port)


def _is_trusted_http_origin(request: Request) -> bool:
    """Validate Origin (or Referer fallback) when sent on browser requests."""
    expected = _normalize_origin(settings.frontend_origin)
    if expected is None:
        return False

    origin_header = request.headers.get("origin")
    if origin_header is not None:
        actual = _normalize_origin(origin_header)
        return actual is not None and actual == expected

    referer_header = request.headers.get("referer")
    if referer_header is not None:
        actual = _normalize_origin(referer_header)
        return actual is not None and actual == expected

    # Non-browser clients (curl, CLI, server-to-server, TestClient) omit Origin/Referer.
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    tracing_active = configure_langsmith_tracing()
    logger.info("LangSmith tracing active=%s project=%s", tracing_active, settings.langsmith_project)
    await init_pool()
    try:
        swept = await reconcile_orphaned_runs()
        if swept:
            logger.warning("Reconciled %s orphaned run(s) left in 'running' state", swept)
    except Exception:
        logger.exception("Failed to reconcile orphaned runs during startup")
    logger.info("DevPilot backend starting env=%s", settings.app_env)
    yield
    await close_pool()
    logger.info("DevPilot backend shutting down")


app = FastAPI(title="DevPilot AI API", version="0.1.0", lifespan=lifespan)
register_exception_handlers(app)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    path = request.url.path
    method = request.method.upper()

    # Defense-in-depth CSRF origin check on cookie-authenticated state-changing HTTP routes.
    if (
        method in _STATE_CHANGING_METHODS
        and path.startswith("/api/")
        and not path.startswith("/api/runner/")
        and not _is_trusted_http_origin(request)
    ):
        return JSONResponse(
            status_code=403,
            content={
                "error": {
                    "code": "CSRF_ORIGIN_MISMATCH",
                    "message": "Cross-origin state-changing request rejected.",
                }
            },
        )

    matched_rule = _match_rate_limit_rule(method, path)
    if matched_rule is not None:
        bucket, limit, window_seconds = matched_rule
        client_ip = _extract_client_ip(request)
        allowed, retry_after = api_rate_limiter.check(
            bucket=bucket,
            client_ip=client_ip,
            limit=limit,
            window_seconds=window_seconds,
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests. Please retry shortly.",
                    }
                },
            )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.app_env.lower() == "production":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    """Lightweight liveness check that avoids waking or querying Neon on every ping."""
    return {"status": "ok", "env": settings.app_env}


@app.get("/health/ready")
async def health_ready() -> JSONResponse:
    """Readiness check that verifies active Neon PostgreSQL connectivity."""
    try:
        await check_db_health()
        return JSONResponse(
            status_code=200,
            content={"status": "ok", "db": "connected", "env": settings.app_env},
        )
    except Exception:
        logger.warning("Readiness check failed", exc_info=True)
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "db": "error", "env": settings.app_env},
        )


app.include_router(auth_router)
app.include_router(repos_router)
app.include_router(runner_router)
app.include_router(runs_router)
