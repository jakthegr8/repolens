"""Search the active index: dense by exact cosine distance, full-text by any word of the query, or both fused.

The helpers that shape the index for search (`searchable`, `vector_literal`) live here too, so the ingest
pipeline writes exactly what these queries read.
"""

import asyncio
import re
from typing import Literal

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


class SearchResults(BaseModel):
    mode: str
    hits: list[Hit]


class NoIndex(LookupError):
    """No repository is indexed yet."""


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


async def search(conn: AsyncConnection, embedder: Embedder, request: SearchRequest) -> SearchResults:
    active = await (
        await conn.execute(
            "SELECT id, provider, owner, name, revision, embedder FROM repos WHERE status = 'ready'"
        )
    ).fetchone()
    if active is None:
        raise NoIndex("no repository is indexed")
    repo_id, provider, owner, name, revision, built_with = active
    if built_with != embedder.model_id:
        raise EmbedderMismatch(
            f"the index was built with {built_with}, but {embedder.model_id} is configured;"
            " re-ingest to search"
        )

    depth = CANDIDATES if request.mode == "hybrid" else request.k
    dense = await _dense(conn, embedder, repo_id, request.q, depth) if request.mode != "fts" else []
    fts = await _fts(conn, repo_id, request.q, depth) if request.mode != "dense" else []
    if request.mode == "hybrid":
        fused = fuse(dense=[chunk_id for chunk_id, _ in dense], fts=[chunk_id for chunk_id, _ in fts])
        ranked = [(hit.chunk_id, hit.score, hit.dense_rank, hit.fts_rank) for hit in fused[: request.k]]
    else:
        ranked = [(chunk_id, score, None, None) for chunk_id, score in dense or fts]

    rows = await (
        await conn.execute(
            "SELECT c.id, f.path, c.start_line, c.end_line, c.symbol, c.kind, c.flags"
            " FROM chunks c JOIN files f ON f.id = c.file_id WHERE c.id = ANY(%s)",
            ([chunk_id for chunk_id, *_ in ranked],),
        )
    ).fetchall()
    details = {row[0]: row for row in rows}
    source = GithubSource(owner=owner, name=name) if provider == "github" else None
    hits = []
    for rank, (chunk_id, score, dense_rank, fts_rank) in enumerate(ranked, start=1):
        _, path, start, end, symbol, kind, flags = details[chunk_id]
        link = permalink(source, revision=revision, path=path, start=start, end=end) if source else None
        hits.append(
            Hit(
                chunk_id=chunk_id,
                path=path,
                start_line=start,
                end_line=end,
                symbol=symbol,
                kind=kind,
                flags=flags,
                permalink=link,
                rank=rank,
                score=score,
                dense_rank=dense_rank,
                fts_rank=fts_rank,
            )
        )
    return SearchResults(mode=request.mode, hits=hits)


async def _dense(
    conn: AsyncConnection, embedder: Embedder, repo_id: int, q: str, depth: int
) -> list[tuple[int, float]]:
    vector = await asyncio.to_thread(embedder.embed_query, q)  # model inference, off the event loop
    rows = await (
        await conn.execute(
            "SELECT id, embedding <=> %s::vector AS distance FROM chunks WHERE repo_id = %s"
            " ORDER BY distance, id LIMIT %s",
            (vector_literal(vector), repo_id, depth),
        )
    ).fetchall()
    return [(chunk_id, 1 - distance) for chunk_id, distance in rows]  # cosine similarity


async def _fts(conn: AsyncConnection, repo_id: int, q: str, depth: int) -> list[tuple[int, float]]:
    # plainto_tsquery joins the query's words with AND; turning that into OR lets a whole question match a
    # chunk that holds only some of its words, and ts_rank_cd then favours chunks covering more of them.
    rows = await (
        await conn.execute(
            "SELECT c.id, ts_rank_cd(c.search, q.query) AS score"
            " FROM chunks c,"
            " (SELECT replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery AS query) q"
            " WHERE c.repo_id = %s AND c.search @@ q.query ORDER BY score DESC, c.id LIMIT %s",
            (searchable(q), repo_id, depth),
        )
    ).fetchall()
    return [(chunk_id, float(score)) for chunk_id, score in rows]
