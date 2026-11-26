"""Recorded live answers replay offline through the real SDK, and fail when a request drifts
(spec: quality-gates)."""

import shutil
from pathlib import Path

import pytest
from scenarios import (
    SCENARIOS,
    Drift,
    Scenario,
    comparable,
    replay,
)

from repolens.answering.prompts import PROMPTS
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner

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
