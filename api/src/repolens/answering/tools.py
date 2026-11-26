"""The three tools the model reads the index with, and the dispatcher that runs them (design decision 7).

Tools read only the index in Postgres, for the repository fixed when the question started: no file is
opened, no process runs and nothing reaches the network. Every failure becomes an error result the model can
act on, and every result fits the character cap by construction, so no block is ever cut in half.
"""

from __future__ import annotations

import asyncio
import difflib
import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal

import psycopg
from psycopg import AsyncConnection
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from repolens.answering.budgets import Budgets
from repolens.answering.sources import Sources, TagCollision, file_lines
from repolens.embeddings import Embedder
from repolens.retrieval.search import IndexChanged, SearchRequest, chunks_by_id, search

log = logging.getLogger(__name__)

_LIMITS = Budgets()  # the schema's limits are the default budgets, so the prompt version tracks them
_WINDOWS_DRIVE = re.compile(r"^[A-Za-z]:")


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SearchCode(_Input):
    """Search the indexed repository. Returns the best matching chunks as source blocks with line numbers.
    The mode hybrid, the default, combines meaning and exact words; dense matches meaning; fts matches words
    and identifiers."""

    query: str = Field(min_length=1, max_length=500)
    mode: Literal["hybrid", "dense", "fts"] = "hybrid"
    k: int = Field(default=_LIMITS.search_k, ge=1, le=_LIMITS.search_k_max)

    @field_validator("query")
    @classmethod
    def _readable(cls, query: str) -> str:
        if not query.strip() or "\x00" in query:
            raise ValueError("the query needs words")
        return query


class OpenFile(_Input):
    """Read lines of an indexed file as a source block with line numbers, at most 200 lines per call. Use it
    to see the code around a search result."""

    path: str = Field(min_length=1, max_length=1000)
    start_line: int = Field(default=1, ge=1)
    end_line: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _ordered(self) -> OpenFile:
        if self.end_line is not None and self.end_line < self.start_line:
            raise ValueError("end_line comes before start_line")
        return self


class ListDirectory(_Input):
    """List the files and folders directly inside a folder of the indexed repository. The default is the
    repository's root."""

    path: str = Field(default="", max_length=1000)


_TOOLS: dict[str, type[_Input]] = {
    "list_directory": ListDirectory,
    "open_file": OpenFile,
    "search_code": SearchCode,
}


def definitions() -> list[dict[str, Any]]:
    """The tool definitions as sent, sorted by name so they never change between requests."""
    tools = []
    for name, model in sorted(_TOOLS.items()):
        schema = model.model_json_schema()
        schema.pop("description", None)
        schema.pop("title", None)
        description = " ".join((model.__doc__ or "").split())
        tools.append({"name": name, "description": description, "input_schema": schema})
    return tools


@dataclass(frozen=True)
class ToolResult:
    name: str
    content: str
    is_error: bool = False
    handles: tuple[str, ...] = ()


def normalise(path: str) -> str | None:
    """The path relative to the repository root, or None for an absolute path or one with a `..` segment."""
    path = path.strip().replace("\\", "/")
    if path.startswith("/") or _WINDOWS_DRIVE.match(path):
        return None
    parts = [part for part in path.split("/") if part not in ("", ".")]
    if ".." in parts:
        return None
    return "/".join(parts)


_OUTSIDE = "paths must be relative to the repository root, with no '..' segment"


class Tools:
    def __init__(
        self,
        conn: AsyncConnection,
        *,
        repo_id: int,
        embedder: Embedder,
        sources: Sources,
        budgets: Budgets | None = None,
    ) -> None:
        self._conn, self._repo_id, self._embedder, self._sources = conn, repo_id, embedder, sources
        self._budgets = budgets if budgets is not None else Budgets()

    async def run(self, name: str, arguments: object) -> ToolResult:
        model = _TOOLS.get(name)
        if model is None:
            return ToolResult(name, "there is no tool with that name", is_error=True)
        try:
            request = model.model_validate(arguments)
        except ValidationError as error:
            problems = "; ".join(
                f"{'.'.join(str(part) for part in problem['loc']) or 'input'}: {problem['msg']}"
                for problem in error.errors()
            )
            return ToolResult(name, f"invalid input: {problems}", is_error=True)
        handler: Callable[[Any], Awaitable[ToolResult]] = getattr(self, f"_{name}")
        try:
            async with asyncio.timeout(self._budgets.tool_timeout_s):
                if not await self._index_is_current():
                    return ToolResult(name, str(IndexChanged()), is_error=True)
                return await handler(request)
        except TimeoutError:
            await self._recover()
            seconds = f"{self._budgets.tool_timeout_s:g}"
            return ToolResult(name, f"the tool failed: it took longer than {seconds} s", is_error=True)
        except TagCollision:
            return ToolResult(name, "this text cannot be shown safely", is_error=True)
        except IndexChanged as error:
            return ToolResult(name, str(error), is_error=True)
        # Anything else: the model gets a usable error and the log gets the type, with no text and no trace.
        except Exception as error:
            log.warning("tool failed", extra={"fields": {"tool": name, "error": type(error).__name__}})
            await self._recover()
            return ToolResult(name, "the tool failed", is_error=True)

    async def _recover(self) -> None:
        """A cancelled or failed query aborts the transaction, and every later query would fail with it."""
        try:
            await self._conn.rollback()
        except psycopg.Error as error:
            log.warning("rollback failed", extra={"fields": {"error": type(error).__name__}})

    async def _index_is_current(self) -> bool:
        row = await (
            await self._conn.execute(
                "SELECT 1 FROM repos WHERE id = %s AND status = 'ready'", (self._repo_id,)
            )
        ).fetchone()
        return row is not None

    async def _search_code(self, request: SearchCode) -> ToolResult:
        results = await search(
            self._conn,
            self._embedder,
            SearchRequest(q=request.query, mode=request.mode, k=request.k),
            repo_id=self._repo_id,
        )
        rows = await chunks_by_id(self._conn, self._repo_id, [hit.chunk_id for hit in results.hits])
        if not rows:
            return ToolResult("search_code", "No indexed code matches that search.")
        pieces: list[str] = []
        handles: list[str] = []
        room = self._budgets.tool_result_chars
        for index, row in enumerate(rows):
            existing = self._sources.for_chunk(row.chunk_id)
            if existing is not None:
                piece, source = f"{existing.handle} is already shown above.", existing
            else:
                source = self._sources.prepare(
                    path=row.path,
                    start_line=row.start_line,
                    lines=file_lines(row.text),
                    flags=row.flags,
                    chunk_id=row.chunk_id,
                )
                piece = self._sources.block(source)
            more = f"{len(rows) - index} more results are not shown: ask for fewer, or search more narrowly."
            if len(piece) + 1 > room - len(more):
                pieces.append(more)
                break
            if existing is None:
                self._sources.keep(source)
            pieces.append(piece)
            handles.append(source.handle)
            room -= len(piece) + 1
        return ToolResult("search_code", "\n".join(pieces), handles=tuple(handles))

    async def _open_file(self, request: OpenFile) -> ToolResult:
        path = normalise(request.path)
        if not path:
            return ToolResult("open_file", _OUTSIDE, is_error=True)
        row = await (
            await self._conn.execute(
                "SELECT content FROM files WHERE repo_id = %s AND path = %s", (self._repo_id, path)
            )
        ).fetchone()
        if row is None:
            return await self._missing("open_file", path)
        lines = file_lines(row[0])
        if request.start_line > len(lines):
            return ToolResult("open_file", f"the file has {len(lines)} lines", is_error=True)
        start = request.start_line
        last = min(len(lines), request.end_line or len(lines), start + self._budgets.open_file_lines - 1)
        room = self._budgets.tool_result_chars - 120  # leaves room for the marker that names the next line
        source = self._sources.prepare(path=path, start_line=start, lines=lines[start - 1 : last])
        block = self._sources.block(source)
        while len(block) > room and last > start:  # whole lines only, so the block always closes
            last = max(start, last - max(1, (len(block) - room) // max(1, len(block) // (last - start + 1))))
            source = self._sources.prepare(path=path, start_line=start, lines=lines[start - 1 : last])
            block = self._sources.block(source)
        self._sources.keep(source)
        wanted = min(len(lines), request.end_line or len(lines))
        if last < wanted:
            block += f"\nLines {last + 1}-{wanted} are not shown: call open_file with start_line={last + 1}."
        return ToolResult("open_file", block, handles=(source.handle,))

    async def _list_directory(self, request: ListDirectory) -> ToolResult:
        prefix = normalise(request.path)
        if prefix is None:
            return ToolResult("list_directory", _OUTSIDE, is_error=True)
        rows = await (
            await self._conn.execute(
                "SELECT path, line_count FROM files WHERE repo_id = %s"
                " AND (%s = '' OR left(path, length(%s) + 1) = %s || '/') ORDER BY path",
                (self._repo_id, prefix, prefix, prefix),
            )
        ).fetchall()
        if not rows:
            return await self._missing("list_directory", prefix)
        folders: dict[str, int] = {}
        files: list[tuple[str, str]] = []
        for path, line_count in rows:
            rest = path[len(prefix) + 1 :] if prefix else path
            head, _, tail = rest.partition("/")
            child = f"{prefix}/{head}" if prefix else head
            if tail:
                folders[child] = folders.get(child, 0) + 1
            else:
                files.append((child, f"{line_count} lines"))
        entries = [(f"{folder}/", f"folder, {count} files") for folder, count in folders.items()] + files
        room = self._budgets.tool_result_chars - 200
        kept: list[tuple[str, str]] = []
        for entry in entries[: self._budgets.listing_entries]:
            if len(self._sources.listing(prefix, [*kept, entry])) > room:
                break
            kept.append(entry)
        listing = self._sources.listing(prefix, kept)
        if len(kept) < len(entries):
            listing += f"\n{len(entries) - len(kept)} more entries are not shown: list a deeper folder."
        return ToolResult("list_directory", listing)

    async def _missing(self, name: str, path: str) -> ToolResult:
        skipped = await (
            await self._conn.execute(
                "SELECT reason FROM skipped_files WHERE repo_id = %s AND path = %s", (self._repo_id, path)
            )
        ).fetchone()
        if skipped is not None:
            return ToolResult(name, f"that file was not indexed (reason: {skipped[0]})", is_error=True)
        indexed = [
            row[0]
            for row in await (
                await self._conn.execute("SELECT path FROM files WHERE repo_id = %s", (self._repo_id,))
            ).fetchall()
        ]
        if name == "list_directory":
            if path in indexed:
                return ToolResult(name, "that is a file: read it with open_file", is_error=True)
            indexed = sorted({candidate.rsplit("/", 1)[0] for candidate in indexed if "/" in candidate})
        # In a thread, so the tool's timeout still holds on a large repository.
        closest = await asyncio.to_thread(difflib.get_close_matches, path, indexed, 3, 0.6)
        what = "folder" if name == "list_directory" else "file"
        message = f"no indexed {what} has that path"
        if closest:
            message += f". The closest indexed paths:\n{self._sources.paths(closest)}"
        return ToolResult(name, message, is_error=True)
