"""Each hit's similarity to the query (spec: retrieval). The fixture is indexed with the fake embedder, whose
vectors are hashed word counts, and a scanner that finds nothing. So these tests need neither a model download
nor gitleaks: what they check comes after the scan."""

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.retrieval import search as search_module

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
QUERY = "verify the token"

MakeApi = Callable[..., TestClient]


class NoSecrets:
    """A secret scanner that finds nothing."""

    def scan(self, root: Path) -> dict[str, str]:
        return {}


@pytest.fixture(scope="module")
def indexed(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> Settings:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    report = pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=NoSecrets())
    assert report.index is not None
    return settings


@pytest.fixture
def api(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> TestClient:
    return make_api(indexed, embedder=fake_embedder)


def search(api: TestClient, **body: Any) -> list[dict[str, Any]]:
    response = api.post("/search", json=body)
    assert response.status_code == 200, response.text
    hits: list[dict[str, Any]] = response.json()["hits"]
    return hits


def dense_scores(api: TestClient, q: str) -> dict[int, float]:
    """Each chunk's score in a dense search deep enough to hold every chunk: its cosine similarity to `q`."""
    return {hit["chunk_id"]: hit["score"] for hit in search(api, q=q, mode="dense", k=50)}


def test_hybrid_hits_carry_their_dense_similarity(api: TestClient) -> None:
    expected = dense_scores(api, QUERY)

    hits = search(api, q=QUERY, k=10)

    assert hits
    for hit in hits:
        assert hit["similarity"] == pytest.approx(expected[hit["chunk_id"]])


def test_a_hit_only_full_text_found_carries_its_similarity(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    expected = dense_scores(api, QUERY)
    # Both lists one chunk deep. For this query their tops differ: two chunks of app/auth.py, one per list.
    monkeypatch.setattr(search_module, "CANDIDATES", 1)

    hits = search(api, q=QUERY, k=5)

    assert len(hits) == 2, "the premise: the two lists' tops are different chunks"
    text_only = [(hit["dense_rank"], hit["fts_rank"]) for hit in hits if hit["dense_rank"] is None]
    assert text_only == [(None, 1)]
    for hit in hits:
        assert hit["similarity"] == pytest.approx(expected[hit["chunk_id"]])


def test_full_text_mode_carries_no_similarity(
    make_api: MakeApi, indexed: Settings, unreachable_embedder: Embedder
) -> None:
    # This embedder fails every embedding, so a full-text search that called it would fail.
    api = make_api(indexed, embedder=unreachable_embedder)

    hits = search(api, q=QUERY, mode="fts")

    assert hits
    assert all(hit["similarity"] is None for hit in hits)
