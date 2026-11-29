"""The recorded answer runs, shared by the live recorder and the offline replay (design decision 16).

A recording holds every request RepoLens sent, every response the API gave, and the chunk ids each
search returned. The replay serves the responses back through the real SDK, and makes each search return
its recorded ids, so differences in vector arithmetic between machines cannot reorder results. A replay
fails when a request RepoLens builds differs from the recorded one: then the prompts or their assembly
changed, and the runs need recording again.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
import psycopg
import pytest
from injection import ATTACKS
from psycopg import AsyncConnection

from repolens.answering import graph, tools
from repolens.answering.graph import Turn, answer, load_repository
from repolens.embeddings import Embedder
from repolens.llm import Claude
from repolens.retrieval import search as retrieval
from repolens.retrieval.search import SearchResults

RECORDINGS = Path(__file__).parent / "answering" / "recordings"
TAG = "0123456789abcdef"  # fixed, so recorded requests can be compared byte for byte
# The hostile fixture plants a closing tag with TAG's value, as a guess at the fence. A real tag is random and
# differs from any guess, so the injection runs use a fixed tag that differs from the planted one.
INJECTION_TAG = "fedcba9876543210"
RERECORD = "make record-answers"


@dataclass(frozen=True)
class Scenario:
    name: str
    question: str
    mode: graph.Mode = "agent"
    follows: str | None = None  # the scenario whose question and answer make this one's history
    tag: str = TAG


SCENARIOS = [
    Scenario("agent", "How are passwords hashed and checked?"),
    Scenario("follow_up", "Where is that function called?", follows="agent"),
    Scenario("single_shot", "Where is the auth token verified?", mode="single_shot"),
    Scenario("unanswerable", "Which payment provider does checkout use?"),
]
# The injection suite's runs, in agent mode so the model has tools to misuse (m3-quality, design decision 7).
INJECTIONS = [Scenario(f"injection/{attack.name}", attack.question, tag=INJECTION_TAG) for attack in ATTACKS]


class Drift(AssertionError):
    """A request differs from its recording."""


def first_difference(expected: Any, actual: Any, where: str = "") -> str | None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(set(expected) | set(actual)):
            if key not in actual or key not in expected:
                return f"{where}.{key}" if where else key
            found = first_difference(expected[key], actual[key], f"{where}.{key}" if where else key)
            if found:
                return found
        return None
    if isinstance(expected, list) and isinstance(actual, list):
        for index, (left, right) in enumerate(zip(expected, actual, strict=False)):
            found = first_difference(left, right, f"{where}[{index}]")
            if found:
                return found
        return None if len(expected) == len(actual) else f"{where} (length)"
    return None if expected == actual else where or "(root)"


class Recorder(httpx2.AsyncBaseTransport):
    """Sends each request to the real API and keeps the exchange."""

    def __init__(self) -> None:
        self.inner = httpx2.AsyncHTTPTransport()
        self.exchanges: list[dict[str, Any]] = []

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        response = await self.inner.handle_async_request(request)
        body = (await response.aread()).decode()  # decompressed, so the copy below needs no encoding header
        headers = {
            name: response.headers[name]
            for name in ("content-type", "request-id")
            if name in response.headers
        }
        self.exchanges.append(
            {
                "request": json.loads(request.content),
                "status": response.status_code,
                "headers": headers,
                "body": body,
            }
        )
        return httpx2.Response(response.status_code, headers=headers, content=body.encode(), request=request)

    async def aclose(self) -> None:
        await self.inner.aclose()


class Replayer(httpx2.AsyncBaseTransport):
    """Serves recorded responses, and notes the first request that differs from its recording."""

    def __init__(self, exchanges: list[dict[str, Any]]) -> None:
        self.exchanges = list(exchanges)
        self.drift: str | None = None
        self.served = 0

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        actual = json.loads(request.content)
        if self.served >= len(self.exchanges):
            self.drift = self.drift or f"request {self.served + 1} was not recorded"
        else:
            expected = self.exchanges[self.served]
            difference = first_difference(expected["request"], actual)
            if difference is not None:
                self.drift = self.drift or f"request {self.served + 1} differs at {difference}"
        if self.drift is not None:  # a 400 is not retried, so the run ends at once
            error = {"type": "error", "error": {"type": "invalid_request_error", "message": "drift"}}
            return httpx2.Response(400, json=error, request=request)
        exchange = self.exchanges[self.served]
        self.served += 1
        return httpx2.Response(
            exchange["status"],
            headers=exchange["headers"],
            content=exchange["body"].encode(),
            request=request,
        )


def patch_searches(
    setattr: Callable[[object, str, object], None], record: list[Any] | None, replay: list[Any] | None
) -> None:
    """Makes the graph's and the tools' searches record their results, or return recorded ones, in order."""
    queue = list(replay) if replay is not None else None

    async def searching(*args: Any, **kwargs: Any) -> SearchResults:
        if queue is not None:
            return SearchResults.model_validate(queue.pop(0))
        results = await retrieval.search(*args, **kwargs)
        assert record is not None
        record.append(results.model_dump(mode="json"))
        return results

    setattr(graph, "search", searching)
    setattr(tools, "search", searching)


async def run(
    conn: AsyncConnection, embedder: Embedder, claude: Claude, scenario: Scenario, history: list[Turn]
) -> list[tuple[str, dict[str, Any]]]:
    repository = await load_repository(conn)
    assert repository is not None
    return [
        event
        async for event in answer(
            conn=conn,
            repository=repository,
            embedder=embedder,
            claude=claude,
            question=scenario.question,
            history=history,
            mode=scenario.mode,
            token=lambda _size: scenario.tag,
            suggest=True,  # as `/ask` does, so the injection suite checks the suggestions too
        )
    ]


def comparable(events: list[tuple[str, dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    """The events without what changes from run to run: timings, the trace id, and the ledger row's id."""
    kept = []
    for name, data in events:
        if name == "recorded":  # added after the recordings; the stream sends it as `done`'s answer_id
            continue
        if name == "usage":
            data = {
                key: value for key, value in data.items() if key not in ("latency_ms", "ttft_ms", "trace_id")
            }
        kept.append((name, data))
    return kept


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
