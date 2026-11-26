"""Recorded live answers replay offline through the real SDK, and fail when a request drifts
(spec: quality-gates)."""

import asyncio
import json
import shutil
from pathlib import Path
from typing import Any

import psycopg
import pytest
from scenarios import (
    RECORDINGS,
    RERECORD,
    SCENARIOS,
    Drift,
    Replayer,
    Scenario,
    comparable,
    patch_searches,
    run,
)

from repolens.answering.graph import Turn
from repolens.answering.prompts import PROMPTS
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.llm import Claude

TINY_SHOP_PATH = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"


@pytest.fixture(scope="module")
def index_url(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> str:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP_PATH, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    assert pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner()).index
    return module_database_url


def recording(name: str) -> dict[str, Any]:
    path = RECORDINGS / f"{name}.json"
    assert path.exists(), f"{path.name} is missing: run `{RERECORD}`"
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


async def _no_sleep(_seconds: float) -> None:
    return None


def replay(
    url: str, embedder: Embedder, scenario: Scenario, monkeypatch: pytest.MonkeyPatch
) -> tuple[list[tuple[str, dict[str, Any]]], dict[str, Any]]:
    recorded = recording(scenario.name)
    replayer = Replayer(recorded["exchanges"])
    patch_searches(monkeypatch.setattr, record=None, replay=recorded["searches"])
    history = [Turn(**turn) for turn in recorded["history"]]

    async def go() -> list[tuple[str, dict[str, Any]]]:
        async with await psycopg.AsyncConnection.connect(url) as conn:
            claude = Claude("replay-key", transport=replayer, sleep=_no_sleep, jitter=lambda: 0.0)
            return await run(conn, embedder, claude, scenario, history)

    events = asyncio.run(go())
    if replayer.drift is not None:
        raise Drift(
            f"{scenario.name}: {replayer.drift}. The prompts or their assembly changed: run `{RERECORD}`"
        )
    assert replayer.served == len(recorded["exchanges"]), f"{scenario.name}: fewer requests than recorded"
    return events, recorded


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[scenario.name for scenario in SCENARIOS])
def test_recordings_replay(
    index_url: str, fake_embedder: Embedder, scenario: Scenario, monkeypatch: pytest.MonkeyPatch
) -> None:
    events, recorded = replay(index_url, fake_embedder, scenario, monkeypatch)

    assert comparable(events) == [tuple(event) for event in comparable(recorded["events"])]
    answer = dict(events)["answer"]
    if scenario.name == "unanswerable":
        assert answer["outcome"] in ("not_found", "incomplete")
    else:
        assert answer["outcome"] == "answered"
        assert answer["citations"]


def test_drift_fails_replay(index_url: str, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(PROMPTS, "answer_system", PROMPTS["answer_system"] + " Answer in one line.")

    with pytest.raises(Drift, match="make record-answers") as raised:
        replay(index_url, fake_embedder, SCENARIOS[0], monkeypatch)

    assert "system[0].text" in str(raised.value)
