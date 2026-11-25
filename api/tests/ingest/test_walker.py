"""Which files are indexed and why others are skipped; name-based skips never open the file (spec: ingest)."""

from pathlib import Path

import pytest

from repolens.ingest import walker
from repolens.ingest.walker import WalkError, walk

CAP = 1024


def make_mixed_tree(root: Path) -> None:
    """One file per skip reason, built at test time so no environment file or credential is ever committed."""
    (root / "app.py").write_text("print('hi')\n")
    (root / "README.md").write_text("# Title\n\nSome words.\n")
    (root / ".env").write_text("API_TOKEN=do-not-read\n")
    (root / ".env.local").write_text("API_TOKEN=do-not-read\n")
    (root / ".env.example").write_text("PORT=8000\n")
    (root / "package-lock.json").write_text("{}\n")
    (root / "node_modules" / "left-pad").mkdir(parents=True)
    (root / "node_modules" / "left-pad" / "index.js").write_text("module.exports = 1;\n")
    (root / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    (root / "big.txt").write_text("a" * (CAP + 1))
    (root / "latin1.txt").write_bytes(b"caf\xe9\n")
    (root / "empty.py").write_text("")
    (root / "blank.md").write_text("\n\n  \n")
    (root / "link.py").symlink_to(root / "app.py")
    (root / "config.txt").write_text("flagged by the scanner\n")
    (root / "upper").mkdir()  # its own folder: on a case-insensitive disk .ENV and .env are one file
    (root / "upper" / ".ENV").write_text("API_TOKEN=do-not-read\n")
    (root / "nested").mkdir()
    (root / "nested" / ".Env.Production").write_text("API_TOKEN=do-not-read\n")
    (root / "docs").mkdir()
    (root / "docs" / "guide.md").write_text("# Guide\n")
    (root / "linked-docs").symlink_to(root / "docs", target_is_directory=True)


EXPECTED_SKIPS = {
    ".env": "environment file",
    ".env.local": "environment file",
    "package-lock.json": "lockfile",
    "node_modules": "vendored",
    "logo.png": "binary",
    "big.txt": "oversized",
    "latin1.txt": "not utf-8",
    "empty.py": "empty",
    "blank.md": "empty",
    "link.py": "symlink",
    "config.txt": "secret",
    "upper/.ENV": "environment file",
    "nested/.Env.Production": "environment file",
    "linked-docs": "symlink",
}


def test_skip_reasons(tmp_path: Path) -> None:
    make_mixed_tree(tmp_path)

    result = walk(tmp_path, secrets={"config.txt": "generic-api-key"}, max_file_bytes=CAP, max_files=100)

    assert {skip.path: skip.reason for skip in result.skipped} == EXPECTED_SKIPS
    assert sorted(f.path for f in result.files) == [".env.example", "README.md", "app.py", "docs/guide.md"]


def test_env_files_never_opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    make_mixed_tree(tmp_path)
    opened: list[str] = []
    real_read = walker.read_bytes

    def watched_read(path: Path) -> bytes:
        opened.append(path.relative_to(tmp_path).as_posix())
        return real_read(path)

    monkeypatch.setattr(walker, "read_bytes", watched_read)

    walk(tmp_path, secrets={"config.txt": "generic-api-key"}, max_file_bytes=CAP, max_files=100)

    never_read = {".env", ".env.local", "upper/.ENV", "nested/.Env.Production"}
    never_read |= {"config.txt", "package-lock.json"}
    assert not (never_read | {"link.py", "big.txt"}) & set(opened)
    assert not [path for path in opened if path.startswith("node_modules/")]
    assert ".env.example" in opened


def test_file_cap_fails_ingest(tmp_path: Path) -> None:
    for index in range(8):
        (tmp_path / f"module_{index}.py").write_text(f"VALUE = {index}\n")

    with pytest.raises(WalkError, match=r"too many files: 8 .*cap of 5"):
        walk(tmp_path, secrets={}, max_file_bytes=CAP, max_files=5)


def test_kept_file_records_content_hash_and_lines(tmp_path: Path) -> None:
    (tmp_path / "two.py").write_text("a = 1\nb = 2\n")
    (tmp_path / "no_newline.py").write_text("a = 1\nb = 2")

    files = {f.path: f for f in walk(tmp_path, secrets={}, max_file_bytes=CAP, max_files=10).files}

    assert files["two.py"].line_count == 2
    assert files["no_newline.py"].line_count == 2
    assert files["two.py"].text == "a = 1\nb = 2\n"
    assert len(files["two.py"].sha256) == 64


def test_unreadable_entries_are_recorded(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text("A = 1\n")
    (tmp_path / "locked.py").write_text("B = 2\n")
    (tmp_path / "locked-dir").mkdir()
    (tmp_path / "locked-dir" / "inside.py").write_text("C = 3\n")
    (tmp_path / "locked.py").chmod(0)
    (tmp_path / "locked-dir").chmod(0)
    try:
        result = walk(tmp_path, secrets={}, max_file_bytes=CAP, max_files=10)
    finally:
        (tmp_path / "locked.py").chmod(0o644)
        (tmp_path / "locked-dir").chmod(0o755)

    assert {skip.path: skip.reason for skip in result.skipped} == {
        "locked.py": "unreadable",
        "locked-dir": "unreadable",
    }
    assert [f.path for f in result.files] == ["ok.py"]


def test_crlf_lines_counted_like_git(tmp_path: Path) -> None:
    (tmp_path / "windows.py").write_bytes(b"a = 1\r\nb = 2\r\n")

    (only,) = walk(tmp_path, secrets={}, max_file_bytes=CAP, max_files=10).files

    assert only.line_count == 2
    assert only.text == "a = 1\r\nb = 2\r\n"


@pytest.mark.parametrize(
    "name",
    ["package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb", "uv.lock", "poetry.lock"],
)
def test_lockfiles_skipped(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text("{}\n")

    result = walk(tmp_path, secrets={}, max_file_bytes=CAP, max_files=10)

    assert [(skip.path, skip.reason) for skip in result.skipped] == [(name, "lockfile")]
