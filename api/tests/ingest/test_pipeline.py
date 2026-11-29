"""The ingest pipeline: fetch, scan, walk, chunk, embed and store, then swap in the new index in one step
(spec: ingest)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import psycopg
import pytest
from psycopg.types.json import Jsonb

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.chunker import CHUNKER_VERSION, Chunking
from repolens.ingest.secrets import GitleaksScanner
from repolens.ingest.sources import parse_source
from repolens.retrieval.search import vector_literal

REPO_ROOT = Path(__file__).resolve().parents[3]


def ingest(database_url: str, sources: Path, embedder: Embedder) -> pipeline.Report:
    config = Settings(database_url=database_url, sources_root=sources)
    return pipeline.ingest(config, "tiny-shop", embedder=embedder, scanner=GitleaksScanner())


def rows(database_url: str, query: str, *params: object) -> list[tuple[object, ...]]:
    with psycopg.connect(database_url) as conn:
        return conn.execute(query, params).fetchall()


def test_ingest_builds_the_index(database_url: str, sources: Path, fake_embedder: Embedder) -> None:
    report = ingest(database_url, sources, fake_embedder)

    assert report.index is not None
    assert report.last_attempt is None
    assert (report.index.status, report.index.embedder, report.index.provider) == ("ready", "fake", "local")
    assert report.index.chunker_version == CHUNKER_VERSION  # the defaults keep the plain version
    assert (report.index.files, report.index.skipped, report.index.skips_by_reason) == (10, 0, {})
    assert report.index.chunks >= report.index.files
    assert len(report.index.revision) == 64  # a local source is identified by a hash of its files
    assert rows(database_url, "SELECT count(*) FROM chunks WHERE embedding IS NOT NULL") == [
        (report.index.chunks,)
    ]


def test_reingest_replaces_index(database_url: str, sources: Path, fake_embedder: Embedder) -> None:
    first = ingest(database_url, sources, fake_embedder)
    (sources / "tiny-shop" / "app" / "extra.py").write_text("def extra() -> int:\n    return 1\n")

    second = ingest(database_url, sources, fake_embedder)

    assert first.index is not None
    assert second.index is not None
    assert second.index.revision != first.index.revision
    assert rows(database_url, "SELECT id, status FROM repos") == [(second.index.id, "ready")]
    assert rows(database_url, "SELECT DISTINCT repo_id FROM chunks") == [(second.index.id,)]
    assert rows(database_url, "SELECT count(*) FROM files WHERE path = 'app/extra.py'") == [(1,)]


def test_failed_ingest_keeps_previous_index(
    database_url: str, sources: Path, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = ingest(database_url, sources, fake_embedder)

    def broken_chunker(*_: object, **__: object) -> list[object]:
        raise RuntimeError("the chunker broke")

    monkeypatch.setattr(pipeline, "chunk_file", broken_chunker)

    report = ingest(database_url, sources, fake_embedder)

    assert first.index is not None
    assert report.index is not None
    assert (report.index.id, report.index.status) == (first.index.id, "ready")
    assert report.last_attempt is not None
    assert (report.last_attempt.status, report.last_attempt.phase) == ("failed", "chunk")
    assert report.last_attempt.error == "internal error: RuntimeError"
    assert rows(database_url, "SELECT count(*) FROM chunks WHERE repo_id = %s", first.index.id) == [
        (first.index.chunks,)
    ]


def test_failed_store_keeps_previous_index(
    database_url: str, sources: Path, fake_embedder: Embedder, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = ingest(database_url, sources, fake_embedder)
    calls = 0

    def fails_midway(vector: list[float]) -> str:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("the store broke halfway")
        return vector_literal(vector)

    monkeypatch.setattr("repolens.ingest.pipeline.vector_literal", fails_midway)

    report = ingest(database_url, sources, fake_embedder)

    assert first.index is not None
    assert report.index is not None
    assert report.index.id == first.index.id
    assert report.last_attempt is not None
    assert (report.last_attempt.status, report.last_attempt.phase) == ("failed", "store")
    assert rows(database_url, "SELECT DISTINCT repo_id FROM files") == [(first.index.id,)]
    assert rows(database_url, "SELECT DISTINCT repo_id FROM chunks") == [(first.index.id,)]


def test_attempt_ended_elsewhere_never_becomes_ready(
    database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    first = ingest(database_url, sources, fake_embedder)
    config = Settings(database_url=database_url, sources_root=sources)
    source = parse_source("tiny-shop", sources)
    with psycopg.connect(database_url) as conn:
        repo_id = pipeline.begin(conn, source, fake_embedder.model_id)
        pipeline.mark_interrupted(conn)  # as another process would, at its startup

    pipeline.run(config, repo_id, source, embedder=fake_embedder, scanner=GitleaksScanner())

    assert first.index is not None
    assert rows(database_url, "SELECT id, status, error FROM repos ORDER BY id") == [
        (first.index.id, "ready", None),
        (repo_id, "failed", "interrupted"),
    ]


def test_huge_line_is_indexed(database_url: str, sources: Path, fake_embedder: Embedder) -> None:
    # About 690 KB on one line, with 100,000 distinct words: elided for the model, and fully searchable.
    words = " ".join(f"w{number}" for number in range(100_000))
    (sources / "tiny-shop" / "words.txt").write_text(words + "\n")

    report = ingest(database_url, sources, fake_embedder)

    assert report.index is not None
    assert (report.index.files, report.index.long_lines) == (11, 1)


def test_long_line_kept_but_not_embedded(
    database_url: str, sources: Path, make_embedder: Callable[[int], Embedder]
) -> None:
    line = "var a = " + "1 + " * 400 + "1;\n"
    (sources / "tiny-shop" / "web" / "bundle.min.js").write_text(line)

    report = ingest(database_url, sources, make_embedder(256))

    assert report.index is not None
    assert (report.index.files, report.index.skipped, report.index.long_lines) == (11, 0, 1)
    stored = rows(
        database_url,
        "SELECT c.text FROM chunks c JOIN files f ON f.id = c.file_id WHERE f.path = 'web/bundle.min.js'",
    )
    assert stored == [(line,)]


def test_line_too_long_file_skipped(
    database_url: str, sources: Path, make_embedder: Callable[[int], Embedder]
) -> None:
    # A model so small that not even a header and a marker fit, so no file can be chunked.
    report = ingest(database_url, sources, make_embedder(12))

    assert report.index is not None
    assert (report.index.files, report.index.chunks) == (0, 0)
    assert report.index.skips_by_reason == {"line too long": 10}
    assert rows(database_url, "SELECT detail FROM skipped_files WHERE path = 'app/auth.py'") == [("line 1",)]


def test_a_chunking_variant_is_named_in_its_index(
    database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    config = Settings(database_url=database_url, sources_root=sources)
    variant = Chunking(budget=750, syntax=False)

    report = pipeline.ingest(
        config, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner(), chunking=variant
    )

    assert report.index is not None
    assert report.index.chunker_version == f"{CHUNKER_VERSION}+lines-750"
    kinds = rows(
        database_url,
        "SELECT DISTINCT c.kind FROM chunks c JOIN files f ON f.id = c.file_id"
        " WHERE c.repo_id = %s AND f.path = %s",
        report.index.id,
        "app/orders.py",
    )
    assert kinds == [("window",)]


def test_report_lists_the_suggestions(database_url: str, sources: Path, fake_embedder: Embedder) -> None:
    report = ingest(database_url, sources, fake_embedder)

    # tiny-shop has app/auth.py, web/src/api.ts and app/db.py: the overview, then those three rules in order.
    assert report.index is not None
    assert report.index.suggestions == [
        "What does this repository do, and where does it start?",
        "How does authentication work?",
        "Which API endpoints exist, and where are they defined?",
        "How is data stored and read?",
    ]


def test_report_of_an_older_index_has_no_suggestions() -> None:
    # An index made before suggestions existed has none in its counts record.
    counts = {"files": 1, "skipped": 0, "chunks": 1, "long_lines": 0, "skips_by_reason": {}}
    counts |= {"flags_by_kind": {}, "flagged_files": []}
    fields = {"id": 1, "source": "/sources/x", "provider": "local", "revision": "r", "status": "ready"}
    fields |= {"embedder": "e", "chunker_version": "3", "finished_at": "2026-11-26T09:00:00Z"}

    assert pipeline.IndexReport(**fields, **counts).suggestions == []


def test_ingest_repolens_own_source(database_url: str, fake_embedder: Embedder) -> None:
    config = Settings(database_url=database_url, sources_root=REPO_ROOT)

    report = pipeline.ingest(config, "api/src", embedder=fake_embedder, scanner=GitleaksScanner())

    assert report.index is not None
    assert report.index.files > 20
    assert report.index.chunks >= report.index.files


class FinishesAfterFirstRead:
    """A connection on which another session swaps the attempt in right after the first statement runs, as a
    concurrent ingest's store can."""

    def __init__(self, conn: psycopg.Connection[Any], finish: Callable[[], None]) -> None:
        self._conn, self._finish, self._reads = conn, finish, 0

    def cursor(self, **options: Any) -> Any:
        inner, outer = self._conn.cursor(**options), self

        class Reader:
            def __enter__(self) -> "Reader":
                inner.__enter__()
                return self

            def __exit__(self, *exc: object) -> None:
                inner.__exit__(*exc)

            def execute(self, *args: Any, **kwargs: Any) -> Any:
                result = inner.execute(*args, **kwargs)
                outer._reads += 1
                if outer._reads == 1:
                    outer._finish()
                return result

        return Reader()


def test_report_reads_one_snapshot(database_url: str, sources: Path, fake_embedder: Embedder) -> None:
    source = parse_source("tiny-shop", sources)
    with psycopg.connect(database_url) as conn:
        repo_id = pipeline.begin(conn, source, fake_embedder.model_id)

    def swap_in() -> None:
        with psycopg.connect(database_url) as other:
            other.execute(
                "UPDATE repos SET status = 'ready', revision = 'r', finished_at = now(), counts = %s"
                " WHERE id = %s",
                (
                    Jsonb(
                        {
                            "files": 0,
                            "skipped": 0,
                            "chunks": 0,
                            "long_lines": 0,
                            "skips_by_reason": {},
                            "flags_by_kind": {},
                            "flagged_files": [],
                        }
                    ),
                    repo_id,
                ),
            )

    with psycopg.connect(database_url) as conn:
        found = pipeline.report(cast(Any, FinishesAfterFirstRead(conn, swap_in)))

    assert found is not None
    # One snapshot: before the swap, the attempt is still running. Never "ready" with no index beside it.
    assert found.index is None
    assert found.last_attempt is not None
    assert found.last_attempt.status == "indexing"
