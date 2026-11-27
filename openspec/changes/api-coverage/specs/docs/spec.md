# Spec Delta: docs

## ADDED Requirements

### Requirement: The README's API coverage floor is the gate's

The README SHALL state the coverage floor that `make api-test` enforces, and the floor it states SHALL equal the
one set in `api/pyproject.toml`.

#### Scenario: The floor matches

- **WHEN** the check reads the floor from the README and from the API's test configuration
- **THEN** the README's floor equals the configuration's
- **AND** `api/tests/tooling/test_coverage_gate.py::test_readme_states_the_floor` proves it

#### Scenario: A README with another floor, or none (negative)

- **GIVEN** a README whose sentence gives a floor that differs from the configuration's, or that has no such
  sentence
- **WHEN** the check reads it
- **THEN** what it reads does not equal the configuration's floor, so the check fails
- **AND** `api/tests/tooling/test_coverage_gate.py::test_other_floor_or_none_is_told` proves it
