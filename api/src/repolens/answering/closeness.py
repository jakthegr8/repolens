"""A retrieved chunk's lines, each with its own cosine similarity to the text the answer's first search
embedded (chunk-closeness, design decisions 1 to 3). The drawer shades each line by it, so a reader sees which
lines of a chunk are closest to the question.
"""

import asyncio
import math
from collections.abc import Sequence
from typing import Any

from psycopg import AsyncConnection
from pydantic import BaseModel

from repolens.answering.ledger import Record
from repolens.answering.sources import file_lines
from repolens.embeddings import Embedder
from repolens.guardrails.flags import show_hidden
from repolens.retrieval.search import EmbedderMismatch

QUERY_CHARS = 1000  # the first search cuts its query here, so the lines are compared with the same text


class LinesGone(LookupError):
    """The index the answer used was replaced by a later ingest, and its chunks with it."""


class Line(BaseModel):
    number: int
    text: str  # hidden and control characters written as <U+XXXX>
    similarity: float | None  # None for a blank line, or one longer than the model's input


class ChunkLines(BaseModel):
    """`GET /answers/{id}/chunks/{position}`."""

    path: str
    start_line: int
    end_line: int
    compared_with: str
    lines: list[Line]


async def chunk_lines(
    conn: AsyncConnection, embedder: Embedder, record: Record, hit: dict[str, Any]
) -> ChunkLines:
    """The lines of `hit`, a chunk the answer `record` retrieved, each with its similarity to the text the
    answer's first search embedded. Raises LinesGone when that index is no longer the ready one."""
    found = await (
        await conn.execute(
            "SELECT r.embedder, c.text FROM repos r JOIN chunks c ON c.repo_id = r.id"
            " JOIN files f ON f.id = c.file_id WHERE r.id = %s AND r.status = 'ready'"
            " AND f.path = %s AND c.start_line = %s AND c.end_line = %s",
            (record.repo.id, hit["path"], hit["start_line"], hit["end_line"]),
        )
    ).fetchone()
    if found is None:
        raise LinesGone(f"the index answer {record.id} used was replaced, and its chunks with it")
    built_with, text = found
    if built_with != embedder.model_id:
        raise EmbedderMismatch(
            f"the index was built with {built_with}, but {embedder.model_id} is configured;"
            " re-ingest to compare"
        )
    compared_with = (record.rewritten or record.question)[:QUERY_CHARS]
    lines = file_lines(text)
    # A blank line is not embedded, nor is one the model cannot read whole, which the index replaced with a
    # marker.
    embedded = [
        i
        for i, line in enumerate(lines)
        if line.strip() and embedder.count_tokens(line) <= embedder.max_tokens
    ]
    similarities = await asyncio.to_thread(
        _similarities, embedder, compared_with, [lines[i] for i in embedded]
    )
    by_line = dict(zip(embedded, similarities, strict=True))
    return ChunkLines(
        path=hit["path"],
        start_line=hit["start_line"],
        end_line=hit["end_line"],
        compared_with=compared_with,
        lines=[
            Line(number=hit["start_line"] + i, text=show_hidden(line), similarity=by_line.get(i))
            for i, line in enumerate(lines)
        ],
    )


def _similarities(embedder: Embedder, query: str, lines: Sequence[str]) -> list[float | None]:
    """Model inference, so it runs off the event loop."""
    if not lines:
        return []
    asked = embedder.embed_query(query)
    return [_cosine(asked, vector) for vector in embedder.embed_documents(lines)]


def _cosine(a: Sequence[float], b: Sequence[float]) -> float | None:
    """None when either vector is zero, since it has no angle."""
    norms = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norms if norms else None
