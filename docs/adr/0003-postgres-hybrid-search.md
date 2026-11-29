# ADR-0003: One Postgres for vectors and full-text search, fused with RRF

Status: accepted, 2026-11-26

## Context

Questions about code mix two kinds of query.
- **Concepts:** "where is auth enforced?". These need semantic (dense) search.
- **Identifiers:** `verify_token`, `ApiClient`. These need exact lexical matching.

Neither method alone serves both. At this scale, one repository is expected to hold thousands of chunks, not
millions. No committed measurement records the count yet.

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
- **An HNSW index now.** Rejected: an exact scan has perfect recall, and is expected to be cheap at a few
  thousand vectors, though no committed measurement records its latency yet. An
  approximate index would make recall a tuning knob before scale needs one.
- **AND-semantics queries** (`plainto_tsquery`, `websearch_to_tsquery`). Rejected: a whole question rarely
  shares every word with the chunk that answers it. Observed on 2026-11-26 with Postgres 17 (reproduce with the
  query below): "How are the passwords hashed before storing them?" does not match a chunk about hashing
  passwords, because "store" is missing from it. The OR form does match.

  ```sql
  SELECT to_tsvector('english', 'hash password salt pbkdf2')
           @@ plainto_tsquery('english', 'How are the passwords hashed before storing them?') AS and_mode,
         to_tsvector('english', 'hash password salt pbkdf2')
           @@ replace(plainto_tsquery('english', 'How are the passwords hashed before storing them?')::text,
                      '&', '|')::tsquery AS or_mode;  -- f, t
  ```
- **True BM25** (a Postgres extension or a search engine). Rejected for now: another extension and image.
  Postgres full-text ranking is not BM25.
- **Learned fusion weights.** Rejected: there is no training data, and RRF needs no tuning.

## Consequences

- One container and one backup, and search, metadata and citations can share a single query.
- Full-text ranking is weaker than BM25 on long documents. Chunks are short, which may narrow the gap, though
  nothing measures it yet.

## Would change if

- Corpus size or search latency crosses a trigger. The starting thresholds are design parameters, not
  measurements: about 100,000 chunks, or p95 search time above 50 ms. Then add an HNSW expression index per
  embedding model.
- Multi-tenant or very large corpora. Then move to Azure AI Search, which offers hybrid retrieval with a
  semantic reranker.

## Since

- 2026-11-29: the chunk count is recorded. [chunking.md](../../evals/results/chunking.md), measured at chunker
  version 2 with the default chunking, gives 804 chunks for the demo repository and 14 for tiny-shop.
