# Proposal: answer-similarity

## Why

"Why this answer" shows each retrieved chunk's dense rank, full-text rank and fused score. None of those says how
close a chunk is to the question. A rank says only that one chunk came before another, and the fused score mixes
two rankings into one number. The search does compute each chunk's cosine similarity to the question, then drops
it during fusion. A reader cannot tell a close match from the best of a poor set, nor see that a chunk found only
by full-text search may sit far from the question in meaning.

## What Changes

- **Search keeps each hit's similarity.** In dense and hybrid modes, each hit carries its cosine similarity to the
  query, as the index's embedding model scores it. A hit that only full-text search found gets its similarity
  from one more query, for those chunks only. Full-text mode embeds nothing, so its hits carry none.
- **The ledger keeps it.** Each retrieved chunk in an answer's record carries the similarity its search gave it.
- **The drawer shows it.** The chunks table gains a "Similarity" column, and below the table a scale from 0 to 1
  places each chunk by its similarity, with the question at 1. A record written before this change shows "not
  recorded".

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `retrieval` gains one requirement, "A hit carries its similarity to the query".
- `answering` gains one requirement, "The ledger keeps each retrieved chunk's similarity".
- `web-ui` gains one requirement, "The drawer shows how close each chunk is to the question".
- None of their own requirements is rewritten.

## Out of Scope

- A map of the embedding space, such as a projection of every chunk into two dimensions. A projection distorts
  distances, and a reader would take its picture for evidence.
- Similarity for the chunks that `search_code` finds during an answer. The ledger keeps the first search's hits
  only, as before.
- Any change to what the model sees. The search tool passes chunk text to the model, never scores.
- Back-filling records written before this change.

## Assumptions Taken as Defaults

- Cosine similarity of normalised embeddings lies between 0 and 1 for real text. The scale shows a negative value
  at 0, and the column prints it as it is.
- One more query for at most `k` chunks costs little next to the two searches it follows.

## Impact

- Code: `api/src/repolens/retrieval/search.py`, `_retrieved` in `api/src/repolens/answering/graph.py`,
  `web/src/components/WhyThisAnswer.tsx`, and their tests.
- `POST /search` and `repolens search` gain one field per hit. `GET /answers/{id}` gains one field per retrieved
  chunk, in rows written from now on. No migration: the ledger keeps `retrieved` as JSON.
- Dependencies: none new.
- API spend: none. The model's requests do not change, so no recording is made again.
- CI minutes: no new job.
