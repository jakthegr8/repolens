"""RepoLens's own repository carries no hidden characters (Trojan Source class), using its own detector.

Covers every tracked text file, decoded as UTF-8, the repository's encoding. Binary files are skipped.
"""

import subprocess
from pathlib import Path

from repolens.guardrails.flags import HIDDEN_CHARACTERS, flags_for

REPO_ROOT = Path(__file__).resolve().parents[3]


def tracked_text() -> dict[str, str]:
    listing = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "-z"], check=True, capture_output=True
    ).stdout.split(b"\0")
    texts: dict[str, str] = {}
    for name in filter(None, listing):
        path = REPO_ROOT / name.decode()
        if not path.is_file():  # listed by git but not on disk, such as a deletion not yet committed
            continue
        data = path.read_bytes()
        if b"\0" not in data[:8192]:
            texts[name.decode()] = data.decode("utf-8")
    return texts


def test_tracked_files_have_no_hidden_characters() -> None:
    texts = tracked_text()
    assert len(texts) > 50

    hidden = [name for name, text in texts.items() if HIDDEN_CHARACTERS in flags_for(text, starts_file=True)]

    assert hidden == []
