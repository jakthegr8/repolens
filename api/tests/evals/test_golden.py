"""The golden set is validated on every run (spec: evals)."""

import shutil
from pathlib import Path

import pytest

from repolens.evals.__main__ import main
from repolens.evals.golden import GoldenSetError, golden_hash, load_golden

REPO_ROOT = Path(__file__).resolve().parents[3]
GOLDEN = REPO_ROOT / "evals" / "golden.yaml"
FIXTURES = REPO_ROOT / "evals" / "fixtures"
DEMO = "github:fastapi/full-stack-fastapi-template@77e550a73bb49dd2967622c5ed11bf7a49603c93"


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

    assert len(cases) == 30
    assert sum(not c.answerable for c in cases) == 6
    assert sum(c.target == DEMO for c in cases) == 20


def test_smoke_reports_the_case_count(database_url: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["smoke", "--database-url", database_url]) == 0
    assert "30 cases" in capsys.readouterr().out


def test_pinned_github_target_accepted(tmp_path: Path) -> None:
    # Only the form is checked here; a full run checks the files at the pinned commit.
    golden = golden_file(tmp_path, case(target=DEMO, files="[backend/app/core/security.py]"))

    assert [loaded.target for loaded in load_golden(golden, FIXTURES)] == [DEMO]


@pytest.mark.parametrize(
    "target",
    [
        "github:fastapi/full-stack-fastapi-template",
        "github:fastapi/full-stack-fastapi-template@77e550a",
        "github:fastapi/full-stack-fastapi-template@master",
        "github:fastapi/..@77e550a73bb49dd2967622c5ed11bf7a49603c93",
    ],
)
def test_unpinned_github_target_rejected(tmp_path: Path, target: str) -> None:
    golden = golden_file(tmp_path, case(target=target))

    with pytest.raises(GoldenSetError, match=r"auth-where.*pinned"):
        load_golden(golden, FIXTURES)


def test_golden_hash_covers_the_set_and_its_fixtures(tmp_path: Path) -> None:
    fixtures, golden = tmp_path / "fixtures", tmp_path / "golden.yaml"
    shutil.copytree(FIXTURES, fixtures)
    shutil.copy(GOLDEN, golden)
    first = golden_hash(golden, fixtures)

    assert golden_hash(golden, fixtures) == first
    (fixtures / "tiny-shop" / "app" / "db.py").write_text("# changed\n")
    after_fixture = golden_hash(golden, fixtures)
    golden.write_text(golden.read_text() + "\n")
    assert len({first, after_fixture, golden_hash(golden, fixtures)}) == 3


def test_golden_hash_ignores_untargeted_fixtures(tmp_path: Path) -> None:
    # No golden case targets the injection suite's fixture, so changing it must not stale retrieval results.
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES / "tiny-shop", fixtures / "tiny-shop")
    before = golden_hash(GOLDEN, fixtures)
    (fixtures / "hostile-repo").mkdir()
    (fixtures / "hostile-repo" / "README.md").write_text("No golden case targets this folder.\n")

    assert golden_hash(GOLDEN, fixtures) == before


def test_golden_hash_reads_targets_as_paths(tmp_path: Path) -> None:
    # "./tiny-shop" and "tiny-shop/" name the same fixture, so its files stay in the hash.
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES / "tiny-shop", fixtures / "tiny-shop")
    plain, dotted = golden_file(tmp_path, case()), tmp_path / "dotted.yaml"
    dotted.write_text(f"cases:\n{case(target='./tiny-shop')}")
    before = golden_hash(dotted, fixtures)

    (fixtures / "tiny-shop" / "app" / "db.py").write_text("# changed\n")

    assert golden_hash(dotted, fixtures) != before
    assert golden_hash(plain, fixtures) != golden_hash(dotted, fixtures)  # the two files differ in text


def test_demo_set_size() -> None:
    demo = [case for case in load_golden(GOLDEN, FIXTURES) if case.target == DEMO]

    assert len(demo) >= 18
    assert sum(not case.answerable for case in demo) >= 4


def test_golden_hash_ignores_tooling_litter(tmp_path: Path) -> None:
    # Files git ignores in the fixtures would otherwise make the hash differ between machines.
    fixtures = tmp_path / "fixtures"
    shutil.copytree(FIXTURES, fixtures)
    before = golden_hash(GOLDEN, fixtures)
    (fixtures / "tiny-shop" / ".DS_Store").write_bytes(b"finder")
    (fixtures / "tiny-shop" / "app" / "__pycache__").mkdir()
    (fixtures / "tiny-shop" / "app" / "__pycache__" / "auth.cpython-312.pyc").write_bytes(b"bytecode")

    assert golden_hash(GOLDEN, fixtures) == before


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
