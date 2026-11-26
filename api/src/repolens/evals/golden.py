"""Loads and validates the golden set: questions, the files their answers must cite, and key facts.

A case targets a fixture under `evals/fixtures/`, or a GitHub repository pinned to a commit,
`github:<owner>/<repo>@<sha>`, so results never drift with a default branch.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class GoldenSetError(ValueError):
    """The golden set cannot be trusted; the message names the offending case."""


GITHUB_TARGET = re.compile(r"github:(?P<owner>[A-Za-z0-9-]+)/(?P<name>[A-Za-z0-9._-]+)@(?P<sha>[0-9a-f]{40})")


@dataclass(frozen=True)
class GithubTarget:
    owner: str
    name: str
    sha: str


def github_target(target: str) -> GithubTarget | None:
    """The pinned repository a target names, or None for a fixture target."""
    match = GITHUB_TARGET.fullmatch(target)
    if match is None or match["name"] in {".", ".."}:
        return None
    return GithubTarget(match["owner"], match["name"], match["sha"])


class GoldenCase(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    target: str = Field(min_length=1)
    question: str = Field(min_length=1)
    answerable: bool
    expected_files: tuple[str, ...] = ()
    key_facts: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _answerable_cases_cite_files(self) -> "GoldenCase":
        if self.answerable and not self.expected_files:
            raise ValueError("answerable cases need expected_files")
        return self


def _parse(raw: object, index: int) -> GoldenCase:
    try:
        return GoldenCase.model_validate(raw)
    except ValidationError as exc:
        name = raw.get("id", f"#{index}") if isinstance(raw, dict) else f"#{index}"
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'case'}: {e['msg']}" for e in exc.errors())
        raise GoldenSetError(f"case {name}: {problems}") from exc


def _check_files(case: GoldenCase, fixtures_root: Path) -> None:
    if case.target.startswith("github:"):
        if github_target(case.target) is None:
            raise GoldenSetError(
                f"case {case.id}: a GitHub target must be pinned to a full commit SHA, as"
                " github:<owner>/<repo>@<40 hex characters>, so results do not drift with the default branch"
            )
        return  # the full run checks these files at the pinned commit
    fixture = (fixtures_root / case.target).resolve()
    if not fixture.is_dir():
        raise GoldenSetError(f"case {case.id}: unknown target {case.target!r} (no {fixture})")
    for relative in case.expected_files:
        path = (fixture / relative).resolve()
        if not path.is_relative_to(fixture):
            raise GoldenSetError(f"case {case.id}: expected file {relative} is outside the fixture")
        if not path.is_file():
            raise GoldenSetError(f"case {case.id}: expected file {relative} does not exist in {case.target}")


def load_golden(golden_path: Path, fixtures_root: Path) -> list[GoldenCase]:
    document = yaml.safe_load(golden_path.read_text())
    raw_cases = document.get("cases") if isinstance(document, dict) else None
    if not isinstance(raw_cases, list):
        raise GoldenSetError(f"{golden_path}: expected a top-level 'cases' list")
    cases = [_parse(raw, index) for index, raw in enumerate(raw_cases)]
    seen: set[str] = set()
    for case in cases:
        if case.id in seen:
            raise GoldenSetError(f"case {case.id}: duplicate id")
        seen.add(case.id)
        _check_files(case, fixtures_root)
    return cases


# Tooling litter that git ignores: counting it would make the hash differ from one machine to the next.
_LITTER = frozenset({".DS_Store", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"})


def golden_hash(golden_path: Path, fixtures_root: Path) -> str:
    """A SHA-256 over the golden set and the fixtures its cases target, which thresholds and results record. A
    fixture no case targets, such as the injection suite's, is left out, so changing it stales no results."""
    document = yaml.safe_load(golden_path.read_text())
    cases = document.get("cases", []) if isinstance(document, dict) else []
    targets = {
        Path(str(case.get("target"))).parts[0]
        for case in cases
        if isinstance(case, dict) and case.get("target")
    }
    digest = hashlib.sha256(golden_path.read_bytes())
    files = (
        item
        for item in fixtures_root.rglob("*")
        if item.is_file()
        and item.relative_to(fixtures_root).parts[0] in targets
        and not _LITTER.intersection(item.relative_to(fixtures_root).parts)
    )
    for path in sorted(files):
        digest.update(b"\0" + path.relative_to(fixtures_root).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()
