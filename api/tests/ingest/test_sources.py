"""Where a repository may come from, and how fetching it is bounded (spec: ingest)."""

import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from repolens.ingest.sources import (
    GithubSource,
    LocalSource,
    SourceError,
    clone_command,
    clone_env,
    head_revision,
    parse_source,
    permalink,
    run_bounded,
)

TEMPLATE = "full-stack-fastapi-template"


@pytest.mark.parametrize(
    ("raw", "owner", "name"),
    [
        (f"https://github.com/fastapi/{TEMPLATE}", "fastapi", TEMPLATE),
        (f"https://github.com/fastapi/{TEMPLATE}.git", "fastapi", TEMPLATE),
        (f"https://github.com/fastapi/{TEMPLATE}/", "fastapi", TEMPLATE),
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
        "https://GITHUB.com/a/b",
        "https://github.com/a%2Fb/c",
        "https://github.com/" + chr(0x430) + "dmin/b",  # a Cyrillic letter that looks like "a"
        "https://github.com\\a\\b",
    ],
)
def test_unsafe_urls_rejected(tmp_path: Path, raw: str) -> None:
    with pytest.raises(SourceError, match=r"https://github\.com/<owner>/<repo>"):
        parse_source(raw, sources_root=tmp_path)


def test_clone_command_is_shallow_and_https_only(tmp_path: Path) -> None:
    command = clone_command(GithubSource(owner="a", name="b"), tmp_path / "checkout")

    assert command[:5] == ["git", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always"]
    assert {"--depth", "1", "--single-branch", "--no-tags"} <= set(command)
    assert "--recurse-submodules" not in command
    assert command[-2:] == ["https://github.com/a/b.git", str(tmp_path / "checkout")]


def test_clone_env_inherits_nothing_from_the_user(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GIT_ASKPASS", "/usr/bin/secret-helper")
    monkeypatch.setenv("GITHUB_TOKEN", "should-not-leak")

    env = clone_env(home=tmp_path)

    assert env["HOME"] == str(tmp_path)
    assert env["GIT_CONFIG_GLOBAL"] == "/dev/null"
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_TERMINAL_PROMPT"] == "0"
    assert set(env) == {
        "PATH",
        "HOME",
        "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_NOSYSTEM",
        "GIT_TERMINAL_PROMPT",
        "GIT_LFS_SKIP_SMUDGE",
    }


class FakeProcess:
    """A clone that keeps running until killed, or that exits after a given number of polls."""

    def __init__(self, on_poll: Callable[[], object] | None = None, exit_after: int | None = None) -> None:
        self.killed = False
        self.on_poll = on_poll
        self.exit_after = exit_after
        self.polls = 0

    def poll(self) -> int | None:
        self.polls += 1
        if self.on_poll is not None:
            self.on_poll()
        if self.killed:
            return -9
        if self.exit_after is not None and self.polls >= self.exit_after:
            return 0
        return None

    def kill(self) -> None:
        self.killed = True

    def wait(self, timeout: float | None = None) -> int:
        return -9 if self.killed else 0


def test_clone_timeout_fails_ingest(tmp_path: Path) -> None:
    process = FakeProcess()
    started = time.monotonic()

    with pytest.raises(SourceError, match="clone timed out"):
        run_bounded(lambda: process, tmp_path, timeout_s=0.2, max_bytes=10**9, poll_s=0.02)

    assert process.killed
    assert time.monotonic() - started < 2


def test_clone_stopped_at_size_cap(tmp_path: Path) -> None:
    written = iter(range(10_000))
    process = FakeProcess(on_poll=lambda: (tmp_path / f"blob{next(written)}").write_bytes(b"x" * 4096))

    with pytest.raises(SourceError, match="repository too large"):
        run_bounded(lambda: process, tmp_path, timeout_s=10, max_bytes=40_000, poll_s=0.0)

    assert process.killed


def test_size_cap_checked_after_a_fast_clone(tmp_path: Path) -> None:
    def write_everything_at_once() -> None:
        (tmp_path / "huge.pack").write_bytes(b"x" * 100_000)

    process = FakeProcess(on_poll=write_everything_at_once, exit_after=1)

    with pytest.raises(SourceError, match="repository too large"):
        run_bounded(lambda: process, tmp_path, timeout_s=10, max_bytes=40_000, poll_s=0.0)


def test_process_stopped_when_the_watcher_itself_fails(tmp_path: Path) -> None:
    process = FakeProcess()

    with pytest.raises(OSError, match="disk vanished"):
        run_bounded(
            lambda: process,
            tmp_path / "missing",
            timeout_s=10,
            max_bytes=1,
            poll_s=0.0,
            measure=lambda _: (_ for _ in ()).throw(OSError("disk vanished")),
        )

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

    assert head_revision(tmp_path, env=clone_env(home=tmp_path)) == git("rev-parse", "HEAD")


def test_local_folder_inside_root_accepted(tmp_path: Path) -> None:
    (tmp_path / "project").mkdir()
    expected = LocalSource(path=(tmp_path / "project").resolve())

    assert parse_source("project", sources_root=tmp_path) == expected
    assert parse_source(str(tmp_path / "project"), sources_root=tmp_path) == expected


@pytest.fixture
def sources_root(tmp_path: Path) -> Path:
    root = tmp_path / "sources"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (root / "link-out").symlink_to(outside, target_is_directory=True)
    (root / "a-file.txt").write_text("not a folder\n")
    return root


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("../outside", "outside the sources root"),
        ("link-out", "outside the sources root"),
        ("/", "outside the sources root"),
        ("missing-folder", "no readable folder"),
        ("nul\x00byte", "no readable folder"),
        ("a-file.txt", "must be a folder"),
    ],
)
def test_local_escapes_rejected(sources_root: Path, raw: str, reason: str) -> None:
    with pytest.raises(SourceError, match=reason):
        parse_source(raw, sources_root=sources_root)


def test_permalink_pins_commit() -> None:
    link = permalink(
        GithubSource(owner="fastapi", name=TEMPLATE),
        revision="77e550a73bb49dd2967622c5ed11bf7a49603c93",
        path="backend/app/core/security.py",
        start=10,
        end=24,
    )

    assert link == (
        f"https://github.com/fastapi/{TEMPLATE}/blob/"
        "77e550a73bb49dd2967622c5ed11bf7a49603c93/backend/app/core/security.py#L10-L24"
    )


def test_permalink_quotes_the_path() -> None:
    link = permalink(GithubSource(owner="o", name="r"), revision="abc", path="a b/#?%é.py", start=1, end=1)

    assert link == "https://github.com/o/r/blob/abc/a%20b/%23%3F%25%C3%A9.py#L1-L1"


def test_local_source_has_no_permalink(tmp_path: Path) -> None:
    assert permalink(LocalSource(path=tmp_path), revision="abc", path="a.py", start=1, end=2) is None
