"""A full run checks every expected file at its pinned commit before measuring anything (spec: evals).

The remote is a local bare repository, so these tests need no network.
"""

import os
import subprocess
from pathlib import Path

import pytest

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
