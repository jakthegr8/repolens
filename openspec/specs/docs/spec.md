# docs Specification

## Purpose
Keeps RepoLens's documentation true to the code: the README's results sections are generated from the results
files, every relative link in tracked Markdown resolves, the runbook explains every failure RepoLens reports, and
the coverage floors the README states are the ones the web and API tests enforce.

## Requirements

### Requirement: The README's results sections are generated

`python -m repolens.evals report` SHALL write the retrieval and answer results into the README between
`<!-- results:retrieval -->` and `<!-- results:answers -->`, each closed by `<!-- /results -->`. Each section SHALL
hold its results file as rendered, without the title line and with each heading two levels lower. With `--check`,
it SHALL fail when a section differs. With or without it, it SHALL fail and write nothing when a marker is
missing, repeated or unclosed.

#### Scenario: Sections written from the results

- **WHEN** the report runs on sample results and a README with both sections
- **THEN** each section holds its results file without the title line, with each heading two levels lower
- **AND** the text outside the markers is unchanged
- **AND** `api/tests/evals/test_report.py::test_readme_sections_written` proves it

#### Scenario: A hand-edited section (negative)

- **GIVEN** a README whose retrieval or answer section differs from what its results file produces
- **WHEN** `report --check` runs
- **THEN** it exits non-zero, naming the README and the section
- **AND** `api/tests/evals/test_report.py::test_stale_readme_section_fails` proves it, for each section

#### Scenario: A bad marker (negative)

- **GIVEN** a README in which a section's opening marker is missing or appears twice, or no closing marker follows
  it
- **WHEN** the report runs, with or without `--check`
- **THEN** it exits non-zero, naming the marker, and writes nothing
- **AND** `api/tests/evals/test_report.py::test_bad_readme_marker_fails` proves it, for each of the three

### Requirement: Relative links resolve

Every relative link in a tracked Markdown file SHALL point to a file or folder that exists inside the
repository, resolved from the linking file's folder. External links, in-page anchors and links inside code are
not checked.

#### Scenario: The repository's links

- **WHEN** the check reads every tracked Markdown file
- **THEN** each relative link resolves
- **AND** `api/tests/tooling/test_docs.py::test_relative_links_resolve` proves it

#### Scenario: A broken link (negative)

- **GIVEN** a Markdown file linking to a path that does not exist, or that resolves outside the repository
- **WHEN** the check runs over it
- **THEN** it fails, naming the file, the line and the target
- **AND** `api/tests/tooling/test_docs.py::test_broken_link_is_named` proves it

### Requirement: The runbook covers every reported failure

`RUNBOOK.md` SHALL give a symptom, where to look and a fix for every `error` event code, and for every status of
400 or above that the API, its framework or the web routes return. It SHALL end with rollback steps for a bad
deploy and a bad index.

#### Scenario: Every code and status

- **WHEN** the check collects the `error` codes and the statuses of 400 or above from the API's and the web
  routes' source, and adds the framework's 422 and 500
- **THEN** the runbook names each one
- **AND** `api/tests/tooling/test_docs.py::test_runbook_covers_every_failure` proves it

#### Scenario: A new error code (negative)

- **GIVEN** an error code or status that the runbook does not name
- **WHEN** the check runs
- **THEN** it fails, naming each one the runbook lacks
- **AND** `api/tests/tooling/test_docs.py::test_unexplained_code_is_named` proves it

### Requirement: The README's coverage floors are the gate's

The README SHALL state the four coverage floors that `make web-test` enforces, and the floors it states SHALL
equal those set in `web/vitest.config.mts`.

#### Scenario: The floors match

- **WHEN** the check reads the floors from the README and from the web test configuration
- **THEN** the README's four floors, for statements, branches, functions and lines, equal the configuration's
- **AND** `web/vitest.config.test.ts` ("states the same floors in the README") proves it

#### Scenario: A README with other floors, or none (negative)

- **GIVEN** a README whose sentence gives a floor that differs from the configuration's, or that has no such
  sentence
- **WHEN** the check reads it
- **THEN** what it reads does not equal the configuration's floors, so the check fails
- **AND** `web/vitest.config.test.ts` ("tells a README that states other floors, or none") proves it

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
