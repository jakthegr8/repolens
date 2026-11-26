"""GET /health reports whether the database answers (spec: service-health)."""

import os
import time
from collections.abc import Callable
from importlib.metadata import version

from fastapi.testclient import TestClient
from pydantic import SecretStr

from repolens.config import Settings
from repolens.llm import Claude

VERSION = version("repolens")
TEST_DATABASE_URL = os.environ.get(
    "REPOLENS_TEST_DATABASE_URL", "postgresql://repolens:repolens@127.0.0.1:5433/repolens"
)


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok", "answers": "no_key", "version": VERSION}


def test_health_db_unavailable(client_without_db: TestClient) -> None:
    started = time.monotonic()
    response = client_without_db.get("/health")
    elapsed = time.monotonic() - started

    assert response.status_code == 503
    assert response.json() == {
        "status": "degraded",
        "db": "unavailable",
        "answers": "no_key",
        "version": VERSION,
    }
    assert elapsed < 5, "the check must give up after its 0.5 s timeout, not wait for the pool's 30 s default"


def test_health_reports_no_key(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["answers"] == "no_key"


def test_health_reports_answers_enabled(make_api: Callable[..., TestClient]) -> None:
    built: list[str] = []
    settings = Settings(database_url=TEST_DATABASE_URL).model_copy(
        update={"anthropic_api_key": SecretStr("test-key")}
    )

    def factory(api_key: str, tracer_provider: object) -> Claude:
        built.append(api_key)
        raise AssertionError("health must not build a model client")

    response = make_api(settings, claude_factory=factory).get("/health")

    assert response.json()["answers"] == "enabled"
    assert built == []  # a set key is not tested with a call
