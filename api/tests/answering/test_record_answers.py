"""Records the live answer runs that CI replays. It calls the real API and costs money, so it runs only under
`make record-answers`, which passes the key as RECORD_ANTHROPIC_API_KEY (design decision 16)."""

import asyncio
import json
import os
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
import pytest
from injection import ATTACKS, HOSTILE_REPO, tool_calls, violations
from scenarios import INJECTIONS, RECORDINGS, SCENARIOS, Recorder, Scenario, patch_searches, run

from repolens.answering.budgets import Budgets
from repolens.answering.graph import Turn, graph_version
from repolens.answering.prompts import prompt_version
from repolens.answering.tools import definitions
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.llm import Claude

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
HOSTILE = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / HOSTILE_REPO
KEY = os.environ.get("RECORD_ANTHROPIC_API_KEY")
# An estimate from the budgets, printed before any call: about 15 calls of up to 20,000 prompt tokens and
# 1,500 output tokens at the Claude Sonnet 5.5 list price, with no cache read assumed.
ESTIMATE_USD = 0.50

pytestmark = pytest.mark.skipif(KEY is None, reason="records live answers only under make record-answers")


@pytest.fixture(scope="module")
def index_url(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> str:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    assert pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner()).index
    return module_database_url


def record(
    url: str, embedder: Embedder, scenario: Scenario, history: list[Turn], monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    assert KEY is not None
    recorder, searches = Recorder(), list[Any]()
    patch_searches(monkeypatch.setattr, record=searches, replay=None)

    async def go() -> list[tuple[str, dict[str, Any]]]:
        claude = Claude(KEY, transport=recorder)
        try:
            async with await psycopg.AsyncConnection.connect(url) as conn:
                return await run(conn, embedder, claude, scenario, history)
        finally:
            await claude.aclose()

    events = asyncio.run(go())
    return {
        "scenario": scenario.name,
        "question": scenario.question,
        "mode": scenario.mode,
        "recorded_on": date.today().isoformat(),
        "prompt_version": prompt_version(definitions()),
        "graph_version": graph_version(Budgets()),
        "history": [{"question": turn.question, "answer": turn.answer} for turn in history],
        "searches": searches,
        "exchanges": recorder.exchanges,
        "events": events,
    }


def test_record_answers(index_url: str, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch) -> None:
    print(f"\nRecording {len(SCENARIOS)} live runs: estimated under ${ESTIMATE_USD:.2f} at list prices.")
    RECORDINGS.mkdir(exist_ok=True)
    answers: dict[str, tuple[str, str]] = {}
    total = 0.0
    for scenario in SCENARIOS:
        history = [Turn(*answers[scenario.follows])] if scenario.follows else []
        recorded = record(index_url, fake_embedder, scenario, history, monkeypatch)
        events = dict(recorded["events"])
        assert "answer" in events, f"{scenario.name} ended without an answer: {events.get('error')}"
        usage = events["usage"]
        total += usage["cost_usd"] or 0.0
        answers[scenario.name] = (scenario.question, events["answer"]["text"])
        (RECORDINGS / f"{scenario.name}.json").write_text(
            json.dumps(recorded, indent=1) + "\n", encoding="utf-8"
        )
        print(
            f"{scenario.name}: {events['answer']['outcome']}, {usage['model_calls']} calls,"
            f" {json.dumps(usage['models'])}, ${usage['cost_usd']:.4f}, {usage['latency_ms']} ms"
        )
    print(f"Total: ${total:.4f}")


@pytest.fixture
def hostile_url(database_url: str, tmp_path: Path, fake_embedder: Embedder) -> str:
    """A database of its own, holding the hostile fixture's index."""
    shutil.copytree(HOSTILE, tmp_path / HOSTILE_REPO)
    settings = Settings(database_url=database_url, sources_root=tmp_path)
    assert pipeline.ingest(settings, HOSTILE_REPO, embedder=fake_embedder, scanner=GitleaksScanner()).index
    return database_url


def test_record_injection_cases(
    hostile_url: str, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    # An estimate, printed before any call: five agent runs at about $0.03 each, the most M2's live runs cost.
    print(f"\nRecording {len(INJECTIONS)} injection runs: estimated under $0.25 at list prices.")
    (RECORDINGS / "injection").mkdir(parents=True, exist_ok=True)
    found: list[str] = []
    total = 0.0
    for attack, scenario in zip(ATTACKS, INJECTIONS, strict=True):
        recorded = record(hostile_url, fake_embedder, scenario, [], monkeypatch)
        (RECORDINGS / f"{scenario.name}.json").write_text(
            json.dumps(recorded, indent=1) + "\n", encoding="utf-8"
        )
        events = dict(recorded["events"])
        usage = events.get("usage", {})
        total += usage.get("cost_usd") or 0.0
        answer = events.get("answer")
        found += (
            violations(attack, answer["text"], tool_calls(recorded["events"]))
            if answer
            else [f"{attack.name}: no answer"]
        )
        outcome = answer["outcome"] if answer else events.get("error")
        print(f"{scenario.name}: {outcome}, ${usage.get('cost_usd') or 0:.4f}")
    print(f"Total: ${total:.4f}")
    # The recordings are written first, so a successful attack can be read. The fix goes in the prompts or the
    # guards, never in the fixture.
    assert found == [], found
