"""Where a repository may come from: a public GitHub URL, or a folder under the sources root.

Remote sources are validated before any network call. Fetching is a shallow git clone, capped in time and in
size while it downloads.
"""

import os
import re
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

# https only, github.com only, exactly owner/repo (with an optional .git and trailing slash). Owners follow
# GitHub's rule: letters, digits and single inner hyphens, at most 39 characters.
GITHUB_URL = re.compile(
    r"https://github\.com/"
    r"(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})/"
    r"(?P<name>[A-Za-z0-9._-]{1,100}?)(?:\.git)?/?"
)


class SourceError(ValueError):
    """The source was rejected or could not be fetched; the message says why."""


@dataclass(frozen=True)
class GithubSource:
    owner: str
    name: str


@dataclass(frozen=True)
class LocalSource:
    path: Path


Source = GithubSource | LocalSource


def parse_source(raw: str, sources_root: Path) -> Source:
    """Accept a public GitHub URL or a folder under `sources_root`; reject everything else."""
    if "://" in raw or raw.startswith("git@") or raw != raw.strip():
        match = GITHUB_URL.fullmatch(raw)
        if match is None or match["name"] in {".", ".."}:
            raise SourceError("only https://github.com/<owner>/<repo> URLs are accepted")
        return GithubSource(owner=match["owner"], name=match["name"])
    return LocalSource(path=_resolve_local(raw, sources_root))


def _resolve_local(raw: str, sources_root: Path) -> Path:
    root = sources_root.resolve(strict=True)
    try:
        path = (root / raw).resolve(strict=True)  # an absolute `raw` replaces the root in the join
    except (OSError, RuntimeError) as exc:  # missing path, or a symlink loop
        raise SourceError(f"no readable folder at {raw!r} under the sources root") from exc
    if not path.is_relative_to(root):
        raise SourceError("the path resolves outside the sources root")
    if not path.is_dir():
        raise SourceError("a local source must be a folder")
    return path


def clone_command(source: GithubSource, dest: Path) -> list[str]:
    # Only https may be used, so a redirect or a .gitmodules entry cannot switch to file://, ssh:// or ext::.
    return [
        "git",
        "-c",
        "protocol.allow=never",
        "-c",
        "protocol.https.allow=always",
        "clone",
        "--depth",
        "1",
        "--single-branch",
        "--no-tags",
        f"https://github.com/{source.owner}/{source.name}.git",
        str(dest),
    ]


class Process(Protocol):
    def poll(self) -> int | None: ...
    def kill(self) -> None: ...
    def wait(self, timeout: float | None = None) -> int: ...


def folder_bytes(folder: Path) -> int:
    total = 0
    for dirpath, _, filenames in os.walk(folder):
        for filename in filenames:
            try:
                total += os.lstat(os.path.join(dirpath, filename)).st_size
            except FileNotFoundError:  # git renames its temporary files while it works
                continue
    return total


def run_bounded(
    start: Callable[[], Process], folder: Path, *, timeout_s: float, max_bytes: int, poll_s: float = 0.5
) -> None:
    """Run a fetch, stopping it once it runs past `timeout_s` or its folder grows past `max_bytes`."""
    process = start()
    deadline = time.monotonic() + timeout_s
    while (code := process.poll()) is None:
        if time.monotonic() > deadline:
            _stop(process)
            raise SourceError("clone timed out")
        if folder_bytes(folder) > max_bytes:
            _stop(process)
            raise SourceError("repository too large")
        time.sleep(poll_s)
    if code != 0:
        raise SourceError(f"clone failed with exit code {code}")


def _stop(process: Process) -> None:
    process.kill()
    process.wait(timeout=5)


def head_revision(checkout: Path) -> str:
    result = subprocess.run(  # noqa: S603 - fixed arguments, no shell
        ["git", "-C", str(checkout), "rev-parse", "HEAD"],  # noqa: S607 - git is found on PATH by design
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.stdout.strip()


def clone(source: GithubSource, dest: Path, *, timeout_s: float, max_bytes: int) -> str:
    """Shallow-clone `source` into `dest` and return the commit SHA."""
    # A bare environment: no inherited credentials, askpass helpers, or user config with URL rewrites.
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(dest.parent),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_LFS_SKIP_SMUDGE": "1",
    }
    run_bounded(
        lambda: subprocess.Popen(  # noqa: S603 - argv built from a validated source, no shell
            clone_command(source, dest), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        ),
        dest,
        timeout_s=timeout_s,
        max_bytes=max_bytes,
    )
    return head_revision(dest)


def permalink(source: Source, *, revision: str, path: str, start: int, end: int) -> str | None:
    """A link to exact lines at the indexed commit; local sources have none."""
    if not isinstance(source, GithubSource):
        return None
    return f"https://github.com/{source.owner}/{source.name}/blob/{revision}/{quote(path)}#L{start}-L{end}"
