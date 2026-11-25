"""Where a repository may come from, and how fetching it is bounded (spec: ingest)."""

import subprocess
import time
from pathlib import Path

import pytest

from repolens.ingest.sources import (
    GithubSource,
    LocalSource,
    SourceError,
    clone_command,
    head_revision,
    parse_source,
    permalink,
    run_bounded,
)


@pytest.mark.parametrize(
    ("raw", "owner", "name"),
    [
        ("https://github.com/fastapi/full-stack-fastapi-template", "fastapi", "full-stack-fastapi-template"),
        ("https://github.com/fastapi/full-stack-fastapi-template.git", "fastapi", "full-stack-fastapi-template"),
        ("https://github.com/fastapi/full-stack-fastapi-template/", "fastapi", "full-stack-fastapi-template"),
        ("https://github.com/a-b/c.d_e", "a-b", "c.d_e"),
    ],
)
def test_github_urls_accepted(tmp_path: Path, raw: str, owner: str, name: str) -> None:
    assert parse_source(raw, sources_root=tmp_path) == GithubSource(owner=owner, name=name)


@pytest.mark.parametrize(
    "raw",
    [
        "http://github.com/a/b",
        "git@github.com:a/b.git",
        "ssh://git@github.com/a/b",
        "file:///etc/passwd",
        "https://gitlab.com/a/b",
        "https://github.com.evil.example/a/b",
        "https://evil.example/github.com/a/b",
        "https://github.com:8443/a/b",
        "https://user:secret@github.com/a/b",
        "https://user@github.com/a/b",
        "https://140.82.112.3/a/b",
        "https://github.com/a/b/tree/main",
        "https://github.com/a",
        "https://github.com/a/b?ref=x",
        "https://github.com/a/b#readme",
        "https://github.com/-a/b",
        "https://github.com/a/..",
        "https://github.com/a/.",
        " https://github.com/a/b",
        "https://github.com/a/b\n",
        "HTTPS://github.com/a/b",
    ],
)
def test_unsafe_urls_rejected(tmp_path: Path, raw: str) -> None:
    with pytest.raises(SourceError):
        parse_source(raw, sources_root=tmp_path)


def test_clone_command_is_shallow_and_https_only(tmp_path: Path) -> None:
    command = clone_command(GithubSource(owner="a", name="b"), tmp_path / "checkout")

    assert command[:5] == ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always"]
    assert {"--depth", "1", "--single-branch", "--no-tags"} <= set(command)
    assert "--recurse-submodules" not in command
    assert command[-2:] == ["https://github.com/a/b.git", str(tmp_path / "checkout")]


class StuckProcess:
    """Never finishes on its own, like a clone of a huge repository on a slow link."""

    def __init__(self, on_poll: object = None) -> None:
        self.killed = False
        self.on_poll = on_poll
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if callable(self.on_poll):
            self.on_poll()
        return -9 if self.killed else None

    def kill(self) -> None:
        self.killed = True

    def wait(self, timeout: float | None = None) -> int:
        return -9


def test_clone_timeout_fails_ingest(tmp_path: Path) -> None:
    process = StuckProcess()
    started = time.monotonic()

    with pytest.raises(SourceError, match="clone timed out"):
        run_bounded(lambda: process, tmp_path, timeout_s=0.2, max_bytes=10**9, poll_s=0.02)

    assert process.killed
    assert time.monotonic() - started < 2


def test_clone_stopped_at_size_cap(tmp_path: Path) -> None:
    written = iter(range(10_000))
    process = StuckProcess(on_poll=lambda: (tmp_path / f"blob{next(written)}").write_bytes(b"x" * 4096))

    with pytest.raises(SourceError, match="repository too large"):
        run_bounded(lambda: process, tmp_path, timeout_s=10, max_bytes=40_000, poll_s=0.0)

    assert process.killed


def test_head_revision_reads_the_commit(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(tmp_path), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    git("init", "-q")
    (tmp_path / "README.md").write_text("hello\n")
    git("add", "README.md")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", "first")

    assert head_revision(tmp_path) == git("rev-parse", "HEAD")


def test_local_folder_inside_root_accepted(tmp_path: Path) -> None:
    (tmp_path / "project").mkdir()

    assert parse_source("project", sources_root=tmp_path) == LocalSource(path=(tmp_path / "project").resolve())
    assert parse_source(str(tmp_path / "project"), sources_root=tmp_path) == LocalSource(
        path=(tmp_path / "project").resolve()
    )


def test_local_escapes_rejected(tmp_path: Path) -> None:
    root = tmp_path / "sources"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "link-out").symlink_to(outside, target_is_directory=True)

    for raw in [str(outside), "../outside", "link-out", "missing-folder"]:
        with pytest.raises(SourceError):
            parse_source(raw, sources_root=root)


def test_permalink_pins_commit() -> None:
    link = permalink(
        GithubSource(owner="fastapi", name="full-stack-fastapi-template"),
        revision="77e550a73bb49dd2967622c5ed11bf7a49603c93",
        path="backend/app/core/security.py",
        start=10,
        end=24,
    )

    assert link == (
        "https://github.com/fastapi/full-stack-fastapi-template/blob/"
        "77e550a73bb49dd2967622c5ed11bf7a49603c93/backend/app/core/security.py#L10-L24"
    )


def test_local_source_has_no_permalink(tmp_path: Path) -> None:
    assert permalink(LocalSource(path=tmp_path), revision="abc", path="a.py", start=1, end=2) is None
