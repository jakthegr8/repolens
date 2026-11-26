"""Relative links in the repository's Markdown resolve, and the runbook explains every failure RepoLens
reports (spec: docs)."""

import re
from pathlib import Path

import doc_checks

REPO_ROOT = Path(__file__).resolve().parents[3]
RUNBOOK = REPO_ROOT / "RUNBOOK.md"


def test_relative_links_resolve() -> None:
    files = doc_checks.tracked_markdown(REPO_ROOT)
    assert len(files) > 20

    assert doc_checks.broken_links(REPO_ROOT, files) == []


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

    assert doc_checks.broken_links(root, [page]) == [
        "docs/page.md:8: missing/code.py#L3",
        "docs/page.md:8: shots/gone.png",
        "docs/page.md:9: gone.md",
        "docs/page.md:9: gone page.md",
        "docs/page.md:9: /etc/hosts",
        "docs/page.md:9: ../../outside.md",
    ]


def test_runbook_covers_every_failure() -> None:
    codes, statuses = doc_checks.reported_failures(REPO_ROOT)
    # Today's values, so a pattern that stops matching cannot pass by finding nothing.
    assert codes >= {"upstream", "auth", "spend_limit", "internal"}
    assert statuses >= {400, 403, 404, 409, 415, 422, 429, 500, 502, 503}
    assert min(statuses) >= 400  # the 202 of POST /repos is a success
    runbook = RUNBOOK.read_text()

    assert doc_checks.unexplained(runbook, codes, statuses) == []
    rollbacks = re.findall(r"^## (.+)$", runbook, flags=re.MULTILINE)[-2:]
    assert rollbacks == ["Rolling back a bad deploy", "Rolling back a bad index"]


def test_unexplained_code_is_named() -> None:
    codes, statuses = doc_checks.reported_failures(REPO_ROOT)
    lines = RUNBOOK.read_text().splitlines()
    kept = [line for line in lines if "`spend_limit`" not in line and "HTTP 409" not in line]

    assert doc_checks.unexplained("\n".join(kept), codes, statuses) == ["`spend_limit`", "HTTP 409"]
