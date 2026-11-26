# Spec Delta: web-ui

## ADDED Requirements

### Requirement: The ingest shows its phases while it runs

While an ingest runs, the index report SHALL show each of the six phases (fetch, scan, walk, chunk, embed, store)
as done, running or waiting, and the disabled Index button SHALL say "Indexing".

#### Scenario: An ingest at its embed phase

- **GIVEN** an attempt that reports `indexing` at phase `embed`
- **WHEN** the panel shows it
- **THEN** fetch, scan, walk and chunk show as done, embed as running and store as waiting, and the Index button is
  disabled and says "Indexing"
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows the phases of a running ingest") proves it

#### Scenario: A phase the panel does not know (negative)

- **GIVEN** an attempt that reports `indexing` at a phase outside the six
- **WHEN** the panel shows it
- **THEN** no phase shows as running, and the status line still names the phase as sent
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows an unknown phase as text only") proves it

### Requirement: An answer shows its progress while it streams

While an answer streams, the disabled Ask button SHALL say "Answering", and the turn SHALL show the steps so far
and a running line, then the text so far followed by a cursor, or placeholder lines before any text has arrived.
None of the running line, the cursor or the placeholder lines SHALL show once the turn has ended, and the
button SHALL say "Ask" again.

#### Scenario: An answer before its first text

- **GIVEN** a turn with steps, and no text or answer yet
- **WHEN** the chat shows it
- **THEN** it shows the steps, the running line and placeholder lines, and the Ask button is disabled and says
  "Answering"
- **AND** `web/src/components/Chat.test.tsx` ("shows placeholders before the first text") proves it

#### Scenario: Text streaming in

- **GIVEN** a turn whose text has started and whose answer has not arrived
- **WHEN** the chat shows it
- **THEN** it shows the text followed by a cursor, and no placeholder lines
- **AND** `web/src/components/Chat.test.tsx` ("shows a cursor while text streams") proves it

#### Scenario: A turn that has ended (negative)

- **GIVEN** a turn that is done, with an answer or with an error
- **WHEN** the chat shows it
- **THEN** no running line, cursor or placeholder line shows, and the Ask button says "Ask" again
- **AND** `web/src/components/Chat.test.tsx` ("shows no loader once a turn ends") proves it

### Requirement: The drawer shows placeholders while it loads

While the "Why this answer" drawer loads its row, it SHALL show placeholder rows beside its "Loading…" text, and
neither once the row has arrived or the load has failed.

#### Scenario: The drawer loading

- **GIVEN** a ledger row that has not arrived yet
- **WHEN** the drawer opens
- **THEN** it shows "Loading…" and placeholder rows, and neither once the row arrives
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows placeholder rows while loading") proves it

#### Scenario: A load that fails (negative)

- **GIVEN** the route answers 404 or 503
- **WHEN** the drawer opens
- **THEN** it shows the error, and no placeholder rows
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("shows a failed load") proves it

### Requirement: Motion follows the reader's setting

Every animation class in the components SHALL take effect only when the reader allows motion, through Tailwind's
`motion-safe:` variant. A number that counts up SHALL count once from zero to its first value, and once from the
number shown to each later value. It SHALL show its value at once when the reader asks for reduced motion or the
browser cannot animate, and the server SHALL render the value itself.

#### Scenario: Every animation is guarded

- **WHEN** the motion check scans the components
- **THEN** every `animate-` class carries `motion-safe:`
- **AND** `web/src/lib/motion.test.ts` ("every animation is motion-safe") proves it

#### Scenario: An unguarded animation (negative)

- **GIVEN** a component with `animate-spin` and no `motion-safe:`
- **WHEN** the check scans it
- **THEN** it fails, naming the file and the class
- **AND** `web/src/lib/motion.test.ts` ("flags an unguarded animation") proves it

#### Scenario: A number counts up

- **GIVEN** a reader who allows motion
- **WHEN** a count-up starts on 806
- **THEN** it shows 0, then values in between, then 806, and stops there
- **AND** `web/src/lib/useCountUp.test.tsx` ("counts up to the value") proves it

#### Scenario: A changed value counts on

- **GIVEN** a count-up that shows 806
- **WHEN** its value becomes 1000
- **THEN** it counts on from 806, not from zero, and stops at 1000
- **AND** `web/src/lib/useCountUp.test.tsx` ("counts on from the number shown when the value changes") proves it

#### Scenario: The server render

- **WHEN** the server renders a count-up on 806
- **THEN** the markup holds 806, never a zero
- **AND** `web/src/lib/useCountUp.server.test.tsx` ("renders the value, never a zero") proves it

#### Scenario: No motion (negative)

- **GIVEN** a reader who asks for reduced motion, or a browser without `matchMedia` or `requestAnimationFrame`
- **WHEN** a count-up starts on 806
- **THEN** it shows 806 at once
- **AND** `web/src/lib/useCountUp.test.tsx` ("shows the value at once without motion") proves it

### Requirement: The thread lists its sources

Beside the thread, the page SHALL list the citations of the session's answers by file: each file once, in the order
it was first cited; its line ranges as plain text, in line order and without repeats; and the number of citations
in all, repeats included. With no citation, it SHALL show nothing.

#### Scenario: Two answers cite one file

- **GIVEN** two answers that cite `app/auth.py` four times between them, one range twice, and `app/db.py` once
- **WHEN** the list shows them
- **THEN** `app/auth.py` comes first and once, with its ranges in line order and none repeated, and the count is 5
- **AND** `web/src/components/Sources.test.tsx` ("groups citations by file") proves it

#### Scenario: The page lists them

- **GIVEN** an answer that cites `app/auth.py:18-24`
- **WHEN** the chat shows it
- **THEN** the list "Sources in this thread" holds `app/auth.py` with `18-24`, and says "1 checked"
- **AND** `web/src/components/Chat.test.tsx` ("asks a question and shows the streamed answer") proves it

#### Scenario: No citations (negative)

- **GIVEN** no answer yet, or answers without citations
- **WHEN** the page renders the list
- **THEN** it renders nothing
- **AND** `web/src/components/Sources.test.tsx` ("shows nothing without citations") proves it

### Requirement: Fonts and the logo load from the app

The web app SHALL serve its fonts itself, from the installed font packages, and draw its logo as inline SVG. No
stylesheet or component SHALL load a font from another host.

#### Scenario: The fonts are the app's own

- **WHEN** the font check reads the layout and the global stylesheet
- **THEN** the layout imports both font packages, the theme names both families, and nothing names a remote font
- **AND** `web/src/lib/fonts.test.ts` ("loads the fonts from the app itself") proves it

#### Scenario: A remote font (negative)

- **GIVEN** a stylesheet that imports a font from a remote host, or a `@font-face` with a remote `url()`
- **WHEN** the check reads it
- **THEN** it fails, naming the file and the address
- **AND** `web/src/lib/fonts.test.ts` ("flags a remote font") proves it

## MODIFIED Requirements

### Requirement: Home page shows API status

The web app SHALL render a home page whose header shows the RepoLens logo, the wordmark as the page's heading, and
a status that shows one of three values:
- "API ok" when the API's `/health` reports ok;
- "API degraded: database unavailable" when `/health` reports degraded;
- "API unavailable" when the API cannot be reached or answers with anything else.

The header SHALL also say "Claude answers on" when `/health` reports that answers are enabled, and nothing about
answers otherwise. In every case the page SHALL render.

#### Scenario: API healthy

- **GIVEN** `/health` returns 200 with `status` "ok"
- **WHEN** the home page renders
- **THEN** it shows "API ok"
- **AND** the tests `web/src/lib/api.test.ts` ("maps ok") and `web/src/components/HealthBadge.test.tsx`
  ("shows ok") prove it

#### Scenario: The header

- **GIVEN** `/health` reports ok, with answers enabled
- **WHEN** the home page renders
- **THEN** the header shows the logo, hidden from assistive technology, the heading "RepoLens" and
  "Claude answers on"
- **AND** `web/src/app/page.test.tsx` ("shows the header with the logo") proves it

#### Scenario: No key (negative)

- **GIVEN** `/health` reports that no Anthropic key is set
- **WHEN** the home page renders
- **THEN** it shows the search-only banner, and the header does not say "Claude answers on"
- **AND** `web/src/app/page.test.tsx` ("shows the search-only banner when the API has no key") proves it

#### Scenario: Database down behind the API (negative)

- **GIVEN** `/health` returns 503 with `status` "degraded"
- **WHEN** the home page renders
- **THEN** it shows "API degraded: database unavailable"
- **AND** the tests `web/src/lib/api.test.ts` ("maps 503 degraded") and
  `web/src/components/HealthBadge.test.tsx` ("shows degraded") prove it

#### Scenario: API unreachable (negative)

- **GIVEN** the API cannot be reached, or answers with a body that is not a health report
- **WHEN** the home page renders
- **THEN** it shows "API unavailable" instead of an error page, and does not say "Claude answers on"
- **AND** the tests `web/src/lib/api.test.ts` ("maps a network failure" and "maps a malformed body"),
  `web/src/components/HealthBadge.test.tsx` ("shows unavailable") and `web/src/app/page.test.tsx` ("still renders
  when the API is degraded or cannot be reached") prove it

### Requirement: The ingest screen shows live status

The home page SHALL let a user start an ingest from a GitHub URL or a folder name. It SHALL show the latest
attempt's status and failure message, and the served index's source, revision, embedder, counts of files, chunks,
skipped files and long lines, skips by reason and flags by kind, and refresh them while an ingest runs.

#### Scenario: Progress until ready

- **GIVEN** an ingest that reports `indexing` twice and then `ready`
- **WHEN** the panel polls
- **THEN** it shows the progress, then the counts of the ready index, and then stops polling
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows progress until ready") proves it

#### Scenario: The served index

- **GIVEN** a report whose index has a revision, an embedder, counts, two skip reasons and both flag kinds
- **WHEN** the panel shows it
- **THEN** it shows the source, the revision's first seven characters, the embedder, the four counts, each skip
  reason with its count, and each flag kind in words with its count
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows the served index") proves it

#### Scenario: A flag kind the panel does not know (negative)

- **GIVEN** a report with a flag kind other than `hidden_characters` and `instruction_like`
- **WHEN** the panel shows it
- **THEN** it names that kind as sent, with its count
- **AND** `web/src/components/IngestPanel.test.tsx` ("names an unknown flag kind as sent") proves it

#### Scenario: A rejected source (negative)

- **WHEN** the API answers 400 to the submitted source
- **THEN** the panel shows the API's message, and does not poll
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows a rejected source") proves it

#### Scenario: An ingest already running (negative)

- **WHEN** the API answers 409
- **THEN** the panel says an ingest is already running, and keeps showing its progress
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows a running ingest") proves it

### Requirement: Text meets WCAG AA contrast

Every text colour class the components use SHALL have a contrast ratio of at least 4.5:1 against its
background, in the light and the dark theme, computed from the installed Tailwind palette and the app's own
colour tokens in `web/src/app/globals.css`. The test SHALL list every pair. A class it finds in the components but
not in that list, or a class or modifier it cannot resolve, SHALL fail it.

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
