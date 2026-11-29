# Spec Delta: answering

## ADDED Requirements

### Requirement: The API serves a retrieved chunk's lines with their closeness

`GET /answers/{id}/chunks/{position}` SHALL return the lines of the chunk at that position of the row's retrieved
list, read from the index the row used, each with its cosine similarity to the text the row's first search
embedded. A blank line, or one longer than the model's input, SHALL have no similarity. When that index is no
longer the ready one, it SHALL answer 410.

#### Scenario: A chunk's lines

- **GIVEN** an answer about tiny-shop whose first retrieved chunk is in `app/orders.py`
- **WHEN** its first chunk is asked for
- **THEN** the response gives the chunk's lines with their numbers, each line that is not blank with a
  similarity, and the text they were compared with
- **AND** `api/tests/answering/test_closeness.py::test_chunk_lines_with_their_closeness` proves it

#### Scenario: A replaced index (negative)

- **GIVEN** an answer whose index is no longer the ready one
- **WHEN** one of its chunks is asked for
- **THEN** the API answers 410, and embeds nothing
- **AND** `api/tests/answering/test_closeness.py::test_replaced_index_is_410` proves it

#### Scenario: An unknown chunk (negative)

- **WHEN** the position is past the row's retrieved chunks, or no answer has the id
- **THEN** the API answers 404
- **AND** `api/tests/answering/test_closeness.py::test_unknown_chunk_is_404` proves it
