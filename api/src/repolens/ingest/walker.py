"""Chooses which files of a source tree get indexed, and records why every other file was skipped.

Skips decided by a file's name, its secret-scan finding or its size happen before the file is opened, so
environment files and files holding secrets are never read at all.
"""

import hashlib
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

VCS_DIRS = frozenset({".git", ".hg", ".svn"})  # repository metadata, not source: skipped without a record
VENDORED_DIRS = frozenset(
    {
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        "dist",
        "build",
        ".next",
        "out",
        "coverage",
        "vendor",
        "target",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".gradle",
        ".idea",
        ".vscode",
    }
)
LOCKFILES = frozenset(
    {
        "package-lock.json",
        "npm-shrinkwrap.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "bun.lock",
        "bun.lockb",
        "poetry.lock",
        "uv.lock",
        "Pipfile.lock",
        "Cargo.lock",
        "composer.lock",
        "Gemfile.lock",
        "go.sum",
    }
)
ENV_EXAMPLES = frozenset({".env.example", ".env.sample", ".env.template"})
BINARY_SNIFF_BYTES = 8192


@dataclass(frozen=True)
class SourceFile:
    path: str  # relative to the source root, with forward slashes
    text: str
    sha256: str
    line_count: int


@dataclass(frozen=True)
class Skip:
    path: str
    reason: str
    detail: str | None = None


@dataclass
class Walk:
    files: list[SourceFile] = field(default_factory=list)
    skipped: list[Skip] = field(default_factory=list)


class WalkError(Exception):
    """The tree as a whole cannot be indexed; the message says why."""


def read_bytes(path: Path) -> bytes:
    """The walker's only file read, kept separate so a test can watch every file it opens."""
    return path.read_bytes()


def is_environment_file(name: str) -> bool:
    lowered = name.lower()  # .ENV and .Env.local are still environment files
    return (lowered == ".env" or lowered.startswith(".env.")) and lowered not in ENV_EXAMPLES


def line_count(text: str) -> int:
    """Lines as git and GitHub number them: split on newline (CRLF included), with a last line that may lack
    one. A file using bare carriage returns, the classic Mac convention, counts as one line, as in git."""
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def walk(root: Path, *, secrets: Mapping[str, str], max_file_bytes: int, max_files: int) -> Walk:
    """Select indexable files under `root`. `secrets` maps relative paths to the scanner rule that fired."""
    result = Walk()
    candidates: list[tuple[str, Path]] = []

    def unreadable_folder(error: OSError) -> None:
        result.skipped.append(Skip(Path(str(error.filename)).relative_to(root).as_posix(), "unreadable"))

    # os.walk does not follow symlinked folders, and reports folders it cannot list to `onerror`.
    for dirpath, dirnames, filenames in os.walk(root, onerror=unreadable_folder):
        current = Path(dirpath)
        dirnames.sort()
        for dirname in list(dirnames):
            path = current / dirname
            relative = path.relative_to(root).as_posix()
            if dirname in VCS_DIRS:
                dirnames.remove(dirname)
            elif path.is_symlink():
                result.skipped.append(Skip(relative, "symlink"))
                dirnames.remove(dirname)
            elif dirname in VENDORED_DIRS:
                result.skipped.append(Skip(relative, "vendored"))
                dirnames.remove(dirname)
        for filename in sorted(filenames):
            path = current / filename
            relative = path.relative_to(root).as_posix()
            skip = _skip_before_reading(path, relative, secrets, max_file_bytes)
            if skip is None:
                candidates.append((relative, path))
            else:
                result.skipped.append(skip)

    if len(candidates) > max_files:
        raise WalkError(f"too many files: {len(candidates)} to index, over the cap of {max_files}")

    for relative, path in candidates:
        try:
            data = read_bytes(path)
        except OSError:  # unreadable, or removed while the walk ran
            result.skipped.append(Skip(relative, "unreadable"))
            continue
        if b"\x00" in data[:BINARY_SNIFF_BYTES]:
            result.skipped.append(Skip(relative, "binary"))
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            result.skipped.append(Skip(relative, "not utf-8"))
            continue
        if not text.strip():
            result.skipped.append(Skip(relative, "empty"))
            continue
        result.files.append(SourceFile(relative, text, hashlib.sha256(data).hexdigest(), line_count(text)))
    return result


def _skip_before_reading(
    path: Path, relative: str, secrets: Mapping[str, str], max_bytes: int
) -> Skip | None:
    if path.is_symlink():
        return Skip(relative, "symlink")
    if is_environment_file(path.name):
        return Skip(relative, "environment file")
    if path.name in LOCKFILES:
        return Skip(relative, "lockfile")
    if relative in secrets:
        return Skip(relative, "secret", secrets[relative])
    try:
        size = path.lstat().st_size
    except OSError:  # removed while the walk ran
        return Skip(relative, "unreadable")
    if size > max_bytes:
        return Skip(relative, "oversized")
    return None
