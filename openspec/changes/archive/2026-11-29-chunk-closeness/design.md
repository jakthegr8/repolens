# Design: chunk-closeness

## Context

Each ledger row keeps the chunks its first search returned: their path, lines, ranks, score and similarity, and
the index's id. The similarity is the cosine between the chunk's embedding and the embedded query, which is the
rewritten question when there is one, and otherwise the question. The index keeps each chunk's text until the
next ingest replaces it. The drawer draws every similarity on a scale from 0 to 1.

## Goals / Non-Goals

**Goals:**
- Spread an answer's chunks across the strip, however close their similarities.
- Show a chunk's lines, and which of them are closest to the question, without leaving the drawer.

**Non-Goals:**
- Explaining the embedding model. A line's similarity is a measurement, not a reason.
- A view of chunks the answer did not retrieve.

## Decisions

### 1. Lines are compared with the text the search embedded

The endpoint embeds `rewritten or question`, cut to 1,000 characters as the first search cuts it, with the
model's query instruction. A line's similarity is then on the same footing as its chunk's in the table.

- Rejected: the question alone. A follow-up's search embedded its rewrite, so the numbers would not match.

### 2. Each line is embedded on its own

Each line is embedded as a document, without the chunk's header. A blank line, and a line longer than the model's
input, gets no similarity, as the index gives such a line a marker instead.

- Rejected: windows of a few lines. They are smoother, but no longer one number per line.
- Rejected: the header with each line. Every line would carry the file path's share of the similarity.

### 3. The chunk is found in the index the row names

The endpoint looks the chunk up by the row's index id, path and lines, in the ready index only. When that index
is no longer the ready one, it answers 410: a later ingest replaced it, and its chunks with it.

- Rejected: chunk ids in the ledger. Older rows would lack them, and the chunk is gone after a re-ingest either
  way.

### 4. One request returns the lines and their similarities

About forty lines are embedded in one batch, so the drawer waits once.

- Rejected: a second request for the shading. Two round trips and two ways to fail, for one small batch.

### 5. The strip spans the answer's own range

Its ends are the nearest ticks around the lowest and highest similarity, at a step of 0.01, 0.02, 0.05, 0.1 or
0.2, the smallest that needs at most 8 intervals. Each chunk has its own row, closest first, so no dots overlap.
The caption says the strip is zoomed.

- Rejected: 0 to 1, the scale this replaces.
- Rejected: dots stacked on shared rows. With one row per chunk, each row can carry its label.

### 6. A line's shading is relative to its chunk

The panel shades each line from the chunk's least to its most similar line, and prints each similarity, so the
shading orders the lines and the number gives the size.

- Rejected: shading on the strip's range. A line embedded alone scores lower than its chunk, so most lines would
  be pale.

### 7. Shared words are a reading aid

The panel marks the words of the compared text, of three letters or more and not in a short list of question
words, wherever a word of the line matches one, ignoring case and a final "s". Words inside identifiers count,
split at underscores and case changes.

- Rejected: Postgres's own highlighting. Its stemmed lexemes do not map back to places in code reliably.

### 8. Hidden characters are shown

Lines are returned with hidden and control characters written as `<U+XXXX>`, as the guardrails show them.

## Risks / Trade-offs

- [voyage-code-4 indexes] → Opening a chunk sends its lines to Voyage and spends tokens, and an account without a
  payment method allows 3 requests a minute. The drawer shows the API's error when one is refused.
- [A short line embeds poorly] → Lines such as `return user` score low on their own. The number is shown, and the
  caption says each line is embedded alone.
