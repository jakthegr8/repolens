# Spec Delta: ingest

## ADDED Requirements

### Requirement: voyage-code-4 is an opt-in hosted embedder

With `REPOLENS_EMBEDDER` set to `voyage-code-4`, the system SHALL embed through Voyage's API with
`VOYAGE_API_KEY`, which sends every chunk's text and every search query to Voyage. It SHALL count tokens with
the model's pinned tokenizer, SHALL never let the API truncate an input, and SHALL send the key nowhere else.
Without the key, ingest SHALL fail before fetching the source, and search SHALL return 503, each naming the
variable.

#### Scenario: Request shape

- **GIVEN** a stub Voyage server on localhost
- **WHEN** a document batch and a query are embedded
- **THEN** each request names `voyage-code-4`, the right `input_type` and `truncation` false, and carries the
  key as a bearer token, and every batch stays within 1,000 inputs and 100,000 tokens
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_request_shape` proves it

#### Scenario: No key (negative)

- **GIVEN** `voyage-code-4` is selected, and `VOYAGE_API_KEY` is unset
- **WHEN** an ingest is requested, or a search runs
- **THEN** the ingest fails before any fetch, and the search returns 503, both naming `VOYAGE_API_KEY`
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_without_key_fails_early` proves it

#### Scenario: Transient failures (negative)

- **GIVEN** a stub server that answers 429 and then 200, and another that answers 503 every time
- **WHEN** a batch is embedded against each
- **THEN** the first succeeds on its second attempt, and the second fails after its third attempt with an
  error naming the status
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_retries_transient_failures` proves it

#### Scenario: Permanent failures (negative)

- **GIVEN** a stub server that answers 400, another that redirects to a second server, and another that
  returns vectors without 1,024 values
- **WHEN** a batch is embedded against each
- **THEN** each fails after one request, with an error naming the status or the length, and the redirect's
  target receives nothing
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_permanent_failures_stop_at_once` proves it
