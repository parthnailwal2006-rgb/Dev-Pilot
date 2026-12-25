import asyncio
import sys
from pathlib import Path

import psycopg

from app.core.config import settings


async def run_migrations() -> None:
    """Apply all idempotent SQL schema migrations in order, separately from worker startup."""
    migrations_dir = Path(__file__).parent / "migrations"
    sql_files = sorted(migrations_dir.glob("*.sql"))
    async with await psycopg.AsyncConnection.connect(
        settings.database_url,
        autocommit=True,
    ) as conn, conn.cursor() as cur:
        for sql_path in sql_files:
            sql = sql_path.read_text(encoding="utf-8")
            await cur.execute(sql)
    print(f"Applied {len(sql_files)} migration(s) successfully.")


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.run(run_migrations(), loop_factory=asyncio.SelectorEventLoop)
    else:
        asyncio.run(run_migrations())
