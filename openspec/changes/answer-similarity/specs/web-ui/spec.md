# Spec Delta: web-ui

## ADDED Requirements

### Requirement: The drawer shows how close each chunk is to the question

The drawer SHALL show each retrieved chunk's similarity to the question, as a number in the chunks table and as
a dot on a scale from 0 to 1, with the question at 1. A chunk whose record has no similarity SHALL show "not
recorded", with no dot.

#### Scenario: The row's similarities

- **WHEN** the drawer opens on a row whose chunks carry similarities
- **THEN** the table shows each to three decimals, and the scale places each chunk's dot at that fraction of its
  width, labelled with the chunk's rank
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows how close each chunk is to the question") proves it

#### Scenario: Dots that would overlap

- **GIVEN** two chunks whose similarities are almost the same
- **WHEN** the scale places them
- **THEN** their dots sit on different rows
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("keeps close dots apart") proves it

#### Scenario: A record with no similarity (negative)

- **GIVEN** a row written before chunks kept their similarity
- **WHEN** the drawer opens
- **THEN** each chunk shows "not recorded", and the scale shows no dot
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("says when a chunk's similarity was not recorded")
  proves it
