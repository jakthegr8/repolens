# Spec Delta: answering

## MODIFIED Requirements

### Requirement: Citations name a source handle and lines

The model SHALL cite as `[S<n>:<start>-<end>]` or `[S<n>:<line>]`, with several allowed in one bracket. A
citation SHALL be valid only when its handle was given out for this question and its lines lie inside that
block, or inside another block of the same file given out for this question. Valid citations SHALL be rendered
as numbered references, and links the model wrote to those references SHALL be neutralised, however their
destination is spelled: literally, or with backslash escapes, character references or percent-escapes that decode
to it. Each link SHALL be judged by its own destination, and a link whose destination is too long to read to its
end SHALL be neutralised as well.

#### Scenario: A valid citation is rendered

- **GIVEN** block S2 covers `app/auth.py` lines 10 to 42
- **WHEN** the answer cites `[S2:12-18]`
- **THEN** the text carries `[1](#cite-1)`, and citation 1 gives `app/auth.py` lines 12 to 18, the permalink when
  the source has one, and the text of those lines as a list
- **AND** `api/tests/answering/test_citations.py::test_valid_citation_rendered` proves it

#### Scenario: Unknown handle or lines outside the blocks (negative)

- **WHEN** the answer cites a handle never given out, or lines outside every block of that file
- **THEN** the citation is invalid, and its error names the citation and the reason
- **AND** `api/tests/answering/test_citations.py::test_invalid_citations_reported` and the property test
  `api/tests/answering/test_citations.py::test_only_ranges_inside_shown_blocks_are_valid` prove it

#### Scenario: Lines shown in another block of the same file

- **GIVEN** blocks S2 and S5 both come from `app/auth.py`, with different line ranges
- **WHEN** the answer cites S2 with lines that only S5 covers
- **THEN** the citation is accepted and points at S5
- **AND** `api/tests/answering/test_citations.py::test_range_repointed_within_file` proves it

#### Scenario: A reference written by the model (negative)

- **GIVEN** an answer whose text already contains `[1](#cite-1)` next to a claim with no citation
- **WHEN** it is rendered
- **THEN** that link becomes the plain text "1", and only the server's own references point at citations
- **AND** `api/tests/answering/test_citations.py::test_model_written_references_neutralised` proves it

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
