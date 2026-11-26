"""Shared fixtures: the API bound to the test database or to an address where nothing listens, throwaway
databases, a copy of the tiny-shop fixture to ingest, and the embedding models the tests use."""

from __future__ import annotations

import contextlib
import hashlib
import itertools
import math
import os
import re
import shutil
import time
import uuid
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from repolens.config import Settings
from repolens.ingest.walker import line_count
from repolens.main import create_app
from repolens.migrate import migrate

if TYPE_CHECKING:
    from repolens.embeddings import Embedder, FastEmbedEmbedder
    from repolens.ingest.chunker import Chunk, TokenCounter

REPO_ROOT = Path(__file__).resolve().parents[2]
TINY_SHOP = REPO_ROOT / "evals" / "fixtures" / "tiny-shop"
TEST_MODEL = "BAAI/bge-small-en-v1.5"  # the smallest candidate, which `make models` fetches before the tests

TEST_DATABASE_URL = os.environ.get(
    "REPOLENS_TEST_DATABASE_URL", "postgresql://repolens:repolens@127.0.0.1:5433/repolens"
)
# Nothing listens on port 1, so every connection attempt is refused at once.
UNREACHABLE_DATABASE_URL = "postgresql://repolens:repolens@127.0.0.1:1/repolens"


@pytest.fixture(autouse=True)
def _no_keys_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests never pick up a developer's keys or tracing switches: each test that needs one sets it."""
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "VOYAGE_API_KEY",
        "LANGSMITH_TRACING",
        "LANGCHAIN_TRACING_V2",
        "ANTHROPIC_OPEN_TELEMETRY_TRACES_CONTENT_MODE",
    ):
        monkeypatch.delenv(name, raising=False)


def _client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        yield client


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from _client(Settings(database_url=TEST_DATABASE_URL))


@pytest.fixture
def client_without_db() -> Iterator[TestClient]:
    yield from _client(Settings(database_url=UNREACHABLE_DATABASE_URL, db_check_timeout_s=0.5))


@contextlib.contextmanager
def _throwaway_database() -> Iterator[str]:
    name = f"repolens_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        yield make_conninfo(TEST_DATABASE_URL, dbname=name)
    finally:
        with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture
def fresh_database_url() -> Iterator[str]:
    """An empty database of its own on the test server, dropped afterwards."""
    with _throwaway_database() as url:
        yield url


@pytest.fixture
def database_url(fresh_database_url: str) -> str:
    """A throwaway database with every migration applied."""
    migrate(fresh_database_url)
    return fresh_database_url


@pytest.fixture(scope="module")
def module_database_url() -> Iterator[str]:
    """A migrated throwaway database that one test module shares."""
    with _throwaway_database() as url:
        migrate(url)
        yield url


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    """A sources root holding a copy of the tiny-shop fixture, which a test may change."""
    root = tmp_path / "sources"
    shutil.copytree(TINY_SHOP, root / "tiny-shop")
    return root


@pytest.fixture
def make_api() -> Iterator[Callable[..., TestClient]]:
    """Start an API client from settings and any other `create_app` arguments. All are closed afterwards."""
    with contextlib.ExitStack() as stack:

        def start(settings: Settings, **options: Any) -> TestClient:
            return stack.enter_context(
                TestClient(create_app(settings, **options), base_url="http://localhost")
            )

        yield start


@dataclass(frozen=True)
class FakeEmbedder:
    """A deterministic stand-in for an embedding model. Its tokenizer counts a token per word or punctuation
    mark, plus a start and an end mark. Its vectors are hashed word counts, so texts that share words are
    near each other."""

    max_tokens: int = 512
    dim: int = 64
    model_id: str = "fake"

    def count_tokens(self, text: str) -> int:
        return len(re.findall(r"\w+|[^\w\s]", text)) + 2

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)

    def _vector(self, text: str) -> list[float]:
        counts = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            counts[int.from_bytes(hashlib.sha256(word.encode()).digest()[:4], "big") % self.dim] += 1.0
        norm = math.sqrt(sum(count * count for count in counts)) or 1.0
        return [count / norm for count in counts]


def covers(text: str, chunks: Sequence[Chunk]) -> None:
    """Contiguous chunks, no overlap, every line covered, and each chunk is exactly the file's lines."""
    lines = text.split("\n")
    file_lines = [line + "\n" for line in lines[:-1]] + ([lines[-1]] if lines[-1] else [])
    assert chunks, "a non-empty file yields at least one chunk"
    assert chunks[0].start_line == 1
    assert chunks[-1].end_line == line_count(text)
    for before, after in itertools.pairwise(chunks):
        assert after.start_line == before.end_line + 1, f"gap or overlap at line {after.start_line}"
    for chunk in chunks:
        assert chunk.start_line <= chunk.end_line
        assert chunk.text == "".join(file_lines[chunk.start_line - 1 : chunk.end_line])


@pytest.fixture(scope="session")
def make_counter() -> Callable[[int], TokenCounter]:
    """Session-scoped, so Hypothesis tests can use it. Call it with the model's input limit in tokens."""
    return lambda max_tokens: FakeEmbedder(max_tokens=max_tokens)


@pytest.fixture(scope="session")
def settle() -> Callable[[TestClient], dict[str, Any]]:
    """Poll `GET /repos/current` until no ingest is running, then return the report."""

    def wait(client: TestClient, timeout_s: float = 60) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            response = client.get("/repos/current")
            if response.status_code == 200:
                report: dict[str, Any] = response.json()
                if report["last_attempt"] is None or report["last_attempt"]["status"] != "indexing":
                    return report
            time.sleep(0.05)
        raise AssertionError(f"the ingest was still running after {timeout_s}s")

    return wait


@dataclass(frozen=True)
class UnreachableEmbedder(FakeEmbedder):
    """The fake embedder, as a hosted model whose API cannot be reached: every embedding fails."""

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        raise _unreachable()

    def embed_query(self, text: str) -> list[float]:
        raise _unreachable()


def _unreachable() -> Exception:
    from repolens.embeddings import EmbeddingFailed  # here, so collecting the tests never loads fastembed

    return EmbeddingFailed("could not reach Voyage: ConnectionRefusedError (after 3 attempts)")


@pytest.fixture(scope="session")
def fake_embedder() -> Embedder:
    return FakeEmbedder()


@pytest.fixture(scope="session")
def unreachable_embedder() -> Embedder:
    """The fake embedder's identity, so it matches a fake index, with every embedding failing."""
    return UnreachableEmbedder()


@pytest.fixture(scope="session")
def make_embedder() -> Callable[[int], Embedder]:
    """A fake embedder with the given input limit in tokens."""
    return lambda max_tokens: FakeEmbedder(max_tokens=max_tokens)


@pytest.fixture(scope="session")
def bge() -> FastEmbedEmbedder:
    """The real test model, loaded once and offline."""
    # Imported here, so collecting the tests never loads fastembed.
    from repolens.embeddings import MODELS, FastEmbedEmbedder, fetch

    return FastEmbedEmbedder(TEST_MODEL, MODELS[TEST_MODEL], fetch(TEST_MODEL, offline=True))


@pytest.fixture(scope="session")
def assert_covers() -> Callable[[str, Sequence[Chunk]], None]:
    return covers
