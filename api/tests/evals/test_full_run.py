"""A full run checks every expected file at its pinned commit before measuring anything (spec: evals).

The remote is a local bare repository, so these tests need no network.
"""

import json
import os
import subprocess
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from repolens.embeddings import MODELS, Embedder, EmbeddingFailed, FastEmbedEmbedder, ModelMissing
from repolens.evals.retrieval import EvalError, fetch_pinned, full_run

FIXTURES = Path(__file__).resolve().parents[3] / "evals" / "fixtures"
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(*args: str) -> str:
    identity = ["-c", "user.name=RepoLens tests", "-c", "user.email=tests@repolens.invalid"]
    done = subprocess.run(["git", *identity, *args], check=True, capture_output=True, text=True, env=GIT_ENV)
    return done.stdout.strip()


def bare_repository(tmp_path: Path) -> tuple[Path, str]:
    """A bare repository with one commit holding app.py, and that commit's SHA."""
    work = tmp_path / "work"
    work.mkdir()
    git("init", "-q", str(work))
    (work / "app.py").write_text("print('hi')\n")
    git("-C", str(work), "add", "app.py")
    git("-C", str(work), "commit", "-q", "-m", "first")
    bare = tmp_path / "shop.git"
    git("clone", "-q", "--bare", str(work), str(bare))
    return bare, git("-C", str(work), "rev-parse", "HEAD")


def one_case_golden(tmp_path: Path, sha: str) -> Path:
    """A golden set with one answerable case about the bare repository's app.py."""
    golden = tmp_path / "golden.yaml"
    golden.write_text(
        "cases:\n"
        "  - id: shop-start\n"
        f"    target: github:acme/shop@{sha}\n"
        "    question: Where does the app print hi?\n"
        "    answerable: true\n"
        "    expected_files: [app.py]\n"
    )
    return golden


def test_pinned_commit_is_checked_out(tmp_path: Path) -> None:
    bare, sha = bare_repository(tmp_path)

    checkout = fetch_pinned(str(bare), sha, tmp_path / "checkout")

    assert (checkout / "app.py").read_text() == "print('hi')\n"


def test_missing_file_at_pinned_commit_stops_run(tmp_path: Path) -> None:
    bare, sha = bare_repository(tmp_path)
    golden = tmp_path / "golden.yaml"
    golden.write_text(
        "cases:\n"
        "  - id: shop-missing\n"
        f"    target: github:acme/shop@{sha}\n"
        "    question: Where does the app start?\n"
        "    answerable: true\n"
        "    expected_files: [app.py, missing.py]\n"
    )
    out = tmp_path / "retrieval.json"

    with pytest.raises(EvalError, match=rf"case shop-missing: missing\.py does not exist at {sha[:7]}"):
        full_run(
            golden,
            FIXTURES,
            database_url="postgresql://unused",  # the run stops before it would connect
            embedder_ids=["BAAI/bge-small-en-v1.5"],
            out=out,
            remote=lambda target: str(bare),
        )

    assert not out.exists()


def test_full_run_writes_results(
    tmp_path: Path, database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    bare, sha = bare_repository(tmp_path)
    golden = one_case_golden(tmp_path, sha)
    out = tmp_path / "results" / "retrieval.json"

    full_run(
        golden,
        FIXTURES,
        database_url=database_url,
        embedder_ids=["BAAI/bge-small-en-v1.5"],
        out=out,
        remote=lambda target: str(bare),
    )

    results = json.loads(out.read_text())
    assert (
        "every expected file of the 1 answerable cases exists at its pinned commit" in capsys.readouterr().out
    )
    assert results["targets"] == {f"github:acme/shop@{sha}": {"revision": sha, "cases": 1}}
    assert results["models"] == {"BAAI/bge-small-en-v1.5": MODELS["BAAI/bge-small-en-v1.5"].revision}
    assert [(run["mode"], run["hit_at_5"], run["first_ranks"]) for run in results["runs"]] == [
        ("hybrid", 1.0, {"shop-start": 1}),
        ("dense", 1.0, {"shop-start": 1}),
        ("fts", 1.0, {"shop-start": 1}),
    ]


def test_hosted_embedder_skipped_without_key(
    tmp_path: Path, database_url: str, capsys: pytest.CaptureFixture[str]
) -> None:
    bare, sha = bare_repository(tmp_path)
    out = tmp_path / "results" / "retrieval.json"

    full_run(
        one_case_golden(tmp_path, sha),
        FIXTURES,
        database_url=database_url,
        embedder_ids=["BAAI/bge-small-en-v1.5", "voyage-code-4"],
        out=out,
        remote=lambda target: str(bare),
    )

    results = json.loads(out.read_text())
    assert "voyage-code-4 skipped: VOYAGE_API_KEY is not set" in capsys.readouterr().out
    assert list(results["models"]) == ["BAAI/bge-small-en-v1.5"]
    assert {run["embedder"] for run in results["runs"]} == {"BAAI/bge-small-en-v1.5"}


class RateLimited:
    """voyage-code-4 on an account Voyage limits: every request is refused."""

    model_id, dim, max_tokens = "voyage-code-4", 1024, 1024

    def count_tokens(self, text: str) -> int:
        return len(text.split()) + 1

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        raise EmbeddingFailed("Voyage answered 429: reduced rate limits")

    def embed_query(self, text: str) -> list[float]:
        raise EmbeddingFailed("Voyage answered 429: reduced rate limits")


def tokenizer_missing() -> Embedder:
    raise ModelMissing("embedding model voyage-code-4 at ac780b4 is not cached")


@pytest.mark.parametrize("hosted", [RateLimited, tokenizer_missing], ids=["refused", "tokenizer-missing"])
def test_hosted_embedder_failure_keeps_local_results(
    tmp_path: Path,
    database_url: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    bge: FastEmbedEmbedder,
    hosted: Callable[[], Embedder],
) -> None:
    monkeypatch.setenv("VOYAGE_API_KEY", "voyage-test-key")
    monkeypatch.setattr(
        "repolens.evals.retrieval.load_embedder",
        lambda model_id, **_: hosted() if model_id == "voyage-code-4" else bge,
    )
    bare, sha = bare_repository(tmp_path)
    out = tmp_path / "results" / "retrieval.json"

    full_run(
        one_case_golden(tmp_path, sha),
        FIXTURES,
        database_url=database_url,
        embedder_ids=["BAAI/bge-small-en-v1.5", "voyage-code-4"],
        out=out,
        remote=lambda target: str(bare),
    )

    results = json.loads(out.read_text())
    assert "voyage-code-4 failed, so it has no results: " in capsys.readouterr().out
    assert list(results["models"]) == ["BAAI/bge-small-en-v1.5"]
    assert {run["embedder"] for run in results["runs"]} == {"BAAI/bge-small-en-v1.5"}


def test_run_that_measures_nothing_writes_nothing(tmp_path: Path, database_url: str) -> None:
    bare, sha = bare_repository(tmp_path)
    out = tmp_path / "results" / "retrieval.json"

    with pytest.raises(EvalError, match="no embedding model was measured"):
        full_run(
            one_case_golden(tmp_path, sha),
            FIXTURES,
            database_url=database_url,
            embedder_ids=["voyage-code-4"],  # and no key, so it is skipped
            out=out,
            remote=lambda target: str(bare),
        )

    assert not out.exists()  # a committed results file would have been left as it was
