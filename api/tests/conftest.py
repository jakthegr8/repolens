"""Shared fixtures: the API bound to the test database or to an address where nothing listens, throwaway
databases for tests that need a schema of their own, and a fake embedding model."""

from __future__ import annotations

import hashlib
import itertools
import math
import os
import re
import uuid
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from repolens.config import Settings
from repolens.ingest.walker import line_count
from repolens.main import create_app

if TYPE_CHECKING:
    from repolens.embeddings import Embedder
    from repolens.ingest.chunker import Chunk, TokenCounter

TEST_DATABASE_URL = os.environ.get(
    "REPOLENS_TEST_DATABASE_URL", "postgresql://repolens:repolens@127.0.0.1:5433/repolens"
)
# Nothing listens on port 1, so every connection attempt is refused at once.
UNREACHABLE_DATABASE_URL = "postgresql://repolens:repolens@127.0.0.1:1/repolens"


def _client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def client() -> Iterator[TestClient]:
    yield from _client(Settings(database_url=TEST_DATABASE_URL))


@pytest.fixture
def client_without_db() -> Iterator[TestClient]:
    yield from _client(Settings(database_url=UNREACHABLE_DATABASE_URL, db_check_timeout_s=0.5))


@pytest.fixture
def fresh_database_url() -> Iterator[str]:
    """An empty database of its own on the test server, dropped afterwards."""
    name = f"repolens_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    yield make_conninfo(TEST_DATABASE_URL, dbname=name)
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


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
def fake_embedder() -> Embedder:
    return FakeEmbedder()


@pytest.fixture(scope="session")
def assert_covers() -> Callable[[str, Sequence[Chunk]], None]:
    return covers
