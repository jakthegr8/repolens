"""GET /health reports whether the database answers (spec: service-health)."""

import time
from importlib.metadata import version

from fastapi.testclient import TestClient

VERSION = version("repolens")


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok", "version": VERSION}


def test_health_db_unavailable(client_without_db: TestClient) -> None:
    started = time.monotonic()
    response = client_without_db.get("/health")
    elapsed = time.monotonic() - started

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "db": "unavailable", "version": VERSION}
    assert elapsed < 5, "the check must give up after its 0.5 s timeout, not wait for the pool's 30 s default"
