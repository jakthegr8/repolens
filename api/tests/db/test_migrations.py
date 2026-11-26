"""Ordered SQL migrations: applied once, in order, safely under concurrency (design: m1-ingest 11)."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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

    assert applied == ["0001_index.sql", "0002_answers.sql"]
    assert set(TABLES) <= existing_tables(fresh_database_url)


def test_rerun_changes_nothing(fresh_database_url: str) -> None:
    migrate(fresh_database_url)

    assert migrate(fresh_database_url) == []
    with psycopg.connect(fresh_database_url) as conn:
        assert conn.execute("SELECT count(*) FROM schema_migrations").fetchone() == (2,)


def test_concurrent_runs_do_not_collide(fresh_database_url: str) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(migrate, [fresh_database_url, fresh_database_url]))

    assert sorted(results, key=len) == [[], ["0001_index.sql", "0002_answers.sql"]]


def test_failed_migration_rolls_back_and_is_not_recorded(fresh_database_url: str, tmp_path: Path) -> None:
    (tmp_path / "0001_ok.sql").write_text("CREATE TABLE kept (id int);")
    (tmp_path / "0002_broken.sql").write_text(
        "CREATE TABLE half_done (id int);\nSELECT * FROM missing_table;"
    )

    with pytest.raises(psycopg.errors.UndefinedTable):
        migrate(fresh_database_url, folder=tmp_path)

    assert {"kept", "schema_migrations"} <= existing_tables(fresh_database_url)
    assert "half_done" not in existing_tables(fresh_database_url)
    with psycopg.connect(fresh_database_url) as conn:
        assert [row[0] for row in conn.execute("SELECT name FROM schema_migrations")] == ["0001_ok.sql"]


def test_database_allows_one_ready_index(fresh_database_url: str) -> None:
    migrate(fresh_database_url)
    insert = (
        "INSERT INTO repos (source, provider, status, embedder, chunker_version) "
        "VALUES ('fixture', 'local', 'ready', 'fake', 'test')"
    )
    with psycopg.connect(fresh_database_url, autocommit=True) as conn:
        conn.execute(insert)
        with pytest.raises(psycopg.errors.UniqueViolation):
            conn.execute(insert)


def test_database_allows_one_ingest_at_a_time(fresh_database_url: str) -> None:
    migrate(fresh_database_url)
    insert = (
        "INSERT INTO repos (source, provider, status, embedder, chunker_version) "
        "VALUES ('fixture', 'local', 'indexing', 'fake', 'test')"
    )
    with psycopg.connect(fresh_database_url, autocommit=True) as conn:
        conn.execute(insert)
        with pytest.raises(psycopg.errors.UniqueViolation):
            conn.execute(insert)
