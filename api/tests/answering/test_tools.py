"""The tools read only the index, validate input and fail with guidance (spec: answering, guardrails)."""

import asyncio
import builtins
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import psycopg
import pytest

from repolens.answering.budgets import Budgets
from repolens.answering.sources import Sources
from repolens.answering.tools import ToolResult, Tools, definitions
from repolens.config import Settings
from repolens.embeddings import Embedder
from repolens.ingest import pipeline
from repolens.ingest.secrets import GitleaksScanner

TINY_SHOP = Path(__file__).resolve().parents[3] / "evals" / "fixtures" / "tiny-shop"
BIG_LINE = "x = 1  # " + "padding " * 11  # about 100 characters


@dataclass(frozen=True)
class Index:
    url: str
    repo_id: int
    embedder: Embedder


@pytest.fixture(scope="module")
def index(
    module_database_url: str, tmp_path_factory: pytest.TempPathFactory, fake_embedder: Embedder
) -> Index:
    sources = tmp_path_factory.mktemp("sources")
    shop = sources / "tiny-shop"
    shutil.copytree(TINY_SHOP, shop)
    (shop / "logo.png").write_bytes(b"\x89PNG\r\n\x00\x00binary")  # skipped at ingest as binary
    (shop / "big.py").write_text("\n".join(f"{BIG_LINE}{number}" for number in range(300)) + "\n")
    # Ingest numbers lines on "\n" only, so a form feed or a line separator must not start a new line.
    (shop / "paged.py").write_text("a = 1\n\x0cb = 2\nc = 3" + chr(0x2028) + "d\n")
    settings = Settings(database_url=module_database_url, sources_root=sources)
    report = pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner())
    assert report.index is not None
    return Index(module_database_url, report.index.id, fake_embedder)


def run(
    index: Index,
    name: str,
    arguments: Any,
    *,
    sources: Sources | None = None,
    budgets: Budgets | None = None,
    repo_id: int | None = None,
) -> ToolResult:
    async def go() -> ToolResult:
        async with await psycopg.AsyncConnection.connect(index.url) as conn:
            tools = Tools(
                conn,
                repo_id=repo_id if repo_id is not None else index.repo_id,
                embedder=index.embedder,
                sources=sources if sources is not None else Sources(token=lambda _size: "feedfacecafebeef"),
                budgets=budgets if budgets is not None else Budgets(),
            )
            return await tools.run(name, arguments)

    return asyncio.run(go())


def test_open_file_range_clamped(index: Index) -> None:
    result = run(index, "open_file", {"path": "app/auth.py", "start_line": 1, "end_line": 10_000})

    assert not result.is_error
    lines = result.content.splitlines()
    assert lines[0].startswith('<source-feedfacecafebeef id="S1" path="app/auth.py" lines="1-53"')
    assert lines[-1] == "</source-feedfacecafebeef>"
    assert result.handles == ("S1",)


def test_unknown_path_is_a_tool_error(index: Index) -> None:
    result = run(index, "open_file", {"path": "app/aut.py"})

    assert result.is_error
    assert "no indexed file has that path" in result.content
    assert '<paths-feedfacecafebeef>\n"app/auth.py"' in result.content  # the closest, fenced
    assert "app/aut.py" not in result.content  # the model's own path is not echoed back


@pytest.mark.parametrize(
    ("arguments", "field"),
    [
        ({"query": "hash", "k": 50}, "k"),
        ({"query": "hash", "limit": 3}, "limit"),
        ({"query": ""}, "query"),
        ({"query": "hash", "mode": "regex"}, "mode"),
    ],
)
def test_invalid_tool_input_rejected(index: Index, arguments: dict[str, Any], field: str) -> None:
    result = run(index, "search_code", arguments)

    assert result.is_error
    assert result.content.startswith("invalid input:")
    assert field in result.content
    assert result.handles == ()


def test_unknown_tool_is_an_error(index: Index) -> None:
    result = run(index, "delete_repository", {})

    assert result.is_error
    assert "no tool" in result.content


def test_tool_timeout_and_exception_become_errors(
    index: Index, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def hangs(self: Tools, request: object) -> ToolResult:
        await asyncio.sleep(5)
        raise AssertionError("not reached")

    async def raises(self: Tools, request: object) -> ToolResult:
        raise RuntimeError("secret detail from inside the tool")

    quick = replace(Budgets(), tool_timeout_s=0.05)
    monkeypatch.setattr(Tools, "_list_directory", hangs)
    slow = run(index, "list_directory", {}, budgets=quick)
    monkeypatch.setattr(Tools, "_list_directory", raises)
    with caplog.at_level("WARNING"):
        broken = run(index, "list_directory", {})

    assert slow.is_error
    assert "took longer than" in slow.content
    assert broken.is_error
    assert broken.content == "the tool failed"
    assert "secret detail" not in broken.content
    assert any("RuntimeError" in str(getattr(record, "fields", "")) for record in caplog.records)


def test_embedding_failure_is_a_tool_error(index: Index, unreachable_embedder: Embedder) -> None:
    result = run(replace(index, embedder=unreachable_embedder), "search_code", {"query": "password hashing"})

    assert result.is_error
    assert result.content == "the tool failed"  # the model can go on without this search


def test_tool_result_capped(index: Index) -> None:
    result = run(index, "open_file", {"path": "big.py", "start_line": 1, "end_line": 300})

    assert not result.is_error
    assert len(result.content) <= Budgets().tool_result_chars
    block_end = result.content.index("</source-feedfacecafebeef>")
    marker = result.content[block_end:]
    shown = int(result.content.split('lines="1-', 1)[1].split('"', 1)[0])
    assert shown < 200  # the character cap bit before the 200-line cap
    assert f"call open_file with start_line={shown + 1}" in marker


def test_skipped_file_not_opened(index: Index) -> None:
    result = run(index, "open_file", {"path": "logo.png"})

    assert result.is_error
    assert "was not indexed" in result.content
    assert "binary" in result.content
    assert "PNG" not in result.content


def test_paths_outside_the_index_refused(index: Index, monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    real_open, real_os_open = builtins.open, os.open

    def watched(original: Callable[..., Any]) -> Callable[..., Any]:
        def wrapper(path: Any, *args: Any, **kwargs: Any) -> Any:
            opened.append(str(path))
            return original(path, *args, **kwargs)

        return wrapper

    monkeypatch.setattr(builtins, "open", watched(real_open))
    monkeypatch.setattr(os, "open", watched(real_os_open))
    results = [
        run(index, "open_file", {"path": path}) for path in ("../../etc/passwd", "/etc/passwd", "a/../b.py")
    ]

    assert all(result.is_error for result in results)
    assert all("relative to the repository root" in result.content for result in results)
    assert not [path for path in opened if "passwd" in path or path.endswith("b.py")]


def test_tools_pinned_to_the_question_repository(
    database_url: str, sources: Path, fake_embedder: Embedder
) -> None:
    settings = Settings(database_url=database_url, sources_root=sources)
    first = pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner())
    second = pipeline.ingest(settings, "tiny-shop", embedder=fake_embedder, scanner=GitleaksScanner())
    assert first.index is not None
    assert second.index is not None
    replaced = Index(
        database_url, first.index.id, fake_embedder
    )  # the question started before the second ingest

    results = [
        run(replaced, "open_file", {"path": "app/auth.py"}),
        run(replaced, "search_code", {"query": "hash password"}),
        run(replaced, "list_directory", {}),
    ]

    assert all(result.is_error for result in results)
    assert all("the index changed" in result.content for result in results)
    assert all(result.handles == () for result in results)


def test_connection_recovers_after_a_timeout_or_a_failure(
    index: Index, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def waits(self: Tools, request: object) -> ToolResult:
        await self._conn.execute(
            "SELECT pg_sleep(5)"
        )  # a real wait in the database, cancelled by the timeout
        raise AssertionError("not reached")

    async def fails(self: Tools, request: object) -> ToolResult:
        await self._conn.execute("SELECT 1 / 0")
        raise AssertionError("not reached")

    async def go() -> list[ToolResult]:
        async with await psycopg.AsyncConnection.connect(index.url) as conn:
            tools = Tools(
                conn,
                repo_id=index.repo_id,
                embedder=index.embedder,
                sources=Sources(token=lambda _size: "feedfacecafebeef"),
                budgets=replace(Budgets(), tool_timeout_s=0.3),
            )
            monkeypatch.setattr(Tools, "_list_directory", waits)
            results = [await tools.run("list_directory", {})]
            results.append(await tools.run("open_file", {"path": "app/auth.py"}))
            monkeypatch.setattr(Tools, "_list_directory", fails)
            results.append(await tools.run("list_directory", {}))
            results.append(await tools.run("open_file", {"path": "app/db.py"}))
            return results

    timed_out, after_timeout, failed, after_failure = asyncio.run(go())

    assert "took longer than" in timed_out.content
    assert failed.content == "the tool failed"
    assert not after_timeout.is_error  # the same connection still works
    assert not after_failure.is_error


def test_lines_are_split_like_ingest(index: Index) -> None:
    result = run(index, "open_file", {"path": "paged.py"})

    lines = result.content.splitlines()
    assert 'lines="1-3"' in lines[0]
    assert lines[1:4] == ["1| a = 1", "2| <U+000C>b = 2", "3| c = 3<U+2028>d"]


def test_search_and_listing_results_capped(index: Index) -> None:
    search = run(
        index,
        "search_code",
        {"query": "padding", "mode": "fts", "k": 10},
        budgets=replace(Budgets(), tool_result_chars=4000),
    )
    listing = run(index, "list_directory", {}, budgets=replace(Budgets(), tool_result_chars=320))

    assert len(search.content) <= 4000
    assert (
        search.content.count("<source-feedfacecafebeef ")
        == search.content.count("</source-feedfacecafebeef>")
        > 0
    )
    assert "more results are not shown" in search.content
    assert len(listing.content) <= 320
    assert listing.content.count("</listing-feedfacecafebeef>") == 1
    assert "more entries are not shown" in listing.content


def test_search_code_returns_blocks_and_reuses_handles(index: Index) -> None:
    sources = Sources(token=lambda _size: "feedfacecafebeef")
    first = run(index, "search_code", {"query": "hash password", "mode": "fts", "k": 3}, sources=sources)
    again = run(index, "search_code", {"query": "hash password", "mode": "fts", "k": 3}, sources=sources)

    assert first.content.count("<source-feedfacecafebeef ") == len(first.handles) > 0
    assert again.handles == first.handles
    assert "<source-" not in again.content
    assert f"{first.handles[0]} is already shown above" in again.content


def test_list_directory_lists_children(index: Index) -> None:
    root = run(index, "list_directory", {})
    app = run(index, "list_directory", {"path": "./app/"})

    assert root.content.startswith('<listing-feedfacecafebeef path="">')
    assert '"app/" folder, 4 files' in root.content
    assert '"README.md" ' in root.content
    assert '"app/auth.py" 53 lines' in app.content
    assert "logo.png" not in root.content  # skipped files are not in the index


def test_definitions_are_sorted_and_carry_limits() -> None:
    tools = definitions()

    assert [tool["name"] for tool in tools] == ["list_directory", "open_file", "search_code"]
    search = next(tool for tool in tools if tool["name"] == "search_code")
    assert search["input_schema"]["properties"]["k"]["maximum"] == 10
    assert search["input_schema"]["additionalProperties"] is False
