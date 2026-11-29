"""Search the active index: dense by exact cosine distance, full-text by any word of the query, or both fused.

The helpers that shape the index for search (`searchable`, `vector_literal`) live here too, so the ingest
pipeline writes exactly what these queries read.
"""

import asyncio
import re
from typing import Literal, NamedTuple

from psycopg import AsyncConnection
from pydantic import BaseModel, Field, field_validator

from repolens.embeddings import Embedder
from repolens.ingest.sources import GithubSource, permalink
from repolens.retrieval.fusion import fuse

CANDIDATES = 50  # parameter: how deep each list goes before hybrid fusion

# Identifiers with an inner capital: verifyToken, OrderSummary, HTTPException.
_MIXED_CASE = re.compile(r"[A-Za-z][a-z0-9]*(?:[A-Z][a-z0-9]*)+")
_WORD_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


class SearchRequest(BaseModel):
    """The query travels in the body, so it never reaches URLs, access logs or traces."""

    q: str = Field(min_length=1, max_length=1000)
    mode: Literal["hybrid", "dense", "fts"] = "hybrid"
    k: int = Field(default=10, ge=1, le=50)

    @field_validator("q")
    @classmethod
    def has_words(cls, q: str) -> str:
        if not q.strip():
            raise ValueError("the query is blank")
        if chr(0) in q:  # Postgres text cannot hold it
            raise ValueError("the query contains a NUL character")
        return q


class Hit(BaseModel):
    chunk_id: int
    path: str
    start_line: int
    end_line: int
    symbol: str | None
    kind: str
    flags: list[str]
    permalink: str | None
    rank: int
    score: float
    dense_rank: int | None = None  # set in hybrid mode, when the chunk is in the dense list
    fts_rank: int | None = None  # set in hybrid mode, when the chunk is in the full-text list
    similarity: float | None = None  # cosine similarity to the query; None in fts mode, which embeds nothing


class SearchResults(BaseModel):
    mode: str
    hits: list[Hit]


class NoIndex(LookupError):
    """No repository is indexed yet."""


class IndexChanged(NoIndex):
    """The index a question started with was replaced by a finished ingest."""

    def __init__(self) -> None:
        super().__init__("the index changed during this question; ask the question again")


class EmbedderMismatch(RuntimeError):
    """The index was built with a different embedding model from the one configured now."""


def searchable(text: str) -> str:
    """What full-text search indexes: the text, plus each mixed-case identifier split into its words, so
    `verifyToken` matches "verify token". Postgres already splits snake_case at the underscores."""
    words = {_WORD_BOUNDARY.sub(" ", identifier) for identifier in _MIXED_CASE.findall(text)}
    return f"{text}\n{' '.join(sorted(words))}" if words else text


def vector_literal(vector: list[float]) -> str:
    """A vector in pgvector's text form."""
    return "[" + ",".join(map(repr, vector)) + "]"


async def search(
    conn: AsyncConnection, embedder: Embedder, request: SearchRequest, *, repo_id: int | None = None
) -> SearchResults:
    """Searches the ready index, or with `repo_id`, only that index, which a question pins when it starts."""
    query = "SELECT id, provider, owner, name, revision, embedder FROM repos WHERE status = 'ready'"
    if repo_id is None:
        active = await (await conn.execute(query)).fetchone()
    else:
        active = await (await conn.execute(query + " AND id = %s", (repo_id,))).fetchone()
    if active is None:
        raise NoIndex("no repository is indexed") if repo_id is None else IndexChanged()
    repo_id, provider, owner, name, revision, built_with = active
    if built_with != embedder.model_id:
        raise EmbedderMismatch(
            f"the index was built with {built_with}, but {embedder.model_id} is configured;"
            " re-ingest to search"
        )

    depth = CANDIDATES if request.mode == "hybrid" else request.k
    vector = None
    if request.mode != "fts":  # model inference, off the event loop
        vector = await asyncio.to_thread(embedder.embed_query, request.q)
    dense = await _dense(conn, vector, repo_id, depth) if vector is not None else []
    fts = await _fts(conn, repo_id, request.q, depth) if request.mode != "dense" else []
    # Each list carries its chunks' details, so an index swap between the queries cannot leave a hit without.
    details = {row.chunk_id: row for row in [*dense, *fts]}
    similarity = {row.chunk_id: row.score for row in dense}  # a dense row's score is its cosine similarity
    if request.mode == "hybrid":
        fused = fuse(dense=[row.chunk_id for row in dense], fts=[row.chunk_id for row in fts])
        ranked = [(hit.chunk_id, hit.score, hit.dense_rank, hit.fts_rank) for hit in fused[: request.k]]
        missing = [chunk_id for chunk_id, *_ in ranked if chunk_id not in similarity]
        if missing and vector is not None:  # chunks only full-text search found
            similarity |= await _similarities(conn, vector, repo_id, missing)
    else:
        ranked = [(row.chunk_id, row.score, None, None) for row in dense or fts]

    source = GithubSource(owner=owner, name=name) if provider == "github" else None
    hits = []
    for rank, (chunk_id, score, dense_rank, fts_rank) in enumerate(ranked, start=1):
        row = details[chunk_id]
        link = (
            permalink(source, revision=revision, path=row.path, start=row.start_line, end=row.end_line)
            if source
            else None
        )
        hits.append(
            Hit(
                chunk_id=chunk_id,
                path=row.path,
                start_line=row.start_line,
                end_line=row.end_line,
                symbol=row.symbol,
                kind=row.kind,
                flags=row.flags,
                permalink=link,
                rank=rank,
                score=score,
                dense_rank=dense_rank,
                fts_rank=fts_rank,
                similarity=similarity.get(chunk_id),
            )
        )
    return SearchResults(mode=request.mode, hits=hits)


class _Row(NamedTuple):
    chunk_id: int
    path: str
    start_line: int
    end_line: int
    symbol: str | None
    kind: str
    flags: list[str]
    score: float


async def _dense(conn: AsyncConnection, vector: list[float], repo_id: int, depth: int) -> list[_Row]:
    rows = await (
        await conn.execute(
            "SELECT c.id, f.path, c.start_line, c.end_line, c.symbol, c.kind, c.flags,"
            " c.embedding <=> %s::vector AS distance"
            " FROM chunks c JOIN files f ON f.id = c.file_id"
            " WHERE c.repo_id = %s ORDER BY distance, c.id LIMIT %s",
            (vector_literal(vector), repo_id, depth),
        )
    ).fetchall()
    return [_Row._make((*row[:-1], 1 - row[-1])) for row in rows]  # the score is cosine similarity


async def _similarities(
    conn: AsyncConnection, vector: list[float], repo_id: int, ids: list[int]
) -> dict[int, float]:
    """The cosine similarity to `vector` of the given chunks, from that index only."""
    rows = await (
        await conn.execute(
            "SELECT c.id, c.embedding <=> %s::vector FROM chunks c WHERE c.repo_id = %s AND c.id = ANY(%s)",
            (vector_literal(vector), repo_id, ids),
        )
    ).fetchall()
    return {chunk_id: 1 - distance for chunk_id, distance in rows}  # as the dense list computes it


async def _fts(conn: AsyncConnection, repo_id: int, q: str, depth: int) -> list[_Row]:
    # plainto_tsquery joins the query's words with AND; turning that into OR lets a whole question match a
    # chunk that holds only some of its words, and ts_rank_cd then favours chunks covering more of them.
    rows = await (
        await conn.execute(
            "SELECT c.id, f.path, c.start_line, c.end_line, c.symbol, c.kind, c.flags,"
            " ts_rank_cd(c.search, q.query) AS score"
            " FROM chunks c JOIN files f ON f.id = c.file_id,"
            " (SELECT replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery AS query) q"
            " WHERE c.repo_id = %s AND c.search @@ q.query ORDER BY score DESC, c.id LIMIT %s",
            (searchable(q), repo_id, depth),
        )
    ).fetchall()
    return [_Row._make((*row[:-1], float(row[-1]))) for row in rows]


class ChunkRow(NamedTuple):
    chunk_id: int
    path: str
    start_line: int
    end_line: int
    text: str
    flags: list[str]


async def chunks_by_id(conn: AsyncConnection, repo_id: int, ids: list[int]) -> list[ChunkRow]:
    """The chunks' text and lines, in the order of `ids`, from that index only."""
    rows = await (
        await conn.execute(
            "SELECT c.id, f.path, c.start_line, c.end_line, c.text, c.flags"
            " FROM chunks c JOIN files f ON f.id = c.file_id WHERE c.repo_id = %s AND c.id = ANY(%s)",
            (repo_id, ids),
        )
    ).fetchall()
    by_id = {row[0]: ChunkRow._make(row) for row in rows}
    return [by_id[chunk_id] for chunk_id in ids if chunk_id in by_id]
