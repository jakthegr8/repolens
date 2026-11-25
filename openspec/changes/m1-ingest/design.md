# Design: m1-ingest

## Context

`m0-foundation` gives an API with a database pool, JSON logs, tracing, a golden set over the tiny-shop fixture
and a compose stack. See proposal.md (Why). Retrieval quality must be measurable without any API key, because
CI and a fresh clone have none.

## Goals / Non-Goals

**Goals:**

- A cited chunk always points at real, exact lines. This is what the coverage invariant guarantees.
- Every decision in the pipeline is visible in its output: skip reasons, chunk metadata, versions.
- Retrieval is measured keyless on every CI run.

**Non-Goals:**

- Fusion, reranking, hosted embeddings.
- Throughput tuning beyond one mid-size repository.

## Decisions

### 1. Fetch with the git CLI: shallow, no tags, no submodules, capped

The command is `git clone --depth 1 --single-branch --no-tags`. It runs with `GIT_TERMINAL_PROMPT=0`, and
with `-c protocol.allow=never -c protocol.https.allow=always` so a redirect cannot switch protocol. The clone
has a 120 s timeout, and its size on disk is checked against the cap afterwards. The URL is validated by one
anchored pattern before any network call. A local source must resolve under `/sources`.

- Rejected: the GitHub tarball API. It needs another call for the commit SHA, and it is rate-limited without a
  token.
- Rejected: GitPython or dulwich. Both are another dependency, wrapping the same git.

### 2. Walk without following links; decide skips by name before opening

The walk uses `os.walk(followlinks=False)`, and symlinked files are skipped. Skips decided by name come first:
vendored and build folders, lockfiles, environment files. Then size. Binary detection (a NUL byte in the
first 8 KB) and the UTF-8 check open the file only after those pass. `.env.example`, `.env.sample` and
`.env.template` are indexed because they document configuration, and they still pass the secret scan.

- Rejected: honouring the indexed repo's `.gitignore`. It is rarely needed for committed files, and it adds a
  parser.

### 3. Secret scan: a short rule set of high-signal token formats

The rules are private-key headers, AWS access key ids, GitHub, Slack, Stripe and Google API tokens, and a
generic `key|secret|token|password = "<16+ chars>"` rule gated on entropy. A hit skips the whole file and logs
only the path and the rule.

- Rejected: running gitleaks inside the API. That puts a second binary in the image and in CI, and a
  subprocess on every ingest. The README names it as the production upgrade.

### 4. An own chunker over tree-sitter, cAST-style

The size metric is non-whitespace characters, with a budget of 1,500. The algorithm:

1. Take the definitions at each level: functions, classes, decorated definitions, exported declarations,
   interfaces and type aliases. Code between definitions forms its own units.
2. A unit within budget is a candidate chunk. An oversized class recurses into its body, with the class as
   parent. An oversized function splits at statement boundaries into contiguous parts.
3. Adjacent candidates with the same parent merge while they fit the budget.
4. Gaps (blank lines, comments, decorators) attach to the next unit.

The coverage invariant is checked by tests on real files.

- Rejected: tree-sitter-language-pack's own `process(...).chunks`. On `app/orders.py` (2026-11-26) one chunk
  merged `Order.summary` with `OrderRepository.__init__` and `get` under the parent `Order`. That would cite
  the wrong class. The pack stays for grammars and import extraction.
- Rejected: character splitters with language separators. They cut through definitions.
- Rejected: astchunk. It is an extra dependency for about 150 lines that must be explainable line by line.

### 5. Context header, embedded and searched with the text

The header has the following form, and it is cheap contextual retrieval: it puts the "where" into every
chunk's vector and its full-text entry.

```
path: app/auth.py
symbol: verify_token (function)
parent: -
imports: hashlib, hmac, os, time, fastapi
```

- Rejected: model-written chunk summaries. They cost money and need a key, and they are a later experiment
  for the evals to judge.

### 6. Embeddings through fastembed, local by default

Behind the seam are an `Embedder` protocol (`model_id`, `dim`, `embed_documents`, `embed_query`) and a
deterministic fake for unit tests. Two candidates run on tiny-shop's golden cases: `BAAI/bge-small-en-v1.5`
(384 dims, 67 MB) and `jinaai/jina-embeddings-v2-base-code` (768 dims, 640 MB). The choice weighs hit@5
against image size and ingest time. ADR-0005 records the numbers. The fixture is small, so the result is
re-checked on the demo repository later.

- Rejected: sentence-transformers. It brings PyTorch, about 2 GB of image, for the same models.

### 7. Postgres layout: exact vector search, full-text search on split identifiers

```
repos(id, source, commit_or_content_hash, status, phase, error, embedder, dim, chunker_version,
      counts, created_at, finished_at)
files(id, repo_id, path, language, content, line_count, sha256)
skipped_files(repo_id, path, reason)
chunks(id, repo_id, file_id, start_line, end_line, symbol, kind, parent, part, header, text,
       search tsvector, embedding vector)
```

- `embedding` has no fixed dimension, so models can be swapped. Search uses exact `<=>` cosine distance. At
  demo scale (thousands of chunks) a scan takes milliseconds and recall is exactly 1.0. The trigger for an HNSW
  expression index is about 100k chunks or p95 search time above 50 ms.
- `search` is `to_tsvector('english', header || ' ' || split_identifiers(text))`, with a GIN index.
- Files keep their full content, so citations and the agent's file tool read from the index and never from
  disk.

Rejected:
- A fixed `vector(N)` column: it ties the schema to one model.
- HNSW now: it makes recall a tuning knob before scale needs it.
- A second store for full-text search: one database is the point of ADR-0003.

### 8. Ordered SQL migrations, run before the API serves

Files `api/src/repolens/migrations/NNNN_name.sql` run in order, each in a transaction, under a Postgres
advisory lock. Each applied file is recorded in `schema_migrations`. The image entrypoint runs them before
uvicorn, and the test fixtures run them on the test database.

- Rejected: Alembic. Its autogenerate needs SQLAlchemy models we do not have.
- Rejected: `CREATE IF NOT EXISTS` at startup. It keeps no history, and changes cannot be ordered.

### 9. Background ingest inside the API process

`POST /repos` creates the `repos` row with status `indexing` and starts an asyncio task. CPU-bound steps
(parsing, embedding) run in a worker thread. A partial unique index allows only one row in `indexing`, so a
second request gets 409 from the database itself. On success, one transaction deletes the previous index and
marks the new one `ready`. On failure the row is marked `failed`, with its reason.

- Rejected: a job queue (arq, Celery). That is extra infrastructure for one user and one repository. The
  production write-up names Azure Service Bus or SQS.

### 10. The image carries everything ingest needs

The API image installs git. At build time it downloads the chosen model into a fixed cache folder and
prefetches the Python, TypeScript, TSX and JavaScript grammars. At run time it sets the fastembed and
language-pack cache paths to those folders. CI caches both folders between runs.

## Risks / Trade-offs

- [The fixture is small and hand-written, so hit@5 there flatters retrieval] → It is a regression gate only.
  Reported numbers come from the demo repository and RepoLens itself, later.
- [The secret rules miss formats outside the list] → A missed secret is still never logged in full, and the
  README states the gap and names gitleaks as the upgrade.
- [A cold model download makes the first CI run slow] → Model and grammar caches in CI.
- [An in-process background task dies with the process] → On startup, a row left in `indexing` is marked
  `failed`, with reason "interrupted".
