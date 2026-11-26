"""The results table is generated from the results JSON, and a stale table fails the check (spec: evals)."""

import json
from pathlib import Path
from typing import Any

import pytest

from repolens.evals.__main__ import EVALS, main
from repolens.evals.golden import golden_hash
from repolens.evals.report import render, render_answers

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


def report(tmp_path: Path, *extra: str) -> list[str]:
    """The report's arguments, with every file in `tmp_path`."""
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
