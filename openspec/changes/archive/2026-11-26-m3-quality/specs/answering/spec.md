# Spec Delta: answering

## ADDED Requirements

### Requirement: Every finished answer is recorded in an append-only ledger

Every run that ends with an `answer` or `error` event, keyless or not, SHALL write and commit one row in
`answers`, and the final `done` event SHALL carry its id as `answer_id`, or null when no row was written. A
database trigger SHALL reject UPDATE, DELETE and TRUNCATE on `answers`. `GET /answers/{id}` SHALL return the
row, 404 for no such row, 422 for an id that is not an integer, and 503 without the database.

#### Scenario: One row per answer

- **WHEN** an agent run and a keyless run each finish
- **THEN** each wrote one committed row with every field of the ledger-row contract, and `done.answer_id` names
  it
- **AND** `api/tests/answering/test_ledger.py::test_one_row_per_answer` proves it

#### Scenario: A run that fails before any model call (negative)

- **GIVEN** a run that ends with an `error` event before any model call, so no `usage` event is sent
- **WHEN** it finishes
- **THEN** it wrote one row with outcome `error`, its code and a null `usage`, and `done.answer_id` names it
- **AND** `api/tests/answering/test_ledger.py::test_failed_run_is_recorded` proves it

#### Scenario: The ledger refuses changes (negative)

- **WHEN** UPDATE, DELETE or TRUNCATE runs on `answers`
- **THEN** the database rejects it and the row is unchanged
- **AND** `api/tests/db/test_ledger_append_only.py::test_rows_cannot_change` proves it

#### Scenario: A failed write (negative)

- **GIVEN** the insert fails
- **WHEN** the run finishes
- **THEN** the answer still arrives, `done.answer_id` is null, and the log names the error type
- **AND** `api/tests/answering/test_ledger.py::test_failed_write_keeps_answer` proves it

#### Scenario: A client that left (negative)

- **WHEN** the client disconnects before the run ends
- **THEN** no row is written
- **AND** `api/tests/answering/test_ledger.py::test_cancelled_run_writes_no_row` proves it

#### Scenario: An unknown id (negative)

- **WHEN** `GET /answers/{id}` names no row
- **THEN** the API answers 404
- **AND** `api/tests/answering/test_ledger.py::test_unknown_answer_is_404` proves it

#### Scenario: An id that is not an integer (negative)

- **WHEN** `GET /answers/abc` arrives
- **THEN** the API answers 422 and runs no query
- **AND** `api/tests/answering/test_ledger.py::test_non_integer_id_is_422` proves it

#### Scenario: No database (negative)

- **GIVEN** the database is unreachable
- **WHEN** `GET /answers/1` arrives
- **THEN** the API answers 503
- **AND** `api/tests/answering/test_ledger.py::test_answer_without_database_is_503` proves it

### Requirement: An embedding failure ends an answer as upstream

When the embedding model's API fails during an answer's first search, or during a keyless answer, the stream
SHALL end with an `error` event whose code is `upstream`, then `done`. A failure during a tool's search SHALL
reach the model as a tool error.

#### Scenario: Voyage fails during the first search (negative)

- **GIVEN** an embedder whose query embedding raises `EmbeddingFailed`
- **WHEN** a question is asked, with a key and without one
- **THEN** each stream ends with `error` code `upstream`, then `done`
- **AND** `api/tests/answering/test_ask_api.py::test_embedding_failure_is_upstream` proves it

#### Scenario: Voyage fails during a tool's search (negative)

- **GIVEN** an embedder that fails only after the first search
- **WHEN** the model calls `search_code`
- **THEN** the model gets a tool error, and the run goes on
- **AND** `api/tests/answering/test_tools.py::test_embedding_failure_is_a_tool_error` proves it
