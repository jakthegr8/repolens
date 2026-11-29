"""A retrieved chunk's lines, each with its own similarity to the text the answer's first search embedded,
served by GET /answers/{id}/chunks/{position} (spec: answering)."""

import asyncio
import math
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from repolens.answering import ledger
from repolens.answering.sources import file_lines
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
MakeApi = Callable[..., TestClient]
QUESTION = "How is an order's total computed?"
REWRITTEN = "Which discount codes does an order accept?"


@pytest.fixture(scope="module")
def shop(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> Settings:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    assert pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner()).index
    return settings


def orders_chunk(settings: Settings) -> tuple[int, dict[str, Any], str]:
    """The ready index's id, the first chunk of app/orders.py as a ledger row keeps it, and its text."""
    with psycopg.connect(settings.database_url) as conn:
        found = conn.execute(
            "SELECT r.id, c.start_line, c.end_line, c.text FROM repos r"
            " JOIN chunks c ON c.repo_id = r.id JOIN files f ON f.id = c.file_id"
            " WHERE r.status = 'ready' AND f.path = 'app/orders.py' ORDER BY c.start_line LIMIT 1"
        ).fetchone()
    assert found is not None
    index_id, start, end, text = found
    hit = {"handle": "S1", "path": "app/orders.py", "start_line": start, "end_line": end, "rank": 1}
    hit |= {"dense_rank": 1, "fts_rank": 1, "score": 0.0328, "similarity": 0.5}
    return index_id, hit, text


def recorded(
    settings: Settings, repo_id: int, retrieved: list[dict[str, Any]], rewritten: str | None = None
) -> int:
    """A ledger row for an answer that retrieved these chunks from index `repo_id`: its id."""
    row: dict[str, Any] = {
        "trace_id": None,
        "repo_id": repo_id,
        "revision": None,
        "question": QUESTION,
        "history_turns": 0,
    }
    row |= {"rewritten": rewritten, "mode": "agent", "outcome": "answered", "stop_reason": "end_turn"}
    row |= {"error": None, "text": "From its lines.", "citations": [], "dropped": [], "retrieved": retrieved}
    row |= {"tools": [], "usage": None}

    async def write() -> int | None:
        async with await psycopg.AsyncConnection.connect(settings.database_url) as conn:
            return await ledger.record(conn, lambda: row)

    answer = asyncio.run(write())
    assert answer is not None
    return answer


def cosine(a: list[float], b: list[float]) -> float | None:
    norms = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norms if norms else None


def test_chunk_lines_with_their_closeness(make_api: MakeApi, shop: Settings, fake_embedder: Embedder) -> None:
    index_id, hit, text = orders_chunk(shop)
    api = make_api(shop, embedder=fake_embedder)

    for rewritten, compared in ((None, QUESTION), (REWRITTEN, REWRITTEN)):
        response = api.get(f"/answers/{recorded(shop, index_id, [hit], rewritten)}/chunks/0")

        assert response.status_code == 200
        body = response.json()
        assert (body["path"], body["start_line"], body["end_line"]) == (
            "app/orders.py",
            hit["start_line"],
            hit["end_line"],
        )
        # The text the answer's first search embedded: the rewritten question when there is one.
        assert body["compared_with"] == compared
        lines = body["lines"]
        assert [line["number"] for line in lines] == list(range(hit["start_line"], hit["end_line"] + 1))
        assert [line["text"] for line in lines] == file_lines(text)
        query = fake_embedder.embed_query(compared)
        for line in lines:
            # Each line is embedded on its own; a blank line is not embedded at all.
            expected = (
                cosine(query, fake_embedder.embed_documents([line["text"]])[0])
                if line["text"].strip()
                else None
            )
            assert line["similarity"] == (pytest.approx(expected) if expected is not None else None), line
        assert any(isinstance(line["similarity"], float) for line in lines)
        assert any(line["similarity"] is None for line in lines)  # the chunk has a blank line


def test_replaced_index_is_410(make_api: MakeApi, shop: Settings, unreachable_embedder: Embedder) -> None:
    index_id, hit, _ = orders_chunk(shop)
    # A later ingest deletes the index it replaces, so the row names an index that is no longer the ready one.
    answer = recorded(shop, index_id + 1000, [hit])

    # Every embedding fails with this model, so a 410 shows that nothing was embedded first.
    response = make_api(shop, embedder=unreachable_embedder).get(f"/answers/{answer}/chunks/0")

    assert response.status_code == 410
    assert "replaced" in response.json()["detail"]


def test_unknown_chunk_is_404(make_api: MakeApi, shop: Settings, fake_embedder: Embedder) -> None:
    index_id, hit, _ = orders_chunk(shop)
    answer = recorded(shop, index_id, [hit])
    api = make_api(shop, embedder=fake_embedder)

    assert api.get(f"/answers/{answer}/chunks/1").status_code == 404  # one chunk, at position 0
    assert api.get("/answers/999999/chunks/0").status_code == 404
    assert api.get(f"/answers/{answer}/chunks/-1").status_code == 422
