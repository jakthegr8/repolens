# Design: spend-alerts

## Context

`repolens.llm` judges every failed call: 401 and 403 are `auth`, a 429 whose error code is
`enforced_spend_limit_reached` is `spend_limit`, and anything else that is not retried is `upstream`. The answer
graph turns the failure into an `error` event whose message comes from `_FAILURES`, which has messages for
`upstream` and `auth` only, so a `spend_limit` failure shows its raw code. The API's error reference lists 402
`billing_error`, "billing or payment problem", as not retryable. The header shows `GET /spend` as "$X of $Y this
month" when `REPOLENS_SPEND_LIMIT_USD` is set. The chat shows a run's error in red under its question, and a
search-only banner above the conversation.

## Goals / Non-Goals

Goals: a reader learns, in plain words, that answers are paused by the account and why; the operator sees the
limit coming in the header.

Non-goals: blocking questions in RepoLens, Anthropic's billed figures, and the demo's setting.

## Decisions

### 1. A 402 is `billing`

`_judge` maps any 402 to `billing`, with no retry, as the reference says. It goes by the status, as the other
codes do.

### 2. Plain messages for the two account failures

`_FAILURES` gains `spend_limit` ("The Anthropic account behind RepoLens has reached its monthly spend limit, so
answers are paused until the limit is raised or it resets.") and `billing` ("The Anthropic account behind
RepoLens has a billing problem, such as no credit left, so answers are paused until its owner fixes it in the
Anthropic console."). The event keeps its code, so a client can tell the cases apart.

### 3. A banner while the latest answer is paused

`AccountBanner` shows above the conversation while the latest finished turn's error code is `spend_limit` or
`billing`, with a sentence for each, and `role="status"`, so a screen reader hears it once. Following the latest
finished turn keeps it up while the reader asks again; a later answer that succeeds removes it. It uses the rose
pair the contrast check already lists for a health badge that is unavailable.

### 4. The header's spend near and over its limit

With a limit set, a spend of at least 80% of it adds "· near the limit" and the amber pair of the health badge's
degraded state; at least 100% adds "· limit reached" and the rose pair. 80% is a design parameter. The page
compares whole cents, as integers, so floating point cannot move a spend across a line (2.4 is 80% of 3), and a
limit of $0 is reached at any spend, since `REPOLENS_SPEND_LIMIT_USD` may be 0. Without a limit, the header is as
it was.

### 5. The runbook

The answer errors table gains a `billing` row: what Anthropic answered, and the fix in its console.

## Risks / Trade-offs

- **The header is RepoLens's estimate.** It can differ from Anthropic's figure, so "limit reached" can show a
  little before or after Anthropic stops answering. The banner, which follows Anthropic's own answer, is the
  signal that answers are paused.
