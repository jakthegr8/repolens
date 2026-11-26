"""Relative links in the repository's Markdown resolve (spec: docs)."""

from pathlib import Path

from doc_checks import broken_links, tracked_markdown

REPO_ROOT = Path(__file__).resolve().parents[3]


def test_relative_links_resolve() -> None:
    files = tracked_markdown(REPO_ROOT)
    assert len(files) > 20

    assert broken_links(REPO_ROOT, files) == []


def test_broken_link_is_named(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    (root / "real.md").write_text("A page.\n")
    (tmp_path / "outside.md").write_text("Not in the repository.\n")
    page = root / "docs" / "page.md"
    page.write_text(
        "See [the real page](../real.md 'its title'), [a site](https://example.com) and"
        " [a heading](#usage).\n"
        "```text\n[an example inside code](nowhere.md)\n```\n"
        "~~~\n[another example](nowhere.md)\n~~~\n"
        "Then [a missing file](missing/code.py#L3) and ![a missing image](shots/gone.png).\n"
        "Also [a titled one](gone.md 'title'), [a spaced one](<gone page.md>), [the root](/etc/hosts) and"
        " [a way out](../../outside.md).\n"
    )

    assert broken_links(root, [page]) == [
        "docs/page.md:8: missing/code.py#L3",
        "docs/page.md:8: shots/gone.png",
        "docs/page.md:9: gone.md",
        "docs/page.md:9: gone page.md",
        "docs/page.md:9: /etc/hosts",
        "docs/page.md:9: ../../outside.md",
    ]
