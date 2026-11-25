"""Search over the active index: dense, full-text and hybrid, over HTTP and from the command line (spec:
retrieval). The fixture is indexed once, with the real test model, so dense results mean something."""

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from repolens.cli import main
from repolens.config import Settings
from repolens.embeddings import Embedder, FastEmbedEmbedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"

MakeApi = Callable[..., TestClient]


@pytest.fixture(scope="module")
def indexed(
    module_database_url: str, bge: FastEmbedEmbedder, tmp_path_factory: pytest.TempPathFactory
) -> Settings:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    report = pipeline.ingest(settings, "tiny-shop", embedder=bge, scanner=GitleaksScanner())
    assert report.index is not None
    return settings


@pytest.fixture
def api(make_api: MakeApi, indexed: Settings, bge: FastEmbedEmbedder) -> TestClient:
    return make_api(indexed, embedder=bge)


def search(api: TestClient, **body: Any) -> list[dict[str, Any]]:
    response = api.post("/search", json=body)
    assert response.status_code == 200, response.text
    hits: list[dict[str, Any]] = response.json()["hits"]
    return hits


def symbols(hit: dict[str, Any]) -> list[str]:
    return (hit["symbol"] or "").split(", ")


def test_dense_finds_password_hashing(api: TestClient) -> None:
    assert search(api, q="how are passwords stored", mode="dense")[0]["path"] == "app/auth.py"


def test_fts_matches_split_identifiers(api: TestClient) -> None:
    assert "verify_token" in symbols(search(api, q="verify token", mode="fts")[0])


def test_fts_matches_camel_case_identifiers(api: TestClient) -> None:
    # "url" occurs in tiny-shop only inside the camel-case identifier baseUrl, in web/src/api.ts.
    assert {hit["path"] for hit in search(api, q="url", mode="fts")} == {"web/src/api.ts"}


def test_fts_matches_any_word_of_a_question(api: TestClient) -> None:
    hits = search(api, q="How are the passwords hashed before storing them?", mode="fts")

    assert any("hash_password" in symbols(hit) for hit in hits[:3])


def test_fts_stopword_query_is_empty(api: TestClient) -> None:
    assert search(api, q="the of and", mode="fts") == []


def test_hybrid_is_the_default_and_carries_both_ranks(api: TestClient) -> None:
    hits = search(api, q="order total with a discount", k=5)

    assert [hit["rank"] for hit in hits] == list(range(1, len(hits) + 1))
    assert all("dense_rank" in hit and "fts_rank" in hit for hit in hits)
    assert any(hit["dense_rank"] and hit["fts_rank"] for hit in hits)
    assert [hit["score"] for hit in hits] == sorted((hit["score"] for hit in hits), reverse=True)
    assert all(hit["permalink"] is None for hit in hits)  # a local source has no permalink


def test_search_without_index(make_api: MakeApi, database_url: str, fake_embedder: Embedder) -> None:
    api = make_api(Settings(database_url=database_url), embedder=fake_embedder)

    response = api.post("/search", json={"q": "orders"})

    assert response.status_code == 404
    assert response.json()["detail"] == "no repository is indexed"


def test_embedder_mismatch_refused(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> None:
    api = make_api(indexed, embedder=fake_embedder)

    response = api.post("/search", json={"q": "orders"})

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "the index was built with BAAI/bge-small-en-v1.5, but fake is configured; re-ingest to search"
    )


def test_http_and_cli_agree(
    api: TestClient, indexed: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("REPOLENS_DATABASE_URL", indexed.database_url)
    monkeypatch.setenv("REPOLENS_EMBEDDER", "BAAI/bge-small-en-v1.5")
    over_http = search(api, q="order total", k=5)

    assert main(["search", "order total", "--k", "5"]) == 0

    from_cli = json.loads(capsys.readouterr().out)["hits"]
    assert [hit["chunk_id"] for hit in from_cli] == [hit["chunk_id"] for hit in over_http]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"q": ""}, "q"),
        ({"q": "   "}, "q"),
        ({"q": "a" + chr(0) + "b"}, "q"),
        ({"q": "orders", "mode": "fuzzy"}, "mode"),
        ({"q": "orders", "k": 0}, "k"),
        ({"q": "orders", "k": 51}, "k"),
    ],
)
def test_invalid_parameters_rejected(api: TestClient, body: dict[str, Any], field: str) -> None:
    response = api.post("/search", json=body)

    assert response.status_code == 422
    assert [error["loc"][-1] for error in response.json()["detail"]] == [field]
