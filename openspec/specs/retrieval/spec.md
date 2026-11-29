# retrieval Specification

## Purpose
Finds the chunks of the indexed repository that best answer a query, with no API key, and returns their file,
lines, ranks and scores so callers can cite them and the evals can explain them.

## Requirements

### Requirement: Dense search over the active index

The system SHALL embed the query with the index's model, and SHALL return the k chunks nearest to it by
cosine distance, using exact search.

#### Scenario: Conceptual query

- **WHEN** tiny-shop is indexed and the query is "how are passwords stored"
- **THEN** the top dense result is a chunk from `app/auth.py`
- **AND** `api/tests/retrieval/test_search.py::test_dense_finds_password_hashing` proves it

#### Scenario: No ready index (negative)

- **WHEN** search runs before any ingest has finished
- **THEN** it returns 404, saying no repository is indexed
- **AND** `api/tests/retrieval/test_search.py::test_search_without_index` proves it

### Requirement: Full-text search matches any word, ranked by coverage

The system SHALL index each chunk's header and text for full-text search, with identifiers split into words
(`verifyToken` and `verify_token` both yield "verify" and "token"). A query SHALL match a chunk that contains
any of the query's non-stop words. Results SHALL be ranked so that chunks covering more of those words, more
densely, rank higher.

#### Scenario: Identifier query

- **WHEN** the query is "verify token"
- **THEN** the chunk defining `verify_token` ranks first in full-text results
- **AND** `api/tests/retrieval/test_search.py::test_fts_matches_split_identifiers` proves it

#### Scenario: A full question still matches (negative)

- **WHEN** the query is "How are the passwords hashed before storing them?", which no single chunk matches
  word for word
- **THEN** full-text search still returns the `hash_password` chunk among its top 3
- **AND** `api/tests/retrieval/test_search.py::test_fts_matches_any_word_of_a_question` proves it

#### Scenario: Query with no searchable words (negative)

- **WHEN** the query contains only stop words or punctuation
- **THEN** full-text search returns an empty list, not an error
- **AND** `api/tests/retrieval/test_search.py::test_fts_stopword_query_is_empty` proves it

### Requirement: Hybrid search fuses both lists

The default mode SHALL fuse the dense and full-text lists with reciprocal rank fusion (k = 60). Each chunk
scores the sum of 1/(k + rank) over the lists it appears in. Ties SHALL break by chunk id, so the same input
always yields the same order. Each result SHALL carry its dense rank, its full-text rank and its fused score.

#### Scenario: Fusion on known ranks

- **GIVEN** a chunk ranked 1st by dense and absent from full-text, and another ranked 2nd by both
- **WHEN** the lists are fused
- **THEN** the second chunk ranks first (2/62 against 1/61), and both results carry both ranks
- **AND** `api/tests/retrieval/test_fusion.py::test_rrf_on_known_ranks` proves it

#### Scenario: Deterministic ties (negative)

- **GIVEN** two chunks with equal fused scores
- **WHEN** fusion runs repeatedly
- **THEN** they always come back in chunk-id order
- **AND** `api/tests/retrieval/test_fusion.py::test_rrf_ties_are_deterministic` proves it

### Requirement: Search is keyless and exposed over HTTP and CLI

`POST /search` and `repolens search` SHALL return the same results with no API key set. The request body is
`{"q", "mode": hybrid|dense|fts, "k"}`, so query text never appears in URLs, access logs or traces. The default
mode is hybrid, and `k` SHALL be between 1 and 50. Each result SHALL carry:
- path, start and end lines, symbol and kind;
- its flags;
- its permalink, when the source has one;
- its rank and score in the chosen mode.

#### Scenario: Same answer from both entry points

- **WHEN** the same query runs through the endpoint and the CLI
- **THEN** both return the same chunk ids in the same order
- **AND** `api/tests/retrieval/test_search.py::test_http_and_cli_agree` proves it

#### Scenario: Invalid parameters (negative)

- **WHEN** `q` is empty, `mode` is unknown, or `k` is outside 1 to 50
- **THEN** the endpoint returns 422, naming the field
- **AND** `api/tests/retrieval/test_search.py::test_invalid_parameters_rejected` proves it

### Requirement: A hit carries its similarity to the query

In dense and hybrid modes, each hit SHALL carry its cosine similarity to the query, as the index's embedding
model scores it, including a hit that only full-text search found. In full-text mode, which embeds nothing, each
hit's similarity SHALL be null.

#### Scenario: A hybrid hit's similarity

- **GIVEN** tiny-shop is indexed
- **WHEN** a hybrid search runs
- **THEN** each hit's similarity equals that chunk's score in a dense search for the same query
- **AND** `api/tests/retrieval/test_similarity.py::test_hybrid_hits_carry_their_dense_similarity` proves it

#### Scenario: A hit that only full-text search found

- **GIVEN** a dense list one chunk deep
- **WHEN** a hybrid search returns a hit that the dense list did not hold
- **THEN** that hit still carries its similarity, equal to its score in a dense search
- **AND** `api/tests/retrieval/test_similarity.py::test_a_hit_only_full_text_found_carries_its_similarity`
  proves it

#### Scenario: Full-text mode (negative)

- **WHEN** a search runs in full-text mode
- **THEN** every hit's similarity is null, and the embedding model is not called
- **AND** `api/tests/retrieval/test_similarity.py::test_full_text_mode_carries_no_similarity` proves it
