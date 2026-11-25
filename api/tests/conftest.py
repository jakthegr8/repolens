"""Shared fixtures: the API bound to the test database or to an address where nothing listens, and
throwaway databases for tests that need a schema of their own."""

import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from repolens.config import Settings
from repolens.main import create_app

TEST_DATABASE_URL = os.environ.get(
    "REPOLENS_TEST_DATABASE_URL", "postgresql://repolens:repolens@127.0.0.1:5433/repolens"
)
# Nothing listens on port 1, so every connection attempt is refused at once.
UNREACHABLE_DATABASE_URL = "postgresql://repolens:repolens@127.0.0.1:1/repolens"


def _client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from _client(Settings(database_url=TEST_DATABASE_URL))


@pytest.fixture
def client_without_db() -> Iterator[TestClient]:
    yield from _client(Settings(database_url=UNREACHABLE_DATABASE_URL, db_check_timeout_s=0.5))


@pytest.fixture
def fresh_database_url() -> Iterator[str]:
    """An empty database of its own on the test server, dropped afterwards."""
    name = f"repolens_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    yield make_conninfo(TEST_DATABASE_URL, dbname=name)
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
