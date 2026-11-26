"""The answer ledger: one row per finished run, written once, never changed (m3-quality, design decision 8).

A row is committed as soon as it is written, on the run's own connection, so it is readable before the stream
ends and a later cancellation cannot roll it back. A failed write is logged and never fails the answer.
"""

import contextlib
import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

import psycopg
from psycopg import AsyncConnection
from psycopg.pq import TransactionStatus
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel

log = logging.getLogger(__name__)

COLUMNS = (
    "trace_id",
    "repo_id",
    "revision",
    "question",
    "history_turns",
    "rewritten",
    "mode",
    "outcome",
    "stop_reason",
    "error",
    "text",
    "citations",
    "dropped",
    "retrieved",
    "tools",
    "usage",
)
_JSON = frozenset({"citations", "dropped", "retrieved", "tools", "usage"})
# Built from the constant column names above, never from input.
_PLACEHOLDERS = ", ".join(["%s"] * len(COLUMNS))
INSERT = f"INSERT INTO answers ({', '.join(COLUMNS)}) VALUES ({_PLACEHOLDERS}) RETURNING id"  # noqa: S608
SELECT = f"SELECT id, created_at, {', '.join(COLUMNS)} FROM answers WHERE id = %s"  # noqa: S608


class Repo(BaseModel):
    id: int
    revision: str | None


class Record(BaseModel):
    """A ledger row as `GET /answers/{id}` serves it: the shape the web drawer is built from."""

    id: int
    created_at: datetime
    trace_id: str | None
    repo: Repo
    question: str
    history_turns: int
    rewritten: str | None
    mode: str
    outcome: str
    stop_reason: str | None
    error: str | None
    text: str | None
    citations: list[dict[str, Any]]
    dropped: list[dict[str, Any]]
    retrieved: list[dict[str, Any]]
    tools: list[dict[str, Any]]
    usage: dict[str, Any] | None


async def record(conn: AsyncConnection, build: Callable[[], dict[str, Any]]) -> int | None:
    """Build, write and commit one row, returning its id, or None when any of that failed."""
    try:
        row = build()
        if conn.info.transaction_status == TransactionStatus.INERROR:
            await conn.rollback()  # an earlier failed query left the transaction unusable
        values = [
            Jsonb(row[name]) if name in _JSON and row[name] is not None else row[name] for name in COLUMNS
        ]
        cursor = await conn.execute(INSERT, values)
        found = await cursor.fetchone()
        await conn.commit()
    # The answer was already sent, and a failed record must never break its stream. Cancellation is a
    # BaseException, so it still passes.
    except Exception as error:
        log.warning("answer not recorded", extra={"fields": {"error": type(error).__name__}})
        with contextlib.suppress(psycopg.Error):  # the connection is gone, and the pool replaces it
            await conn.rollback()
        return None
    return int(found[0]) if found else None


async def read(conn: AsyncConnection, answer_id: int) -> Record | None:
    cursor = conn.cursor(row_factory=dict_row)
    await cursor.execute(SELECT, (answer_id,))
    row = await cursor.fetchone()
    if row is None:
        return None
    row["repo"] = Repo(id=row.pop("repo_id"), revision=row.pop("revision"))
    return Record(**row)
