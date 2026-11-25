"""The results table is generated from the results JSON, and a stale table fails the check (spec: evals)."""

import json
from pathlib import Path
from typing import Any

import pytest

from repolens.evals.__main__ import main
from repolens.evals.report import render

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


def test_stale_table_fails_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    results, table = tmp_path / "retrieval.json", tmp_path / "retrieval.md"
    results.write_text(json.dumps(RESULTS))
    arguments = ["report", "--results", str(results), "--table", str(table)]

    assert main(arguments) == 0
    assert main([*arguments, "--check"]) == 0
    table.write_text(table.read_text().replace("0.90", "0.99"))

    assert main([*arguments, "--check"]) == 1
    assert str(table) in capsys.readouterr().err
