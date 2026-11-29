"""Split a file into chunks that follow its syntax, cover it exactly and fit the embedding model.

Python, TypeScript, TSX, JavaScript, Go, Java, Rust, C#, Ruby and PHP follow their syntax trees, cAST-style
(https://arxiv.org/abs/2506.15655): definitions become chunks, an oversized one is cut at the boundaries
of its children, and small neighbours with the same parent merge. Markdown is cut at its headings. Other
text, and code that does not parse, is cut into line windows. With syntax off, all code is cut into line
windows too: the baseline the chunking eval measures syntax chunks against.

A chunk is a run of whole lines, and a file's chunks cover it exactly, in order, so the lines a citation names
are always real text.
"""

import bisect
import logging
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Protocol

import tree_sitter_c_sharp
import tree_sitter_go
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_php
import tree_sitter_python
import tree_sitter_ruby
import tree_sitter_rust
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from repolens.guardrails.flags import flags_for

logger = logging.getLogger(__name__)

CHUNKER_VERSION = "3"  # bump whenever chunk boundaries or headers change, so older indexes are rebuilt
BUDGET = 1500  # parameter: non-whitespace characters per chunk, as in cAST
IMPORTS_SHARE = 4  # parameter: the imports line may take at most a quarter of the model's input

_PYTHON = Language(tree_sitter_python.language())
_TYPESCRIPT = Language(tree_sitter_typescript.language_typescript())
_TSX = Language(tree_sitter_typescript.language_tsx())
_JAVASCRIPT = Language(tree_sitter_javascript.language())
_GRAMMARS = {
    ".py": _PYTHON,
    ".pyi": _PYTHON,
    ".ts": _TYPESCRIPT,
    ".mts": _TYPESCRIPT,
    ".cts": _TYPESCRIPT,
    ".tsx": _TSX,
    ".js": _JAVASCRIPT,
    ".jsx": _JAVASCRIPT,
    ".mjs": _JAVASCRIPT,
    ".cjs": _JAVASCRIPT,
    ".go": Language(tree_sitter_go.language()),
    ".java": Language(tree_sitter_java.language()),
    ".rs": Language(tree_sitter_rust.language()),
    ".cs": Language(tree_sitter_c_sharp.language()),
    ".rb": Language(tree_sitter_ruby.language()),
    ".php": Language(tree_sitter_php.language_php()),
}
_MARKDOWN = {".md", ".markdown"}

# Built with chr() so this file stays ASCII.
_HEADING_ARROW = " " + chr(0x203A) + " "  # joins a Markdown heading path, as in "Tiny Shop > Run"
_BYTE_ORDER_MARK = chr(0xFEFF)

# Definitions that hold members. An oversized one is chunked member by member, with itself as the parent.
_CONTAINERS = {
    "class_definition": "class",
    "class_declaration": "class",
    "abstract_class_declaration": "class",
    "interface_declaration": "interface",
    "enum_declaration": "enum",
    "record_declaration": "class",  # Java and C#
    "struct_declaration": "struct",  # C#
    "namespace_declaration": "namespace",
    "struct_item": "struct",  # Rust
    "enum_item": "enum",
    "trait_item": "trait",
    "impl_item": "impl",
    "mod_item": "module",
    "trait_declaration": "trait",  # PHP
}
# Ruby's are named plainly, `class` and `module`, so they are looked up in Ruby files only.
_CONTAINERS_BY_SUFFIX = {".rb": _CONTAINERS | {"class": "class", "module": "module"}}
# Containers whose members are functions rather than methods.
_NAMESPACES = {"module", "namespace"}
_NAME_FIELDS = {"impl_item": "type"}  # a Rust impl block is named by the type it implements
_FUNCTIONS = {
    "function_definition",
    "function_declaration",
    "generator_function_declaration",
    "method_definition",
    "method_signature",
    "abstract_method_signature",
    "method_declaration",  # Java, C#, PHP and Go
    "constructor_declaration",  # Java and C#
    "function_item",  # Rust
    "function_signature_item",
    "method",  # Ruby
    "singleton_method",
}
# Methods wherever they sit: Go's are declared at the top level, beside their type.
_ALWAYS_METHODS = {"method_declaration", "singleton_method"}
_GO_TYPES = {"struct_type": "struct", "interface_type": "interface"}
# Nodes whose lines go with the definition after them, as comments do: Rust's attributes, and the comment
# types of the grammars that do not name theirs `comment`.
_ASIDES = {"comment", "line_comment", "block_comment", "attribute_item"}
_FUNCTION_VALUES = {"arrow_function", "function_expression", "generator_function"}
# Wrappers, and the field holding what they wrap: decorators in Python, `export` in TypeScript and JavaScript.
_WRAPPERS = {"decorated_definition": "definition", "export_statement": "declaration"}

# ATX headings and code fences, as CommonMark defines them. Setext headings (underlined) are not recognised.
_HEADING = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*")
# A backtick run followed by another backtick on its line is inline code, not a fence.
_FENCE = re.compile(r" {0,3}(?:(`{3,})(?!.*`)|(~{3,}))")


class TokenCounter(Protocol):
    """What the chunker needs from an embedding model: its input limit and its own tokenizer's count."""

    @property
    def max_tokens(self) -> int: ...

    def count_tokens(self, text: str) -> int:
        """Tokens the model reads for `text` as a document, its prefix and special tokens included."""
        ...


@dataclass(frozen=True)
class Chunk:
    start_line: int  # 1-based, inclusive
    end_line: int  # inclusive
    text: str  # exactly the file's lines from start_line to end_line
    header: str  # where the text comes from; embedded and searched together with it
    # function, method, class, struct, interface, trait, impl, enum, type, module, namespace, mixed, code,
    # section or window
    kind: str
    symbols: tuple[str, ...] = ()  # the definitions the chunk holds, or a Markdown section's title
    parent: str | None = None  # the enclosing class, or the heading path above a Markdown section
    part: int | None = None  # numbered from 1 when one definition or section spans several chunks
    flags: tuple[str, ...] = ()
    elided: bool = False  # a single line too long to embed: the model reads a marker in its place

    @property
    def document(self) -> str:
        """The text the embedding model reads."""
        return _document(self.header, _ELIDED.format(line=self.start_line) if self.elided else self.text)

    @property
    def full_text(self) -> str:
        """The text full-text search indexes: always the whole chunk."""
        return _document(self.header, self.text)


class LineTooLong(ValueError):
    """A line that cannot fit the model's input even as a marker beside its header, so no chunk of it can be
    embedded. Chunks are never truncated, so the file is skipped instead."""

    def __init__(self, line: int, max_tokens: int) -> None:
        super().__init__(f"line {line} does not fit the embedding model's input of {max_tokens} tokens")
        self.line = line


@dataclass(frozen=True)
class Chunking:
    """How files are cut: the size budget, and whether code follows its syntax tree or line windows."""

    budget: int = BUDGET
    syntax: bool = True

    @property
    def version(self) -> str:
        """The chunker version an index records: the plain one for the defaults, else one naming the
        variant, so an index built for an experiment never passes for a default one."""
        if self == Chunking():
            return CHUNKER_VERSION
        return f"{CHUNKER_VERSION}+{'syntax' if self.syntax else 'lines'}-{self.budget}"


DEFAULT_CHUNKING = Chunking()  # what every index the API builds uses


def chunk_file(
    path: str, text: str, counter: TokenCounter, *, budget: int = BUDGET, syntax: bool = True
) -> list[Chunk]:
    """Chunk one file. Raises LineTooLong when a single line cannot fit the model with its header."""
    if not text:
        return []
    file = _File(path, text, counter, budget)
    suffix = PurePosixPath(path).suffix.lower()
    if suffix in _MARKDOWN:
        return file.markdown()
    grammar = _GRAMMARS.get(suffix)
    if grammar is None or not syntax:
        return file.whole_or_windows(0, file.last, _WINDOW)
    # Only line numbers are taken from the tree, and dropping a byte-order mark does not move them.
    tree = Parser(grammar).parse(text.removeprefix(_BYTE_ORDER_MARK).encode())
    if tree.root_node.has_error:
        logger.warning("file did not parse, so it is chunked by lines", extra={"fields": {"path": path}})
        return file.whole_or_windows(0, file.last, _WINDOW)
    try:
        return file.code(tree.root_node, _CONTAINERS_BY_SUFFIX.get(suffix, _CONTAINERS))
    except RecursionError:
        # shortcut: syntax nested deeper than Python's recursion limit, such as a long else-if chain, is
        # chunked by lines; make `cuts` and `scope` iterative if real repositories need syntax chunks there.
        logger.warning(
            "syntax nested too deeply, so it is chunked by lines", extra={"fields": {"path": path}}
        )
        return file.whole_or_windows(0, file.last, _WINDOW)


def _document(header: str, text: str) -> str:
    return f"{header}\n\n{text}"


_ELIDED = "(line {line} is left out: too long to embed)"


@dataclass(frozen=True)
class _Label:
    """What a chunk holds, and the lines its header adds between the file path and the part number."""

    kind: str
    symbols: tuple[str, ...] = ()
    parent: str | None = None
    lines: tuple[str, ...] = ()
    code: bool = False  # code headers also name the file's imports


_WINDOW = _Label("window")


def _code_label(parent: str | None, names: Sequence[tuple[str, str]]) -> _Label:
    kinds = {kind for kind, _ in names}
    kind = kinds.pop() if len(kinds) == 1 else "mixed" if kinds else "code"
    lines = [f"Parent: {parent}"] if parent else []
    if names:
        lines.append("Defines: " + ", ".join(f"{kind} {name}" for kind, name in names))
    return _Label(kind, tuple(name for _, name in names), parent, tuple(lines), code=True)


def _section_label(path: tuple[str, ...]) -> _Label:
    if not path:
        return _Label("section")
    parent = _HEADING_ARROW.join(path[:-1]) or None
    return _Label("section", (path[-1],), parent, (f"Section: {_HEADING_ARROW.join(path)}",))


@dataclass(frozen=True)
class _Definition:
    kind: str
    name: str
    members: Node | None  # a container's body


def _definition(
    node: Node, in_container: bool, containers: Mapping[str, str] = _CONTAINERS
) -> _Definition | None:
    """What `node` defines, looking through decorators and `export`; None for any other statement."""
    if node.type in _WRAPPERS:
        inner = node.child_by_field_name(_WRAPPERS[node.type])
        return _definition(inner, in_container, containers) if inner else None
    if node.type in ("lexical_declaration", "variable_declaration"):  # const handler = () => ...
        declarators = [child for child in node.named_children if child.type == "variable_declarator"]
        value = declarators[0].child_by_field_name("value") if len(declarators) == 1 else None
        if value is None or value.type not in _FUNCTION_VALUES:
            return None
        return _named("function", declarators[0], None)
    if node.type in containers:
        return _named(containers[node.type], node, node.child_by_field_name("body"))
    if node.type in _FUNCTIONS:
        return _named("method" if in_container or node.type in _ALWAYS_METHODS else "function", node, None)
    if node.type == "type_alias_declaration":
        return _named("type", node, None)
    if node.type == "type_declaration":  # Go: `type Order struct {...}`, when it declares one type
        specs = [child for child in node.named_children if child.type == "type_spec"]
        shape = specs[0].child_by_field_name("type") if len(specs) == 1 else None
        return _named(_GO_TYPES.get(shape.type, "type"), specs[0], None) if shape else None
    return None


def _named(kind: str, node: Node, members: Node | None) -> _Definition | None:
    name = node.child_by_field_name(_NAME_FIELDS.get(node.type, "name"))
    if name is None:
        return None
    # A Go method is named by its receiver's type, as in `func (o *Order) Total()`: Order.Total.
    receiver = _first(node.child_by_field_name("receiver"), "type_identifier")
    return _Definition(kind, f"{_text(receiver)}.{_text(name)}" if receiver else _text(name), members)


def _first(node: Node | None, kind: str) -> Node | None:
    """The first node of type `kind` at or under `node`, depth first."""
    if node is None or node.type == kind:
        return node
    return next((found for child in node.named_children if (found := _first(child, kind))), None)


def _text(node: Node) -> str:
    return (node.text or b"").decode("utf-8", "replace")


def _imported_modules(root: Node) -> list[str]:
    """Modules imported at the top of the file, in order, each once. Imports nested in blocks are left out."""
    found: list[str] = []
    for node in root.named_children:
        if node.type == "import_statement":
            if source := node.child_by_field_name("source"):  # TypeScript and JavaScript
                found.append(_text(source).strip("'\""))
            for name in node.children_by_field_name("name"):  # Python: import a.b, c as d
                module = name.child_by_field_name("name") if name.type == "aliased_import" else name
                found.append(_text(module or name))
        elif node.type == "import_from_statement" and (module := node.child_by_field_name("module_name")):
            found.append(_text(module))
        elif node.type == "future_import_statement":
            found.append("__future__")
        elif node.type == "import_declaration":  # Go's import specs, or Java's one dotted name
            listed = [
                spec
                for child in node.named_children
                for spec in (child.named_children if child.type == "import_spec_list" else [child])
            ]
            paths = [spec.child_by_field_name("path") for spec in listed if spec.type == "import_spec"]
            if paths:
                found += [_text(path).strip('"`') for path in paths if path]
            elif node.named_children:
                found.append(_text(node.named_children[0]))
        elif node.type == "use_declaration" and (argument := node.child_by_field_name("argument")):
            found.append(_text(argument))  # Rust
        elif node.type == "using_directive" and node.named_children:
            found.append(_text(node.named_children[-1]))  # C#, the name after any alias
        elif node.type == "namespace_use_declaration":  # PHP
            found += _php_uses(node)
        elif node.type == "call" and (required := _required(node)):  # Ruby
            found.append(required)
    return list(dict.fromkeys(found))


def _required(call: Node) -> str | None:
    """What a Ruby `require` or `require_relative` call names; None for any other call."""
    method, arguments = call.child_by_field_name("method"), call.child_by_field_name("arguments")
    if method is None or _text(method) not in ("require", "require_relative") or arguments is None:
        return None
    first = arguments.named_children[0] if arguments.named_children else None
    if (
        first is None
        or first.type != "string"
        or any(c.type == "interpolation" for c in first.named_children)
    ):
        return None  # a name built at run time names no module
    return _text(first).strip("'\"")


def _php_uses(node: Node) -> list[str]:
    """What a PHP `use` imports: each clause's name, after any group's prefix, without an alias."""
    prefix = next(
        (_text(child) + "\\" for child in node.named_children if child.type == "namespace_name"), ""
    )
    clauses = (node.child_by_field_name("body") or node).named_children
    return [
        prefix + _text(clause.named_children[0])
        for clause in clauses
        if clause.type == "namespace_use_clause" and clause.named_children
    ]


def _members(node: Node) -> list[Node]:
    return [child for child in node.named_children if child.type not in _ASIDES]


def _last_row(node: Node) -> int:
    end = node.end_point
    return end.row - 1 if end.column == 0 and end.row > node.start_point.row else end.row


@dataclass
class _Segment:
    lo: int
    hi: int
    node: Node | None = None
    names: list[tuple[str, str]] = field(default_factory=list)
    definition: _Definition | None = None


def _segments(
    lo: int, hi: int, nodes: Sequence[Node], describe: Callable[[Node], _Definition | None]
) -> list[_Segment]:
    """Cut rows lo..hi between `nodes`. The lines before a node (blank lines, comments, decorators) go with
    it, and the lines after the last node go with the last. A node on rows already taken joins the segment
    before it."""
    segments: list[_Segment] = []
    for node in nodes:
        first = segments[-1].hi + 1 if segments else lo
        end = min(_last_row(node), hi)
        definition = describe(node)
        names = [(definition.kind, definition.name)] if definition else []
        if end < first:
            if segments:
                segments[-1].names += names
            continue
        segments.append(_Segment(first, end, node, names, definition))
    if not segments:
        return [_Segment(lo, hi)]
    segments[-1].hi = hi
    return segments


def _split_lines(text: str) -> list[str]:
    """Lines with their breaks, split only at newline characters, as git numbers them."""
    lines = [line + "\n" for line in text.split("\n")]
    lines[-1] = lines[-1][:-1]
    return lines if lines[-1] else lines[:-1]


class _File:
    def __init__(self, path: str, text: str, counter: TokenCounter, budget: int) -> None:
        self.path = path
        self.counter = counter
        self.budget = budget
        self.lines = _split_lines(text)
        self.last = len(self.lines) - 1
        self.before = [0]  # non-whitespace characters before each row
        for line in self.lines:
            self.before.append(self.before[-1] + len("".join(line.split())))
        self.imports = ""
        self.containers: Mapping[str, str] = _CONTAINERS

    def size(self, lo: int, hi: int) -> int:
        return self.before[hi + 1] - self.before[lo]

    def header(self, label: _Label, part: int | None) -> str:
        lines = [f"File: {self.path}", *label.lines]
        if part is not None:
            lines.append(f"Part: {part}")
        if label.code and self.imports:
            lines.append(self.imports)
        return "\n".join(lines)

    def fits(self, lo: int, hi: int, label: _Label, part: int | None) -> bool:
        """Within the size budget, which a single line may exceed, and within the model's input."""
        if hi > lo and self.size(lo, hi) > self.budget:
            return False
        document = _document(self.header(label, part), "".join(self.lines[lo : hi + 1]))
        return self.counter.count_tokens(document) <= self.counter.max_tokens

    def emit(self, lo: int, hi: int, label: _Label, part: int | None, *, elided: bool = False) -> Chunk:
        header, text = self.header(label, part), "".join(self.lines[lo : hi + 1])
        flags = sorted({*flags_for(text, starts_file=lo == 0), *flags_for(header)})
        return Chunk(
            lo + 1, hi + 1, text, header, label.kind, label.symbols, label.parent, part, tuple(flags), elided
        )

    def elide(self, row: int, label: _Label, part: int | None) -> Chunk:
        """A line too long to embed, as a chunk of its own whose embedding input is a marker."""
        document = _document(self.header(label, part), _ELIDED.format(line=row + 1))
        if self.counter.count_tokens(document) > self.counter.max_tokens:
            raise LineTooLong(row + 1, self.counter.max_tokens)
        return self.emit(row, row, label, part, elided=True)

    def whole_or_windows(self, lo: int, hi: int, label: _Label) -> list[Chunk]:
        if self.fits(lo, hi, label, None):
            return [self.emit(lo, hi, label, None)]
        if lo == hi:
            return [self.elide(lo, label, None)]
        return self.windows(lo, hi, label, 1)

    def windows(self, lo: int, hi: int, label: _Label, part: int) -> list[Chunk]:
        """Consecutive runs of whole lines, each as long as fits, numbered from `part`."""
        chunks: list[Chunk] = []
        while lo <= hi:
            if not self.fits(lo, lo, label, part):
                chunks.append(self.elide(lo, label, part))
                lo, part = lo + 1, part + 1
                continue
            # The longest run within the size budget, then the longest of those within the model's input.
            end = min(max(bisect.bisect_right(self.before, self.before[lo] + self.budget) - 2, lo), hi)
            if not self.fits(lo, end, label, part):
                good, bad = lo, end
                while bad - good > 1:
                    middle = (good + bad) // 2
                    good, bad = (middle, bad) if self.fits(lo, middle, label, part) else (good, middle)
                end = good
            chunks.append(self.emit(lo, end, label, part))
            lo, part = end + 1, part + 1
        return chunks

    def markdown(self) -> list[Chunk]:
        starts: list[tuple[int, tuple[str, ...]]] = [(0, ())]  # each section's first row and heading path
        open_headings: list[tuple[int, str]] = []
        fence = ""
        for row, line in enumerate(self.lines):
            content = line.rstrip("\r\n")
            if fence:
                if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", content):
                    fence = ""
            elif opening := _FENCE.match(content):
                fence = opening.group(1) or opening.group(2)
            elif heading := _HEADING.fullmatch(content):
                level = len(heading.group(1))
                while open_headings and open_headings[-1][0] >= level:
                    open_headings.pop()
                open_headings.append((level, (heading.group(2) or "").strip()))
                starts.append((row, tuple(title for _, title in open_headings)))

        chunks: list[Chunk] = []
        carried: int | None = None  # the first row of sections that hold nothing but their heading
        ends = [row for row, _ in starts[1:]] + [self.last + 1]
        for (row, path), end in zip(starts, ends, strict=True):
            if end <= row:  # no text before the first heading
                continue
            first = row if carried is None else carried
            if self.size(row + 1 if path else row, end - 1) == 0 and end <= self.last:
                carried = first  # an empty section joins the next one
                continue
            chunks += self.whole_or_windows(first, end - 1, _section_label(path))
            carried = None
        return chunks

    def code(self, root: Node, containers: Mapping[str, str]) -> list[Chunk]:
        self.containers = containers
        self.imports = self.imports_line(_imported_modules(root))
        return self.scope(0, self.last, _members(root), None, in_container=False)

    def imports_line(self, modules: list[str]) -> str:
        """The header line naming the file's imports, cut short to fit its share of the model's input."""
        limit = self.counter.max_tokens // IMPORTS_SHARE

        def line(keep: int) -> str:
            return "Imports: " + ", ".join(modules[:keep] + (["..."] if keep < len(modules) else []))

        if not modules or self.counter.count_tokens(line(len(modules))) <= limit:
            return line(len(modules)) if modules else ""
        good, bad = (
            0,
            len(modules),
        )  # the line keeping `good` modules fits and `bad` does not; 0 means no line
        while bad - good > 1:
            middle = (good + bad) // 2
            good, bad = (middle, bad) if self.counter.count_tokens(line(middle)) <= limit else (good, middle)
        return line(good) if good else ""

    def scope(
        self, lo: int, hi: int, nodes: Sequence[Node], parent: str | None, in_container: bool
    ) -> list[Chunk]:
        """Chunk the definitions and statements in rows lo..hi, which all share `parent`."""
        chunks: list[Chunk] = []
        run: _Segment | None = None  # whole units being merged into one chunk
        for segment in _segments(
            lo, hi, nodes, lambda node: _definition(node, in_container, self.containers)
        ):
            if self.fits(segment.lo, segment.hi, _code_label(parent, segment.names), None):
                names = (run.names if run else []) + segment.names
                if run and self.fits(run.lo, segment.hi, _code_label(parent, names), None):
                    run.hi, run.names = segment.hi, names
                else:
                    if run:
                        chunks.append(self.emit(run.lo, run.hi, _code_label(parent, run.names), None))
                    run = segment
                continue
            if run:
                chunks.append(self.emit(run.lo, run.hi, _code_label(parent, run.names), None))
                run = None
            definition = segment.definition
            if definition and definition.members:
                inner = f"{parent}.{definition.name}" if parent else definition.name
                members = _members(definition.members)
                chunks += self.scope(
                    segment.lo, segment.hi, members, inner, definition.kind not in _NAMESPACES
                )
            else:
                chunks += self.split(segment, _code_label(parent, segment.names))
        if run:
            chunks.append(self.emit(run.lo, run.hi, _code_label(parent, run.names), None))
        return chunks

    def split(self, segment: _Segment, label: _Label) -> list[Chunk]:
        """The numbered parts of one oversized unit: its pieces packed in order, with line windows for a piece
        too big on its own."""

        def fits(lo: int, hi: int) -> bool:
            return self.fits(lo, hi, label, 1)

        whole = (segment.lo, segment.hi)
        pieces = self.cuts(segment.node, *whole, fits) if segment.node else [whole]
        chunks: list[Chunk] = []
        current: tuple[int, int] | None = None
        for lo, hi in pieces:
            part = len(chunks) + 1
            if current and self.fits(current[0], hi, label, part):
                current = (current[0], hi)
                continue
            if current:
                chunks.append(self.emit(*current, label, part))
                part += 1
            if self.fits(lo, hi, label, part):
                current = (lo, hi)
            else:
                chunks += self.windows(lo, hi, label, part)
                current = None
        if current:
            chunks.append(self.emit(*current, label, len(chunks) + 1))
        return chunks

    def cuts(self, node: Node, lo: int, hi: int, fits: Callable[[int, int], bool]) -> list[tuple[int, int]]:
        """Rows lo..hi cut at the boundaries of `node`'s descendants, finer until each piece fits or is one
        syntax node with nothing left to cut."""
        if lo == hi or fits(lo, hi):
            return [(lo, hi)]
        segments = _segments(lo, hi, _members(node), lambda _: None)
        if len(segments) == 1:
            only = segments[0].node
            return self.cuts(only, lo, hi, fits) if only else [(lo, hi)]
        pieces: list[tuple[int, int]] = []
        for segment in segments:
            pieces += (
                self.cuts(segment.node, segment.lo, segment.hi, fits)
                if segment.node
                else [(segment.lo, segment.hi)]
            )
        return pieces
