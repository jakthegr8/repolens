"""Tracing, request ids and JSON logs.

One id ties a request's response header, log lines and spans together: the OpenTelemetry trace id.
"""

import json
import logging
import sys
import time
from datetime import UTC, datetime
from typing import Any, TextIO

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SpanExporter
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from repolens.config import Settings

request_logger = logging.getLogger("repolens.request")


def current_trace_id() -> str | None:
    context = trace.get_current_span().get_span_context()
    return f"{context.trace_id:032x}" if context.is_valid else None


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Structured fields travel in `extra={"fields": {...}}`."""

    def format(self, record: logging.LogRecord) -> str:
        entry: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if trace_id := current_trace_id():
            entry["trace_id"] = trace_id
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


class _StdoutJsonHandler(logging.StreamHandler[TextIO]):
    def __init__(self) -> None:
        super().__init__(sys.stdout)
        self.setFormatter(JsonFormatter())


def configure_logging(level: str) -> None:
    """Send every record, uvicorn's included, to stdout as JSON. Safe to call more than once."""
    root = logging.getLogger()
    for handler in [h for h in root.handlers if isinstance(h, _StdoutJsonHandler)]:
        root.removeHandler(handler)
    root.addHandler(_StdoutJsonHandler())
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True


def build_span_exporter(settings: Settings) -> SpanExporter | None:
    match settings.otel_traces_exporter:
        case "console":
            return ConsoleSpanExporter()
        case "otlp":
            return OTLPSpanExporter()  # endpoint from the standard OTEL_EXPORTER_OTLP_ENDPOINT
        case "none":
            return None


def build_tracer_provider(settings: Settings, version: str) -> TracerProvider:
    provider = TracerProvider(
        resource=Resource.create({"service.name": "repolens-api", "service.version": version})
    )
    if exporter := build_span_exporter(settings):
        provider.add_span_processor(BatchSpanProcessor(exporter))
    return provider


class RequestIdMiddleware:
    """Adds the trace id as X-Request-ID and writes one log line per request.

    Runs inside the server span that the FastAPI instrumentation opens around the whole app.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        trace_id = current_trace_id()
        started = time.perf_counter()
        status = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                if trace_id:
                    MutableHeaders(scope=message).append("x-request-id", trace_id)
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            fields = {
                "method": scope["method"],
                "route": getattr(scope.get("route"), "path", "unmatched"),
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            request_logger.info("request handled", extra={"fields": fields})
