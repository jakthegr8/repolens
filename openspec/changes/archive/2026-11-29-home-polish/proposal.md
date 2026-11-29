# Proposal: home-polish

## Why

The maintainer asked for three changes to the home page after using the demo:
- **Suggested questions.** The question box always shows "How are passwords hashed?", which fits one repository
  and no other. They asked for a few meaningful suggestions that ask their question when clicked.
- **This month's spend.** They want the Anthropic spend and its limit next to "Claude answers on".
- **A dissolve.** When a different repository is indexed, the old report should vanish with a particle effect.

## What Changes

- **An index suggests questions from its own files.** At the end of an ingest, rules over the indexed paths choose
  up to four questions: an overview first, then, for example, authentication, API endpoints, data, tests and
  deployment when the code has them. They are stored with the index, and the report returns them. No model is
  called, so they cost nothing and work without a key.
- **The composer offers them** as buttons until the first question of a conversation. A click asks that question.
  The placeholder becomes "Ask about this repository".
- **The API reports this month's spend:** `GET /spend` sums the cost of this calendar month's answers from the
  answer ledger, and returns the limit the operator set in `REPOLENS_SPEND_LIMIT_USD`, if any.
- **The header shows it** beside "Claude answers on", as "$0.42 of $20 this month", and updates after each answer.
- **A replaced index's report dissolves:** when an ingest of a different source starts, the served index's report
  breaks into particles and fades. A note names the index that still answers until the new one is ready. If the
  new ingest fails, the old report comes back. Readers who ask for less motion see it go without particles.

## Capabilities

### Modified Capabilities

- `ingest`: an index suggests questions from its own files.
- `service-health`: the API reports this month's spend.
- `web-ui`: the composer offers the suggestions, the header shows the spend, and a replaced index's report
  dissolves.

## Out of Scope

- **Suggestions written by a model.** A model could write sharper questions, at a cost per index and only with a
  key.
- **Reading Anthropic's own figures.** The console's limit and billed spend need an Admin API key. RepoLens shows
  its own estimate, at list prices, against the limit the operator copies into its settings.
- **Enforcing the limit.** Anthropic enforces its own limit, and RepoLens already reports that refusal.

## Impact

- **Dependencies:** none.
- **Spend:** none. Nothing here calls a model.
- **Existing indexes** have no suggestions until they are indexed again.
