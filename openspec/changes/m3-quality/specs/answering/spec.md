# Spec Delta: answering

## ADDED Requirements

### Requirement: Every finished answer is recorded in an append-only ledger

Every run that ends with an `answer` or `error` event SHALL write one row to `answers` before its `usage` event,
and `usage` SHALL carry the row's id as `answer_id`, or null when the write failed. A database trigger SHALL
reject UPDATE, DELETE and TRUNCATE on `answers`. `GET /answers/{id}` SHALL return the row, 404 for an unknown
id, and 503 when the database is down.

#### Scenario: One row per answer

- **WHEN** an agent run and a keyless run each finish
- **THEN** each wrote one row with every field of the ledger-row contract, and `usage.answer_id` names it
- **AND** `api/tests/answering/test_ledger.py::test_one_row_per_answer` proves it

#### Scenario: The ledger refuses changes (negative)

- **WHEN** UPDATE, DELETE or TRUNCATE runs on `answers`
- **THEN** the database rejects it and the row is unchanged
- **AND** `api/tests/db/test_ledger_append_only.py::test_rows_cannot_change` proves it

#### Scenario: A failed write (negative)

- **GIVEN** the insert fails
- **WHEN** the run finishes
- **THEN** the answer still arrives, `usage.answer_id` is null, and the log names the error type
- **AND** `api/tests/answering/test_ledger.py::test_failed_write_keeps_answer` proves it

#### Scenario: A client that left (negative)

- **WHEN** the client disconnects before the run ends
- **THEN** no row is written
- **AND** `api/tests/answering/test_ledger.py::test_cancelled_run_writes_no_row` proves it

#### Scenario: An unknown id (negative)

- **WHEN** `GET /answers/{id}` names no row
- **THEN** the API answers 404
- **AND** `api/tests/answering/test_ledger.py::test_unknown_answer_is_404` proves it

### Requirement: An embedding failure ends an answer as upstream

When the embedding model's API fails during an answer, the stream SHALL end with an `error` event whose code is
`upstream`, then `done`.

#### Scenario: Voyage fails during the first search (negative)

- **GIVEN** an embedder whose query embedding raises `EmbeddingFailed`
- **WHEN** a question is asked
- **THEN** the stream ends with `error` code `upstream`, then `done`
- **AND** `api/tests/answering/test_ask_api.py::test_embedding_failure_is_upstream` proves it
