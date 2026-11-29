# Spec Delta: web-ui

## MODIFIED Requirements

### Requirement: The drawer shows how close each chunk is to the question

The drawer SHALL show each retrieved chunk's similarity to the question, as a number in the chunks table and as a
dot on a strip that spans only this answer's similarities, one row per chunk, labelled with the chunk and its
similarity. A chunk whose record has no similarity SHALL show "not recorded", with no dot.

#### Scenario: The row's similarities

- **WHEN** the drawer opens on a row whose chunks carry similarities
- **THEN** the table shows each to three decimals, the strip runs between the ticks around the lowest and highest
  of them, and each dot sits at its similarity's place between those ends
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows how close each chunk is to the question") proves it

#### Scenario: Dots that would overlap

- **GIVEN** two chunks whose similarities differ by 0.005
- **WHEN** the strip places them
- **THEN** each has its own row and label, closest first, and their dots are a fifth of the strip apart or more
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("gives every chunk its own row") proves it

#### Scenario: A record with no similarity (negative)

- **GIVEN** a row written before chunks kept their similarity
- **WHEN** the drawer opens
- **THEN** each chunk shows "not recorded", and the strip shows no dot
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("says when a chunk's similarity was not recorded")
  proves it

## ADDED Requirements

### Requirement: The drawer opens a chunk's lines with each line's closeness

Each chunk's row on the strip SHALL be a button that opens the chunk's lines below it: each line's number and
text, shaded by its own similarity to the question, with that similarity printed and the words it shares with
the question marked. When the API cannot give the lines, the drawer SHALL say why.

#### Scenario: Opening a chunk

- **WHEN** a chunk's row is pressed
- **THEN** its lines appear with their numbers and similarities, the closest line is shaded darkest, and the
  question's words are marked
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("opens a chunk's lines with their closeness") proves it

#### Scenario: Lines no longer in the index (negative)

- **GIVEN** the API answers 410 for the chunk
- **WHEN** its row is pressed
- **THEN** the drawer says the lines are no longer in the index, and shows no lines
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("says when a chunk's lines are gone") proves it
