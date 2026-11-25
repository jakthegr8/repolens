"""Ordered SQL migrations: applied once, in order, safely under concurrency (design: m1-ingest 11)."""

from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from repolens.migrate import migrate

TABLES = ("repos", "files", "skipped_files", "chunks", "schema_migrations")


def existing_tables(database_url: str) -> set[str]:
    with psycopg.connect(database_url) as conn:
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    return {row[0] for row in rows}


def test_migrations_apply_to_an_empty_database(fresh_database_url: str) -> None:
    applied = migrate(fresh_database_url)

    assert applied == ["0001_index.sql"]
    assert set(TABLES) <= existing_tables(fresh_database_url)


def test_rerun_changes_nothing(fresh_database_url: str) -> None:
    migrate(fresh_database_url)

    assert migrate(fresh_database_url) == []
    with psycopg.connect(fresh_database_url) as conn:
        assert conn.execute("SELECT count(*) FROM schema_migrations").fetchone() == (1,)


def test_concurrent_runs_do_not_collide(fresh_database_url: str) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(migrate, [fresh_database_url, fresh_database_url]))

    assert sorted(results, key=len) == [[], ["0001_index.sql"]]


def test_database_allows_one_ingest_at_a_time(fresh_database_url: str) -> None:
    migrate(fresh_database_url)
    insert = (
        "INSERT INTO repos (source, provider, status, embedder, dim, chunker_version) "
        "VALUES ('fixture', 'local', 'indexing', 'fake', 8, 'test')"
    )
    with psycopg.connect(fresh_database_url, autocommit=True) as conn:
        conn.execute(insert)
        with pytest.raises(psycopg.errors.UniqueViolation):
            conn.execute(insert)
