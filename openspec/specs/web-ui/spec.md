# web-ui Specification

## Purpose
The browser interface to RepoLens: it shows whether the API can serve and this month's spend, indexes a repository
with live progress, offers the operator's example source, dissolves the report of an index being replaced, offers
the index's suggested questions, streams answers whose citations open the cited lines, and plays a demo video on
request, while loading nothing remote.

## Requirements

### Requirement: Home page shows API status

The home page's header SHALL show the RepoLens logo, the wordmark as the page's heading, and one of three statuses:
"API ok" when `/health` reports ok, "API degraded: database unavailable" when it reports degraded, and "API
unavailable" when the API cannot be reached or answers with anything else. It SHALL say "Claude answers on" only
when `/health` reports that answers are enabled. In every case the page SHALL render.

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

### Requirement: The drawer's load has a time limit

A ledger row that has not loaded within the "Why this answer" drawer's time limit SHALL count as one that cannot
load, and the drawer SHALL say that it took too long. After a failed load, opening the drawer again SHALL try
again.

#### Scenario: The row takes too long (negative)

- **GIVEN** a request for the row that gets no response, or whose body stalls, until the drawer's time limit has
  passed
- **WHEN** the drawer opens
- **THEN** it stops waiting and says the record took too long to load, whichever error the browser reports, and
  opening the drawer again loads the row
- **AND** `web/src/components/WhyThisAnswer.test.tsx` ("says when the row takes too long, and tries again when
  opened again") proves it

### Requirement: The reader chooses the theme

The header SHALL offer a choice of the light or the dark theme. Until the reader chooses, the page SHALL follow
the system's colour scheme. A choice SHALL change every themed style at once, SHALL be kept in the browser, and
SHALL apply before the first paint on a later load. A stored value that is not a theme, or storage that cannot
be used, SHALL leave the system's setting in charge on load.

#### Scenario: Before any choice

- **GIVEN** nothing is chosen, and the system asks for the dark scheme
- **WHEN** the switch runs in the browser
- **THEN** it marks Dark as the theme in use, and marks Light when the system's setting changes to light
- **AND** `web/src/components/ThemeSwitch.test.tsx` ("shows the system's theme until the reader chooses") proves
  it

#### Scenario: The reader chooses

- **GIVEN** a page showing the light theme
- **WHEN** the reader chooses Dark
- **THEN** `<html>` carries `data-theme="dark"`, `repolens-theme` holds `dark`, and the switch marks Dark
- **AND** `web/src/components/ThemeSwitch.test.tsx` ("switches the page and keeps the choice") proves it

#### Scenario: Every dark style follows the choice

- **WHEN** the global stylesheet is compiled with the installed Tailwind
- **THEN** a `dark:` class, the ground, the hero's marker and the placeholder lines each apply under
  `data-theme="dark"`, and under the system's dark scheme only where `data-theme="light"` is absent
- **AND** `web/src/app/globals.test.ts` ("every dark style follows the reader's choice") proves it

#### Scenario: The page loads again

- **GIVEN** `repolens-theme` holds `dark`
- **WHEN** the script in the page's `<head>` runs
- **THEN** `<html>` carries `data-theme="dark"` before the body is parsed
- **AND** `web/src/lib/theme.test.ts` ("applies the stored choice") and `web/src/app/layout.test.tsx` ("runs the
  theme script before the body") prove it

#### Scenario: A stored value that is not a theme (negative)

- **GIVEN** `repolens-theme` holds `blue`
- **WHEN** the script runs
- **THEN** `<html>` carries no `data-theme`, so the system's setting applies
- **AND** `web/src/lib/theme.test.ts` ("ignores a value that is not a theme") proves it

#### Scenario: Storage refuses access (negative)

- **GIVEN** a browser that refuses access to its storage
- **WHEN** the script runs, and when the reader then chooses Dark
- **THEN** neither throws, and the choice still sets `data-theme="dark"` for this load
- **AND** `web/src/lib/theme.test.ts` ("leaves the page alone when storage refuses access") and
  `web/src/components/ThemeSwitch.test.tsx` ("still switches when storage refuses access") prove it

#### Scenario: The server's render

- **WHEN** the server renders the page
- **THEN** the header holds the group "Theme" with the buttons Light and Dark, and neither says it is in use,
  because the server sees neither the storage nor the system's setting
- **AND** `web/src/app/page.test.tsx` ("shows the theme switch in the header") and
  `web/src/components/ThemeSwitch.test.tsx` ("marks neither theme on the server") prove it

### Requirement: A conversation belongs to one index

The chat SHALL hold one conversation for the index the ingest panel shows. When the panel shows another index,
by source or revision, or goes between no index and one, the chat SHALL start a new conversation: its earlier
turns leave the page, and the next question SHALL be sent with no history. A question being typed SHALL stay.

#### Scenario: Another repository is indexed

- **GIVEN** an answered question about the index the panel shows
- **WHEN** an ingest of another repository finishes on the same page
- **THEN** the earlier turn is gone, and the next question is sent with an empty history
- **AND** `web/src/components/Workspace.test.tsx` ("starts a new conversation when another repository is
  indexed") proves it

#### Scenario: The same index again (negative)

- **GIVEN** an answered question, asked before or after the panel's first report
- **WHEN** the panel reports the same source and revision, or reports for the first time
- **THEN** the turn stays, and the next question carries it as history
- **AND** `web/src/components/Chat.test.tsx` ("keeps the conversation while the index stays the same") proves it

#### Scenario: An index appears or goes away

- **GIVEN** a turn asked while the panel showed no index, or while it showed one
- **WHEN** the panel then shows its first index, or none
- **THEN** that turn is gone
- **AND** `web/src/components/Chat.test.tsx` ("starts over when an index appears or goes away") proves it

#### Scenario: A question being typed

- **GIVEN** a question typed and not yet asked
- **WHEN** the index changes
- **THEN** the typed text is still in the form
- **AND** `web/src/components/Chat.test.tsx` ("keeps a typed question when the index changes") proves it

#### Scenario: An answer still streaming (negative)

- **GIVEN** an answer that is still streaming
- **WHEN** the index changes
- **THEN** that answer and its later events never show, the form takes no question until that run has ended, and
  the question asked after it is sent with an empty history
- **AND** `web/src/components/Chat.test.tsx` ("drops an answer that was streaming when the index changed") and
  `web/src/lib/chat.test.ts` ("drops a draining run's events until it ends") prove it

### Requirement: A demo button plays the video in a dialog

The home page SHALL show a "Watch the demo" button that opens a modal dialog and plays a demo video of RepoLens in
it. No page SHALL show the video, or load more of it than nothing, until the button is pressed. Escape, the dialog's
close button, or a click outside the video SHALL close the dialog and pause the video. The app SHALL serve the video
and its still image itself, so the Content-Security-Policy stays limited to the app's own origin. The dialog SHALL
credit the video's music.

#### Scenario: The page offers the demo behind a button

- **WHEN** the home page renders
- **THEN** it shows a "Watch the demo" button, and its only video sits in a closed dialog, with controls,
  `preload="none"`, no still image yet, and a source `/demo/repolens-demo.mp4` of type `video/mp4`
- **AND** `web/src/app/page.test.tsx` ("offers the demo behind a button") proves it

#### Scenario: The button opens the video

- **WHEN** the reader presses "Watch the demo"
- **THEN** the dialog opens as a modal, the video gets its still image under `/demo/`, and it starts playing
- **AND** `web/src/components/DemoVideo.test.tsx` ("opens the video in a dialog and plays it") proves it

#### Scenario: Closing the dialog pauses the video

- **WHEN** the reader closes the dialog with its close button, with Escape, or by a click outside the video
- **THEN** the dialog closes and the video pauses, and a click inside the dialog leaves it open
- **AND** `web/src/components/DemoVideo.test.tsx` ("pauses the video when the dialog closes") proves it

#### Scenario: The files are the app's own

- **WHEN** the check reads `web/public/demo/`
- **THEN** the video and its still image are there, and the video is an MP4 under 10 MB
- **AND** `web/src/app/page.test.tsx` ("serves the video from the app itself") proves it

#### Scenario: Media from another host stays blocked (negative)

- **GIVEN** the Content-Security-Policy the app sends
- **WHEN** it is read
- **THEN** it sets no `media-src`, so media falls back to `default-src 'self'` and a video from another host would
  not load
- **AND** `web/src/lib/security.test.ts` ("keeps media to the app's own origin") proves it

#### Scenario: The stack serves the video

- **WHEN** the compose smoke asks the web app for the first bytes of `/demo/repolens-demo.mp4`
- **THEN** it answers `206 Partial Content` with the type `video/mp4`, so a player can seek
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: The composer offers the index's suggested questions

While no answer runs, the composer SHALL show suggested questions as buttons: in an empty conversation, the served
index's; after an answer, that answer's suggestions, or, when it has none, the index's suggestions that no turn
has asked. A click SHALL ask that question. The question box's placeholder SHALL fit any index.

#### Scenario: Suggestions until the first question

- **GIVEN** a served index with suggestions
- **WHEN** the chat shows an empty conversation, then the reader asks a question whose answer suggests questions
- **THEN** each of the index's suggestions shows as a button until the first question, and after the answer its
  own suggestions show in their place
- **AND** `web/src/components/Chat.test.tsx` ("offers the index's suggestions until the first question") proves it

#### Scenario: An answer's suggestion asks with the conversation

- **GIVEN** an answer whose stream carried suggestions
- **WHEN** the reader clicks one
- **THEN** the chat asks that question, with the earlier question and answer as its history
- **AND** `web/src/components/Chat.test.tsx` ("asks an answer's suggestion with the conversation so far") proves
  it

#### Scenario: The index's unasked suggestions when an answer has none

- **GIVEN** an answer whose stream carries no suggestions, or only questions already asked
- **WHEN** it ends
- **THEN** the index's suggestions that no turn has asked show, and no question already asked does
- **AND** `web/src/components/Chat.test.tsx` ("offers the index's unasked suggestions after an answer without its
  own" and "offers the index's unasked suggestions when an answer's own were all asked") proves it

#### Scenario: A click asks the question

- **WHEN** the reader clicks a suggestion
- **THEN** the chat asks exactly that question, and a draft typed in the box stays there
- **AND** `web/src/components/Chat.test.tsx` ("asks a suggestion when it is clicked" and "keeps a typed draft when
  a suggestion is asked") proves it

#### Scenario: No suggestions to offer (negative)

- **GIVEN** an index with no suggestions, such as one made before them
- **WHEN** the chat renders, and while an answer runs
- **THEN** it shows no suggested questions
- **AND** `web/src/components/Chat.test.tsx` ("offers no suggestions when there are none" and "offers no
  suggestions while an answer runs") proves it

#### Scenario: Suggestions that break the contract (negative)

- **GIVEN** a `suggestions` event whose questions are not a list of strings
- **WHEN** the chat applies it
- **THEN** the turn keeps no suggestions
- **AND** `web/src/lib/chat.test.ts` ("keeps an answer's suggestions, and none that break the contract") proves it

#### Scenario: A placeholder for any index

- **WHEN** the home page renders
- **THEN** the question box's placeholder is "Ask about this repository"
- **AND** `web/src/app/page.test.tsx` ("shows the API's status, the ingest panel and the chat") proves it

### Requirement: The header shows this month's spend

When answers are on, the header SHALL show the API's spend this month beside "Claude answers on", with the limit
when one is set, and SHALL show it again after each answer. At 80% of the limit or more it SHALL also say "near
the limit", and at 100% or more "limit reached", in words and colour. When the spend cannot be read, the header
SHALL show nothing for it.

#### Scenario: Spend and limit

- **GIVEN** answers on, a spend of $0.42 this month and a limit of $20
- **WHEN** the home page renders
- **THEN** the header reads "$0.42 of $20 this month" beside "Claude answers on"
- **AND** `web/src/app/page.test.tsx` ("shows this month's spend beside Claude answers on") proves it

#### Scenario: Near and over the limit

- **GIVEN** answers on and a limit of $5, with a spend of $4.10 or of $5.20; and spends exactly on each line ($4
  and $5 of $5, $2.40 of $3), and a limit of $0
- **WHEN** the home page renders
- **THEN** the header reads "$4.10 of $5 this month · near the limit", or "$5.20 of $5 this month · limit
  reached", each in its warning colour; a spend on a line counts as past it, a limit of $0 is reached at any
  spend, and a spend under 80% of the limit reads as before
- **AND** `web/src/app/page.test.tsx` ("marks the spend near and over the limit") proves it

#### Scenario: No spend to show (negative)

- **GIVEN** answers off, or a spend that cannot be read
- **WHEN** the home page renders
- **THEN** the header shows no spend
- **AND** `web/src/app/page.test.tsx` ("shows no spend when it cannot be read") proves it

#### Scenario: Refreshed after an answer

- **WHEN** an answer finishes
- **THEN** the chat asks the router to render the page again, so the header shows the new spend
- **AND** `web/src/components/Chat.test.tsx` ("refreshes the page after an answer") proves it

### Requirement: A replaced index's report dissolves

When an ingest of a different source starts while an index is served, the served index's report SHALL dissolve
into particles and go, and a note SHALL name the index that still answers. A failed ingest SHALL bring the report
back whole, even during the dissolve; an ingest of the same source SHALL keep it; and a reader who asks for reduced
motion SHALL see it go without particles. A page opened while such an ingest runs SHALL show no served report and no
particles.

#### Scenario: A different source

- **GIVEN** a served index
- **WHEN** an ingest of a different source starts
- **THEN** the served report dissolves and goes, and a note names the served index
- **AND** `web/src/components/IngestPanel.test.tsx` ("dissolves the served report when another source is indexed")
  proves it

#### Scenario: The same source (negative)

- **WHEN** an ingest of the served index's own source starts
- **THEN** the served report stays
- **AND** `web/src/components/IngestPanel.test.tsx` ("keeps the served report while its own source is indexed")
  proves it

#### Scenario: The new ingest fails

- **WHEN** the ingest of the different source fails
- **THEN** the served report comes back, not faded, even when the failure arrives during the dissolve, and the
  particles go in the same commit that brings it back
- **AND** `web/src/components/IngestPanel.test.tsx` ("brings the served report back when the new ingest fails" and
  "brings the report back whole when the ingest fails mid-dissolve") proves the report comes back, and
  `web/src/components/Dissolve.test.tsx` ("drops its particles in the same commit that brings its children back")
  proves the particles go in that commit

#### Scenario: Reduced motion

- **GIVEN** a reader who asks for reduced motion
- **WHEN** an ingest of a different source starts
- **THEN** the served report goes at once, with no particles
- **AND** `web/src/components/IngestPanel.test.tsx` ("removes the served report at once for reduced motion")
  proves it

#### Scenario: A page opened during the ingest (negative)

- **GIVEN** an ingest of a different source already running
- **WHEN** the page opens
- **THEN** the served report does not show, and no particles fly
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows no served report when the page opens during a
  replacement") proves it

### Requirement: The ingest form offers the operator's example

When the operator has set an example source, the Repository form SHALL show it as a button under the box. Pressing
the button SHALL put the example in the box and SHALL NOT start an ingest. The form SHALL show no such button when
no example is set, when the example cannot be read, or while the box already holds it. The web app SHALL serve the
example from `GET /api/example`, read from `WEB_EXAMPLE_SOURCE` on each request, behind the guard its other routes
use.

#### Scenario: The example fills the box

- **GIVEN** a deployment whose operator set an example source
- **WHEN** a visitor presses the example button
- **THEN** the box holds the example, the button goes, and no ingest starts until Index is pressed
- **AND** `web/src/components/IngestPanel.test.tsx` ("fills the box with the operator's example, and indexes only
  on Index") proves it

#### Scenario: No example (negative)

- **WHEN** no example is set, or the example cannot be read
- **THEN** the form shows no example button, and works as before
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows no example when none is set or it cannot be read")
  proves it

#### Scenario: The route reads the setting on each request

- **WHEN** `GET /api/example` is asked
- **THEN** it answers the trimmed `WEB_EXAMPLE_SOURCE`, or null when the setting is unset or blank, marked `no-store`
- **AND** `web/src/app/api/example/route.test.ts` ("answers the setting, trimmed, or null") proves it

#### Scenario: A foreign host (negative)

- **WHEN** `GET /api/example` arrives with a `Host` the web app does not serve
- **THEN** it is refused with 403, as the other routes refuse it
- **AND** `web/src/app/api/example/route.test.ts` ("refuses a host it does not serve") proves it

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

### Requirement: Answers paused by the account are announced

While the latest finished answer ended with the error code `spend_limit` or `billing`, the chat SHALL show a
banner above the conversation that says answers are paused, and why, and SHALL keep it while the next question
runs. Any other ending SHALL show no such banner.

#### Scenario: The spend limit or a billing problem

- **GIVEN** an answer whose stream ends with `error` coded `spend_limit`, or one coded `billing`
- **WHEN** it ends, and the reader asks again
- **THEN** a banner says answers are paused by the account's spend limit, or by its billing; it stays while the
  next answer runs, and a later answer that succeeds removes it
- **AND** `web/src/components/Chat.test.tsx` ("announces answers paused by the account" and "keeps the account
  banner up while the next answer runs") proves it

#### Scenario: Other failures (negative)

- **GIVEN** an answer that ends with `error` coded `upstream`
- **WHEN** it ends
- **THEN** no banner about the account shows
- **AND** `web/src/components/Chat.test.tsx` ("announces nothing about the account for other failures") proves
  it

### Requirement: The home page names its author and links to contact, source and licence

The home page SHALL end with a footer, outside `<main>`, that names the author, Arun Kumar Jayakodi, as a link to
https://akj.is-a.dev, and links to Contact (https://akj.is-a.dev/#contact), the author's GitHub
(https://github.com/jakthegr8), the source repository (https://github.com/jakthegr8/repolens) and its MIT licence,
followed by "© 2026 Arun Kumar Jayakodi". Each of these links SHALL open in a new tab with
`rel="noopener noreferrer"`. The page SHALL hold no mail address.

#### Scenario: The footer names the author, with contact, source and licence

- **WHEN** the home page is rendered
- **THEN** it ends with a footer after `<main>` that holds the five links, each opening in a new tab with
  `rel="noopener noreferrer"`, and the copyright line
- **AND** `web/src/app/page.test.tsx` ("names its author, with contact, source and licence links") proves it

#### Scenario: No mail address on the page (negative)

- **WHEN** the home page is rendered
- **THEN** its HTML holds no `mailto:` link and no mail address; the contact is the author's own site
- **AND** `web/src/app/page.test.tsx` ("names its author, with contact, source and licence links") proves it

### Requirement: The header stays at the top while the page scrolls

On screens at least 1024 px wide, the home page's header SHALL stick to the top of the window while the page scrolls,
above the page's content and below the browser's top layer. On a narrower screen it SHALL scroll with the page. On
wide screens the Sources panel SHALL stick below the header. Where the header sticks, the page SHALL leave room under
it when the browser scrolls to a focused control or an in-page link.

#### Scenario: The header sticks

- **WHEN** the home page is rendered
- **THEN** its header is positioned sticky at the top from 1024 px wide, with a stacking order above the page's
  content, and is not sticky below that width
- **AND** `web/src/app/page.test.tsx` ("keeps the header at the top while the page scrolls") proves it

#### Scenario: Focus is not hidden under the header (negative)

- **WHEN** the browser scrolls to a focused control or an in-page link, on a screen where the header sticks
- **THEN** it stops clear of the header, because the root element sets a top scroll padding larger than the header
- **AND** `web/src/app/layout.test.tsx` ("leaves room under the sticky header") proves it

#### Scenario: The Sources panel sticks below the header

- **WHEN** the Sources panel shows on a wide screen
- **THEN** its sticky offset places it below the header, not under it
- **AND** `web/src/components/Sources.test.tsx` ("sticks below the page's header on wide screens") proves it
