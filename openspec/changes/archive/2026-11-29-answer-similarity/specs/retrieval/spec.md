# Spec Delta: retrieval

## ADDED Requirements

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
