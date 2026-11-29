# Proposal: chunk-closeness

## Why

The drawer's closeness scale runs from 0 to 1, but an answer's chunks sit within a few hundredths of each other:
0.66 to 0.70 in the answer the maintainer looked at. Their dots pile into one column, and the scale says nothing
the table does not. A chunk's similarity also says how close the whole chunk is, not which of its lines make it
close. From three mockups, the maintainer chose a zoomed strip, labelled per chunk, whose dots open the chunk's
lines, each line shaded by its own similarity to the question.

## What Changes

- **A zoomed strip.** The scale spans only this answer's similarities, with ticks, and gives each chunk its own
  row, labelled with its chunk and similarity. The question's marker at 1 goes, since 1 is off the strip.
- **A chunk's lines, on demand.** Each row is a button. It opens the chunk's lines under the strip, with the
  words they share with the question marked.
- **Each line's closeness.** `GET /answers/{id}/chunks/{position}` returns the lines of a retrieved chunk from
  the index, each with its own cosine similarity to the text the answer's first search embedded: the rewritten
  question, or else the question. The API embeds the lines when asked, with the index's model.
- When the index the answer used has been replaced, the endpoint answers 410, and the drawer says the lines are no
  longer in the index.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: "The drawer shows how close each chunk is to the question" is rewritten for the zoomed strip, and one
  requirement is added: "The drawer opens a chunk's lines with each line's closeness".
- `answering`: one requirement is added: "The API serves a retrieved chunk's lines with their closeness".

## Out of Scope

- Any other measure of why a line is close, such as attributions over the model's tokens.
- Keeping lines or their similarities in the ledger. They are computed when asked, from the index.
- Lines of an answer whose index was replaced. They went with it.

## Impact

- Code: a new `api/src/repolens/answering/closeness.py`, `api/src/repolens/main.py`, a new web route
  `web/src/app/api/answers/[id]/chunks/[position]/route.ts`, `web/src/components/WhyThisAnswer.tsx`, and their
  tests.
- Dependencies: none new.
- API spend: none with a local model. With voyage-code-4, each opened chunk sends its lines to Voyage, which
  counts their tokens.
- Data: the lines shown are repository content the index already holds. Nothing new is stored.
