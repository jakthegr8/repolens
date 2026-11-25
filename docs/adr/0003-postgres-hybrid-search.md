# ADR-0003: One Postgres for vectors and full-text search, fused with RRF

Status: accepted, 2026-11-26

## Context

Questions about code mix two kinds of query.
- **Concepts:** "where is auth enforced?". These need semantic (dense) search.
- **Identifiers:** `verify_token`, `ApiClient`. These need exact lexical matching.

Neither method alone serves both. At this scale, one repository holds thousands of chunks, not millions.

## Decision

Postgres 17 with pgvector holds everything: files, chunks, vectors and full-text search vectors.
- **Dense:** exact cosine distance (`<=>`) on an unindexed `vector` column with no fixed dimension, so
  embedding models can be swapped.
- **Full-text:** `to_tsvector('english', …)` over each chunk's header and its text, with identifiers split into
  words (`verifyToken` becomes "verify token"). Queries match *any* of the question's words (OR), ranked by
  `ts_rank_cd`.
- **Hybrid:** reciprocal rank fusion of the top 50 from each list (k = 60,
  [Cormack et al., 2009](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)), with ties broken by
  chunk id. Dense-only and full-text-only stay selectable for the ablation.

## Options considered

- **A dedicated vector database** (Qdrant, Weaviate). Rejected: a second store to run and keep in sync, and no
  SQL joins with chunk metadata.
- **An HNSW index now.** Rejected: at a few thousand vectors an exact scan takes milliseconds and has perfect
  recall. An approximate index would make recall a tuning knob before scale needs one.
- **AND-semantics queries** (`plainto_tsquery`, `websearch_to_tsquery`). Rejected: measured on 2026-11-26,
  "How are the passwords hashed before storing them?" does not match a chunk about hashing passwords, because
  "store" is missing from it.
- **True BM25** (a Postgres extension or a search engine). Rejected for now: another extension and image.
  Postgres ranking is not BM25, and the README says so.
- **Learned fusion weights.** Rejected: there is no training data, and RRF needs no tuning.

## Consequences

- One container and one backup, and search, metadata and citations can share a single query.
- Full-text ranking is weaker than BM25 on long documents. Chunks are short, which narrows the gap.

## Would change if

- About 100,000 chunks, or p95 search time above 50 ms. Then add an HNSW expression index per embedding model.
- Multi-tenant or very large corpora. Then move to Azure AI Search, which offers hybrid retrieval with a
  semantic reranker.
