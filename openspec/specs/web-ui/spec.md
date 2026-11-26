# web-ui Specification

## Purpose
The browser interface to RepoLens: it shows whether the API can serve, indexes a repository with live
progress, and streams answers whose citations open the cited lines, while loading nothing remote.

## Requirements

### Requirement: Home page shows API status

The web app SHALL render a home page whose status shows one of three values:
- "API ok" when the API's `/health` reports ok;
- "API degraded: database unavailable" when `/health` reports degraded;
- "API unavailable" when the API cannot be reached or answers with anything else.

In every case the page SHALL render.

#### Scenario: API healthy

- **GIVEN** `/health` returns 200 with `status` "ok"
- **WHEN** the home page renders
- **THEN** it shows "API ok"
- **AND** the tests `web/src/lib/api.test.ts` ("maps ok") and `web/src/components/HealthBadge.test.tsx`
  ("shows ok") prove it

#### Scenario: Database down behind the API (negative)

- **GIVEN** `/health` returns 503 with `status` "degraded"
- **WHEN** the home page renders
- **THEN** it shows "API degraded: database unavailable"
- **AND** the tests `web/src/lib/api.test.ts` ("maps 503 degraded") and
  `web/src/components/HealthBadge.test.tsx` ("shows degraded") prove it

#### Scenario: API unreachable (negative)

- **GIVEN** the API cannot be reached, or answers with a body that is not a health report
- **WHEN** the home page renders
- **THEN** it shows "API unavailable" instead of an error page
- **AND** the tests `web/src/lib/api.test.ts` ("maps a network failure" and "maps a malformed body") and
  `web/src/components/HealthBadge.test.tsx` ("shows unavailable") prove it

### Requirement: The ingest screen shows live status

The home page SHALL let a user start an ingest from a GitHub URL or a folder name. It SHALL show the latest
attempt's status, counts, skips by reason, flags by kind and failure message, and refresh them while an ingest
runs.

#### Scenario: Progress until ready

- **GIVEN** an ingest that reports `indexing` twice and then `ready`
- **WHEN** the panel polls
- **THEN** it shows the progress, then the counts of the ready index, and then stops polling
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows progress until ready") proves it

#### Scenario: A rejected source (negative)

- **WHEN** the API answers 400 to the submitted source
- **THEN** the panel shows the API's message, and does not poll
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows a rejected source") proves it

#### Scenario: An ingest already running (negative)

- **WHEN** the API answers 409
- **THEN** the panel says an ingest is already running, and keeps showing its progress
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows a running ingest") proves it

### Requirement: Answers stream into the chat

The chat SHALL show steps and provisional text as they arrive, discard provisional text on `reset`, and replace
it with the validated answer. It SHALL show a notice when the stop reason is a budget or when citations were
dropped, and SHALL show the error message when a run fails.

#### Scenario: Events build an answer

- **GIVEN** a recorded event sequence ending in `answer`, `usage` and `done`
- **WHEN** the reducer consumes it
- **THEN** the chat holds the steps, the validated answer, its citations and its usage
- **AND** `web/src/lib/chat.test.ts` ("builds the answer from events") proves it

#### Scenario: Provisional text is reset (negative)

- **GIVEN** the events `token`, `reset`, `token`
- **WHEN** the reducer consumes them
- **THEN** only the text after the reset remains
- **AND** `web/src/lib/chat.test.ts` ("discards text on reset") proves it

#### Scenario: Events split across reads (negative)

- **GIVEN** a stream whose events are split across reads at arbitrary bytes, with one malformed line
- **WHEN** the parser reads it
- **THEN** it yields every well-formed event once, in order, and skips the malformed line
- **AND** `web/src/lib/sse.test.ts` ("parses events split across reads") proves it

#### Scenario: A budget cut the run short (negative)

- **GIVEN** an answer whose stop reason is `tool_budget`, with one dropped citation
- **WHEN** it is shown
- **THEN** a notice says the run stopped at its tool budget, and that one citation could not be verified
- **AND** `web/src/components/Answer.test.tsx` ("shows the budget and dropped-citation notice") proves it

#### Scenario: The run fails (negative)

- **GIVEN** the events `error` and `done`
- **WHEN** the reducer consumes them
- **THEN** the chat shows the error message, and accepts a new question
- **AND** `web/src/lib/chat.test.ts` ("ends on error") proves it

#### Scenario: A JSON error before the stream (negative)

- **GIVEN** `/api/ask` answers 409 or 404 with a JSON error instead of a stream
- **WHEN** the chat sends a question
- **THEN** it shows the API's message as the run's error, and accepts a new question
- **AND** `web/src/lib/ask.test.ts` ("shows a JSON error before the stream") proves it

#### Scenario: The proxy passes the stream through

- **GIVEN** an API that streams events slowly
- **WHEN** `POST /api/ask` is called
- **THEN** each event reaches the caller as the API sends it, unchanged, with no compression
- **AND** `web/src/app/api/ask/route.test.ts` ("streams the API's events through unchanged") proves it

### Requirement: Citation chips open the cited lines

Each `#cite-n` reference SHALL render as a chip that names the path and lines. Opening it SHALL show the cited
lines, with line numbers and syntax highlighting, and the permalink as text.

#### Scenario: A chip opens

- **WHEN** a chip for `app/auth.py` lines 12 to 18 is opened
- **THEN** the seven lines appear, numbered from 12, highlighted as Python
- **AND** `web/src/components/CitationChip.test.tsx` ("opens the cited lines") proves it

#### Scenario: A reference with no citation (negative)

- **GIVEN** an answer with two citations whose text holds `#cite-9`
- **WHEN** it is rendered
- **THEN** that reference renders as plain text, not as a chip
- **AND** `web/src/components/Answer.test.tsx` ("renders an unknown reference as text") proves it

#### Scenario: A language with no grammar (negative)

- **WHEN** a chip opens lines from a file type with no bundled grammar
- **THEN** the lines appear numbered, as plain text
- **AND** `web/src/components/CitationChip.test.tsx` ("falls back to plain text") proves it

### Requirement: Search-only mode is announced

When `/health` reports `no_key`, or an answer's mode is `search`, the page SHALL show a banner saying that
answers need an Anthropic API key and that the results shown are search results.

#### Scenario: No key (negative)

- **GIVEN** `/health` reports `no_key`
- **WHEN** the page renders
- **THEN** the banner is shown
- **AND** `web/src/components/SearchModeBanner.test.tsx` ("shows the banner without a key") proves it

#### Scenario: Key set

- **GIVEN** `/health` reports `enabled`, and no answer has mode `search`
- **WHEN** the page renders
- **THEN** no banner is shown
- **AND** `web/src/components/SearchModeBanner.test.tsx` ("hides the banner with a key") proves it

### Requirement: The session cost is shown

The page SHALL show the summed cost of this session's answers, with the date of the price table. When an
answer's cost is unknown, it SHALL say so instead of counting it as zero.

#### Scenario: Costs add up

- **GIVEN** answers costing $0.012 and $0.031
- **WHEN** the footer renders
- **THEN** it shows $0.043 for 2 answers, with the price date
- **AND** `web/src/components/CostFooter.test.tsx` ("sums the session cost") proves it

#### Scenario: Unknown cost (negative)

- **GIVEN** one answer whose `cost_usd` is null
- **WHEN** the footer renders
- **THEN** it says that the cost of one answer is unknown
- **AND** `web/src/components/CostFooter.test.tsx` ("says when a cost is unknown") proves it

### Requirement: Answers load no remote content

Answer text SHALL render without raw HTML. Images SHALL render as their alt text, and links as plain text with no
`href`, except citation references. Every page SHALL send a Content-Security-Policy that limits images,
connections and frames to the web app's own origin.

#### Scenario: An image and a link in an answer (negative)

- **GIVEN** an answer containing `![x](https://example.invalid/p.png)` and `[y](https://example.invalid)`
- **WHEN** it is rendered
- **THEN** no `img` element and no link with an `href` exist, and both texts are shown
- **AND** `web/src/components/Answer.test.tsx` ("loads no remote content") proves it

#### Scenario: The policy is sent (negative)

- **WHEN** the home page is served by the production build
- **THEN** its `Content-Security-Policy` header holds `img-src 'self' data:`, `connect-src 'self'`,
  `frame-src 'none'`, `frame-ancestors 'none'`, `object-src 'none'` and `script-src 'self' 'unsafe-inline'`
- **AND** `web/src/lib/security.test.ts` ("builds the policy") and `scripts/compose-smoke.sh` prove it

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
