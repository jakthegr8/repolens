"""The chunking eval: one ingest per variant and target, scored in each search mode (spec: evals). It runs on
the tiny-shop fixture with the fake embedder and a scanner that finds nothing, so it needs no network."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from repolens.embeddings import Embedder
from repolens.evals.retrieval import EvalError
from repolens.ingest.chunker import CHUNKER_VERSION

FIXTURES = Path(__file__).resolve().parents[3] / "evals" / "fixtures"


class NoSecrets:
    """A secret scanner that finds nothing."""

    def scan(self, root: Path) -> dict[str, str]:
        return {}


def chunking_run(*args: Any, **kwargs: Any) -> dict[str, Any]:
    # Imported here, so this module loads, and its tests fail one by one, until the eval exists.
    from repolens.evals.chunking import chunking_run as run

    return run(*args, **kwargs)


def two_case_golden(tmp_path: Path) -> Path:
    """A golden set with two answerable cases about the tiny-shop fixture."""
    golden = tmp_path / "golden.yaml"
    golden.write_text(
        "cases:\n"
        "  - id: shop-passwords\n"
        "    target: tiny-shop\n"
        "    question: How are passwords hashed?\n"
        "    answerable: true\n"
        "    expected_files: [app/auth.py]\n"
        "  - id: shop-total\n"
        "    target: tiny-shop\n"
        "    question: How is an order's total computed?\n"
        "    answerable: true\n"
        "    expected_files: [app/orders.py]\n"
    )
    return golden


def test_chunking_run_writes_every_variant(
    tmp_path: Path, database_url: str, fake_embedder: Embedder
) -> None:
    out = tmp_path / "chunking.json"

    results = chunking_run(
        two_case_golden(tmp_path),
        FIXTURES,
        database_url=database_url,
        embedder=fake_embedder,
        variants=["syntax:1500", "lines:1500"],
        out=out,
        scanner=NoSecrets(),
    )

    assert json.loads(out.read_text()) == results
    assert (results["embedder"], results["chunker_version"]) == ("fake", CHUNKER_VERSION)
    assert results["variants"] == ["syntax:1500", "lines:1500"]
    assert results["targets"]["tiny-shop"]["cases"] == 2
    rows = {(run["variant"], run["mode"]): run for run in results["runs"]}
    modes = ("hybrid", "dense", "fts")
    assert set(rows) == {(variant, mode) for variant in results["variants"] for mode in modes}
    for run in rows.values():
        assert (run["target"], run["cases"]) == ("tiny-shop", 2)
        assert run["chunks"] > 0
    # Each variant's index names it, and only the default keeps the plain version.
    assert rows["syntax:1500", "hybrid"]["chunker_version"] == CHUNKER_VERSION
    assert rows["lines:1500", "hybrid"]["chunker_version"] == f"{CHUNKER_VERSION}+lines-1500"
    assert set(rows["lines:1500", "dense"]["first_ranks"]) == {"shop-passwords", "shop-total"}


@pytest.mark.parametrize("variant", ["words:1500", "syntax:big", "syntax:0", "syntax:-5", "lines"])
def test_unknown_variant_refused(tmp_path: Path, fake_embedder: Embedder, variant: str) -> None:
    out = tmp_path / "chunking.json"

    with pytest.raises(EvalError, match=re.escape(repr(variant))):
        chunking_run(
            two_case_golden(tmp_path),
            FIXTURES,
            database_url="postgresql://unused",  # the run stops before it would connect
            embedder=fake_embedder,
            variants=["syntax:1500", variant],
            out=out,
            scanner=NoSecrets(),
        )

    assert not out.exists()
