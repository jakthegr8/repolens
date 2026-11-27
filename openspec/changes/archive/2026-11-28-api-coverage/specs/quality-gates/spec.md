# Spec Delta: quality-gates

## ADDED Requirements

### Requirement: The API tests fail below a coverage floor

`make api-test` SHALL run the API tests with line and branch coverage over the whole `repolens` package. It SHALL
fail when the total coverage falls below its floor. The floor is a parameter, set in `api/pyproject.toml`.

#### Scenario: The whole package is measured

- **WHEN** the API's test configuration is read
- **THEN** coverage measures the `repolens` package with branches, omits nothing, sets a floor above 0 and at most
  100, and the `api-test` recipe runs pytest with coverage
- **AND** `api/tests/tooling/test_coverage_gate.py::test_whole_package_is_measured_against_a_floor` proves it

#### Scenario: Coverage below the floor (negative)

- **GIVEN** a run of one test file alone, which leaves most of the package unrun
- **WHEN** it runs with the same configuration
- **THEN** pytest exits non-zero and says that the required coverage was not reached
- **AND** `api/tests/tooling/test_coverage_gate.py::test_a_run_that_covers_too_little_fails` proves it
