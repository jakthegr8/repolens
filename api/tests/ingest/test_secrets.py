"""Secrets are found by gitleaks with RepoLens's own rules, before anything is stored (spec: ingest)."""

import secrets as random
import shutil
import string
from pathlib import Path

import pytest

from repolens.ingest import walker
from repolens.ingest.secrets import CONFIG, IGNORE_FILE, GitleaksScanner, ScanError
from repolens.ingest.walker import walk


def planted_token() -> str:
    """A credential-shaped token made at test time, so none is ever committed."""
    alphabet = string.ascii_letters + string.digits
    return "ghp_" + "".join(random.choice(alphabet) for _ in range(36))


def test_finding_skips_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    token = planted_token()
    (tmp_path / "settings.py").write_text(f"TOKEN = '{token}'\n")
    (tmp_path / "app.py").write_text("print('hi')\n")
    opened: list[str] = []
    real_read = walker.read_bytes

    def watched_read(path: Path) -> bytes:
        opened.append(path.name)
        return real_read(path)

    monkeypatch.setattr(walker, "read_bytes", watched_read)

    result = walk(tmp_path, secrets={"settings.py": "github-pat"}, max_file_bytes=10_000, max_files=10)

    assert [(s.path, s.reason, s.detail) for s in result.skipped] == [("settings.py", "secret", "github-pat")]
    assert "settings.py" not in opened
    assert all(token not in f.text for f in result.files)


def test_scanner_failure_fails_ingest(tmp_path: Path) -> None:
    with pytest.raises(ScanError, match="secret scan unavailable"):
        GitleaksScanner(binary=str(tmp_path / "no-such-gitleaks")).scan(tmp_path)

    failing = tmp_path / "failing-gitleaks"
    failing.write_text("#!/bin/sh\nexit 3\n")
    failing.chmod(0o755)
    with pytest.raises(ScanError, match="secret scan unavailable"):
        GitleaksScanner(binary=str(failing)).scan(tmp_path)


def test_scan_ignores_in_repo_suppression(tmp_path: Path) -> None:
    command = GitleaksScanner().command(tmp_path)

    assert command[command.index("--config") + 1] == str(CONFIG)
    assert command[command.index("--gitleaks-ignore-path") + 1] == str(IGNORE_FILE)
    assert "--ignore-gitleaks-allow" in command
    assert CONFIG.is_file()
    assert IGNORE_FILE.is_file()
    assert IGNORE_FILE.read_text() == ""
    assert not CONFIG.is_relative_to(tmp_path)


def test_real_gitleaks_finds_tokens_despite_repo_suppression(tmp_path: Path) -> None:
    if shutil.which("gitleaks") is None:
        pytest.fail("gitleaks is not on PATH: run `make tools`, or `make api-test`, which adds .tools/bin")
    (tmp_path / "plain.txt").write_text(f"TOKEN={planted_token()}\n")
    (tmp_path / "allowed.txt").write_text(f"TOKEN={planted_token()}  # gitleaks:allow\n")
    (tmp_path / ".gitleaks.toml").write_text("[extend]\nuseDefault = true\n[allowlist]\npaths = ['''.*''']\n")

    findings = GitleaksScanner().scan(tmp_path)

    assert set(findings) == {"plain.txt", "allowed.txt"}
    assert all(rule for rule in findings.values())


def fake_gitleaks(tmp_path: Path, script: str) -> str:
    binary = tmp_path / "fake-gitleaks"
    binary.write_text(f"#!/bin/sh\n{script}\n")
    binary.chmod(0o755)
    return str(binary)


@pytest.mark.parametrize(
    ("script", "timeout_s"),
    [
        ("exit 0", 5.0),  # no report at all must not read as "no findings"
        ("echo 'not json'", 5.0),
        ("""echo '[{"File": "/etc/passwd", "RuleID": "x"}]'""", 5.0),  # a finding outside the tree
        ("sleep 5", 0.2),
    ],
)
def test_unusable_scanner_output_fails_closed(tmp_path: Path, script: str, timeout_s: float) -> None:
    scanner = GitleaksScanner(binary=fake_gitleaks(tmp_path, script), timeout_s=timeout_s)

    with pytest.raises(ScanError, match="secret scan unavailable"):
        scanner.scan(tmp_path)


def test_relative_root_still_matches_findings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if shutil.which("gitleaks") is None:
        pytest.fail("gitleaks is not on PATH: run `make tools`, or `make api-test`, which adds .tools/bin")
    (tmp_path / "repo" / "pkg").mkdir(parents=True)
    (tmp_path / "repo" / "pkg" / "settings.py").write_text(f"TOKEN = '{planted_token()}'\n")
    monkeypatch.chdir(tmp_path)

    assert set(GitleaksScanner().scan(Path("repo"))) == {"pkg/settings.py"}
