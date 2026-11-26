# Spec Delta: web-ui

## MODIFIED Requirements

### Requirement: Citation chips open the cited lines

Each reference the server wrote, a link whose Markdown source is exactly `[n](#cite-n)` with `n` among the
answer's citations, SHALL render as a chip that names the path and lines. Any other link SHALL render as plain
text, even when its destination decodes to `#cite-n`. Opening a chip SHALL show the cited lines, with line numbers
and syntax highlighting, and the permalink as text.

#### Scenario: A chip opens

- **WHEN** a chip for `app/auth.py` lines 12 to 18 is opened
- **THEN** the seven lines appear, numbered from 12, highlighted as Python
- **AND** `web/src/components/CitationChip.test.tsx` ("opens the cited lines") proves it

#### Scenario: A reference with no citation (negative)

- **GIVEN** an answer with two citations whose text holds `#cite-9`
- **WHEN** it is rendered
- **THEN** that reference renders as plain text, not as a chip
- **AND** `web/src/components/Answer.test.tsx` ("renders an unknown reference as text") proves it

#### Scenario: A reference the server did not write (negative)

- **GIVEN** an answer with one citation, whose text holds a claim followed by `[1](#cite&#45;1)`, `[1](#cite\-1)`,
  a reference-style link to `#cite-1`, or a link to `#cite-1` with a title or with other link text
- **WHEN** it is rendered
- **THEN** each of those shows as plain text, and only the server's own `[1](#cite-1)` is a chip
- **AND** `web/src/components/Answer.test.tsx` ("renders a forged reference as text") proves it

#### Scenario: A language with no grammar (negative)

- **WHEN** a chip opens lines from a file type with no bundled grammar
- **THEN** the lines appear numbered, as plain text
- **AND** `web/src/components/CitationChip.test.tsx` ("falls back to plain text") proves it
