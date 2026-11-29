"""The results tables, and the README sections that repeat them, are generated from the results JSON, and a
stale table or section fails the check (specs: evals, docs)."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from repolens.evals.__main__ import EVALS, main
from repolens.evals.golden import golden_hash
from repolens.evals.report import render, render_answers, render_chunking

DEMO = "github:fastapi/full-stack-fastapi-template@" + "7" * 40


def run(mode: str, hit: float, mrr: float) -> dict[str, Any]:
    return {
        "target": DEMO,
        "embedder": "BAAI/bge-small-en-v1.5",
        "mode": mode,
        "cases": 10,
        "hit_at_5": hit,
        "mrr_at_10": mrr,
        "ingest_seconds": 54.2,
        "first_ranks": {"demo-login-flow": 1, "demo-first-superuser": None},
    }


RESULTS = {
    "golden_hash": "f" * 64,
    "chunker_version": "2",
    "measured_on": "2026-11-26",
    "targets": {DEMO: {"revision": "7" * 40, "cases": 10}},
    "runs": [run("hybrid", 0.9, 0.75), run("dense", 0.8, 0.6)],
}


def test_table_rendered_from_results() -> None:
    table = render(RESULTS)

    assert "| BAAI/bge-small-en-v1.5 | hybrid | 0.90 | 0.75 | 54 |" in table
    assert "| BAAI/bge-small-en-v1.5 | dense | 0.80 | 0.60 | 54 |" in table
    assert "fastapi/full-stack-fastapi-template at 7777777, 10 answerable cases" in table
    assert "f" * 12 in table  # the golden-set hash the results were measured against


CURRENT = golden_hash(EVALS / "golden.yaml", EVALS / "fixtures")


README = (
    "# Sample\n\nBefore.\n\n<!-- results:retrieval -->\nold\n<!-- /results -->\n\n"
    "Between.\n\n<!-- results:answers -->\n<!-- /results -->\n\nAfter.\n"
)


def report(tmp_path: Path, *extra: str) -> list[str]:
    """The report's arguments, with every file in `tmp_path`, and a README with both sections unless the test
    wrote its own. Every test runs the report through here, so none can write the repository's README."""
    readme = tmp_path / "README.md"
    if not readme.exists():
        readme.write_text(README)
    return [
        "report",
        "--results",
        str(tmp_path / "retrieval.json"),
        "--table",
        str(tmp_path / "retrieval.md"),
        "--answers-results",
        str(tmp_path / "answers.json"),
        "--answers-table",
        str(tmp_path / "answers.md"),
        "--chunking-results",
        str(tmp_path / "chunking.json"),
        "--chunking-table",
        str(tmp_path / "chunking.md"),
        "--readme",
        str(tmp_path / "README.md"),
        *extra,
    ]


def test_stale_table_fails_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    results, table = tmp_path / "retrieval.json", tmp_path / "retrieval.md"
    results.write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    arguments = report(tmp_path)

    assert main(arguments) == 0
    assert main([*arguments, "--check"]) == 0
    table.write_text(table.read_text().replace("0.90", "0.99"))

    assert main([*arguments, "--check"]) == 1
    assert str(table) in capsys.readouterr().err


def comparison(n: int, agent: float, single: float, low: float, high: float) -> dict[str, Any]:
    return {
        "n": n,
        "mean_agent": agent,
        "mean_single": single,
        "difference": agent - single,
        "low": low,
        "high": high,
    }


def summary(answered: float) -> dict[str, Any]:
    return {
        "cases": 20,
        "failures": 1,
        "missing_judgments": 0,
        "answered": answered,
        "refusal": 0.75,
        "citation_validity": 0.98,
        "expected_file_hit": 0.85,
        "fact_coverage": 0.7,
        "faithfulness": 4.4,
        "repaired": 0.1,
        "latency_ms_p50": 5100,
        "latency_ms_p95": 9800,
        "cost_usd_mean": 0.021,
        "cache_write_tokens": 90_000,
        "cache_read_tokens": 40_000,
    }


ANSWERS: dict[str, Any] = {
    "golden_hash": CURRENT,
    "versions": {"prompt": "p" * 12, "graph": "g" * 12, "judge": "j" * 12},
    "models": {"answer": "claude-sonnet-5-5", "rewrite": "claude-haiku-5-5", "judge": "claude-haiku-5-5"},
    "measured_on": "2026-11-27",
    "prices_as_of": "2026-11-26",
    "spend_usd": 1.234,
    "complete": True,
    "rows": [],
    "summary": {"agent": summary(0.9), "single_shot": summary(0.8)},
    "comparisons": {"answered": comparison(20, 0.9, 0.8, -0.05, 0.25)},
}


def test_answers_table_rendered() -> None:
    table = render_answers(ANSWERS)

    assert "| Answered | 0.90 | 0.80 | +0.10 [-0.05, +0.25] | 20 |" in table
    assert CURRENT[:12] in table
    assert "$1.23" in table  # what the run cost


def test_results_from_another_golden_set_rejected(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    other = "b" * 64
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    (tmp_path / "answers.json").write_text(json.dumps({**ANSWERS, "golden_hash": other}))
    assert main(report(tmp_path)) == 0  # writing the tables

    assert main(report(tmp_path, "--check")) == 1
    error = capsys.readouterr().err
    assert str(tmp_path / "answers.json") in error
    assert other[:12] in error
    assert CURRENT[:12] in error


def test_no_answer_results_yet(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    assert main(report(tmp_path)) == 0

    assert main(report(tmp_path, "--check")) == 0
    assert "no answer results yet" in capsys.readouterr().out
    assert not (tmp_path / "answers.md").exists()


def test_answers_table_without_results_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    assert main(report(tmp_path)) == 0
    (tmp_path / "answers.md").write_text("# Answer results\n")

    assert main(report(tmp_path, "--check")) == 1
    assert str(tmp_path / "answers.json") in capsys.readouterr().err


def between(readme: str, name: str) -> str:
    """The text of one README section, between its markers."""
    return readme.split(f"<!-- results:{name} -->", 1)[1].split("<!-- /results -->", 1)[0]


def outside(readme: str) -> str:
    """The README without the text of its sections."""
    return re.sub(r"(<!-- results:\w+ -->).*?(<!-- /results -->)", r"\1\2", readme, flags=re.DOTALL)


def both_results(tmp_path: Path) -> None:
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    (tmp_path / "answers.json").write_text(json.dumps(ANSWERS))


def test_readme_sections_written(tmp_path: Path) -> None:
    both_results(tmp_path)

    assert main(report(tmp_path)) == 0
    readme = (tmp_path / "README.md").read_text()
    retrieval, answers = between(readme, "retrieval"), between(readme, "answers")
    assert "Retrieval results" not in retrieval  # the title line goes
    assert "Generated by `python -m repolens.evals report` from `retrieval.json`" in retrieval
    assert "\n#### fastapi/full-stack-fastapi-template at 7777777, 10 answerable cases\n" in retrieval
    assert not re.search(r"^#{1,3} ", retrieval + answers, flags=re.MULTILINE)  # headings two levels lower
    assert "| BAAI/bge-small-en-v1.5 | hybrid | 0.90 | 0.75 | 54 |" in retrieval
    assert "Answer results" not in answers
    assert "| Answered | 0.90 | 0.80 | +0.10 [-0.05, +0.25] | 20 |" in answers
    assert outside(readme) == outside(README)
    assert main(report(tmp_path, "--check")) == 0


@pytest.mark.parametrize("name", ["retrieval", "answers"])
def test_stale_readme_section_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str) -> None:
    both_results(tmp_path)
    assert main(report(tmp_path)) == 0
    readme = tmp_path / "README.md"
    readme.write_text(readme.read_text().replace(between(readme.read_text(), name), "\nedited by hand\n"))

    assert main(report(tmp_path, "--check")) == 1
    error = capsys.readouterr().err
    assert str(readme) in error
    assert f"{name} section" in error
    other = "answers" if name == "retrieval" else "retrieval"
    assert f"{other} section" not in error  # the section that matches is not named


BAD_MARKERS = {
    "missing": README.replace("<!-- results:retrieval -->\n", ""),
    "repeated": README + "\n<!-- results:retrieval -->\n<!-- /results -->\n",
    "unclosed": README.replace("old\n<!-- /results -->", "old"),
}


@pytest.mark.parametrize("check", [False, True], ids=["write", "check"])
@pytest.mark.parametrize("fault", sorted(BAD_MARKERS))
def test_bad_readme_marker_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], fault: str, check: bool
) -> None:
    both_results(tmp_path)
    readme = tmp_path / "README.md"
    readme.write_text(BAD_MARKERS[fault])

    assert main(report(tmp_path, *(["--check"] if check else []))) == 1
    assert "<!-- results:retrieval -->" in capsys.readouterr().err
    assert readme.read_text() == BAD_MARKERS[fault]  # nothing written
    assert not (tmp_path / "retrieval.md").exists()
    assert not (tmp_path / "answers.md").exists()


def chunked(embedder: str, variant: str, mode: str, chunks: int, hit: float, mrr: float) -> dict[str, Any]:
    return {
        "target": DEMO,
        "embedder": embedder,
        "variant": variant,
        "chunker_version": "3" if variant == "syntax:1500" else f"3+{variant.replace(':', '-')}",
        "mode": mode,
        "cases": 16,
        "chunks": chunks,
        "hit_at_5": hit,
        "mrr_at_10": mrr,
        "ingest_seconds": 35.4,
        "first_ranks": {"demo-login-flow": 1},
    }


BGE, NOMIC = "BAAI/bge-small-en-v1.5", "nomic-ai/nomic-embed-text-v1.5-Q"
CHUNKING: dict[str, Any] = {
    "golden_hash": CURRENT,
    "chunker_version": "3",
    "models": {BGE: "a" * 40, NOMIC: "b" * 40},
    "measured_on": "2026-11-29",
    "targets": {DEMO: {"revision": "7" * 40, "cases": 16}},
    "variants": ["lines:1500", "syntax:1500"],
    "runs": [
        chunked(BGE, "lines:1500", "hybrid", 650, 0.69, 0.44),
        chunked(BGE, "lines:1500", "dense", 650, 0.75, 0.5),
        chunked(BGE, "lines:1500", "fts", 650, 0.44, 0.3),
        chunked(BGE, "syntax:1500", "hybrid", 806, 0.75, 0.51),
        chunked(BGE, "syntax:1500", "dense", 806, 0.81, 0.55),
        chunked(BGE, "syntax:1500", "fts", 806, 0.5, 0.36),
        chunked(NOMIC, "lines:1500", "hybrid", 520, 0.62, 0.48),
        chunked(NOMIC, "lines:1500", "dense", 520, 0.69, 0.43),
        chunked(NOMIC, "lines:1500", "fts", 520, 0.5, 0.31),
        chunked(NOMIC, "syntax:1500", "hybrid", 610, 0.56, 0.47),
        chunked(NOMIC, "syntax:1500", "dense", 610, 0.62, 0.4),
        chunked(NOMIC, "syntax:1500", "fts", 610, 0.44, 0.29),
    ],
}


def test_chunking_table_rendered() -> None:
    table = render_chunking(CHUNKING)

    assert table.startswith("# Chunking results\n")
    assert "- Chunker version: 3\n" in table
    target = table.index("## fastapi/full-stack-fastapi-template at 7777777, 16 answerable cases\n")
    bge = table.index("### BAAI/bge-small-en-v1.5 at aaaaaaa\n")
    nomic = table.index("### nomic-ai/nomic-embed-text-v1.5-Q at bbbbbbb\n")
    assert target < bge < nomic
    header = (
        "| Variant | Chunks | Hybrid hit@5 | Hybrid MRR@10 | Dense hit@5 | Dense MRR@10 | Full-text hit@5"
        " | Full-text MRR@10 | Ingest (s) |"
    )
    assert table.count(header) == 2  # a table per model
    rule = "|---|---|---|---|---|---|---|---|---|"
    assert (
        f"{header}\n{rule}\n"
        "| lines:1500 | 650 | 0.69 | 0.44 | 0.75 | 0.50 | 0.44 | 0.30 | 35 |\n"
        "| syntax:1500 | 806 | 0.75 | 0.51 | 0.81 | 0.55 | 0.50 | 0.36 | 35 |\n"
    ) in table[bge:nomic]
    assert (
        f"{header}\n{rule}\n"
        "| lines:1500 | 520 | 0.62 | 0.48 | 0.69 | 0.43 | 0.50 | 0.31 | 35 |\n"
        "| syntax:1500 | 610 | 0.56 | 0.47 | 0.62 | 0.40 | 0.44 | 0.29 | 35 |\n"
    ) in table[nomic:]


def test_stale_chunking_table_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    (tmp_path / "chunking.json").write_text(json.dumps(CHUNKING))
    table = tmp_path / "chunking.md"
    arguments = report(tmp_path)

    assert main(arguments) == 0
    assert table.read_text() == render_chunking(CHUNKING)
    assert main([*arguments, "--check"]) == 0
    table.write_text(table.read_text().replace("0.69", "0.99"))

    assert main([*arguments, "--check"]) == 1
    assert str(table) in capsys.readouterr().err


def test_chunking_results_from_another_golden_set_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    other = "b" * 64
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    (tmp_path / "chunking.json").write_text(json.dumps({**CHUNKING, "golden_hash": other}))
    assert main(report(tmp_path)) == 0  # writing the tables

    assert main(report(tmp_path, "--check")) == 1
    error = capsys.readouterr().err
    assert str(tmp_path / "chunking.json") in error
    assert other[:12] in error


def test_chunking_table_without_results_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (tmp_path / "retrieval.json").write_text(json.dumps({**RESULTS, "golden_hash": CURRENT}))
    assert main(report(tmp_path)) == 0
    (tmp_path / "chunking.md").write_text("# Chunking results\n")

    assert main(report(tmp_path, "--check")) == 1
    assert str(tmp_path / "chunking.json") in capsys.readouterr().err
