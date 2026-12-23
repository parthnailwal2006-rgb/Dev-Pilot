import asyncio
import sys
from pathlib import Path

import psycopg

from app.core.config import settings


async def run_migrations() -> None:
    """Apply idempotent SQL schema migrations separately from worker startup."""
    sql_path = Path(__file__).parent / "migrations" / "001_init.sql"
    sql = sql_path.read_text(encoding="utf-8")
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        autocommit=True,
    ) as conn, conn.cursor() as cur:
        await cur.execute(sql)
    print("Migrations applied successfully.")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(run_migrations(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(run_migrations())
