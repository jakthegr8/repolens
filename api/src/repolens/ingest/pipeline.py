"""The ingest pipeline: fetch a source, scan it for secrets, walk, chunk and embed it, then store the new
index and retire the old one in a single transaction.

`begin` claims the one ingest slot, and `run` does the work. `ingest` does both, then reports, for the command
line and the tests. A failure is recorded on the attempt's row, and the index being served is never touched.
"""

import hashlib
import logging
import tempfile
import traceback
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import psycopg
from opentelemetry import trace
from opentelemetry.trace import Span, Tracer
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from repolens.config import Settings
from repolens.embeddings import Embedder, EmbeddingFailed, ModelMissing, UnknownModel
from repolens.ingest.chunker import (
    CHUNKER_VERSION,
    DEFAULT_CHUNKING,
    Chunk,
    Chunking,
    LineTooLong,
    chunk_file,
)
from repolens.ingest.secrets import ScanError, SecretScanner
from repolens.ingest.sources import GithubSource, Source, SourceError, clone, parse_source
from repolens.ingest.suggestions import suggestions
from repolens.ingest.walker import Skip, SourceFile, Walk, WalkError, walk
from repolens.retrieval.search import searchable, vector_literal

logger = logging.getLogger(__name__)


class AttemptEnded(RuntimeError):
    """Another process ended this attempt, so its index must not be swapped in."""


# Errors whose messages RepoLens wrote itself and that name no file content, so the report may show them.
_EXPLAINED = (SourceError, ScanError, WalkError, ModelMissing, UnknownModel, EmbeddingFailed, AttemptEnded)
_NUL = chr(0)  # Postgres text cannot hold it; the walker only looks for it in a file's first bytes


class IngestBusy(RuntimeError):
    """Another ingest holds the one slot."""


class IndexReport(BaseModel):
    id: int
    source: str
    provider: str
    revision: str
    status: str
    embedder: str
    chunker_version: str
    files: int
    skipped: int
    chunks: int
    long_lines: int  # kept and searchable, but left out of their embeddings
    skips_by_reason: dict[str, int]
    flags_by_kind: dict[str, int]
    flagged_files: list[str]
    # An index made before suggestions existed has none in its counts.
    suggestions: list[str] = []
    finished_at: datetime


class Attempt(BaseModel):
    id: int
    source: str
    status: str
    phase: str | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class Report(BaseModel):
    """`GET /repos/current`: the index being served, and the latest attempt when it is another one."""

    index: IndexReport | None
    last_attempt: Attempt | None


def ingest(
    settings: Settings,
    raw_source: str,
    *,
    embedder: Embedder,
    scanner: SecretScanner,
    tracer: Tracer | None = None,
    chunking: Chunking = DEFAULT_CHUNKING,
) -> Report:
    """Ingest in the foreground and return the report. Raises SourceError or IngestBusy before starting."""
    source = parse_source(raw_source, settings.sources_root)
    with psycopg.connect(settings.database_url) as conn:
        repo_id = begin(conn, source, embedder.model_id, chunking.version)
    run(settings, repo_id, source, embedder=embedder, scanner=scanner, tracer=tracer, chunking=chunking)
    with psycopg.connect(settings.database_url) as conn:
        found = report(conn)
    assert found is not None, "the attempt's own row exists"  # noqa: S101 - an invariant, not input checking
    return found


def begin(
    conn: psycopg.Connection[Any],
    source: Source,
    embedder_id: str,
    chunker_version: str = CHUNKER_VERSION,
) -> int:
    """Record a new attempt in `indexing`. The database allows one such row, so a second ingest fails here."""
    if isinstance(source, GithubSource):
        provider, owner, name = "github", source.owner, source.name
    else:
        provider, owner, name = "local", None, None
    try:
        row = conn.execute(
            "INSERT INTO repos (source, provider, owner, name, status, phase, embedder, chunker_version)"
            " VALUES (%s, %s, %s, %s, 'indexing', 'fetch', %s, %s) RETURNING id",
            (_describe(source), provider, owner, name, embedder_id, chunker_version),
        ).fetchone()
        conn.commit()
    except psycopg.errors.UniqueViolation as busy:
        conn.rollback()
        raise IngestBusy("an ingest is already running") from busy
    assert row is not None  # noqa: S101 - INSERT ... RETURNING returns the row
    repo_id: int = row[0]
    return repo_id


def run(
    settings: Settings,
    repo_id: int,
    source: Source,
    *,
    embedder: Embedder,
    scanner: SecretScanner,
    tracer: Tracer | None = None,
    chunking: Chunking = DEFAULT_CHUNKING,
) -> None:
    """Build the index for attempt `repo_id` and swap it in. Failures are recorded on the row, not raised."""
    tracer = tracer or trace.get_tracer(__name__)
    with (
        psycopg.connect(settings.database_url, autocommit=True) as conn,
        tracer.start_as_current_span("ingest", record_exception=False) as span,
    ):
        span.set_attribute("repo.id", repo_id)
        try:
            _build(conn, settings, repo_id, source, embedder, scanner, tracer, chunking)
        # The job's boundary: every failure ends this attempt, and only this attempt.
        except Exception as error:
            reason = failure_reason(error, repo_id)
            span.set_status(trace.StatusCode.ERROR, reason)
            fail(conn, repo_id, reason)


def failure_reason(error: Exception, repo_id: int) -> str:
    """Log a failed attempt and return the reason to record. RepoLens's own messages name no file content. Any
    other error is reduced to its type and the frames that raised it, since a library's message could quote
    repository content."""
    if isinstance(error, _EXPLAINED):
        logger.warning("ingest failed", extra={"fields": {"repo_id": repo_id, "reason": str(error)}})
        return str(error)
    reason = f"internal error: {type(error).__name__}"
    frames = traceback.extract_tb(error.__traceback__)[-5:]
    where = [f"{Path(frame.filename).name}:{frame.lineno} {frame.name}" for frame in frames]
    logger.error("ingest failed", extra={"fields": {"repo_id": repo_id, "reason": reason, "where": where}})
    return reason


def fail(conn: psycopg.Connection[Any], repo_id: int, reason: str) -> None:
    """End a running attempt. An attempt already ended, by startup recovery in another process, keeps its own
    reason."""
    conn.execute(
        "UPDATE repos SET status = 'failed', error = %s, finished_at = now()"
        " WHERE id = %s AND status = 'indexing'",
        (reason, repo_id),
    )
    conn.commit()


def mark_interrupted(conn: psycopg.Connection[Any]) -> int:
    """Fail every attempt still in `indexing`. Called at startup, when no ingest of this process can be
    running."""
    cursor = conn.execute(
        "UPDATE repos SET status = 'failed', error = 'interrupted', finished_at = now()"
        " WHERE status = 'indexing'"
    )
    conn.commit()
    return cursor.rowcount


def report(conn: psycopg.Connection[Any]) -> Report | None:
    with conn.cursor(row_factory=dict_row) as cursor:
        return _report(cursor.execute(_REPORT).fetchall())


async def report_async(conn: psycopg.AsyncConnection[Any]) -> Report | None:
    async with conn.cursor(row_factory=dict_row) as cursor:
        return _report(await (await cursor.execute(_REPORT)).fetchall())


# One statement, so one snapshot: a swap committed between two separate reads could show the latest
# attempt as ready with no index beside it.
_REPORT = (
    "SELECT id, source, provider, revision, status, phase, error, embedder, chunker_version, counts,"
    " created_at, finished_at FROM repos WHERE status = 'ready' OR id = (SELECT max(id) FROM repos)"
)
_INDEX_FIELDS = (
    "id",
    "source",
    "provider",
    "revision",
    "status",
    "embedder",
    "chunker_version",
    "finished_at",
)
_ATTEMPT_FIELDS = ("id", "source", "status", "phase", "error", "created_at", "finished_at")


def _report(rows: list[dict[str, Any]]) -> Report | None:
    if not rows:
        return None
    ready = next((row for row in rows if row["status"] == "ready"), None)
    latest = max(rows, key=lambda row: int(row["id"]))
    index = IndexReport(**{key: ready[key] for key in _INDEX_FIELDS}, **ready["counts"]) if ready else None
    attempt = Attempt(**{key: latest[key] for key in _ATTEMPT_FIELDS}) if latest is not ready else None
    return Report(index=index, last_attempt=attempt)


def _describe(source: Source) -> str:
    return (
        f"https://github.com/{source.owner}/{source.name}"
        if isinstance(source, GithubSource)
        else str(source.path)
    )


@contextmanager
def _phase(conn: psycopg.Connection[Any], tracer: Tracer, repo_id: int, name: str) -> Iterator[Span]:
    """Record the phase for progress reports, and trace it. Exceptions are not copied into spans, since their
    messages could quote repository content."""
    conn.execute("UPDATE repos SET phase = %s WHERE id = %s", (name, repo_id))
    with tracer.start_as_current_span(f"ingest.{name}", record_exception=False) as span:
        yield span


def _build(
    conn: psycopg.Connection[Any],
    settings: Settings,
    repo_id: int,
    source: Source,
    embedder: Embedder,
    scanner: SecretScanner,
    tracer: Tracer,
    chunking: Chunking,
) -> None:
    with tempfile.TemporaryDirectory(prefix="repolens-") as scratch:
        with _phase(conn, tracer, repo_id, "fetch") as span:
            root, revision = _fetch(source, Path(scratch), settings)
            span.set_attribute("provider", "github" if revision else "local")
        with _phase(conn, tracer, repo_id, "scan") as span:
            secrets = scanner.scan(root)
            span.set_attribute("findings", len(secrets))
        with _phase(conn, tracer, repo_id, "walk") as span:
            tree = walk(
                root, secrets=secrets, max_file_bytes=settings.max_file_bytes, max_files=settings.max_files
            )
            span.set_attribute("files", len(tree.files))
            span.set_attribute("skipped", len(tree.skipped))
    # The walk read every kept file into memory, so the checkout is gone from here on.
    with _phase(conn, tracer, repo_id, "chunk") as span:
        files, skipped, chunks = _chunk(tree, embedder, chunking)
        span.set_attribute("files", len(files))
        span.set_attribute("chunks", len(chunks))
        span.set_attribute("skipped", len(skipped) - len(tree.skipped))
    with _phase(conn, tracer, repo_id, "embed") as span:
        # shortcut: every vector is held in memory until the store phase; stream them for large repositories.
        vectors = embedder.embed_documents([chunk.document for _, chunk in chunks])
        span.set_attribute("chunks", len(vectors))
        span.set_attribute("model", embedder.model_id)
    with _phase(conn, tracer, repo_id, "store") as span:
        _store(
            conn,
            repo_id,
            revision or _content_hash(files),
            embedder.model_id,
            files,
            skipped,
            chunks,
            vectors,
        )
        span.set_attribute("files", len(files))
        span.set_attribute("chunks", len(chunks))


def _fetch(source: Source, scratch: Path, settings: Settings) -> tuple[Path, str | None]:
    """The folder to index, and the commit SHA for a GitHub source. A local source gets a content hash
    later."""
    if isinstance(source, GithubSource):
        checkout = scratch / "checkout"
        revision = clone(
            source, checkout, timeout_s=settings.clone_timeout_s, max_bytes=settings.clone_max_bytes
        )
        return checkout, revision
    return source.path, None


def _chunk(
    tree: Walk, embedder: Embedder, chunking: Chunking
) -> tuple[list[SourceFile], list[Skip], list[tuple[int, Chunk]]]:
    """The files that yield chunks, every skip, and each chunk paired with its file's index in `files`."""
    files: list[SourceFile] = []
    skipped = list(tree.skipped)
    chunks: list[tuple[int, Chunk]] = []
    for file in tree.files:
        if _NUL in file.text:
            skipped.append(Skip(file.path, "binary"))
            continue
        try:
            pieces = chunk_file(
                file.path, file.text, embedder, budget=chunking.budget, syntax=chunking.syntax
            )
        except LineTooLong as too_long:
            skipped.append(Skip(file.path, "line too long", f"line {too_long.line}"))
            continue
        chunks += [(len(files), piece) for piece in pieces]
        files.append(file)
    return files, skipped, chunks


def _content_hash(files: list[SourceFile]) -> str:
    """A local source's revision: a hash over the kept files' paths and contents."""
    digest = hashlib.sha256()
    for file in sorted(files, key=lambda kept: kept.path):
        digest.update(f"{file.path}\n{file.sha256}\n".encode())
    return digest.hexdigest()


def _store(
    conn: psycopg.Connection[Any],
    repo_id: int,
    revision: str,
    embedder_id: str,
    files: list[SourceFile],
    skipped: list[Skip],
    chunks: list[tuple[int, Chunk]],
    vectors: list[list[float]],
) -> None:
    """Write the new index, delete the old one and mark the new one ready, all in one transaction."""
    counts = {
        "files": len(files),
        "skipped": len(skipped),
        "chunks": len(chunks),
        "long_lines": sum(chunk.elided for _, chunk in chunks),
        "skips_by_reason": dict(Counter(skip.reason for skip in skipped)),
        "flags_by_kind": dict(Counter(flag for _, chunk in chunks for flag in chunk.flags)),
        "flagged_files": sorted({files[index].path for index, chunk in chunks if chunk.flags}),
        "suggestions": suggestions([file.path for file in files]),
    }
    with conn.transaction(), conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO files (repo_id, path, content, line_count, sha256)"
            " VALUES (%s, %s, %s, %s, %s) RETURNING id",
            [(repo_id, file.path, file.text, file.line_count, file.sha256) for file in files],
            returning=True,
        )
        file_ids = []
        for _ in cursor.results():
            row = cursor.fetchone()
            assert row is not None  # noqa: S101 - each INSERT ... RETURNING returns its row
            file_ids.append(row[0])
        cursor.executemany(
            "INSERT INTO skipped_files (repo_id, path, reason, detail) VALUES (%s, %s, %s, %s)",
            [(repo_id, skip.path, skip.reason, skip.detail) for skip in skipped],
        )
        cursor.executemany(
            "INSERT INTO chunks (repo_id, file_id, start_line, end_line, symbol, kind, parent, part, header,"
            " text, flags, search, embedding)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, to_tsvector('english', %s), %s::vector)",
            [
                (
                    repo_id,
                    file_ids[index],
                    chunk.start_line,
                    chunk.end_line,
                    ", ".join(chunk.symbols) or None,
                    chunk.kind,
                    chunk.parent,
                    chunk.part,
                    chunk.header,
                    chunk.text,
                    list(chunk.flags),
                    searchable(chunk.full_text),
                    vector_literal(vector),
                )
                for (index, chunk), vector in zip(chunks, vectors, strict=True)
            ],
        )
        cursor.execute("DELETE FROM repos WHERE status = 'ready'")
        cursor.execute(
            "UPDATE repos SET status = 'ready', phase = NULL, revision = %s, embedder = %s, counts = %s,"
            " finished_at = now() WHERE id = %s AND status = 'indexing'",
            (revision, embedder_id, Jsonb(counts), repo_id),
        )
        if cursor.rowcount != 1:  # rolls the whole swap back, so the served index stays
            raise AttemptEnded("the attempt was ended elsewhere, so its index was discarded")
