import asyncio
import logging
import secrets

import psycopg
import psycopg_pool
from psycopg_pool import AsyncConnectionPool

from app.core.config import settings

logger = logging.getLogger("devpilot.db")

_pool: AsyncConnectionPool | None = None
_pool_lock = asyncio.Lock()

MAX_OPEN_ATTEMPTS = 3
DEFAULT_ATTEMPT_TIMEOUT = 10.0
TOTAL_STARTUP_BUDGET = 25.0

TRANSIENT_DB_ERRORS = (
    psycopg.OperationalError,
    psycopg_pool.PoolTimeout,
    OSError,
    TimeoutError,
)


async def _safe_close(pool: AsyncConnectionPool) -> None:
    """Close a partially opened pool without masking the original error."""
    try:
        await pool.close()
    except Exception:
        logger.debug("Ignoring error while closing failed DB pool", exc_info=True)


async def init_pool() -> AsyncConnectionPool:
    """Initialize and open the shared Neon AsyncConnectionPool safely."""
    global _pool
    if _pool is not None:
        return _pool

    async with _pool_lock:
        if _pool is not None:
            return _pool

        pool = AsyncConnectionPool(
            conninfo=settings.database_url,
            min_size=settings.db_pool_min_size,
            max_size=settings.db_pool_max_size,
            timeout=DEFAULT_ATTEMPT_TIMEOUT,
            open=False,
            kwargs={"autocommit": True, "prepare_threshold": 0},
        )

        loop = asyncio.get_running_loop()
        deadline = loop.time() + TOTAL_STARTUP_BUDGET
        last_exc: Exception | None = None

        for attempt in range(MAX_OPEN_ATTEMPTS):
            remaining = deadline - loop.time()
            if remaining <= 0:
                break

            attempt_timeout = min(DEFAULT_ATTEMPT_TIMEOUT, remaining)
            try:
                await pool.open(wait=True, timeout=attempt_timeout)
                _pool = pool
                logger.info("Neon PostgreSQL connection pool opened")
                return pool
            except TRANSIENT_DB_ERRORS as exc:
                last_exc = exc
                logger.warning(
                    "DB pool open attempt %s/%s failed: %s",
                    attempt + 1,
                    MAX_OPEN_ATTEMPTS,
                    type(exc).__name__,
                )
                if attempt < MAX_OPEN_ATTEMPTS - 1:
                    jitter = secrets.randbelow(500) / 1000.0
                    delay = min((2**attempt) + jitter, max(0.0, deadline - loop.time()))
                    if delay > 0:
                        await asyncio.sleep(delay)
            except Exception:
                await _safe_close(pool)
                raise

        await _safe_close(pool)
        raise RuntimeError("Failed to connect to Neon PostgreSQL") from last_exc


def get_pool() -> AsyncConnectionPool:
    """Return the initialized connection pool or raise if uninitialized."""
    if _pool is None:
        raise RuntimeError("Database pool has not been initialized.")
    return _pool


async def check_db_health() -> bool:
    """Run a lightweight readiness query against the database pool."""
    async with get_pool().connection() as conn, conn.cursor() as cur:
        await cur.execute("SELECT 1")
        await cur.fetchone()
    return True


async def close_pool() -> None:
    """Close the shared connection pool if it is open."""
    global _pool
    async with _pool_lock:
        if _pool is not None:
            pool = _pool
            _pool = None
            await pool.close()
            logger.info("Neon PostgreSQL connection pool closed")
