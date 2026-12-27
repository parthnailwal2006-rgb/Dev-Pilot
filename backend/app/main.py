from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.repos import router as repos_router
from app.api.runner import router as runner_router
from app.api.runs import router as runs_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging_config import configure_logging
from app.db.pool import check_db_health, close_pool, init_pool

logger = configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_pool()
    logger.info("DevPilot backend starting env=%s", settings.app_env)
    yield
    await close_pool()
    logger.info("DevPilot backend shutting down")


app = FastAPI(title="DevPilot AI API", version="0.1.0", lifespan=lifespan)
register_exception_handlers(app)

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
