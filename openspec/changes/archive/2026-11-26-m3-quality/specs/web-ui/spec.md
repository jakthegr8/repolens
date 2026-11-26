# Spec Delta: web-ui

## ADDED Requirements

### Requirement: Why this answer

A finished answer whose `done` event carried an `answer_id` SHALL offer a "Why this answer" drawer, loading the
row through `GET /api/answers/[id]`: the rewritten question, the retrieved chunks with their ranks and score, the
tool steps, the usage, the dropped citations and the versions, all as plain text. A row that cannot load SHALL
show its error in the drawer.

#### Scenario: The drawer shows the row

- **WHEN** the drawer opens on a ledger row fixture
- **THEN** it shows the rewritten question, every retrieved chunk with its ranks and score, the tool steps, the
  usage, the dropped citations and the versions
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows the ledger row") proves it

#### Scenario: No answer id (negative)

- **GIVEN** an answer whose `done.answer_id` is null
- **THEN** no "Why this answer" button is shown
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("offers nothing without an answer id") proves it

#### Scenario: The row fails to load (negative)

- **GIVEN** the route answers 404 or 503
- **WHEN** the drawer opens
- **THEN** it shows the error, and the answer above it is unchanged
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows a failed load") proves it

#### Scenario: A foreign host (negative)

- **WHEN** `GET /api/answers/[id]` arrives with a `Host` outside the local names
- **THEN** the route answers 403 and does not call the API
- **AND** `web/src/app/api/answers/[id]/route.test.ts` ("refuses a foreign host") proves it

#### Scenario: An id that is not digits (negative)

- **WHEN** `GET /api/answers/12abc` arrives
- **THEN** the route answers 400 and does not call the API
- **AND** `web/src/app/api/answers/[id]/route.test.ts` ("refuses an id that is not digits") proves it

#### Scenario: Markup in the row (negative)

- **GIVEN** a ledger row whose question and tool input hold Markdown links and an HTML tag
- **WHEN** the drawer shows it
- **THEN** they appear as plain text, with no link and no element made from them
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows the row as plain text") proves it

### Requirement: Text meets WCAG AA contrast

Every text colour class the components use SHALL have a contrast ratio of at least 4.5:1 against its
background, in the light and the dark theme, computed from the installed Tailwind palette. The test SHALL list
every pair. A class it finds in the components but not in that list, or a class or modifier it cannot resolve,
SHALL fail it.

#### Scenario: The palette passes

- **WHEN** the test resolves every text and background pair in the components
- **THEN** each ratio is at least 4.5:1
- **AND** `web/src/lib/contrast.test.ts` ("every text pair meets AA") proves it

#### Scenario: A low-contrast pair (negative)

- **GIVEN** `text-zinc-400` on a white background
- **WHEN** it is checked
- **THEN** the check fails, naming the pair and its ratio
- **AND** `web/src/lib/contrast.test.ts` ("flags a low-contrast pair") proves it

#### Scenario: A colour it cannot resolve (negative)

- **GIVEN** a component using a text class missing from the test's pairs, or one with an opacity modifier
- **WHEN** the test runs
- **THEN** it fails, naming the class
- **AND** `web/src/lib/contrast.test.ts` ("fails on a colour it cannot resolve") proves it
