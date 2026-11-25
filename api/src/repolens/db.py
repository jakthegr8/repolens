"""The Postgres connection pool and the database health check."""

import asyncio
import logging

import psycopg
from psycopg_pool import AsyncConnectionPool

from repolens.config import Settings

logger = logging.getLogger(__name__)


def create_pool(settings: Settings) -> AsyncConnectionPool:
    # Opened later with wait=False, so the API starts and reports degraded health while Postgres is down.
    return AsyncConnectionPool(
        settings.database_url,
        min_size=1,
        max_size=5,
        open=False,
        check=AsyncConnectionPool.check_connection,
    )


async def database_ok(pool: AsyncConnectionPool, timeout_s: float) -> bool:
    try:
        async with asyncio.timeout(timeout_s), pool.connection() as conn:
            await conn.execute("SELECT 1")
    except (TimeoutError, psycopg.Error) as exc:
        logger.warning("database check failed", extra={"fields": {"error": type(exc).__name__}})
        return False
    return True
