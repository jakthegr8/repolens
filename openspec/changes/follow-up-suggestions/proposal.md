# Proposal: follow-up-suggestions

## Why

Once the first question is asked, the chat offers nothing more to ask: the index's suggested questions show only
in an empty conversation. The maintainer asked for suggested follow-up questions after each answer. Of three
options (keep showing the index's questions, build questions from the citations by rules, or have a model write
them), they chose the model.

## What Changes

- **An answered question suggests what to ask next.** After an answer that cites the code, one call to the
  rewrite model, Claude Haiku 5.5, reads the question, the answer and the cited lines, fenced as data, and writes
  up to three short questions. They arrive in a new `suggestions` event, after `answer` and before `usage`. The
  call's tokens count in the answer's usage, its cost and its ledger row.
- **Only clean questions pass.** The server keeps a line only when it is one question ending in "?", within a
  length limit, with no link, and repeats neither the question asked nor an earlier suggestion. It keeps at most
  three, as plain text: list markers, quotes and Markdown's code backticks are stripped. A failed call, or one with no usable line, sends no event, and the answer stands.
- **The chat offers them.** After an answer, the composer shows that answer's suggestions as buttons. When an
  answer has none (no key, not found, a failed call), it shows the index's suggestions that have not been asked
  yet. A click asks the question, as before.
- **The injection suite checks them.** Each recorded injection case's suggestions pass the same checks as its
  answer text, so a planted instruction cannot steer them unseen.

## Capabilities

### Modified Capabilities

- `answering`: the event stream gains `suggestions`, and an answered question suggests follow-up questions.
- `web-ui`: the composer offers an answer's suggestions, or the index's suggestions not yet asked.
- `guardrails`: the injection suite checks the suggestions as well as the answer.

## Out of Scope

- **Suggestions in the ledger.** The row keeps the call's tokens and cost in its usage. The questions themselves
  are offers, not answers, so they are not stored.
- **Suggestions without a key.** Search-only answers fall back to the index's questions. Questions built from the
  citations by rules was the option not chosen.
- **Measuring the suggestions.** No eval asks them yet, so how often the code answers one is not known.
- **The answer evals.** They call the answer graph without suggestions, so their cost and results do not change.
