# Spec Delta: web-ui

## MODIFIED Requirements

### Requirement: Why this answer

A finished answer whose `done` event carried an `answer_id` SHALL offer a "Why this answer" drawer, loading the
row through `GET /api/answers/[id]`: the rewritten question, the retrieved chunks with their ranks and score, the
tool steps, the usage, the dropped citations and the versions, all as plain text. A row that cannot load SHALL
show its error in the drawer. A row that has not loaded within the drawer's time limit SHALL count as one that
cannot load, and the drawer SHALL say that it took too long. After a failed load, opening the drawer again SHALL
try again.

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

#### Scenario: The row takes too long (negative)

- **GIVEN** a request for the row that gets no response, or whose body stalls, until the drawer's time limit has
  passed
- **WHEN** the drawer opens
- **THEN** it stops waiting and says the record took too long to load, whichever error the browser reports, and
  opening the drawer again loads the row
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("says when the row takes too long, and tries again when
  opened again") proves it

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

Every text colour class the components use SHALL reach 4.5:1 against its background in both themes, computed from
the installed Tailwind palette and the app's tokens in `web/src/app/globals.css`. The test SHALL list every pair,
and fail on a component class the list lacks, on a class or modifier it cannot resolve, and on a pair no element
can show: a dark-theme text class on a light-theme background. It SHALL read class strings as string literals, so
no quote in a comment or text can hide one.

#### Scenario: The palette passes

- **WHEN** the test resolves every text and background pair in the components
- **THEN** each ratio is at least 4.5:1
- **AND** `web/src/lib/contrast.test.ts` ("every text pair meets AA") proves it

#### Scenario: The app's own tokens resolve

- **WHEN** the test reads the global stylesheet's theme
- **THEN** the tokens resolve to their values, such as `lens-700` to `#00706b`
- **AND** `web/src/lib/contrast.test.ts` ("reads the app's own tokens") proves it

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

#### Scenario: A pair that mixes the themes (negative)

- **GIVEN** a listed pair with a `dark:` text class on a background with no `dark:`, 16:1 apart
- **WHEN** it is checked
- **THEN** the check fails, naming the pair, whatever its ratio
- **AND** `web/src/lib/contrast.test.ts` ("refuses a pair that puts a dark-theme text class on a light-theme
  background") proves it

#### Scenario: Quotes beside a class string (negative)

- **GIVEN** a component line with an apostrophe in a comment before a `className`, and another in the element's
  text after it
- **WHEN** the test scans the component
- **THEN** it still finds the text colour class in that `className`
- **AND** `web/src/lib/contrast.test.ts` ("reads class strings past apostrophes and comments") proves it
