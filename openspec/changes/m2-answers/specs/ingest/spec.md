# Spec Delta: ingest

## ADDED Requirements

### Requirement: voyage-code-3 is an opt-in hosted embedder

With `REPOLENS_EMBEDDER` set to `voyage-code-3`, the system SHALL embed through Voyage's API with
`VOYAGE_API_KEY`, which sends every chunk's text to Voyage. It SHALL count tokens with the model's pinned
tokenizer, and SHALL never let the API truncate an input. Without the key, ingest SHALL fail before fetching the
source, and search SHALL return 503, each naming the variable.

#### Scenario: Request shape

- **GIVEN** a stub Voyage server on localhost
- **WHEN** a document batch and a query are embedded
- **THEN** each request names `voyage-code-3`, the right `input_type`, `truncation` false and 1,024 dimensions,
  and every batch stays within the per-request limits
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_request_shape` proves it

#### Scenario: No key (negative)

- **GIVEN** `voyage-code-3` is selected, and `VOYAGE_API_KEY` is unset
- **WHEN** an ingest is requested, or a search runs
- **THEN** the ingest fails before any fetch, and the search returns 503, both naming `VOYAGE_API_KEY`
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_without_key_fails_early` proves it

#### Scenario: Transient and permanent failures (negative)

- **GIVEN** a stub server that answers 429 and then 200, and another that answers 400
- **WHEN** a batch is embedded against each
- **THEN** the first succeeds on its second attempt, and the second fails at once with an error naming the
  status
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_retries_transient_failures` proves it
