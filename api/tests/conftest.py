"""Shared fixtures: the API bound to the test database, or to an address where nothing listens."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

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
