"""Answers are traced without content, and no environment variable can switch content or LangSmith on
(spec: observability)."""

import json
import logging
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.tracers import langchain as tracers
from model_stub import ModelStub, Reply, ToolCall, cite
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import TracerProvider as ApiTracerProvider
from pydantic import SecretStr

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.llm import Claude

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
MakeApi = Callable[..., TestClient]
CONTENT_ATTRIBUTES = ("gen_ai.input.messages", "gen_ai.output.messages", "gen_ai.system_instructions")


@pytest.fixture(scope="module")
def indexed(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> Settings:
    sources = tmp_path_factory.mktemp("sources")
    shutil.copytree(TINY_SHOP, sources / "tiny-shop")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    assert pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner()).index
    return settings.model_copy(update={"anthropic_api_key": SecretStr("test-key")})


async def _no_sleep(_seconds: float) -> None:
    return None


def factory(stub: ModelStub) -> Callable[[str, ApiTracerProvider], Claude]:
    def build(api_key: str, tracer_provider: ApiTracerProvider) -> Claude:
        return Claude(
            api_key,
            transport=stub.transport(),
            tracer_provider=tracer_provider,
            sleep=_no_sleep,
            jitter=lambda: 0.0,
        )

    return build


def recording() -> tuple[TracerProvider, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


def ask(
    make_api: MakeApi, settings: Settings, embedder: Embedder, stub: ModelStub, **body: Any
) -> list[ReadableSpan]:
    provider, exporter = recording()
    api = make_api(settings, embedder=embedder, claude_factory=factory(stub), tracer_provider=provider)
    response = api.post("/ask", json={"question": "How are passwords hashed?", **body})
    assert response.status_code == 200
    return list(exporter.get_finished_spans())


def open_auth() -> Reply:
    return Reply(
        tool_calls=[ToolCall("toolu_open", "open_file", {"path": "app/auth.py"})], stop_reason="tool_use"
    )


def test_answer_spans(make_api: MakeApi, indexed: Settings, fake_embedder: Embedder) -> None:
    suggesting = Reply(model="claude-haiku-5-5", text="How is the hash checked?")
    spans = ask(make_api, indexed, fake_embedder, ModelStub(open_auth(), cite("app/auth.py"), suggesting))

    names = [span.name for span in spans]
    (root,) = [span for span in spans if span.name == "answer"]
    under = [
        span.name for span in spans if span.parent is not None and span.parent.span_id == root.context.span_id
    ]
    assert sorted({name for name in under if not name.startswith("anthropic.")}) == [
        "answer.finish",
        "answer.model",
        "answer.retrieve",
        "answer.suggest",
        "answer.tools",
        "answer.validate",
    ]  # no history, so no rewrite
    assert under.count("answer.model") == 2
    assert names.count("answer.tool") == 1
    (suggest,) = [span for span in spans if span.name == "answer.suggest"]
    assert suggest.attributes is not None
    assert dict(suggest.attributes) == {"repolens.suggestions": 1}  # a count, and no question text
    sdk = [span for span in spans if span.name.startswith("anthropic.")]
    assert len(sdk) == 3
    assert all(span.attributes and span.attributes.get("gen_ai.usage.input_tokens") == 100 for span in sdk)
    assert all(span.attributes and "gen_ai.usage.output_tokens" in span.attributes for span in sdk)
    assert root.attributes is not None
    assert root.attributes["repolens.model_calls"] == 3
    assert root.attributes["repolens.outcome"] == "answered"
    assert root.attributes["repolens.prompt_version"]


def test_sdk_content_mode_pinned(
    make_api: MakeApi, indexed: Settings, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_OPEN_TELEMETRY_TRACES_CONTENT_MODE", "content")

    spans = ask(make_api, indexed, fake_embedder, ModelStub(cite()))

    sdk = [span for span in spans if span.name.startswith("anthropic.")]
    assert sdk
    assert all(not any(key in (span.attributes or {}) for key in CONTENT_ATTRIBUTES) for span in sdk)


def test_langsmith_tracing_stays_off(
    make_api: MakeApi, indexed: Settings, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "not-a-real-key")
    started: list[str] = []
    original = tracers.LangChainTracer.__init__

    def recorded(self: Any, *args: Any, **kwargs: Any) -> None:
        started.append("LangChainTracer")
        original(self, *args, **kwargs)

    monkeypatch.setattr(tracers.LangChainTracer, "__init__", recorded)

    ask(make_api, indexed, fake_embedder, ModelStub(cite()))

    assert started == []


def test_no_answer_content_in_telemetry(
    make_api: MakeApi, indexed: Settings, fake_embedder: Embedder, caplog: pytest.LogCaptureFixture
) -> None:
    question, earlier, answer = (
        "zebra-quartz-7411 where are passwords hashed",
        "amber-falcon-2093",
        "lynx-ochre-5530",
    )
    rewrite = Reply(model="claude-haiku-5-5", text="Where are passwords hashed?")
    probe = Reply(
        tool_calls=[ToolCall("toolu_q", "search_code", {"query": "orca-umber-6612 hashing"})],
        stop_reason="tool_use",
    )
    stub = ModelStub(rewrite, probe, open_auth(), cite("app/auth.py", prefix=f"{answer} "))

    with caplog.at_level(logging.DEBUG):
        spans = ask(
            make_api,
            indexed,
            fake_embedder,
            stub,
            question=question,
            history=[{"question": "q?", "answer": earlier}],
        )

    captured = [record.getMessage() for record in caplog.records]
    captured += [json.dumps(record.__dict__.get("fields", {}), default=str) for record in caplog.records]
    captured += [f"{span.name} {json.dumps(dict(span.attributes or {}), default=str)}" for span in spans]
    fixture_lines = {
        line.strip()
        for path in TINY_SHOP.rglob("*")
        if path.is_file()
        for line in path.read_text(encoding="utf-8").splitlines()
        if len(line.strip()) >= 20
    }
    for secret in ("zebra-quartz-7411", earlier, answer, "orca-umber-6612"):  # the last is a tool input
        assert [value for value in captured if secret in value] == []
    assert sorted(line for line in fixture_lines if any(line in value for value in captured)) == []
