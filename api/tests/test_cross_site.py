"""Other websites cannot drive the API: a rebound host name is refused, and so is JSON sent as something
else, which is how a cross-site form or a no-preflight fetch would arrive (spec: local-stack)."""

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.main import create_app

MakeApi = Callable[..., TestClient]


def test_untrusted_host_refused(database_url: str) -> None:
    with TestClient(
        create_app(Settings(database_url=database_url)), base_url="http://attacker.example:8000"
    ) as api:
        response = api.get("/health")

    assert response.status_code == 400


def test_allowed_hosts_come_from_settings(database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REPOLENS_ALLOWED_HOSTS", "repolens.internal, localhost")
    settings = Settings(database_url=database_url)

    assert settings.allowed_hosts == ["repolens.internal", "localhost"]
    with TestClient(create_app(settings), base_url="http://repolens.internal") as api:
        assert api.get("/health").status_code == 200


@pytest.mark.parametrize("content_type", ["text/plain", None])
def test_non_json_posts_refused(
    make_api: MakeApi, database_url: str, sources: Path, fake_embedder: Embedder, content_type: str | None
) -> None:
    api = make_api(Settings(database_url=database_url, sources_root=sources), embedder=fake_embedder)
    headers = {"content-type": content_type} if content_type else {}

    ingest = api.post("/repos", content=b'{"source": "tiny-shop"}', headers=headers)
    ask = api.post("/ask", content=b'{"question": "How are passwords hashed?"}', headers=headers)

    assert ingest.status_code == 422
    assert ask.status_code == 422
    assert api.get("/repos/current").status_code == 404  # no ingest started
