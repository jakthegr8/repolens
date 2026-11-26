# Spec Delta: quality-gates

## ADDED Requirements

### Requirement: Only one module imports the Claude SDK

The API lint gate SHALL fail when any module other than `repolens/llm.py` imports `anthropic`.

#### Scenario: An import outside the client module (negative)

- **WHEN** ruff, with the API's configuration, checks `import anthropic` as `src/repolens/other.py`
- **THEN** it reports the banned import, and the same text checked as `src/repolens/llm.py` passes
- **AND** `api/tests/tooling/test_banned_imports.py::test_sdk_import_confined` proves it

### Requirement: Recorded answers replay offline and fail on drift

CI SHALL replay the recorded answers through the Claude SDK, with no network and no key. A replay SHALL fail when
a request RepoLens builds differs from its recording, naming the first difference and the command that records
again.

#### Scenario: Replay passes

- **WHEN** the API tests run without a key
- **THEN** each recorded run is rebuilt, and its answer, citations and usage match the recording
- **AND** `api/tests/answering/test_recordings.py::test_recordings_replay` proves it

#### Scenario: A changed prompt without a new recording (negative)

- **GIVEN** a system prompt changed after the recordings were made
- **WHEN** the replay runs
- **THEN** it fails, naming the first differing request field and `make record-answers`
- **AND** `api/tests/answering/test_recordings.py::test_drift_fails_replay` proves it
