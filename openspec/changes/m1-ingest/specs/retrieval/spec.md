# Spec Delta: retrieval

## Purpose

Finds the chunks of the indexed repository that best answer a query, with no API key, and returns their file,
lines and scores so callers can cite them.

## ADDED Requirements

### Requirement: Dense search over the active index

The system SHALL embed the query with the index's model, and SHALL return the k chunks nearest to it by
cosine distance, using exact search. Each result SHALL carry its path, start and end lines, symbol, rank and
score.

#### Scenario: Conceptual query

- **WHEN** tiny-shop is indexed and the query is "how are passwords stored"
- **THEN** a chunk from `app/auth.py` is among the top 5 dense results
- **AND** `api/tests/retrieval/test_search.py::test_dense_finds_password_hashing` proves it

#### Scenario: No ready index (negative)

- **WHEN** search runs before any ingest has finished
- **THEN** it returns 404, saying no repository is indexed
- **AND** `api/tests/retrieval/test_search.py::test_search_without_index` proves it

### Requirement: Full-text search understands identifiers

The system SHALL index each chunk's header and text for full-text search, with identifiers split into words
(`verifyToken` and `verify_token` both yield "verify" and "token"). It SHALL rank matches with Postgres
full-text ranking.

#### Scenario: Identifier query

- **WHEN** the query is "verify token"
- **THEN** the chunk defining `verify_token` ranks first in full-text results
- **AND** `api/tests/retrieval/test_search.py::test_fts_matches_split_identifiers` proves it

#### Scenario: Query with no searchable words (negative)

- **WHEN** the query contains only stop words or punctuation
- **THEN** full-text search returns an empty list, not an error
- **AND** `api/tests/retrieval/test_search.py::test_fts_stopword_query_is_empty` proves it

### Requirement: Search is keyless and exposed over HTTP and CLI

`GET /search?q=&mode=dense|fts&k=` and `repolens search` SHALL return the same results, with no API key set.
`k` SHALL be between 1 and 50.

#### Scenario: Same answer from both entry points

- **WHEN** the same query runs through the endpoint and the CLI
- **THEN** both return the same chunk ids in the same order
- **AND** `api/tests/retrieval/test_search.py::test_http_and_cli_agree` proves it

#### Scenario: Invalid parameters (negative)

- **WHEN** `q` is empty, `mode` is unknown, or `k` is outside 1 to 50
- **THEN** the endpoint returns 422, naming the parameter
- **AND** `api/tests/retrieval/test_search.py::test_invalid_parameters_rejected` proves it
