"""voyage-code-4 behind the embedder seam: its requests, no key, and Voyage's failures (spec: ingest).

A stub HTTP server on 127.0.0.1 stands in for Voyage, so these tests need no key and no network. The
tokenizer is the real pinned one, loaded offline from the test model cache.
"""

import json
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from repolens.config import Settings
from repolens.embeddings import EmbeddingFailed, VoyageEmbedder, fetch

VOYAGE = "voyage-code-4"
KEY = SecretStr("voyage-test-key")


@dataclass(frozen=True)
class Reply:
    """One scripted answer. With no body, the stub returns a vector per input whose first value is the
    input's length, in reverse order, each with its index."""

    status: int = 200
    body: dict[str, Any] | None = None
    headers: dict[str, str] = field(default_factory=dict)
    dim: int = 1024
    raw: bytes | None = None  # sent as it is, instead of any JSON

    def payload(self, request: dict[str, Any]) -> dict[str, Any]:
        if self.body is not None:
            return self.body
        inputs: list[str] = request["input"]
        data = [
            {"object": "embedding", "index": index, "embedding": [float(len(text))] + [0.0] * (self.dim - 1)}
            for index, text in enumerate(inputs)
        ]
        return {"object": "list", "data": data[::-1], "model": VOYAGE, "usage": {"total_tokens": len(inputs)}}


@dataclass
class Stub:
    replies: list[Reply]
    url: str = ""
    requests: list[dict[str, Any]] = field(default_factory=list)


@contextmanager
def stub_voyage(*replies: Reply) -> Iterator[Stub]:
    """A server that answers each POST with the next reply (the last one repeats) and records each request."""
    stub = Stub(list(replies))

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            key = self.headers["Authorization"]
            stub.requests.append({"path": self.path, "authorization": key, "body": body})
            reply = stub.replies[min(len(stub.requests), len(stub.replies)) - 1]
            payload = reply.raw if reply.raw is not None else json.dumps(reply.payload(body)).encode()
            self.send_response(reply.status)
            for name, value in {**reply.headers, "Content-Type": "application/json"}.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_: object) -> None:  # keep the test output quiet
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stub.url = f"http://127.0.0.1:{server.server_port}/v1/embeddings"
    try:
        yield stub
    finally:
        server.shutdown()
        server.server_close()


def voyage(url: str, sleep: Callable[[float], None] = lambda _: None) -> VoyageEmbedder:
    return VoyageEmbedder(VOYAGE, fetch(VOYAGE, offline=True), KEY, url=url, sleep=sleep)


def test_voyage_request_shape() -> None:
    # 1,001 short inputs pass the 1,000-input cap, and 120 long ones pass the 100,000-token cap.
    documents = ["def add(a, b):\n    return a + b\n"] * 1001 + ["word " * 900] * 120
    question = "where is the order total computed?"

    with stub_voyage(Reply()) as stub:
        embedder = voyage(stub.url)
        vectors = embedder.embed_documents(documents)
        query = embedder.embed_query(question)

    *batches, asked = [request["body"] for request in stub.requests]
    assert len(batches) > 2
    for body in batches:
        assert {key: body[key] for key in body if key != "input"} == {
            "model": VOYAGE,
            "input_type": "document",
            "truncation": False,
        }
        assert len(body["input"]) <= 1000
        assert sum(embedder.count_tokens(text) for text in body["input"]) <= 100_000
    assert asked == {"input": [question], "model": VOYAGE, "input_type": "query", "truncation": False}
    assert {(request["path"], request["authorization"]) for request in stub.requests} == {
        ("/v1/embeddings", "Bearer voyage-test-key")
    }
    # Each vector comes back to its own input, whatever order Voyage returns them in.
    assert [vector[0] for vector in vectors] == [float(len(text)) for text in documents]
    assert (query[0], {len(vector) for vector in [*vectors, query]}) == (float(len(question)), {1024})
    assert embedder.tokens_used == len(documents) + 1  # as Voyage reported them


def test_voyage_without_key_fails_early(
    make_api: Callable[..., TestClient],
    settle: Callable[[TestClient], dict[str, Any]],
    database_url: str,
    sources: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fetched: list[object] = []
    monkeypatch.setattr("repolens.ingest.pipeline._fetch", lambda *args: fetched.append(args))
    api = make_api(Settings(database_url=database_url, sources_root=sources, embedder=VOYAGE))

    assert api.post("/repos", json={"source": "tiny-shop"}).status_code == 202
    attempt = settle(api)["last_attempt"]
    searched = api.post("/search", json={"q": "order total"})
    asked = api.post("/ask", json={"question": "How is the order total computed?"})

    assert attempt["status"] == "failed"
    assert "VOYAGE_API_KEY" in attempt["error"]
    assert fetched == []  # the ingest failed before the source was fetched
    for response in (searched, asked):
        assert response.status_code == 503
        assert "VOYAGE_API_KEY" in response.json()["detail"]


def test_voyage_retries_transient_failures() -> None:
    waits: list[float] = []

    with stub_voyage(Reply(429, body={"detail": "rate limited"}), Reply()) as stub:
        assert voyage(stub.url, waits.append).embed_query("total")[0] == 5.0
    assert len(stub.requests) == 2

    with (
        stub_voyage(Reply(503, body={"detail": "unavailable"})) as stub,
        pytest.raises(EmbeddingFailed, match="503"),
    ):
        voyage(stub.url, waits.append).embed_query("total")
    assert len(stub.requests) == 3

    with pytest.raises(EmbeddingFailed, match="could not reach Voyage"):
        voyage("http://127.0.0.1:1/v1/embeddings", waits.append).embed_query("total")  # nothing listens there
    assert waits == [1.0, 1.0, 2.0, 1.0, 2.0]


def test_voyage_permanent_failures_stop_at_once() -> None:
    with (
        stub_voyage(Reply(400, body={"detail": "Input too long."})) as stub,
        pytest.raises(EmbeddingFailed, match=r"Voyage answered 400: Input too long\."),
    ):
        voyage(stub.url).embed_query("total")
    assert len(stub.requests) == 1

    with stub_voyage(Reply(dim=512)) as stub, pytest.raises(EmbeddingFailed, match="512 values, not 1024"):
        voyage(stub.url).embed_query("total")
    assert len(stub.requests) == 1

    with (
        stub_voyage(Reply()) as target,
        stub_voyage(Reply(302, headers={"Location": target.url})) as stub,
        pytest.raises(EmbeddingFailed, match="Voyage answered 302"),
    ):
        voyage(stub.url).embed_query("total")
    assert (len(stub.requests), target.requests) == (1, [])  # the key never went to the redirect's target

    # A 200 whose body is not JSON, or lacks a vector, fails as Voyage's, not as an internal error.
    for unusable in (Reply(raw=b"<html>busy</html>"), Reply(body={"data": [{"index": 0}]})):
        with (
            stub_voyage(unusable) as stub,
            pytest.raises(EmbeddingFailed, match="Voyage sent an unusable reply"),
        ):
            voyage(stub.url).embed_query("total")
        assert len(stub.requests) == 1
