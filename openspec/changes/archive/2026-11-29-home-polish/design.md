# Design: home-polish

## Context

The composer's placeholder is fixed to a question about one repository. The ingest pipeline writes a `counts`
record for each index, which `/repos/current` spreads into its report. The answer ledger keeps each answer's
`usage.cost_usd`, estimated at list prices, and is append-only. While a new ingest runs, the served index keeps
answering, and its report stays on screen under the running one until the swap succeeds.

## Goals / Non-Goals

Goals: questions that fit the indexed code, one click away; a visible spend against a limit; a clear sign that a
different repository is replacing the current one.

Non-goals: model-written questions, Anthropic's billed figures, and enforcing a limit.

## Decisions

### 1. Suggestions come from rules over the indexed paths

`repolens.ingest.suggestions` holds an overview question and six rules. Each rule is a question and a pattern
over lower-cased paths: authentication, API endpoints, data, tests, deployment and configuration. An index gets the
overview, then the questions whose pattern matches any of its paths, in that order, up to four. The patterns match
whole path segments, so `author.py` is not about authentication.

Found while building (2026-11-28), in the group 1 review: `docs/api-reference.md` matched the API rule. Paths of
documentation (`.md`, `.mdx`, `.rst`, `.txt`, `.adoc`) now take no part. A client folder such as `web/src/api.ts`
still matches the API rule, which is kept: a client is about the API too.

- Rejected: questions written by Claude after each ingest. They would cost money on every index and need a key, and
  the replayed tests would need recordings for them.
- Rejected: one fixed list. It would suggest tests for a repository with none.

### 2. They are stored with the index

The pipeline computes them while it writes the index and stores them in the `counts` record, which the report
already returns. So `/repos/current` needs no query of its own, and no migration is needed. An index made before
this change has none, and the report defaults them to an empty list.

- Rejected: computing them on each request from `files`. `/repos/current` is polled during an ingest.

### 3. The composer offers them until the first question

Under the question box, the suggestions show as buttons while the conversation is empty, with no answer running.
A click asks that question, as if it had been typed and sent. The placeholder becomes "Ask about this
repository", which fits any index.

- Rejected: keeping them after the first question. They would compete with the thread for the reader's eye.

### 4. Spend comes from the ledger, and the limit from a setting

`GET /spend` returns `month_usd`, the sum of `usage.cost_usd` over the answers since the start of this calendar
month in UTC, and `limit_usd`, read from `REPOLENS_SPEND_LIMIT_USD`. A blank or missing setting gives `null`. The
figure is RepoLens's own estimate at list prices; Anthropic's console has the billed amount. The month is the
calendar month because Anthropic's spend limits are monthly.

- Rejected: the Admin API's cost report. It needs an admin key, which would give this app access to the whole
  organisation's usage.
- Rejected: adding the sum to `/health`. Compose's health check calls it every few seconds.

### 5. The header shows it, and refreshes after each answer

When answers are on, the header reads the spend with the health check and shows "$0.42 of $20 this month" beside
"Claude answers on", or "$0.42 this month" without a limit. If the spend cannot be read, nothing shows. After each
answer, the chat calls the router's `refresh()`, so the server renders the header again with the new figure. The
chat's own state stays as it is.

- Rejected: a client component that polls the API. It would need a new proxy route, and it would poll when nobody
  asks anything.

### 6. A replaced report dissolves into particles

When the report shows an ingest running for a different source than the served index, the served index's report
dissolves:
- a canvas over its box draws a few hundred particles, which drift up and fade in about 0.8 s;
- meanwhile the report itself blurs and fades;
- then the report is removed;
- a note says which index still answers until the new one is ready.

When the swap succeeds, the new index's report rises in, as before. When the new ingest fails, the old report comes
back. An ingest of the same source keeps the old report on screen, as now. Readers who ask for reduced motion see
the report go at once, without particles. Where a browser has no canvas, as in jsdom, the particles are skipped.

Found while building (2026-11-28): the particles are about 200 small elements animated with the Web Animations API,
not a canvas. A test can stand in for `Element.animate` and count them, while a canvas in jsdom draws nothing a test
can see. Where a browser has no Web Animations, the report goes at once, as it does for reduced motion. The first
build missed four things:
- a failure that arrived during the dissolve brought the report back still faded out, so the fade is now undone;
- a page opened while a different source was already being indexed played the dissolve on load, so it now shows no
  served report and no particles;
- a particle whose animation ended before its layer went snapped back to full opacity over the report, which the
  review found, so each now holds its faded end and ends before the layer goes;
- in a production build the particles faded from their first frame and were too faint to see, so each now fades in,
  stays solid for the first part of its flight, then fades.

- Rejected: snapshotting the report into the particles' colours. It needs a DOM-to-image library.
- Rejected: dissolving at the swap. The swap can come minutes after the click, when nobody is watching.

## Risks / Trade-offs

- **Rules miss repositories that name things differently.** The overview question always shows.
- **The spend is an estimate**, and it counts only this deployment's answers.
