"""Every response carries its trace id as X-Request-ID, and so do log lines (spec: observability)."""

import io
import json
import logging
import re
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from repolens.telemetry import JsonFormatter

TRACE_ID = re.compile(r"^[0-9a-f]{32}$")


def assert_fresh_trace_id(value: str) -> None:
    assert TRACE_ID.match(value), value
    assert value != "0" * 32


@pytest.fixture
def log_lines() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    yield stream
    root.removeHandler(handler)


def parsed(stream: io.StringIO) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stream.getvalue().splitlines()]


def test_response_has_request_id(client: TestClient) -> None:
    assert_fresh_trace_id(client.get("/health").headers["x-request-id"])


def test_request_id_follows_traceparent(client: TestClient) -> None:
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"

    response = client.get("/health", headers={"traceparent": traceparent})

    assert response.headers["x-request-id"] == "4bf92f3577b34da6a3ce929d0e0e4736"


def test_malformed_traceparent_gets_fresh_id(client: TestClient) -> None:
    response = client.get("/health", headers={"traceparent": "00-not-a-trace-01"})

    assert_fresh_trace_id(response.headers["x-request-id"])


def test_log_line_carries_request_id(client: TestClient, log_lines: io.StringIO) -> None:
    request_id = client.get("/health").headers["x-request-id"]

    handled = [record for record in parsed(log_lines) if record["msg"] == "request handled"]
    assert handled, "the API writes one log line per request"
    assert handled[-1]["trace_id"] == request_id
    assert handled[-1]["route"] == "/health"
    assert handled[-1]["status"] == 200


def test_log_outside_request_has_no_trace_id(log_lines: io.StringIO) -> None:
    logging.getLogger("repolens.test").warning("outside any request")

    record = parsed(log_lines)[-1]
    assert record["msg"] == "outside any request"
    assert {"ts", "level", "logger", "msg"} <= record.keys()
    assert "trace_id" not in record
