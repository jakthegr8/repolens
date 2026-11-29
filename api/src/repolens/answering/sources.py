"""The blocks that carry repository text to the model (design decision 5).

Every block's tag ends in a random suffix drawn for the question, so repository text cannot close its block.
Paths are written as JSON strings, so no file name can break an attribute or a line. Hidden characters are
shown escaped and long lines are cut, and the reader later sees exactly the lines the model saw.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from repolens.guardrails.flags import show_hidden

TAG_BYTES = 8  # 16 hexadecimal characters
LINE_CHARS = 500  # design parameter: Budgets.line_chars
TAG_DRAWS = 10

Permalink = Callable[[str, int, int], str | None]


class TagCollision(ValueError):
    """Text bound for the prompt contains the question's tag, so it cannot be fenced safely."""


@dataclass(frozen=True)
class Source:
    handle: str
    path: str
    start_line: int
    lines: tuple[str, ...]  # as shown: hidden characters escaped, long lines cut
    flags: tuple[str, ...] = ()
    chunk_id: int | None = None

    @property
    def end_line(self) -> int:
        return self.start_line + len(self.lines) - 1

    def covers(self, start: int, end: int) -> bool:
        return self.start_line <= start <= end <= self.end_line

    def text_of(self, start: int, end: int) -> list[str]:
        return list(self.lines[start - self.start_line : end - self.start_line + 1])


def shown(line: str, limit: int = LINE_CHARS) -> str:
    """A line as the model and the reader see it."""
    if len(line) <= limit:
        return show_hidden(line)
    return f"{show_hidden(line[:limit])} [cut: the line has {len(line)} characters]"


def file_lines(text: str) -> list[str]:
    """Lines as ingest numbers them: split on "\n" only, with a trailing "\r" dropped. `str.splitlines` would
    also split on form feeds and Unicode separators, and the numbers would drift from the index's."""
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line.removesuffix("\r") for line in lines]


def quoted(path: str) -> str:
    return json.dumps(show_hidden(path), ensure_ascii=False)


class Sources:
    """Every block given out in one question, by handle, and the question's tag."""

    def __init__(
        self,
        *,
        token: Callable[[int], str] = secrets.token_hex,
        permalink_for: Permalink | None = None,
        line_chars: int = LINE_CHARS,
    ) -> None:
        self._token = token
        self._permalink_for = permalink_for
        self._line_chars = line_chars
        self._sources: dict[str, Source] = {}
        self._by_chunk: dict[int, Source] = {}
        self.tag = token(TAG_BYTES)

    def fix_tag(self, texts: Iterable[str]) -> None:
        """Draws tags until none of the texts contains the tag. Called once, before the first message."""
        texts = list(texts)
        for _ in range(TAG_DRAWS):
            if not any(self.tag in text for text in texts):
                return
            self.tag = self._token(TAG_BYTES)
        raise TagCollision("no tag could be drawn that the text does not already contain")

    def _refuse_tag(self, texts: Iterable[str]) -> None:
        if any(self.tag in text for text in texts):
            raise TagCollision("this text contains the question's tag")

    def for_chunk(self, chunk_id: int) -> Source | None:
        return self._by_chunk.get(chunk_id)

    def prepare(
        self,
        *,
        path: str,
        start_line: int,
        lines: Sequence[str],
        flags: Sequence[str] = (),
        chunk_id: int | None = None,
    ) -> Source:
        """The block these lines would become, with the next handle, given out only once `keep` is called."""
        self._refuse_tag([path, *lines])
        return Source(
            handle=f"S{len(self._sources) + 1}",
            path=path,
            start_line=start_line,
            lines=tuple(shown(line, self._line_chars) for line in lines),
            flags=tuple(flags),
            chunk_id=chunk_id,
        )

    def keep(self, source: Source) -> None:
        if source.handle != f"S{len(self._sources) + 1}":
            raise ValueError(f"{source.handle} was prepared before another block was kept")
        self._sources[source.handle] = source
        if source.chunk_id is not None:
            self._by_chunk[source.chunk_id] = source

    def add(
        self,
        *,
        path: str,
        start_line: int,
        lines: Sequence[str],
        flags: Sequence[str] = (),
        chunk_id: int | None = None,
    ) -> tuple[Source, bool]:
        """The block for these lines, and whether it is new. A chunk already shown keeps its handle."""
        if chunk_id is not None and (existing := self.for_chunk(chunk_id)) is not None:
            return existing, False
        source = self.prepare(path=path, start_line=start_line, lines=lines, flags=flags, chunk_id=chunk_id)
        self.keep(source)
        return source, True

    def get(self, handle: str) -> Source | None:
        return self._sources.get(handle)

    def in_file(self, path: str) -> list[Source]:
        return [source for source in self._sources.values() if source.path == path]

    def permalink(self, path: str, start: int, end: int) -> str | None:
        return self._permalink_for(path, start, end) if self._permalink_for is not None else None

    def block(self, source: Source) -> str:
        attributes = (
            f'id="{source.handle}" path={quoted(source.path)} lines="{source.start_line}-{source.end_line}"'
        )
        if source.flags:
            attributes += f' flags="{" ".join(source.flags)}"'
        body = "\n".join(f"{source.start_line + offset}| {line}" for offset, line in enumerate(source.lines))
        return f"<source-{self.tag} {attributes}>\n{body}\n</source-{self.tag}>"

    def listing(self, path: str, entries: Sequence[tuple[str, str]]) -> str:
        """A directory's entries: each a path and RepoLens's own note about it, such as its line count."""
        self._refuse_tag([path, *(name for name, _ in entries)])
        body = "\n".join(f"{quoted(name)} {note}" for name, note in entries)
        return f"<listing-{self.tag} path={quoted(path)}>\n{body}\n</listing-{self.tag}>"

    def paths(self, paths: Sequence[str]) -> str:
        self._refuse_tag(paths)
        body = "\n".join(quoted(path) for path in paths)
        return f"<paths-{self.tag}>\n{body}\n</paths-{self.tag}>"

    def history(self, text: str) -> str:
        self._refuse_tag([text])
        return f"<history-{self.tag}>\n{text}\n</history-{self.tag}>"

    def context(self, text: str) -> str:
        """The question, answer and cited lines a suggestion request reads, fenced like the history."""
        self._refuse_tag([text])
        return f"<context-{self.tag}>\n{text}\n</context-{self.tag}>"
