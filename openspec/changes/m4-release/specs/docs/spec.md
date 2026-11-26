# Spec Delta: docs

## ADDED Requirements

### Requirement: The README's results sections are generated

`python -m repolens.evals report` SHALL write the retrieval and answer tables into the README between
`<!-- results:retrieval -->` and `<!-- results:answers -->`, each closed by `<!-- /results -->`. With `--check`, it
SHALL fail when a section differs from what its results produce, or when a marker is missing or appears twice.

#### Scenario: Sections written from the results

- **WHEN** the report runs on sample results and a README with both markers
- **THEN** each section holds the table its results produce, and the text outside the markers is unchanged
- **AND** `api/tests/evals/test_report.py::test_readme_sections_written` proves it

#### Scenario: A hand-edited section (negative)

- **GIVEN** a README whose answers section differs from what `answers.json` produces
- **WHEN** `report --check` runs
- **THEN** it exits non-zero, naming the README and the section
- **AND** `api/tests/evals/test_report.py::test_stale_readme_section_fails` proves it

#### Scenario: A missing marker (negative)

- **GIVEN** a README without the retrieval marker
- **WHEN** the report runs, with or without `--check`
- **THEN** it exits non-zero, naming the missing marker, and writes nothing
- **AND** `api/tests/evals/test_report.py::test_missing_readme_marker_fails` proves it

### Requirement: Relative links resolve

Every relative link in a tracked Markdown file SHALL point to a file or folder that exists, resolved from the
linking file's folder. External links and in-page anchors are not checked.

#### Scenario: The repository's links

- **WHEN** the check reads every tracked Markdown file
- **THEN** each relative link resolves
- **AND** `api/tests/tooling/test_docs.py::test_relative_links_resolve` proves it

#### Scenario: A broken link (negative)

- **GIVEN** a Markdown file linking to a path that does not exist
- **WHEN** the check runs over it
- **THEN** it fails, naming the file, the line and the target
- **AND** `api/tests/tooling/test_docs.py::test_broken_link_is_named` proves it

### Requirement: The runbook covers every reported failure

`RUNBOOK.md` SHALL give a symptom, where to look and a fix for every `error` event code and every HTTP status that
the API and the web routes return, and SHALL end with rollback steps for a bad deploy and a bad index.

#### Scenario: Every code and status

- **WHEN** the check collects the error codes and HTTP statuses from the code
- **THEN** the runbook names each one
- **AND** `api/tests/tooling/test_docs.py::test_runbook_covers_every_failure` proves it

#### Scenario: A new error code (negative)

- **GIVEN** an error code that the runbook does not name
- **WHEN** the check runs
- **THEN** it fails, naming the code
- **AND** `api/tests/tooling/test_docs.py::test_unexplained_code_is_named` proves it
