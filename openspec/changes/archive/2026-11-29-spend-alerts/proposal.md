# Proposal: spend-alerts

## Why

The maintainer asked what a reader sees when the Anthropic account behind RepoLens runs out: its monthly spend
limit reached, or no credit left. Today:
- At the spend limit, Anthropic answers 429 with the error code `enforced_spend_limit_reached`. RepoLens stops
  without retrying, but the answer's error shows that raw code as its message.
- With no credit or another billing problem, Anthropic answers 402 `billing_error`. RepoLens files it as an
  `upstream` failure, so the reader is told "The model's API could not be reached", which is not what happened.
- The header's "$X of $Y this month" looks the same at 10% of the limit and past it, and nothing on the page says
  that answers are paused.

## What Changes

- **A billing failure has its own code.** A 402 ends the call at once with the error code `billing`.
- **Both say why, in plain words.** An answer stopped by the spend limit or by billing says that answers are
  paused, why, and that the account's owner can fix it in the Anthropic console.
- **The chat announces it.** While the latest answer ended that way, a banner above the conversation says that
  answers are paused and why.
- **The header warns before and at the limit.** At 80% of the limit or more, the spend reads "near the limit" in
  amber; at 100% or more, "limit reached" in rose. The words carry the warning, and the colour repeats it.
- **The runbook** names the `billing` code, where to look and the fix.

## Capabilities

### Modified Capabilities

- `answering`: a 402 is a `billing` failure, and both account failures carry a plain message.
- `web-ui`: a banner announces answers paused by the account, and the header marks a spend near or over its limit.

## Out of Scope

- **Enforcing a limit in RepoLens.** Anthropic's console enforces the limit; RepoLens shows its own estimate
  against the figure the operator copies into `REPOLENS_SPEND_LIMIT_USD`, as `home-polish` decided.
- **Anthropic's billed figures.** Reading them needs an admin key.
- **The demo's own setting.** Setting `REPOLENS_SPEND_LIMIT_USD` on the demo VM is an operator step, which the
  runbook already describes.
