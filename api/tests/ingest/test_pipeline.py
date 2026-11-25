"""The ingest pipeline: fetch, scan, walk, chunk, embed and store, then swap in the new index in one step
(spec: ingest)."""

from collections.abc import Callable
from pathlib import Path

import psycopg
import pytest

from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner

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


def test_ingest_repolens_own_source(database_url: str, fake_embedder: Embedder) -> None:
    config = Settings(database_url=database_url, sources_root=REPO_ROOT)

    report = pipeline.ingest(config, "api/src", embedder=fake_embedder, scanner=GitleaksScanner())

    assert report.index is not None
    assert report.index.files > 20
    assert report.index.chunks >= report.index.files
