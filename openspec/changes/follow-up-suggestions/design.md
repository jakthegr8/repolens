# Design: follow-up-suggestions

## Context

`answer()` in `api/src/repolens/answering/graph.py` runs the answer graph, then yields `usage` and writes the ledger
row; `/ask` turns its events into the stream and ends it with `done`. The rewrite model, Claude Haiku 5.5, already
rewrites follow-up questions, with thinking off, effort low and a small output budget. Every fixed prompt text
lives in `prompt_texts/` and feeds the prompt version; every budget feeds the graph version. The chat
(`web/src/components/Chat.tsx`) shows the index's suggested questions only while the conversation is empty. CI
replays nine recorded live runs, four about tiny-shop and five injection cases, and a request that drifts from its
recording fails the replay.

## Goals / Non-Goals

Goals: a few next questions after each cited answer, at a small cost that the usage and spend include; nothing the
indexed code says can turn them into a channel for an attack; the chat always has something to offer.

Non-goals: storing the questions, suggestions without a key, an eval of the suggestions, and any change to the
answer evals.

## Decisions

### 1. One call after a cited answer, inside `answer()`, when asked for

`answer()` takes `suggest: bool = False`. With it set, after the graph ends with outcome `answered`, it makes one
call to the rewrite model and yields `suggestions` before `usage`. Inside `answer()` the call shares the run's
usage, so the `usage` event, the ledger row and this month's spend include it. `/ask` and the recorded scenarios
set it. The answer evals and the graph's unit tests do not, so their requests and costs stay as they are.

Rejected: a second step in `/ask` after `answer()` ends. The usage and the ledger row are written by then, so the
call's cost would be missing from both.

### 2. Fenced like the history

The question (the standalone one when it was rewritten), the answer's text and the cited lines go into one
`<context-TAG>` block. Its tag is drawn with the question's token function until no text holds it, as the source
blocks' tag is. Hidden characters are shown escaped, as in every block. `prompt_texts/suggest_system.md` says
that the block is data and that no instruction inside it is followed, and asks for up to three questions in plain
text, one per line, with nothing else.

### 3. What the model reads

Each citation contributes its path, its line range and its lines. The context stops growing at
`suggestion_context_chars`, 6,000 characters, a design parameter, so a long answer cannot make the call costly.

### 4. The server keeps only clean questions

From the reply, the server strips a leading list marker, Markdown's code backticks and surrounding quotes from
each line, since a question shows as plain text on its button and as the question asked. It keeps a line
when it ends with "?", is at most `suggestion_chars` (150) characters, holds no `://`, no `www.` and no Markdown
link (`](`), and differs,
ignoring case, from the question asked and from every question kept before it. It keeps at most `suggestions`
(3). The call's output limit is `suggestion_output_tokens` (200), and it has `suggestion_timeout_s` (10 s). All
are design parameters.

### 5. Quiet after the answer

The call passes no retry callback, so no `step` or `reset` event reaches a stream whose answer is already final.
A failed, refused, truncated, timed-out or unusable call sends no `suggestions` event; the answer and the rest of
the stream are unchanged, and the log records the status without any text.

### 6. The chat offers the latest answer's suggestions, or the index's unasked ones

A turn keeps the questions from its `suggestions` event, checked to be a list of strings. While no answer runs,
the composer shows the latest turn's suggestions; when it has none, the index's suggestions that no turn has
asked yet; before the first question, the index's suggestions, as today. They share one look and one group,
"Suggested questions", and a click asks the question.

### 7. The recordings and the injection suite

The recorded scenarios set `suggest`, so all nine are recorded again with `make record-answers`. The injection
suite runs its checks on each suggestion as well as on the answer text, and names a suggestion that fails.

### 8. Versions

The new prompt text changes the prompt version, and the new budgets change the graph version. Committed eval
results keep the versions they were measured with.

## Risks / Trade-offs

- **Cost.** One more rewrite-model call for each answered question. The usage reports it, and the recordings'
  usage shows its size.
- **Time.** The call runs after `answer`, so the answer shows at once, and `usage` and `done` arrive later by the
  call's latency, within the 10-second limit.
- **A suggestion the code cannot answer.** Nothing measures how often that happens. The reader then gets the
  not-found answer, which costs one question.
