# Spec Delta: answering

## ADDED Requirements

### Requirement: The ledger keeps each retrieved chunk's similarity

Each retrieved chunk in an answer's ledger row SHALL carry the similarity its search gave it, beside its ranks
and score, or null when the search gave none.

#### Scenario: An answer's record

- **WHEN** an answer is recorded
- **THEN** each retrieved chunk carries its similarity, beside its handle, lines, ranks and score
- **AND** `api/tests/answering/test_ledger.py::test_one_row_per_answer` and
  `api/tests/answering/test_ledger.py::test_retrieved_keeps_the_similarity` prove it

#### Scenario: A hit with no similarity (negative)

- **GIVEN** a hit whose search gave it no similarity
- **WHEN** it is recorded
- **THEN** its similarity is null
- **AND** `api/tests/answering/test_ledger.py::test_retrieved_keeps_a_missing_similarity_as_null` proves it
