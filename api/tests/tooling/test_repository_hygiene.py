"""RepoLens's own repository carries no hidden characters (Trojan Source class), using its own detector."""

import subprocess
from pathlib import Path

from repolens.guardrails.flags import HIDDEN_CHARACTERS, flags_for

REPO_ROOT = Path(__file__).resolve().parents[3]


def tracked_text_files() -> list[Path]:
    listing = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"], check=True, capture_output=True
    ).stdout.split(b"\0")
    files = [REPO_ROOT / name.decode() for name in listing if name]
    return [path for path in files if path.is_file() and b"\0" not in path.read_bytes()[:8192]]


def test_tracked_files_have_no_hidden_characters() -> None:
    files = tracked_text_files()
    assert len(files) > 50

    hidden = [
        str(path.relative_to(REPO_ROOT))
        for path in files
        if HIDDEN_CHARACTERS in flags_for(path.read_text(errors="replace"), starts_file=True)
    ]

    assert hidden == []
