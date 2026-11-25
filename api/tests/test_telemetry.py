"""Trace export is opt-in through the standard OTEL_TRACES_EXPORTER variable (spec: observability)."""

import pytest
from opentelemetry.sdk.trace.export import ConsoleSpanExporter
from pydantic import ValidationError

from repolens.config import Settings
from repolens.telemetry import build_span_exporter


def test_no_exporter_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OTEL_TRACES_EXPORTER", raising=False)

    settings = Settings()

    assert settings.otel_traces_exporter == "none"
    assert build_span_exporter(settings) is None


def test_console_exporter_on_request(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "console")

    assert isinstance(build_span_exporter(Settings()), ConsoleSpanExporter)


def test_unknown_exporter_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OTEL_TRACES_EXPORTER", "bogus")

    with pytest.raises(ValidationError, match="OTEL_TRACES_EXPORTER"):
        Settings()
