"""Checks over the repository's Markdown, for the docs tests (spec: docs)."""

import re
import subprocess
from pathlib import Path

# [text](target) or ![alt](target), with an optional "title" after the target.
_LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")
_INLINE_CODE = re.compile(r"`[^`]*`")


def tracked_markdown(root: Path) -> list[Path]:
    """Every Markdown file git tracks under `root` that is on disk."""
    listing = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.md"], check=True, capture_output=True
    ).stdout.split(b"\0")
    return [path for name in listing if name and (path := root / name.decode()).is_file()]


def broken_links(root: Path, files: list[Path]) -> list[str]:
    """Each relative link whose target does not exist, as `file:line: target`, resolved from the linking
    file's folder. External links, in-page anchors, and links inside code are not checked."""
    broken: list[str] = []
    for path in files:
        fenced = False
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for target in _LINK.findall(_INLINE_CODE.sub("", line)):
                if _SCHEME.match(target) or target.startswith("#"):
                    continue
                if not (path.parent / target.split("#", 1)[0]).exists():
                    broken.append(f"{path.relative_to(root)}:{number}: {target}")
    return broken
