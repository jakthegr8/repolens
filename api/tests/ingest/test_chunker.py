"""Chunks follow the syntax, carry a context header and fit the embedding model (spec: ingest)."""

import logging
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from repolens.ingest.chunker import (
    BUDGET,
    CHUNKER_VERSION,
    Chunk,
    Chunking,
    LineTooLong,
    TokenCounter,
    chunk_file,
)

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
SAMPLES = Path(__file__).resolve().parent / "samples"  # one small program per language
# Built with chr() so this file stays ASCII.
HEADING_ARROW, BOM = chr(0x203A), chr(0xFEFF)  # the heading-path separator, a byte-order mark

MakeCounter = Callable[[int], TokenCounter]
AssertCovers = Callable[[str, Sequence[Chunk]], None]


def chunk_fixture(path: str, counter: TokenCounter, budget: int = BUDGET) -> list[Chunk]:
    return chunk_file(path, (TINY_SHOP / path).read_text(encoding="utf-8"), counter, budget=budget)


def chunk_at(chunks: list[Chunk], line: int) -> Chunk:
    return next(chunk for chunk in chunks if chunk.start_line <= line <= chunk.end_line)


def non_whitespace(text: str) -> int:
    return len("".join(text.split()))


@pytest.mark.parametrize("budget", [BUDGET, 300])
def test_chunks_never_span_two_parents(budget: int, make_counter: MakeCounter) -> None:
    chunks = chunk_fixture("app/orders.py", make_counter(512), budget)
    total_cents, get = chunk_at(chunks, 29), chunk_at(chunks, 43)

    assert total_cents is not get
    # Measured on 2026-11-26: the language pack's chunker put Order.summary and
    # OrderRepository.__init__ in one chunk, under the parent Order.
    assert chunk_at(chunks, 35) is not chunk_at(chunks, 40)
    assert "Order" in (total_cents.parent, *total_cents.symbols)
    assert "OrderRepository" in (get.parent, *get.symbols)


def test_methods_keep_their_class(make_counter: MakeCounter) -> None:
    # A budget small enough to split both classes into their methods.
    chunks = chunk_fixture("app/orders.py", make_counter(512), budget=300)
    total_cents, get = chunk_at(chunks, 29), chunk_at(chunks, 43)

    assert (total_cents.kind, total_cents.parent) == ("method", "Order")
    assert "total_cents" in total_cents.symbols
    assert (get.kind, get.parent) == ("method", "OrderRepository")
    assert "Parent: OrderRepository" in get.header


def test_small_siblings_merge(make_counter: MakeCounter) -> None:
    chunks = chunk_fixture("app/orders.py", make_counter(512), budget=300)

    # The dataclass fields and the small method after them share one chunk within the class.
    assert chunk_at(chunks, 21) is chunk_at(chunks, 26)
    assert chunk_at(chunks, 26).parent == "Order"


def test_comments_and_decorators_stay_with_their_definition(make_counter: MakeCounter) -> None:
    orders = chunk_fixture("app/orders.py", make_counter(512), budget=300)
    api = chunk_fixture("web/src/api.ts", make_counter(512), budget=300)

    assert chunk_at(orders, 19) is chunk_at(orders, 20)  # @dataclass
    assert chunk_at(orders, 65) is chunk_at(orders, 66)  # @staticmethod
    assert chunk_at(api, 14) is chunk_at(api, 15)  # the doc comment above request()


def test_typescript_definitions_are_named(make_counter: MakeCounter) -> None:
    api = chunk_fixture("web/src/api.ts", make_counter(512), budget=300)
    order_list = chunk_fixture("web/src/OrderList.tsx", make_counter(512), budget=150)

    request = chunk_at(api, 15)
    assert (request.kind, request.parent) == ("method", "ApiClient")
    assert "request" in request.symbols
    assert "OrderSummary" in chunk_at(api, 1).symbols
    assert "formatCents" in chunk_at(order_list, 5).symbols  # an arrow function assigned to a constant
    assert "Imports: react, ./api" in chunk_at(order_list, 5).header


# Per sample: its imports; lines, each with what its chunk's header says it defines, and the chunk's parent;
# and pairs of lines that share a chunk: a comment or an attribute with its definition. At a budget of 60, big
# classes split into their members, and small definitions stay whole, merging with a small neighbour at most.
LANGUAGES: dict[str, tuple[str, list[tuple[int, str | None, str | None]], list[tuple[int, int]]]] = {
    "shop.go": (
        "errors, fmt",
        [
            (10, "struct Order", None),
            (16, "struct Item", None),
            (22, "method Order.Total", None),  # named by its receiver
            (31, "interface Store", None),
            (38, "function describe", None),
        ],
        [(21, 22)],
    ),
    "Shop.java": (
        "java.util.List, java.util.Map",
        [
            (10, "method Order", "Order"),
            (15, "method total", "Order"),
            (24, "method toString", "Order"),
            (29, "interface Store", None),
            (35, "enum Status", None),
            (37, "class Item", None),
        ],
        [(14, 15), (23, 24)],
    ),
    "shop.rs": (
        "std::collections::HashMap, std::fmt",
        [
            (5, "struct Order", None),
            (16, "method total", "Order"),  # an impl block is its type's parent
            (21, "trait Store", None),
            (25, "enum Status", None),
            (31, None, "Memory"),  # 61 characters with its attribute, so split into its fields
            (36, "method fmt", "Order"),
            (41, "module checks", None),
        ],
        [(4, 5), (30, 31)],
    ),
    "Shop.cs": (
        "System, System.Collections.Generic",
        [
            (11, "method Order", "Shop.Order"),
            (17, "method Total", "Shop.Order"),
            (28, "interface IStore", "Shop"),
            (33, "enum Status", "Shop"),
            (35, "class Item", "Shop"),
            (38, "struct Money", "Shop"),
        ],
        [(37, 38)],
    ),
    "shop.rb": (
        "json, item",
        [
            (8, "method initialize", "Order"),
            (13, "method total", "Order"),
            (17, "method empty", "Order"),
            (22, "module Store", None),
            (28, "function describe", None),
        ],
        [(12, 13)],
    ),
    "shop.php": (
        "Shop\\Item, JsonSerializable",
        [
            (13, "method __construct", "Order"),
            (19, "method total", "Order"),
            (28, "method jsonSerialize", "Order"),
            (34, "interface Store", None),
            (39, "enum Status", None),
            (47, "method describe", "Describes"),  # the trait is 63 characters, so split into its methods
            (53, "function describe", None),
        ],
        [(18, 19)],
    ),
}


@pytest.mark.parametrize("path", sorted(LANGUAGES))
def test_definitions_are_named_in_each_language(path: str, make_counter: MakeCounter) -> None:
    imports, definitions, together = LANGUAGES[path]

    chunks = chunk_file(path, (SAMPLES / path).read_text(encoding="utf-8"), make_counter(512), budget=60)

    for line, defined, parent in definitions:
        chunk = chunk_at(chunks, line)
        if defined is not None:
            assert defined in chunk.header.removeprefix(f"File: {path}"), (line, chunk.header)
        assert chunk.parent == parent, (line, chunk.header)
    for first, second in together:
        assert chunk_at(chunks, first) is chunk_at(chunks, second), (first, second)
    assert all(f"Imports: {imports}" in chunk.header for chunk in chunks)


@pytest.mark.parametrize(
    ("path", "text", "imports"),
    [
        # A group, a function, and an alias, each named as what it imports.
        (
            "uses.php",
            "<?php\nuse A\\B\\{C, D as E};\nuse function X\\f;\nuse A\\E as F;\n\nfunction g() {}\n",
            "A\\B\\C, A\\B\\D, X\\f, A\\E",
        ),
        # A name built at run time is not a module's name.
        ("requires.rb", 'require "json"\nrequire "a#{b}"\n\ndef g\nend\n', "json"),
    ],
)
def test_imports_are_named_as_imported(path: str, text: str, imports: str, make_counter: MakeCounter) -> None:
    chunks = chunk_file(path, text, make_counter(512))

    assert all(chunk.header.endswith(f"Imports: {imports}") for chunk in chunks), [c.header for c in chunks]


def test_unparsable_go_falls_back(
    make_counter: MakeCounter, assert_covers: AssertCovers, caplog: pytest.LogCaptureFixture
) -> None:
    text = "package shop\n\nfunc broken( {\n" + "\tvalue := compute(value)\n" * 200

    with caplog.at_level(logging.WARNING, logger="repolens.ingest.chunker"):
        chunks = chunk_file("shop/broken.go", text, make_counter(512))

    assert len(chunks) > 1
    assert {chunk.kind for chunk in chunks} == {"window"}
    assert_covers(text, chunks)
    warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert [record.__dict__["fields"]["path"] for record in warnings] == ["shop/broken.go"]


def test_oversized_function_split(make_counter: MakeCounter, assert_covers: AssertCovers) -> None:
    body = "".join(f"    total += step_{i}(value) * {i}\n" for i in range(150))
    text = f"def long_function(value):\n    total = 0\n{body}    return total\n"
    # A model with a long input, so the size budget decides where the function is cut.
    chunks = chunk_file("app/long.py", text, make_counter(8192))

    assert len(chunks) > 1
    assert [chunk.part for chunk in chunks] == list(range(1, len(chunks) + 1))
    assert all(chunk.symbols == ("long_function",) and chunk.kind == "function" for chunk in chunks)
    assert all(non_whitespace(chunk.text) <= BUDGET for chunk in chunks)
    assert all(f"Part: {chunk.part}" in chunk.header for chunk in chunks)
    assert_covers(text, chunks)


def test_code_in_line_windows_when_syntax_is_off(
    make_counter: MakeCounter, assert_covers: AssertCovers
) -> None:
    text = (TINY_SHOP / "app/orders.py").read_text(encoding="utf-8")

    windows = chunk_file("app/orders.py", text, make_counter(512), budget=300, syntax=False)
    default = chunk_file("app/orders.py", text, make_counter(512), budget=300)

    assert {chunk.kind for chunk in windows} == {"window"}
    assert all(chunk.symbols == () and chunk.parent is None for chunk in windows)
    assert_covers(text, windows)
    # The default still follows the file's classes and functions.
    assert {"class", "method"} & {chunk.kind for chunk in default}
    assert "window" not in {chunk.kind for chunk in default}


def test_only_the_default_chunking_keeps_the_plain_version() -> None:
    assert Chunking().version == CHUNKER_VERSION
    assert Chunking(budget=BUDGET, syntax=True).version == CHUNKER_VERSION
    assert Chunking(budget=BUDGET - 1).version == f"{CHUNKER_VERSION}+syntax-{BUDGET - 1}"
    assert Chunking(syntax=False).version == f"{CHUNKER_VERSION}+lines-{BUDGET}"


def test_unparsable_file_falls_back(
    make_counter: MakeCounter, assert_covers: AssertCovers, caplog: pytest.LogCaptureFixture
) -> None:
    text = "def broken(:\n" + "    value = compute(value)\n" * 200

    with caplog.at_level(logging.WARNING, logger="repolens.ingest.chunker"):
        chunks = chunk_file("app/broken.py", text, make_counter(512))

    assert len(chunks) > 1
    assert {chunk.kind for chunk in chunks} == {"window"}
    assert_covers(text, chunks)
    warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert [record.__dict__["fields"]["path"] for record in warnings] == ["app/broken.py"]


def test_header_names_path_symbol_and_imports(make_counter: MakeCounter) -> None:
    chunks = chunk_fixture("app/auth.py", make_counter(512))
    verify = next(chunk for chunk in chunks if "verify_token" in chunk.symbols)

    assert verify.kind == "function"
    assert verify.header.startswith("File: app/auth.py\n")
    assert "function verify_token" in verify.header
    imports = next(line for line in verify.header.splitlines() if line.startswith("Imports: "))
    assert "hmac" in imports.removeprefix("Imports: ").split(", ")
    assert verify.document == f"{verify.header}\n\n{verify.text}"


def test_markdown_header_has_heading_path(make_counter: MakeCounter) -> None:
    chunks = chunk_fixture("README.md", make_counter(512))
    run = chunk_at(chunks, 9)  # the install command

    assert f"Section: Tiny Shop {HEADING_ARROW} Run" in run.header
    assert (run.kind, run.symbols, run.parent) == ("section", ("Run",), "Tiny Shop")
    assert chunk_at(chunks, 3) is not run


def test_markdown_ignores_headings_inside_code_fences(make_counter: MakeCounter) -> None:
    text = "# Setup\n\n```bash\n# not a heading\nmake setup\n```\n\n## Next\n\nMore.\n"
    chunks = chunk_file("docs/setup.md", text, make_counter(512))

    assert [(chunk.start_line, chunk.symbols) for chunk in chunks] == [(1, ("Setup",)), (8, ("Next",))]


def test_chunks_fit_the_embedder(make_counter: MakeCounter, assert_covers: AssertCovers) -> None:
    counter = make_counter(64)
    body = "".join(f"    total = total + weights[{i}] * values[{i}]\n" for i in range(38))
    text = f"def weighted_total(weights, values):\n    total = 0\n{body}"  # 40 lines
    chunks = chunk_file("app/weights.py", text, counter)

    assert len(chunks) > 1
    assert all(counter.count_tokens(chunk.document) <= 64 for chunk in chunks)
    assert_covers(text, chunks)


def test_long_line_is_kept_but_not_embedded(make_counter: MakeCounter, assert_covers: AssertCovers) -> None:
    counter = make_counter(64)
    text = "const ok = 1;\nconst blob = '" + "ab " * 200 + "';\nconst after = 2;\n"

    chunks = chunk_file("web/blob.js", text, counter)

    long_line = chunk_at(chunks, 2)
    assert (long_line.start_line, long_line.end_line, long_line.elided) == (2, 2, True)
    assert (
        long_line.text == text.splitlines(keepends=True)[1]
    )  # kept whole, for citations and full-text search
    assert "ab ab" not in long_line.document
    assert "line 2" in long_line.document  # the model reads a marker in its place
    assert long_line.full_text == f"{long_line.header}\n\n{long_line.text}"
    assert not chunk_at(chunks, 1).elided
    assert not chunk_at(chunks, 3).elided
    assert all(counter.count_tokens(chunk.document) <= 64 for chunk in chunks)
    assert_covers(text, chunks)


def test_line_too_long_is_refused(make_counter: MakeCounter) -> None:
    # A limit so small that even the header and the marker cannot fit.
    with pytest.raises(LineTooLong) as refused:
        chunk_file("web/blob.js", "const blob = '" + "ab " * 50 + "';\n", make_counter(12))

    assert refused.value.line == 1


def test_first_chunk_allows_a_byte_order_mark(make_counter: MakeCounter) -> None:
    text = f"{BOM}import os\n\n\ndef run():\n    return os.getcwd()\n"
    chunks = chunk_file("app/run.py", text, make_counter(512))

    assert chunks[0].text.startswith(BOM)
    assert all(chunk.flags == () for chunk in chunks)
    assert "Imports: os" in chunks[0].header


def test_markdown_backticks_followed_by_text_open_no_fence(make_counter: MakeCounter) -> None:
    # CommonMark reads a backtick run with a backtick after it on the same line as inline code, not a fence.
    text = "# A\n\n```js``` is inline code.\n\n## B\n\nMore.\n"
    chunks = chunk_file("docs/inline.md", text, make_counter(512))

    assert [(chunk.start_line, chunk.symbols) for chunk in chunks] == [(1, ("A",)), (5, ("B",))]


@pytest.mark.parametrize(
    ("path", "text"),
    [
        # A left-nested sum over 1,500 lines: each operator nests one level deeper.
        ("deep.py", "total = (\n" + "".join(f"    a{i} +\n" for i in range(1500)) + "    0\n)\n"),
        # A 600-branch else-if chain: each branch nests inside the one before.
        (
            "deep.js",
            "if (x === 0) {\n  f(0);\n}"
            + "".join(f" else if (x === {i}) {{\n  f({i});\n}}" for i in range(1, 600))
            + "\n",
        ),
    ],
)
def test_deeply_nested_code_is_chunked(
    path: str, text: str, make_counter: MakeCounter, assert_covers: AssertCovers
) -> None:
    counter = make_counter(512)
    chunks = chunk_file(path, text, counter)

    assert_covers(text, chunks)
    assert all(counter.count_tokens(chunk.document) <= 512 for chunk in chunks)
