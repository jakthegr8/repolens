"""The CI smoke gates keyless retrieval on the fixtures, against thresholds tied to the golden set (spec:
evals)."""

import re
from pathlib import Path

import pytest
import yaml

from repolens.evals.__main__ import main
from repolens.evals.golden import golden_hash

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN = REPO_ROOT / "evals" / "golden.yaml"
FIXTURES = REPO_ROOT / "evals" / "fixtures"
MODES = ("hybrid", "dense", "fts")


def thresholds(tmp_path: Path, *, recorded_hash: str, dense_hit: float = 0.0) -> Path:
    path = tmp_path / "thresholds.yaml"
    floors = {mode: {"hit_at_5": dense_hit if mode == "dense" else 0.0, "mrr_at_10": 0.0} for mode in MODES}
    path.write_text(
        yaml.safe_dump({"golden_hash": recorded_hash, "embedder": "BAAI/bge-small-en-v1.5", "modes": floors})
    )
    return path


def smoke(database_url: str, path: Path) -> int:
    return main(["smoke", "--database-url", database_url, "--thresholds", str(path)])


def test_smoke_reports_metrics_per_mode(
    database_url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = thresholds(tmp_path, recorded_hash=golden_hash(GOLDEN, FIXTURES))

    assert smoke(database_url, path) == 0

    out = capsys.readouterr().out
    for mode in MODES:
        assert re.search(rf"^{mode}: hit@5 [01]\.\d{{3}}, MRR@10 [01]\.\d{{3}}$", out, re.MULTILINE), out


def test_smoke_fails_below_threshold(
    database_url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = thresholds(tmp_path, recorded_hash=golden_hash(GOLDEN, FIXTURES), dense_hit=1.01)

    assert smoke(database_url, path) == 1

    message = capsys.readouterr().err
    assert re.search(r"hit@5 in dense mode is [01]\.\d{3}, below its threshold of 1\.010", message), message


def test_stale_thresholds_fail(database_url: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = thresholds(tmp_path, recorded_hash="0" * 64)

    assert smoke(database_url, path) == 1

    assert "the golden set or its fixtures changed" in capsys.readouterr().err
