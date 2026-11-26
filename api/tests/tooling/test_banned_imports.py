"""Only `repolens/llm.py` may import the Claude SDK, and the lint gate enforces it (spec: quality-gates)."""

import subprocess
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[2]
SOURCE = "import anthropic\n\nVERSION = anthropic.__version__\n"


def ruff(path: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "--stdin-filename", path, "-"],
        input=SOURCE,
        capture_output=True,
        text=True,
        cwd=API_DIR,
        check=False,
    )


def test_sdk_import_confined() -> None:
    elsewhere = ruff("src/repolens/other.py")
    client = ruff("src/repolens/llm.py")

    assert elsewhere.returncode == 1
    assert "TID251" in elsewhere.stdout
    assert client.returncode == 0, client.stdout
