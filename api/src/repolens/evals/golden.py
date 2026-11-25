"""Loads and validates the golden set: questions, the files their answers must cite, and key facts."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


class GoldenSetError(ValueError):
    """The golden set cannot be trusted; the message names the offending case."""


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
