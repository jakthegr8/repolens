"""The coding-agent guard in .claude/hooks blocks reads of .env files and fails closed."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[3] / ".claude" / "hooks" / "block_env_read.py"
BLOCK = 2


def run_hook(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK)], input=stdin, capture_output=True, text=True, check=False
    )


def event(tool_name: str, **tool_input: str) -> str:
    return json.dumps({"tool_name": tool_name, "tool_input": tool_input})


@pytest.mark.parametrize(
    ("stdin", "named"),
    [
        (event("Read", file_path="/work/repolens/.env.local"), ".env.local"),
        (event("Read", file_path="api/.env.production"), ".env.production"),
        (event("Read", file_path=".env"), ".env"),
        (event("Grep", pattern="KEY", path=".env"), ".env"),
        (event("Bash", command="cat .env.local"), ".env.local"),
        (event("Bash", command="cp .env.example .env.local"), ".env.local"),
    ],
)
def test_env_files_blocked(stdin: str, named: str) -> None:
    result = run_hook(stdin)
    assert result.returncode == BLOCK
    assert named in result.stderr


@pytest.mark.parametrize(
    "stdin",
    [
        event("Read", file_path="/work/repolens/.env.example"),
        event("Bash", command="diff .env.example README.md"),
    ],
)
def test_env_example_allowed(stdin: str) -> None:
    assert run_hook(stdin).returncode == 0


@pytest.mark.parametrize(
    "stdin",
    [
        event("Read", file_path="api/src/repolens/config.py"),
        event("Bash", command="grep -rn process.env.API_URL web/src"),
        event("Bash", command='python -c "import os; print(sorted(os.environ))"'),
    ],
)
def test_ordinary_paths_allowed(stdin: str) -> None:
    assert run_hook(stdin).returncode == 0


@pytest.mark.parametrize(
    "stdin",
    ["not json", json.dumps({"tool_input": {}}), json.dumps({"tool_name": "Read", "tool_input": [1]})],
)
def test_malformed_input_blocks(stdin: str) -> None:
    result = run_hook(stdin)
    assert result.returncode == BLOCK
    assert "unreadable hook input" in result.stderr
