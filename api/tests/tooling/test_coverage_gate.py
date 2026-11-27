"""`make api-test` measures the whole package against a coverage floor, and the README states that floor
(specs: quality-gates, docs)."""

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

API = Path(__file__).resolve().parents[2]
REPO_ROOT = API.parent
# The README's sentence about `make api-test`, up to its floor.
STATED = re.compile(r"`make api-test` measures [^.]*? fails below (\d+)% in total")


def configured() -> dict[str, Any]:
    """The `[tool.coverage]` tables of the API's pyproject.toml, or an empty dict when it has none."""
    project = tomllib.loads((API / "pyproject.toml").read_text())
    coverage: dict[str, Any] = project.get("tool", {}).get("coverage", {})
    return coverage


def stated_floor(readme: str) -> int | None:
    """The floor a README's sentence about `make api-test` gives, or None when it has no such sentence."""
    # The README wraps its lines, so the sentence is read with its whitespace collapsed.
    stated = STATED.search(re.sub(r"\s+", " ", readme))
    return int(stated.group(1)) if stated else None


def test_whole_package_is_measured_against_a_floor() -> None:
    coverage = configured()
    # Only these two tables, with only these settings: an `omit`, an exclusion or a path map in any of them
    # would shrink what is measured. Naming the package counts a module that no test imports as unrun.
    assert set(coverage) == {"run", "report"}
    assert coverage["run"] == {"source_pkgs": ["repolens"], "branch": True}
    assert set(coverage["report"]) == {"fail_under", "precision"}
    floor = coverage["report"]["fail_under"]
    assert isinstance(floor, int)
    assert 0 < floor <= 100
    # Without the bare flag, `make api-test` would measure nothing, or something other than the configuration
    # names: `--cov=<path>` sets the measured source itself.
    recipe = re.search(r"^api-test:.*\n\t(.+)$", (REPO_ROOT / "Makefile").read_text(), re.MULTILINE)
    assert recipe is not None
    assert re.search(r"\bpytest\b.*\s--cov(\s|$)", recipe.group(1))


def test_a_run_that_covers_too_little_fails(tmp_path: Path) -> None:
    # One test file alone leaves most of the package unrun, so the floor must fail it. This holds only while
    # the file named below stays one that covers little. The child gets none of this run's coverage settings,
    # and its data file goes to a folder of its own, away from the one the run around this test is writing.
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("COV_CORE_", "COVERAGE_")) and name != "PYTEST_ADDOPTS"
    }
    environment["COVERAGE_FILE"] = str(tmp_path / "coverage")
    one_file = ["tests/retrieval/test_fusion.py", "--cov", "-q", "-p", "no:cacheprovider"]
    run = subprocess.run(
        [sys.executable, "-m", "pytest", *one_file],
        cwd=API,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    output = run.stdout + run.stderr
    assert re.search(r"Required test coverage of \d+(\.\d+)?% not reached", output), output[-600:]
    assert run.returncode != 0


def test_readme_states_the_floor() -> None:
    # The floor stands in two places, so one raised without the other fails here.
    floor = configured().get("report", {}).get("fail_under")
    assert floor is not None
    sentence = "README.md must say: `make api-test` measures … and fails below N% in total"
    assert stated_floor((REPO_ROOT / "README.md").read_text()) == floor, sentence


def test_other_floor_or_none_is_told() -> None:
    def sentence(floor: int) -> str:
        return (
            "`make api-test` measures line and branch coverage over the `repolens` package, prints the\n"
            f"table, and fails below {floor}% in total."
        )

    # The sentence is found across a line break, and its number is read.
    assert stated_floor(sentence(93)) == 93
    assert stated_floor(sentence(92)) == 92
    assert stated_floor(sentence(92)) != 93
    assert stated_floor("`make api-test` runs pytest. The API's tests have no coverage gate.") is None
    # The web tests' sentence, which gives four floors, is not this one.
    assert stated_floor("`make web-test` measures V8 coverage and fails below 97% of statements.") is None
