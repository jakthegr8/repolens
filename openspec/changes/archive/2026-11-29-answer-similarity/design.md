# Design: answer-similarity

## Context

`search()` runs a dense list and a full-text list, each up to `CANDIDATES` deep, and in hybrid mode fuses them
by rank. The dense query already computes `1 - (embedding <=> query)` for its rows, the cosine similarity, and
keeps it as the hit's score in dense mode. Fusion replaces that score with the RRF sum, so the number is gone
before the hit reaches the answer loop, the ledger or the drawer.

## Goals / Non-Goals

**Goals:**
- Each hit in dense and hybrid modes says how close it is to the query, on the embedding model's own scale.
- An answer's record keeps that number, and the drawer shows it without distorting it.

**Non-Goals:**
- A two-dimensional map of the index.
- Changing ranking, fusion or what the model is sent.

## Decisions

### 1. The similarity is the dense query's own number

`search()` embeds the query once and passes the vector to the dense query. Each dense row's similarity is kept
by chunk id. After fusion, a hit whose chunk the dense list did not include gets its similarity from one query
over those chunk ids only. In full-text mode nothing is embedded, and each hit's similarity is null.

- Rejected: fetching the chunks' vectors and computing cosine in Python. It moves each chunk's whole vector to
  do what Postgres does with the operator the dense query already uses.
- Rejected: embedding the query in full-text mode too. That mode exists to search without the model.
- Rejected: leaving the dense rank as the only signal. A rank cannot tell a close match from the best of a poor
  set.

### 2. The ledger adds a key, not a column

`_retrieved` adds `similarity` to each retrieved entry. The ledger already stores `retrieved` as JSON, so no
migration is needed, and rows written before keep their shape.

- Rejected: a migration with a column per chunk. `retrieved` is a list, and the ledger is append-only.

### 3. The drawer shows the number and a straight scale

The chunks table gains a "Similarity" column, to three decimals. Below the table, a scale runs from 0 at the
left to 1 at the right, where the question sits. Each chunk is a dot labelled with its rank, placed by its
similarity alone; dots that would overlap go on another row. The table is what a screen reader reads; the scale
is hidden from it, since it repeats the column.

- Rejected: a projection of the chunks into two dimensions. It distorts distances, and with eight points it says
  almost nothing.
- Rejected: a second bar per row beside the score bar. Two bars in one row, on different scales, invite a
  comparison that means nothing.
- Rejected: a scale zoomed to the values shown. It would stretch small differences into large ones.

## Risks / Trade-offs

- [Cosine similarity is not comparable across embedding models] → The drawer names no threshold, and the scale
  is the same for every model. An index built with another model gives other numbers.
- [Most real similarities sit between 0.5 and 0.9, so the dots crowd the right half] → Overlapping dots go on
  another row, and the column gives the exact numbers.
- [The extra query adds a round trip] → It runs only when a fused hit is missing from the dense list, and reads
  at most `k` rows by id.
- [Records written before this change have no similarity] → The column and the scale say "not recorded" for them.
