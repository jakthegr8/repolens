"""Secret scanning with gitleaks, using RepoLens's own rules so a scanned repository cannot switch it off.

Measured on 2026-11-26: with a repository-supplied `.gitleaks.toml` that allow-lists every path, a
default `gitleaks dir` reported nothing. Hence the pinned config, the pinned ignore file, and
`--ignore-gitleaks-allow`.
"""

import json
import subprocess
from pathlib import Path
from typing import Protocol

CONFIG = Path(__file__).with_name("gitleaks.toml")
IGNORE_FILE = Path(__file__).with_name("gitleaksignore")


class ScanError(Exception):
    """The scan could not run, so the ingest must not continue."""


class SecretScanner(Protocol):
    def scan(self, root: Path) -> dict[str, str]: ...


class GitleaksScanner:
    def __init__(self, binary: str = "gitleaks", timeout_s: float = 300) -> None:
        self.binary = binary
        self.timeout_s = timeout_s

    def command(self, root: Path) -> list[str]:
        return [
            self.binary,
            "dir",
            str(root),
            "--config",  # RepoLens's rules, never a .gitleaks.toml found in the repository
            str(CONFIG),
            "--gitleaks-ignore-path",  # RepoLens's empty ignore list, never the repository's
            str(IGNORE_FILE),
            "--ignore-gitleaks-allow",  # inline allow comments in the repository do not count
            "--report-format",
            "json",
            "--report-path",
            "-",
            "--redact",
            "--no-banner",
            "--no-color",
            "--log-level",
            "error",
            "--exit-code",
            "0",
        ]

    def scan(self, root: Path) -> dict[str, str]:
        """Map each file with a finding (path relative to `root`) to the first rule that fired.

        Fails closed: no report, an unreadable report, or a finding outside `root` all raise ScanError.
        """
        base = root.resolve()  # an absolute root makes gitleaks report absolute paths under it
        try:
            result = subprocess.run(  # noqa: S603 - fixed arguments, no shell
                self.command(base), capture_output=True, text=True, timeout=self.timeout_s, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ScanError(f"secret scan unavailable: {exc}") from exc
        if result.returncode != 0:
            raise ScanError(f"secret scan unavailable: gitleaks exited with {result.returncode}")
        if not result.stdout.strip():  # gitleaks prints [] when it finds nothing
            raise ScanError("secret scan unavailable: no report")
        try:
            report = json.loads(result.stdout)
            findings: dict[str, str] = {}
            for finding in report:
                relative = Path(finding["File"]).resolve().relative_to(base).as_posix()
                findings.setdefault(relative, finding["RuleID"])
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise ScanError(f"secret scan unavailable: unusable report ({exc})") from exc
        return findings
