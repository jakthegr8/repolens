"""Citations by source handle, checked against what the model was shown (design decision 6).

The model cites `[S3:12-18]`, `[S3:12]`, or several citations in one bracket. A citation is valid only when
its handle was given out in this question and its lines lie inside that block, or inside another block of the
same file, to which it is then re-pointed. Code quoted in a fenced block after a citing line must match the
cited lines. Errors name handles and line numbers only, never repository text, because they go back to the
model.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote

from repolens.answering.prompts import fill
from repolens.answering.sources import Source, Sources

NOT_FOUND = "Not found in this codebase."

_DASH = r"\s*[-" + chr(0x2013) + chr(0x2014) + r"]\s*"  # hyphen, en dash or em dash
_ITEM = rf"S(\d{{1,6}})\s*:\s*(\d{{1,6}})(?:{_DASH}(\d{{1,6}}))?"
_BRACKET = re.compile(rf"\[\s*({_ITEM}(?:\s*,\s*{_ITEM})*)\s*\]")
_ITEMS = re.compile(_ITEM)
_LOOSE = re.compile(r"\[\s*(S\d{1,6})\b[^\]\n]{0,60}\]")  # handle-like brackets the grammar does not accept
# References the model wrote itself: inline links to #cite-, with a title or none, and reference definitions.
_FORGED_LINK = re.compile(r"\[([^\]\n]*)\]\(\s*<?#cite-[^)\n]*\)")
_FORGED_DEFINITION = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*<?#cite-[^\n]*(?:\n|$)", re.MULTILINE)
# Where a link's destination can start: after `](`, in an inline link or an image, or after a definition's
# `]:`. Spaces and at most one line ending may come first. Markdown takes CR, LF and CRLF for one, and inside
# a block quote it strips the next line's `>` markers, so those may come before the destination too.
_OPENER = re.compile(r"\][(:]")
_GAP = re.compile(r"[ \t]*(?:(?:\r\n|\r|\n)(?:[ \t]*>)*[ \t]*)?")
_PUNCTUATION = frozenset("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")  # a backslash before ASCII punctuation, which Markdown removes
# A parameter: no destination an answer has reason to write is this long. One that runs past it is escaped
# unread, which also bounds the work a text made of nothing but openers can cause.
_DESTINATION_CHARS = 512
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")  # any indent: models indent fences inside list items
_LINE_NUMBER = re.compile(r"^\s*\d+\s*\|\s?")
_ELLIPSIS = re.compile(r"^(?:#|//)?\s*(?:\.\.\.|" + chr(0x2026) + r")\s*$")


@dataclass(frozen=True)
class Citation:
    source: Source
    start_line: int
    end_line: int


@dataclass(frozen=True)
class Problem:
    citation: str
    reason: str


@dataclass
class _Item:
    span: tuple[int, int]  # of the bracket that holds it
    label: str
    citation: Citation | None = None
    problem: Problem | None = None


@dataclass(frozen=True)
class Checked:
    valid: list[Citation]
    problems: list[Problem]


@dataclass(frozen=True)
class Rendered:
    text: str
    citations: list[dict[str, Any]]
    dropped: list[dict[str, str]]


def _resolve(label: str, handle: str, start: int, end: int, sources: Sources) -> Citation | Problem:
    source = sources.get(handle)
    if source is None:
        return Problem(label, f"no source {handle} was given in this conversation")
    if start > end:
        return Problem(label, f"the start line {start} is after the end line {end}")
    if source.covers(start, end):
        return Citation(source, start, end)
    covering = next((other for other in sources.in_file(source.path) if other.covers(start, end)), None)
    if covering is not None:  # the model was shown these lines, in another block of the same file
        return Citation(covering, start, end)
    return Problem(
        label,
        f"{handle} shows lines {source.start_line}-{source.end_line}; no source in this conversation shows"
        f" lines {start}-{end} of that file",
    )


def _items(text: str, sources: Sources) -> list[_Item]:
    items: list[_Item] = []
    strict_spans = []
    for bracket in _BRACKET.finditer(text):
        strict_spans.append(bracket.span())
        for match in _ITEMS.finditer(bracket.group(1)):
            number, start, end = match.group(1), int(match.group(2)), match.group(3)
            label = f"S{number}:{start}" + (f"-{end}" if end is not None else "")
            item = _Item(span=bracket.span(), label=label)
            resolved = _resolve(label, f"S{number}", start, int(end) if end is not None else start, sources)
            if isinstance(resolved, Citation):
                item.citation = resolved
            else:
                item.problem = resolved
            items.append(item)
    for loose in _LOOSE.finditer(text):
        if not any(start <= loose.start() < end for start, end in strict_spans):
            label = loose.group(
                1
            )  # the handle only: the rest is model-written text, which goes back to the model
            reason = "a citation needs a source and its lines, as [S3:12-18]"
            items.append(_Item(span=loose.span(), label=label, problem=Problem(label, reason)))
    items.sort(key=lambda item: item.span)
    _check_quotes(text, items)
    return items


def _check_quotes(text: str, items: list[_Item]) -> None:
    """Fails each citation whose quoted code, in the fenced block after its line, differs from its lines."""
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    index = 0
    while index < len(lines):
        fence = _FENCE.match(lines[index])
        if fence is None:
            index += 1
            continue
        closing = next(
            (
                later
                for later in range(index + 1, len(lines))
                if lines[later].strip().startswith(fence.group(1))
            ),
            len(lines),
        )
        quote = [line.strip() for line in lines[index + 1 : closing]]
        above = index - 1
        while above >= 0 and not lines[above].strip():
            above -= 1
        if above >= 0:  # the nearest non-blank line above the fence: the code quotes its citations
            line_start, line_end = offsets[above], offsets[above + 1]
            citing = [
                (item, item.citation)
                for item in items
                if line_start <= item.span[0] < line_end and item.citation is not None
            ]
            _match_quote(quote, citing)
        index = closing + 1


def _match_quote(quote: list[str], citing: list[tuple[_Item, Citation]]) -> None:
    cited = {
        line.strip()
        for _, citation in citing
        for line in citation.source.text_of(citation.start_line, citation.end_line)
    }
    for line in quote:
        line = _LINE_NUMBER.sub("", line).strip()
        if line and not _ELLIPSIS.match(line) and line not in cited:
            for item, citation in citing:
                lines = f"{citation.start_line}-{citation.end_line}"
                reason = f"the quoted code does not match lines {lines} of {citation.source.handle}"
                item.problem, item.citation = Problem(item.label, reason), None
            return


def check(text: str, sources: Sources) -> Checked:
    items = _items(text, sources)
    return Checked(
        valid=[item.citation for item in items if item.citation is not None],
        problems=[item.problem for item in items if item.problem is not None],
    )


def repair_message(problems: list[Problem]) -> str:
    errors = "\n".join(f"- [{problem.citation}]: {problem.reason}" for problem in problems)
    return fill("repair", errors=errors)


def _spells_reference(destination: str) -> bool:
    """Whether a link destination holds `#cite-` once it is decoded. Markdown removes backslash escapes and
    character references from a destination. A browser then drops tabs and line breaks, and only after that
    decodes percent-escapes, so one may be split by a tab. Decoding more than a given client does is safe: it
    only breaks one more link."""
    markdown = html.unescape(_ESCAPED.sub(r"\1", destination))
    return "#cite-" in unquote(re.sub(r"[\t\n\r]", "", markdown))


def _destination(text: str, start: int) -> str | None:
    """The link destination that starts at `start`, read as CommonMark reads one, or None when it runs past
    `_DESTINATION_CHARS`. In angle brackets it ends at the closing `>`, or at the line's end. Otherwise it
    ends at a space or a control character, or at a `)` that closes no `(` inside it. A backslash keeps the
    punctuation after it."""
    angled = text.startswith("<", start)
    depth = 0
    index = start + 1 if angled else start
    limit = min(len(text), start + _DESTINATION_CHARS)
    while index < limit:
        character = text[index]
        if character == "\\" and text[index + 1 : index + 2] in _PUNCTUATION:
            index += 2
            continue
        ends = character in ">\r\n" if angled else (character <= " " or character == "\x7f")
        if ends:
            return text[start:index]
        if not angled and character == "(":
            depth += 1
        elif not angled and character == ")":
            if depth == 0:
                return text[start:index]
            depth -= 1
        index += 1
    return text[start:] if index >= len(text) else None


def _break_spelled_references(text: str) -> str:
    """Escapes the bracket before each link, image or definition destination that spells a reference some
    other way than literally, so that it is no longer a link, whatever the shape of its label. Every opener is
    judged by its own destination: one link can come right after another, or sit inside another's."""
    pieces: list[str] = []
    cursor = 0
    for opener in _OPENER.finditer(text):
        gap = _GAP.match(text, opener.end())
        destination = _destination(text, gap.end() if gap else opener.end())
        if destination is None or _spells_reference(destination):
            pieces.append(text[cursor : opener.start() + 1] + "\\")
            cursor = opener.start() + 1
    pieces.append(text[cursor:])
    return "".join(pieces)


def render(text: str, sources: Sources) -> Rendered:
    """The answer with each valid citation as a numbered reference and every invalid one removed."""
    text = _FORGED_LINK.sub(lambda match: match.group(1), text)
    text = _FORGED_DEFINITION.sub("", text).replace("#cite-", "#cite ")
    text = _break_spelled_references(text)  # no model text can point at a reference, however it spells one
    items = _items(text, sources)
    numbers: dict[tuple[str, int, int], int] = {}
    citations: list[dict[str, Any]] = []
    dropped: list[dict[str, str]] = []
    pieces: list[str] = []
    cursor = 0
    for span in sorted({item.span for item in items}):
        references = []
        for item in (item for item in items if item.span == span):
            if item.problem is not None:
                entry = {"citation": item.problem.citation, "reason": item.problem.reason}
                if entry not in dropped:
                    dropped.append(entry)
            if item.citation is None:
                continue
            citation = item.citation
            key = (citation.source.handle, citation.start_line, citation.end_line)
            if key not in numbers:
                numbers[key] = len(numbers) + 1
                citations.append(_payload(numbers[key], citation, sources))
            references.append(f"[{numbers[key]}](#cite-{numbers[key]})")
        before = text[cursor : span[0]]
        if not references and before.endswith(" "):
            before = before[:-1]  # no reference is left where the bracket was, so drop its space too
        pieces.extend([before, "".join(references)])
        cursor = span[1]
    pieces.append(text[cursor:])
    return Rendered(text="".join(pieces), citations=citations, dropped=dropped)


def _payload(number: int, citation: Citation, sources: Sources) -> dict[str, Any]:
    source = citation.source
    return {
        "n": number,
        "path": source.path,
        "start_line": citation.start_line,
        "end_line": citation.end_line,
        "permalink": sources.permalink(source.path, citation.start_line, citation.end_line),
        "lines": source.text_of(citation.start_line, citation.end_line),
    }
