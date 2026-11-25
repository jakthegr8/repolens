"""Ingest phases are traced, and telemetry never carries file content or query text (spec: observability)."""

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner
from repolens.telemetry import JsonFormatter

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
PHASES = ["ingest.fetch", "ingest.scan", "ingest.walk", "ingest.chunk", "ingest.embed", "ingest.store"]
DISTINCTIVE_QUERY = "zebra-quartz-7411 password hashing"


def recording() -> tuple[TracerProvider, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


def test_ingest_phases_traced(database_url: str, sources: Path, fake_embedder: Embedder) -> None:
    provider, exporter = recording()
    settings = Settings(database_url=database_url, sources_root=sources)

    pipeline.ingest(
        settings,
        "tiny-shop",
        embedder=fake_embedder,
        scanner=GitleaksScanner(),
        tracer=provider.get_tracer("test"),
    )

    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert [name for name in spans if name.startswith("ingest.")] == PHASES
    parent, phase_parents = spans["ingest"].context, [spans[name].parent for name in PHASES]
    assert all(context is not None and context.span_id == parent.span_id for context in phase_parents)
    walk, chunk = spans["ingest.walk"].attributes or {}, spans["ingest.chunk"].attributes or {}
    assert (walk["files"], walk["skipped"]) == (10, 0)
    assert isinstance(chunk["chunks"], int)
    assert chunk["chunks"] >= 10


def test_failure_details_stay_out_of_logs(
    database_url: str,
    sources: Path,
    fake_embedder: Embedder,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    quoted = "def verify_token(token: str) -> int:"  # a fixture line, as a library error might quote it
    provider, exporter = recording()

    def leaky_chunker(*_: object, **__: object) -> list[object]:
        raise RuntimeError(f"could not parse {quoted}")

    monkeypatch.setattr(pipeline, "chunk_file", leaky_chunker)
    settings = Settings(database_url=database_url, sources_root=sources)

    with caplog.at_level(logging.DEBUG):
        report = pipeline.ingest(
            settings,
            "tiny-shop",
            embedder=fake_embedder,
            scanner=GitleaksScanner(),
            tracer=provider.get_tracer("test"),
        )

    assert report.last_attempt is not None
    assert report.last_attempt.error == "internal error: RuntimeError"
    formatted = [JsonFormatter().format(record) for record in caplog.records]
    assert [line for line in formatted if quoted in line] == []
    events = [str(event.attributes) for span in exporter.get_finished_spans() for event in span.events]
    assert [event for event in events if quoted in event] == []


def test_no_content_in_telemetry(
    make_api: Callable[..., TestClient],
    settle: Callable[[TestClient], dict[str, Any]],
    database_url: str,
    sources: Path,
    fake_embedder: Embedder,
    caplog: pytest.LogCaptureFixture,
) -> None:
    provider, exporter = recording()
    settings = Settings(database_url=database_url, sources_root=sources)

    with caplog.at_level(logging.DEBUG):
        api = make_api(settings, embedder=fake_embedder, scanner=GitleaksScanner(), tracer_provider=provider)
        api.post("/repos", json={"source": "tiny-shop"})
        settle(api)
        assert api.post("/search", json={"q": DISTINCTIVE_QUERY}).status_code == 200

    spans = exporter.get_finished_spans()
    assert any(span.name == "ingest" for span in spans)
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
    assert [value for value in captured if DISTINCTIVE_QUERY in value] == []
    assert sorted(line for line in fixture_lines if any(line in value for value in captured)) == []
