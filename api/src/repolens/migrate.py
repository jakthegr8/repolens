"""Ordered SQL migrations. Run with `python -m repolens.migrate` before the API serves.

Each file in `migrations/` runs once, in name order, in its own transaction. An advisory lock serialises
concurrent runs (two replicas starting together), and `schema_migrations` records what has been applied.
"""

import logging
import sys
from importlib.resources import files

import psycopg

from repolens.config import Settings
from repolens.telemetry import configure_logging

logger = logging.getLogger(__name__)

# Any constant shared by every runner works; this one spells "repolens" in ASCII hex.
ADVISORY_LOCK_ID = 0x7265706F6C656E73


def migrate(database_url: str) -> list[str]:
    """Apply pending migrations; return the names applied by this call."""
    folder = files("repolens").joinpath("migrations")
    migrations = sorted(
        (entry for entry in folder.iterdir() if entry.name.endswith(".sql")), key=lambda entry: entry.name
    )
    applied_now: list[str] = []
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_ID,))
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
            )
            done = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}
            for migration in migrations:
                if migration.name in done:
                    continue
                with conn.transaction():
                    conn.execute(migration.read_text())
                    conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (migration.name,))
                applied_now.append(migration.name)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_ID,))
    return applied_now


def main() -> int:
    settings = Settings()
    configure_logging(settings.log_level)
    applied = migrate(settings.database_url)
    logger.info("migrations applied", extra={"fields": {"applied": applied}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
