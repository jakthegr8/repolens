"""The chunking eval: one ingest per model, variant and target, scored in each search mode (spec: evals). It
runs on the tiny-shop fixture with the test model, fake embedders and a scanner that finds nothing, so it
needs no network."""

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from repolens.embeddings import MODELS, Embedder, FastEmbedEmbedder
from repolens.evals import __main__ as cli
from repolens.evals.__main__ import main
from repolens.evals.chunking import chunking_run
from repolens.evals.retrieval import EvalError
from repolens.ingest.chunker import CHUNKER_VERSION

BGE, NOMIC, JINA = (
    "BAAI/bge-small-en-v1.5",
    "nomic-ai/nomic-embed-text-v1.5-Q",
    "jinaai/jina-embeddings-v2-base-code",
)

FIXTURES = Path(__file__).resolve().parents[3] / "evals" / "fixtures"


class NoSecrets:
    """A secret scanner that finds nothing."""

    def scan(self, root: Path) -> dict[str, str]:
        return {}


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


def test_chunking_run_writes_every_model_and_variant(
    tmp_path: Path, database_url: str, bge: FastEmbedEmbedder, fake_embedder: Embedder
) -> None:
    out = tmp_path / "chunking.json"
    narrow = replace(fake_embedder, model_id="fake-narrow", max_tokens=128)  # type: ignore[type-var]

    results = chunking_run(
        two_case_golden(tmp_path),
        FIXTURES,
        database_url=database_url,
        embedders=[bge, narrow],
        variants=["syntax:1500", "lines:1500"],
        out=out,
        scanner=NoSecrets(),
    )

    assert json.loads(out.read_text()) == results
    assert results["chunker_version"] == CHUNKER_VERSION
    assert results["models"] == {BGE: MODELS[BGE].revision, "fake-narrow": None}  # a fake has no revision
    assert results["variants"] == ["syntax:1500", "lines:1500"]
    assert results["targets"]["tiny-shop"]["cases"] == 2
    rows = {(run["embedder"], run["variant"], run["mode"]): run for run in results["runs"]}
    modes = ("hybrid", "dense", "fts")
    assert len(results["runs"]) == len(rows) == 2 * 2 * len(modes)
    assert set(rows) == {
        (model, variant, mode)
        for model in results["models"]
        for variant in results["variants"]
        for mode in modes
    }
    for run in rows.values():
        assert (run["target"], run["cases"]) == ("tiny-shop", 2)
        assert run["chunks"] > 0
    # Each model's own input sizes its chunks, so each ingest used its own model.
    for variant in results["variants"]:
        assert rows["fake-narrow", variant, "hybrid"]["chunks"] > rows[BGE, variant, "hybrid"]["chunks"]
    # Each variant's index names it, and only the default keeps the plain version.
    assert rows[BGE, "syntax:1500", "hybrid"]["chunker_version"] == CHUNKER_VERSION
    assert rows[BGE, "lines:1500", "hybrid"]["chunker_version"] == f"{CHUNKER_VERSION}+lines-1500"
    assert set(rows["fake-narrow", "lines:1500", "dense"]["first_ranks"]) == {"shop-passwords", "shop-total"}


@pytest.mark.parametrize("variant", ["words:1500", "syntax:big", "syntax:0", "syntax:-5", "lines"])
def test_unknown_variant_refused(tmp_path: Path, fake_embedder: Embedder, variant: str) -> None:
    out = tmp_path / "chunking.json"

    with pytest.raises(EvalError, match=re.escape(repr(variant))):
        chunking_run(
            two_case_golden(tmp_path),
            FIXTURES,
            database_url="postgresql://unused",  # the run stops before it would connect
            embedders=[fake_embedder],
            variants=["syntax:1500", variant],
            out=out,
            scanner=NoSecrets(),
        )

    assert not out.exists()


def test_chunking_measures_every_local_model_by_default(
    monkeypatch: pytest.MonkeyPatch, fake_embedder: Embedder
) -> None:
    measured: list[list[str]] = []

    def load(model_id: str) -> Embedder:
        return replace(fake_embedder, model_id=model_id)  # type: ignore[type-var]

    monkeypatch.setattr(cli, "load_embedder", load)
    monkeypatch.setattr(
        cli,
        "chunking_run",
        lambda *args, embedders, **kwargs: measured.append([embedder.model_id for embedder in embedders]),
    )

    assert main(["chunking"]) == 0
    assert main(["chunking", "--embedder", JINA, "--embedder", BGE, "--embedder", JINA]) == 0

    # Named, each model is measured once, in the order given.
    assert measured == [[BGE, NOMIC, JINA], [JINA, BGE]]


def test_chunking_refuses_a_hosted_model(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "load_embedder", lambda model_id: pytest.fail(f"{model_id} was loaded"))

    with pytest.raises(SystemExit) as refused:
        main(["chunking", "--embedder", "voyage-code-4"])

    assert refused.value.code == 2
    assert "invalid choice: 'voyage-code-4'" in capsys.readouterr().err
