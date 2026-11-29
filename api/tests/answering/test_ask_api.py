"""POST /ask: the event stream, its errors, the keyless answer and disconnects (spec: answering)."""

import json
import shutil
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2
import psycopg
import pytest
import uvicorn
from fastapi.testclient import TestClient
from model_stub import Failure, ModelStub, Reply, ToolCall, cite
from opentelemetry.trace import TracerProvider
from pydantic import SecretStr

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.llm import Claude
from repolens.main import create_app

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
MakeApi = Callable[..., TestClient]
QUESTION = {"question": "How are passwords hashed?"}


@pytest.fixture(scope="module")
def indexed(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> Settings:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    assert pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner()).index
    return settings


def keyed(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("test-key")})


async def _no_sleep(_seconds: float) -> None:
    return None


def factory(stub: ModelStub, built: list[str] | None = None) -> Callable[[str, TracerProvider], Claude]:
    def build(api_key: str, tracer_provider: TracerProvider) -> Claude:
        if built is not None:
            built.append(api_key)
        return Claude(
            api_key,
            transport=stub.transport(),
            tracer_provider=tracer_provider,
            sleep=_no_sleep,
            jitter=lambda: 0.0,
        )

    return build


def events_of(text: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in text.strip().split("\n\n"):
        name, data = None, None
        for line in block.splitlines():
            if line.startswith("event: "):
                name = line.removeprefix("event: ")
            elif line.startswith("data: "):
                data = json.loads(line.removeprefix("data: "))
        if name is not None and data is not None:
            events.append((name, data))
    return events


def ledger_rows(settings: Settings) -> int:
    with psycopg.connect(settings.database_url) as conn:
        (count,) = conn.execute("SELECT count(*) FROM answers").fetchone() or (0,)
        return int(count)


def open_auth() -> Reply:
    return Reply(
        tool_calls=[ToolCall("toolu_open", "open_file", {"path": "app/auth.py"})], stop_reason="tool_use"
    )


def test_event_order(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> None:
    suggestions = Reply(model="claude-haiku-5-5", text="How is the hash checked?")
    stub = ModelStub(open_auth(), cite("app/auth.py"), suggestions)
    api = make_api(keyed(indexed), embedder=fake_embedder, claude_factory=factory(stub))

    response = api.post("/ask", json=QUESTION)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache, no-transform"
    events = events_of(response.text)
    shape = [name if name != "step" else f"step:{data['kind']}" for name, data in events]
    first_token = shape.index("token")
    assert shape[:2] == ["step:retrieve", "step:tool"]
    assert set(shape[first_token : shape.index("answer")]) == {"token"}
    assert shape[-4:] == ["answer", "suggestions", "usage", "done"]
    answer = dict(events)["answer"]
    assert answer["citations"][0]["path"] == "app/auth.py"
    assert answer["outcome"] == "answered"
    assert dict(events)["suggestions"] == {"questions": ["How is the hash checked?"]}


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"question": ""}, "question"),
        ({"question": "x" * 2001}, "question"),
        ({"question": "why?", "history": [{"question": "q", "answer": "a"}] * 21}, "history"),
        ({"question": "why?", "history": [{"question": "q" * 2001, "answer": "a"}]}, "question"),
        ({"question": "why?", "history": [{"question": "q", "answer": "a" * 20_001}]}, "answer"),
        ({"question": "why?", "mode": "think-hard"}, "mode"),
    ],
)
def test_invalid_request_rejected(
    make_api: MakeApi, indexed: Settings, fake_embedder: Embedder, body: dict[str, Any], field: str
) -> None:
    stub = ModelStub()
    api = make_api(keyed(indexed), embedder=fake_embedder, claude_factory=factory(stub))

    response = api.post("/ask", json=body)

    assert response.status_code == 422
    assert field in json.dumps(response.json()["detail"])
    assert stub.requests == []


def test_ask_without_index(make_api: MakeApi, database_url: str, fake_embedder: Embedder) -> None:
    stub = ModelStub()
    api = make_api(
        keyed(Settings(database_url=database_url)), embedder=fake_embedder, claude_factory=factory(stub)
    )

    response = api.post("/ask", json=QUESTION)

    assert response.status_code == 404
    assert response.json()["detail"] == "no repository is indexed"
    assert stub.requests == []


def test_ask_embedder_errors(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> None:
    other = replace(fake_embedder, model_id="another-model")  # type: ignore[type-var]
    mismatched = make_api(keyed(indexed), embedder=other, claude_factory=factory(ModelStub()))
    missing = make_api(keyed(indexed.model_copy(update={"embedder": "no-such/model"})))

    assert mismatched.post("/ask", json=QUESTION).status_code == 409
    assert missing.post("/ask", json=QUESTION).status_code == 503


def test_upstream_failure_ends_stream(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> None:
    stub = ModelStub(*[Failure(503, "api_error")] * 3)
    api = make_api(keyed(indexed), embedder=fake_embedder, claude_factory=factory(stub))

    events = events_of(api.post("/ask", json=QUESTION).text)

    names = [name for name, _ in events]
    assert "answer" not in names
    assert names[-3:] == ["error", "usage", "done"]
    assert dict(events)["error"]["code"] == "upstream"


def test_embedding_failure_is_upstream(
    make_api: MakeApi, indexed: Settings, unreachable_embedder: Embedder
) -> None:
    keyed_api = make_api(keyed(indexed), embedder=unreachable_embedder, claude_factory=factory(ModelStub()))
    keyless_api = make_api(indexed, embedder=unreachable_embedder)

    for api in (keyed_api, keyless_api):
        events = events_of(api.post("/ask", json=QUESTION).text)

        assert [name for name, _ in events][-2:] == ["error", "done"]
        assert dict(events)["error"]["code"] == "upstream"


def test_keyless_ask_returns_search_results(
    make_api: MakeApi, indexed: Settings, fake_embedder: Embedder
) -> None:
    built: list[str] = []
    api = make_api(indexed, embedder=fake_embedder, claude_factory=factory(ModelStub(), built))

    events = events_of(api.post("/ask", json={"question": "how are passwords stored"}).text)

    answer, usage = dict(events)["answer"], dict(events)["usage"]
    assert answer["mode"] == "search"
    assert answer["outcome"] == "search_only"
    assert answer["stop_reason"] == "no_key"
    assert "Answers need an Anthropic API key" in answer["text"]
    assert "app/auth.py" in [citation["path"] for citation in answer["citations"]]
    assert usage["cost_usd"] == 0
    assert [name for name, _ in events][-1] == "done"
    assert built == []  # no model client was built


def test_sdk_credential_discovery_not_used(
    make_api: MakeApi, indexed: Settings, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "discoverable-token")
    built: list[str] = []
    stub = ModelStub()
    api = make_api(
        Settings(database_url=indexed.database_url),
        embedder=fake_embedder,
        claude_factory=factory(stub, built),
    )

    answer = dict(events_of(api.post("/ask", json=QUESTION).text))["answer"]

    assert answer["mode"] == "search"
    assert built == []
    assert stub.requests == []


def test_concurrent_asks_are_capped(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> None:
    api = make_api(keyed(indexed), embedder=fake_embedder, claude_factory=factory(ModelStub()), ask_slots=0)

    response = api.post("/ask", json=QUESTION)

    assert response.status_code == 429
    assert "already being answered" in response.json()["detail"]


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def test_disconnect_cancels_run(indexed: Settings, fake_embedder: Embedder) -> None:
    stub = ModelStub(Reply(text="Passwords are hashed", pause_after_text_s=10))
    app = create_app(keyed(indexed), embedder=fake_embedder, claude_factory=factory(stub))
    before = ledger_rows(indexed)
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.05)
        with (
            httpx2.Client(base_url=f"http://127.0.0.1:{port}", timeout=10) as client,
            client.stream("POST", "/ask", json=QUESTION) as response,
        ):
            for line in response.iter_lines():
                if line == "event: token":
                    break  # leaving the block closes the connection mid-answer
        deadline = time.monotonic() + 5
        while stub.cancelled == 0 and time.monotonic() < deadline:
            time.sleep(0.05)
    finally:
        server.should_exit = True
        thread.join(10)

    assert stub.cancelled == 1  # the model stream was cancelled, not left to run for 10 s
    assert len(stub.requests) == 1  # and no further call started
    assert ledger_rows(indexed) == before  # a run whose client left writes no ledger row
