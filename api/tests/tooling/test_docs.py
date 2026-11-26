"""Relative links in the repository's Markdown resolve (spec: docs)."""

from pathlib import Path

from doc_checks import broken_links, tracked_markdown

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_relative_links_resolve() -> None:
    files = tracked_markdown(REPO_ROOT)
    assert len(files) > 20

    assert broken_links(REPO_ROOT, files) == []


def test_broken_link_is_named(tmp_path: Path) -> None:
    (tmp_path / "real.md").write_text("A page.\n")
    page = tmp_path / "docs" / "page.md"
    page.parent.mkdir()
    page.write_text(
        "See [the real page](../real.md), [a site](https://example.com) and [a heading](#usage).\n"
        "```text\n[an example inside code](nowhere.md)\n```\n"
        "Then [a missing file](missing/code.py#L3) and ![a missing image](shots/gone.png).\n"
    )

    assert broken_links(tmp_path, [page]) == [
        "docs/page.md:5: missing/code.py#L3",
        "docs/page.md:5: shots/gone.png",
    ]
