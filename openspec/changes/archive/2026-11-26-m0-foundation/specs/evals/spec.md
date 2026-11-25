# Spec Delta: evals

## Purpose

Keeps the data that RepoLens is measured against trustworthy: the golden questions, the facts their answers
must contain, and the fixture repositories they are asked about.

## ADDED Requirements

### Requirement: Golden set is validated on every run

The eval smoke command SHALL load `evals/golden.yaml`. It SHALL exit non-zero, with a message naming the
offending case, in any of these situations:
- two cases share an id;
- a required field is missing;
- an answerable case lists no expected files;
- a case targets an unknown fixture;
- an expected file does not exist in the target fixture.

#### Scenario: Committed set is valid

- **WHEN** `python -m repolens.evals smoke` runs against the committed golden set
- **THEN** it exits 0 and prints the number of cases checked
- **AND** the test `api/tests/evals/test_golden.py::test_committed_golden_set_is_valid` proves it

#### Scenario: Duplicate case ids (negative)

- **GIVEN** a golden file in which two cases share the id `auth-where`
- **WHEN** it is loaded
- **THEN** loading fails with an error naming `auth-where`
- **AND** the test `api/tests/evals/test_golden.py::test_duplicate_ids_rejected` proves it

#### Scenario: Expected file missing from the fixture (negative)

- **GIVEN** a case whose expected file does not exist in its target fixture
- **WHEN** it is loaded
- **THEN** loading fails with an error naming the case and the missing path
- **AND** the test `api/tests/evals/test_golden.py::test_missing_expected_file_rejected` proves it

#### Scenario: Unknown target fixture (negative)

- **GIVEN** a case whose target names no fixture under `evals/fixtures/`
- **WHEN** it is loaded
- **THEN** loading fails with an error naming the case and the target
- **AND** the test `api/tests/evals/test_golden.py::test_unknown_target_rejected` proves it

#### Scenario: Unanswerable case

- **GIVEN** a case marked `answerable: false` with no expected files
- **WHEN** it is loaded
- **THEN** it is accepted
- **AND** the test `api/tests/evals/test_golden.py::test_unanswerable_case_needs_no_files` proves it
