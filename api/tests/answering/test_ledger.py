"""The answer ledger: one committed row per finished run, served by GET /answers/{id} (spec: answering)."""

import asyncio
import shutil
from collections.abc import AsyncGenerator, Callable
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from model_stub import ModelStub, cite
from test_ask_api import QUESTION, events_of, factory, keyed, open_auth

from repolens.answering import ledger
from repolens.answering.graph import answer, load_repository
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.llm import Claude

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
MakeApi = Callable[..., TestClient]
ROW_FIELDS = {
    "id",
    "created_at",
    "trace_id",
    "repo",
    "question",
    "history_turns",
    "rewritten",
    "mode",
    "outcome",
    "stop_reason",
    "error",
    "text",
    "citations",
    "dropped",
    "retrieved",
    "tools",
    "usage",
}


@pytest.fixture(scope="module")
def shop(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> Settings:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    assert pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner()).index
    return settings


def answer_id(events: list[tuple[str, dict[str, Any]]]) -> int | None:
    name, data = events[-1]
    assert name == "done"
    found: int | None = data["answer_id"]
    return found


def rows(settings: Settings) -> int:
    with psycopg.connect(settings.database_url) as conn:
        (count,) = conn.execute("SELECT count(*) FROM answers").fetchone() or (0,)
        return int(count)


def test_one_row_per_answer(make_api: MakeApi, shop: Settings, fake_embedder: Embedder) -> None:
    stub = ModelStub(open_auth(), cite("app/auth.py"))
    agent = make_api(keyed(shop), embedder=fake_embedder, claude_factory=factory(stub))
    keyless = make_api(shop, embedder=fake_embedder)

    agent_events = events_of(agent.post("/ask", json=QUESTION).text)
    keyless_events = events_of(keyless.post("/ask", json=QUESTION).text)
    agent_row = agent.get(f"/answers/{answer_id(agent_events)}").json()
    keyless_row = agent.get(f"/answers/{answer_id(keyless_events)}").json()

    events = dict(agent_events)
    assert set(agent_row) == ROW_FIELDS == set(keyless_row)
    assert (agent_row["question"], agent_row["history_turns"], agent_row["rewritten"]) == (
        QUESTION["question"],
        0,
        None,
    )
    assert (agent_row["mode"], agent_row["outcome"], agent_row["error"]) == ("agent", "answered", None)
    assert agent_row["text"] == events["answer"]["text"]
    assert agent_row["citations"] == events["answer"]["citations"]
    assert agent_row["usage"] == events["usage"]
    assert agent_row["repo"]["id"] > 0
    [tool] = agent_row["tools"]
    assert (tool["name"], tool["input"], tool["is_error"]) == ("open_file", {"path": "app/auth.py"}, False)
    assert tool["result_chars"] > 0
    first = agent_row["retrieved"][0]
    assert set(first) == {"handle", "path", "start_line", "end_line", "rank", "dense_rank", "fts_rank"} | {
        "score"
    }
    assert first["handle"] == "S1"
    assert (keyless_row["mode"], keyless_row["outcome"]) == ("search", "search_only")
    assert keyless_row["retrieved"]


def test_failed_run_is_recorded(make_api: MakeApi, shop: Settings, unreachable_embedder: Embedder) -> None:
    api = make_api(keyed(shop), embedder=unreachable_embedder, claude_factory=factory(ModelStub()))

    events = events_of(api.post("/ask", json=QUESTION).text)
    row = api.get(f"/answers/{answer_id(events)}").json()

    assert "usage" not in dict(events)  # no model was called
    assert (row["outcome"], row["error"], row["usage"], row["text"]) == ("error", "upstream", None, None)


def test_failed_write_keeps_answer(
    make_api: MakeApi,
    shop: Settings,
    fake_embedder: Embedder,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr(
        ledger, "INSERT", ledger.INSERT.replace("INSERT INTO answers", "INSERT INTO no_such_table")
    )
    api = make_api(
        keyed(shop), embedder=fake_embedder, claude_factory=factory(ModelStub(cite("app/auth.py")))
    )
    before = rows(shop)

    with caplog.at_level("WARNING", logger="repolens.answering.ledger"):
        events = events_of(api.post("/ask", json=QUESTION).text)

    assert dict(events)["answer"]["outcome"] == "answered"
    assert answer_id(events) is None
    assert rows(shop) == before
    assert any("UndefinedTable" in str(getattr(record, "fields", "")) for record in caplog.records)


def test_cancelled_run_writes_no_row(shop: Settings, fake_embedder: Embedder) -> None:
    async def leave_early() -> None:
        stub = ModelStub(open_auth(), cite("app/auth.py"))
        async with await psycopg.AsyncConnection.connect(shop.database_url) as conn:
            repository = await load_repository(conn)
            assert repository is not None
            stream = answer(
                conn=conn,
                repository=repository,
                embedder=fake_embedder,
                claude=Claude("test-key", transport=stub.transport()),
                question=QUESTION["question"],
            )
            assert isinstance(stream, AsyncGenerator)
            async for name, _ in stream:
                if name == "step":
                    break  # the client leaves after the first step
            await stream.aclose()

    before = rows(shop)
    asyncio.run(leave_early())

    assert rows(shop) == before


def test_unknown_answer_is_404(make_api: MakeApi, shop: Settings, fake_embedder: Embedder) -> None:
    assert make_api(shop, embedder=fake_embedder).get("/answers/999999").status_code == 404


@pytest.mark.parametrize("bad", ["abc", "1.5", str(2**63)])
def test_non_integer_id_is_422(make_api: MakeApi, shop: Settings, fake_embedder: Embedder, bad: str) -> None:
    assert make_api(shop, embedder=fake_embedder).get(f"/answers/{bad}").status_code == 422


def test_answer_without_database_is_503(client_without_db: TestClient) -> None:
    assert client_without_db.get("/answers/1").status_code == 503
