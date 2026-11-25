"""The golden set is validated on every run (spec: evals)."""

from pathlib import Path

import pytest

from repolens.evals.__main__ import main
from repolens.evals.golden import GoldenSetError, load_golden

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN = REPO_ROOT / "evals" / "golden.yaml"
FIXTURES = REPO_ROOT / "evals" / "fixtures"


def golden_file(tmp_path: Path, cases: str) -> Path:
    path = tmp_path / "golden.yaml"
    path.write_text(f"cases:\n{cases}")
    return path


CASE = """\
  - id: {id}
    target: {target}
    question: Where is the auth token verified?
    answerable: {answerable}
    expected_files: {files}
    key_facts: [verify_token checks the signature]
"""


def case(
    id: str = "auth-where",
    target: str = "tiny-shop",
    answerable: str = "true",
    files: str = "[app/auth.py]",
) -> str:
    return CASE.format(id=id, target=target, answerable=answerable, files=files)


def test_committed_golden_set_is_valid() -> None:
    cases = load_golden(GOLDEN, FIXTURES)

    assert len(cases) == 10
    assert sum(not c.answerable for c in cases) == 2


def test_smoke_reports_the_case_count(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["smoke"]) == 0
    assert "10 cases" in capsys.readouterr().out


def test_duplicate_ids_rejected(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, case() + case())

    with pytest.raises(GoldenSetError, match="auth-where"):
        load_golden(golden, FIXTURES)


def test_missing_expected_file_rejected(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, case(files="[app/missing.py]"))

    with pytest.raises(GoldenSetError, match=r"auth-where.*app/missing\.py"):
        load_golden(golden, FIXTURES)


def test_expected_file_outside_fixture_rejected(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, case(files="[../../golden.yaml]"))

    with pytest.raises(GoldenSetError, match="outside"):
        load_golden(golden, FIXTURES)


def test_unknown_target_rejected(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, case(target="no-such-repo"))

    with pytest.raises(GoldenSetError, match=r"auth-where.*no-such-repo"):
        load_golden(golden, FIXTURES)


def test_answerable_case_without_files_rejected(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, case(files="[]"))

    with pytest.raises(GoldenSetError, match="expected_files"):
        load_golden(golden, FIXTURES)


def test_missing_required_field_rejected(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, "  - id: no-question\n    target: tiny-shop\n    answerable: false\n")

    with pytest.raises(GoldenSetError, match=r"no-question.*question"):
        load_golden(golden, FIXTURES)


def test_unanswerable_case_needs_no_files(tmp_path: Path) -> None:
    golden = golden_file(tmp_path, case(answerable="false", files="[]"))

    assert len(load_golden(golden, FIXTURES)) == 1


def test_smoke_fails_on_an_invalid_set(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    golden = golden_file(tmp_path, case(files="[app/missing.py]"))

    assert main(["smoke", "--golden", str(golden), "--fixtures", str(FIXTURES)]) == 1
    assert "auth-where" in capsys.readouterr().err
