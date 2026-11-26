"""Checks over the repository's Markdown, for the docs tests (spec: docs)."""

import re
import subprocess
from pathlib import Path

# [text](target) or ![alt](target). The target is <...>, or a run with no space and no ")", and a title in
# double or single quotes may follow it.
# shortcut: a bare target holding ")" is not matched; widen the pattern when a doc links such a path.
_LINK = re.compile(r"\[[^\]]*\]\((?:<([^>]*)>|([^)\s]+))(?:\s+(?:\"[^\"]*\"|'[^']*'))?\)")
_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:")
_INLINE_CODE = re.compile(r"`[^`]*`")
_FENCES = ("```", "~~~")


def tracked_markdown(root: Path) -> list[Path]:
    """Every Markdown file git tracks under `root` that is on disk."""
    listing = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.md"], check=True, capture_output=True
    ).stdout.split(b"\0")
    return [path for name in listing if name and (path := root / name.decode()).is_file()]


def broken_links(root: Path, files: list[Path]) -> list[str]:
    """Each relative link whose target is missing or outside `root`, as `file:line: target`, resolved from the
    linking file's folder. External links, in-page anchors, and links inside code are not checked."""
    inside = root.resolve()
    broken: list[str] = []
    for path in files:
        fence: str | None = None
        for number, line in enumerate(path.read_text().splitlines(), start=1):
            marker = line.lstrip()[:3]
            if marker in _FENCES and fence in (None, marker):
                fence = None if fence else marker
                continue
            if fence:
                continue
            for angled, bare in _LINK.findall(_INLINE_CODE.sub("", line)):
                target = angled or bare
                if _SCHEME.match(target) or target.startswith("#"):
                    continue
                resolved = (path.parent / target.split("#", 1)[0]).resolve()
                if not resolved.is_relative_to(inside) or not resolved.exists():
                    broken.append(f"{path.relative_to(root)}:{number}: {target}")
    return broken
