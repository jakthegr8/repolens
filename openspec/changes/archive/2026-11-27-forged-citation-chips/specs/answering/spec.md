# Spec Delta: answering

## ADDED Requirements

### Requirement: A link to a reference is neutralised however it is spelled

A link the model wrote to a numbered reference SHALL be neutralised however its destination is spelled:
literally, or with backslash escapes, character references or percent-escapes that decode to it. Each link SHALL
be judged by its own destination, and a link whose destination is too long to read to its end SHALL be
neutralised as well.

#### Scenario: A reference the model spelled another way (negative)

- **GIVEN** an answer whose text holds a link or a link definition whose destination decodes to `#cite-1`, such
  as `[1](#cite&#45;1)`, `[1](#cite\-1)`, `[1](&#35;cite%2D1)` or `[1](#%6&#9;3ite-1)`, next to a claim with no
  citation
- **WHEN** it is rendered
- **THEN** that text is no longer a link, the server's own references are untouched, and a link to anywhere else
  is left as it was
- **AND** `api/tests/answering/test_citations.py::test_encoded_references_neutralised` and the property test
  `api/tests/answering/test_citations.py::test_no_spelling_of_a_reference_survives` prove it

#### Scenario: Forged links run together (negative)

- **GIVEN** two such links with nothing between them, one inside another's destination, one whose destination
  follows a CR, a CRLF or a block quote's `>` markers on the next line, or a link whose destination runs past 512
  characters
- **WHEN** the answer is rendered
- **THEN** each of them is no longer a link, and an ordinary link that an encoded mention follows is left as it
  was
- **AND** `api/tests/answering/test_citations.py::test_each_link_is_judged_by_its_own_destination` proves it
