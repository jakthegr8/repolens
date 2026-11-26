# Design: m1-ingest

## Context

`m0-foundation` gives an API with a database pool, JSON logs, tracing, a golden set over the tiny-shop fixture
and a compose stack. See proposal.md (Why). Retrieval quality must be measurable with no API key, because CI and
a fresh clone have none. It must also be measured on real code, not only on a hand-written fixture.

## Goals / Non-Goals

**Goals:**

- A cited chunk always points at real, exact lines. This is what the coverage invariant guarantees.
- Repository content is handled as untrusted from the moment it is read, by RepoLens and by its tools.
- Every retrieval number in the docs comes from a committed results file.

**Non-Goals:**

- Hosted embeddings and reranking.
- Throughput tuning beyond one mid-size repository.

## Settings

| Variable | Default | Used by |
|---|---|---|
| `REPOLENS_SOURCES_ROOT` | `/sources` | the only local root accepted (tests point it at a temporary folder) |
| `REPOLENS_EMBEDDER` | the model chosen in task 8.4 | embedder seam; must match the index |
| `REPOLENS_MAX_FILE_BYTES` | 1,048,576 | walker size cap |
| `REPOLENS_MAX_FILES` | 20,000 | file-count cap |
| `REPOLENS_CLONE_TIMEOUT_S` | 120 | clone time cap |
| `REPOLENS_CLONE_MAX_BYTES` | 524,288,000 | clone size cap, enforced while downloading |
| `REPOLENS_GITLEAKS_BIN` | `gitleaks` | scanner binary |

`REPOLENS_SOURCES` is the compose-level host folder that gets mounted at `/sources`. It is not an API setting.

## Decisions

### 1. Fetch with the git CLI: shallow, no tags, no submodules, capped while downloading

The command is `git clone --depth 1 --single-branch --no-tags`. It runs with `GIT_TERMINAL_PROMPT=0`, and with
`-c protocol.allow=never -c protocol.https.allow=always`.

Two caps apply while the clone runs:
- **Time:** the process is killed after 120 s.
- **Size:** a watcher measures the checkout every half second, and kills the process once it passes the cap.
  git has no size limit of its own, and a check after the clone would bound nothing.

The URL is validated by one anchored pattern before any network call. For GitHub sources, the owner,
repository and commit SHA are stored, so any citation can become a permalink at that exact commit.

- Rejected: the GitHub tarball API. It needs another call for the SHA, and it is rate-limited without a token.
- Rejected: GitPython or dulwich. Another dependency, wrapping the same git.

### 2. Walk without following links; decide skips by name before opening

The walk uses `os.walk(followlinks=False)`, and symlinked files are skipped. Skips decided by name come first:
vendored and build folders, lockfiles, environment files. Size comes next. Only then are files opened, for
binary detection (a NUL byte in the first 8 KB), the UTF-8 check and the empty check. `.env.example`,
`.env.sample` and `.env.template` are indexed, because they document configuration.

If the kept files exceed `REPOLENS_MAX_FILES`, the ingest fails rather than indexing a subset.

### 3. Secrets: gitleaks with RepoLens's own rules, failing closed

The scan runs once per ingest:

```
gitleaks dir <tree> --config <repolens rules> --ignore-gitleaks-allow --gitleaks-ignore-path <repolens empty ignore file>
    --report-format json --report-path - --redact --no-banner --exit-code 0
```

Files with findings are skipped with the rule id, and the finding text is never read back.

The three pinning flags matter. Measured on 2026-11-26: with a repository-supplied `.gitleaks.toml` that
allow-lists every path, a default scan reported **nothing**. With RepoLens's own config and
`--ignore-gitleaks-allow`, both planted tokens were found, including the one carrying an inline allow comment.
A hostile repository must not be able to switch the scanner off.

A missing binary or a scanner error fails the ingest. There is no switch to skip the scan. One
`GITLEAKS_VERSION` in the Makefile pins the binary in three places: the API image (copied from the official
image), CI (release tarball, checksum verified), and local runs (`make tools`, into `.tools/bin`). Unit tests
inject a fake scanner and assert the flags it is called with. The compose smoke proves the real binary end to
end.

- Rejected: hand-written token patterns. They cover far fewer formats, and they would be a second rule set
  beside the one that guards this repository.
- Rejected: detect-secrets. Same objection: a second rule set and a second allowlist.
- Rejected: a setting that turns the scan off. A switch that disables a control will be left on somewhere.

### 4. Flag hostile content; never drop it

There are two kinds of flag:
- **`hidden_characters`:** bidirectional controls, the zero-width space and word joiner, a byte-order mark
  after the first character, and Unicode tag characters. These cover Trojan Source
  ([CVE-2021-42574](https://www.cve.org/CVERecord?id=CVE-2021-42574), [paper](https://trojansource.codes/))
  and invisible instructions smuggled in tag characters. Zero-width joiners and non-joiners are left alone,
  because emoji and scripts such as Persian need them.
- **`instruction_like`:** a short set of regular expressions for text that addresses an AI assistant. The
  module holds only the expressions, never example phrases, so RepoLens's own source stays unflagged; the
  examples live in the tests.

Flagged chunks stay searchable, because a repository may legitimately discuss prompts. Later changes fence them
with an explicit warning and show a badge. The injection suite measures whether that works.

- Rejected: dropping flagged chunks. That hides real code silently, and it makes "where does this repo handle
  prompt injection?" unanswerable.
- Rejected: an LLM classifier at ingest. It costs money and needs a key, which breaks keyless mode.

### 5. An own chunker over tree-sitter, cAST-style, fitted to the embedder

The size metric is non-whitespace characters, with a budget of 1,500
([cAST](https://arxiv.org/abs/2506.15655)), further capped by the embedding model's maximum input measured
with its own tokenizer. The algorithm:

1. Take the definitions at each level: functions, classes, decorated definitions, exported declarations,
   interfaces and type aliases. Code between definitions forms its own units.
2. A unit within budget is a candidate chunk. An oversized class recurses into its body, with the class as
   parent. An oversized function splits at statement boundaries; line windows are the last resort.
3. Adjacent candidates with the same parent merge while they fit the budget.
4. Gaps (blank lines, comments, decorators) attach to the next unit. A trailing gap attaches to the last unit.

Markdown splits at headings, and its headers carry the heading path. The coverage invariant is tested on real
files, and with Hypothesis on generated Python and TypeScript.

- Rejected: tree-sitter-language-pack's `process(...).chunks`. On `app/orders.py` (2026-11-26) one chunk merged
  `Order.summary` with `OrderRepository.__init__` and `get` under the parent `Order`, which would cite the
  wrong class.
- Rejected: character splitters with language separators. They cut through definitions.
- Rejected: astchunk. An extra dependency for one module that must be explainable line by line.

Found while building (2026-11-26):
- **Grammars:** the official `tree-sitter-python`, `tree-sitter-typescript` and `tree-sitter-javascript`
  packages replace the language pack, which downloads each grammar from its GitHub release on first use. The
  packages are locked by hash in `uv.lock`, so tests and the image need no network for grammars. Imports come
  from the same syntax tree, top-level statements only. The language is chosen by file extension.
- **No truncation:** a line too long for the model, even alone with its header, becomes a chunk of its own,
  kept whole and searchable by full text, and the model reads a marker in its place. Changed while building
  group 7: at first such a line skipped its whole file, and ingesting the demo repository skipped its
  generated API client, `frontend/src/client/sdk.gen.ts` (384 lines), for one 1,673-character import line.
  Only a model too small for a header and the marker still raises `LineTooLong`, and the file is skipped.
- **Parts:** the parts of a split unit never merge with neighbours, so each part names a single definition.
- **Deep nesting:** syntax nested past Python's recursion limit, such as a 600-branch else-if chain, is chunked
  by line windows with a warning, rather than failing the ingest.
- **Markdown:** sections do not merge, so each chunk keeps one heading path. A section that holds nothing but
  its heading joins the next one. Headings inside code fences are ignored. A backtick run with another
  backtick after it is inline code, not a fence. Underlined (setext) headings are not recognised.
- **Header:** lines in a fixed order: `File:`, then `Section:` (Markdown) or `Parent:` and `Defines:` (code),
  then `Part:` and `Imports:`. The imports line is cut short to a quarter of the model's input (a parameter).
  The model reads the header, a blank line, then the text.

### 6. A context header, embedded and searched with the text

A code header states the path, symbol, kind, parent and the file's imports. A Markdown header states the path
and the heading path. This is the cheap form of contextual retrieval: it puts the "where" into every chunk's
vector and full-text entry.

- Rejected: model-written chunk summaries. They cost money and need a key; they are a later experiment for the
  evals to judge.

### 7. Embeddings: three local candidates, measured once and chosen on real code

An `Embedder` protocol sits behind the seam (`model_id`, `dim`, `max_tokens`, `count_tokens`,
`embed_documents`, `embed_query`), with a deterministic fake whose `max_tokens` is configurable. fastembed's
query and passage methods add each model's own prefixes.

The candidates are `BAAI/bge-small-en-v1.5` (384 dims, 67 MB), `nomic-ai/nomic-embed-text-v1.5-Q` (768 dims,
130 MB quantized) and `jinaai/jina-embeddings-v2-base-code` (768 dims, 640 MB). Three is enough to separate
"small and general", "long-context and general" and "trained on code". The comparison is a one-off local run.
Only the winner goes into the image and CI. The choice goes by hit@5 and MRR@10 on the demo repository first,
then ingest time and image size. ADR-0005 records the table.

- Rejected: sentence-transformers. It brings PyTorch, about 2 GB of image, for the same models.

Found while building (2026-11-26):
- **Prefixes:** fastembed 0.9.1 adds none; its query and passage methods both call `embed`. RepoLens adds
  the prefixes each model card asks for: an instruction before bge queries, `search_query: ` and
  `search_document: ` for nomic, and nothing for jina.
- **Revisions:** fastembed fetches a model's newest revision. RepoLens fetches each model at a pinned commit
  with `huggingface_hub` and loads it from that folder, so results stay comparable between runs.
- **Counting:** fastembed's own token count stops at the model's limit, so it cannot tell a chunk would not
  fit. RepoLens counts with an uncut copy of the same tokenizer.
- **Limits:** bge-small accepts 512 tokens, and nomic and jina accept 8,192, as
  `python -m repolens.embeddings MODEL` prints them. RepoLens uses at most 1,024 of them (a parameter), so
  for nomic and jina the 1,500-character budget usually decides chunk size.
- **Memory, found by the first full eval run:** that run was killed while nomic embedded the demo
  repository. fastembed pads a batch of 32 to its longest document, and attention memory grows with the
  square of length. Measured with nomic: one 830-token document among 31 short ones peaked at 5 GB, and
  one of 4,718 tokens was killed. So documents are capped at 1,024 tokens, and grouped shortest first so
  that a batch's size times its longest document stays within 8,192 tokens (a parameter). To re-run, from
  `api/` with nomic fetched, under `/usr/bin/time -l uv run --locked python`:

  ```python
  from fastembed import TextEmbedding
  from repolens.embeddings import fetch
  model = "nomic-ai/nomic-embed-text-v1.5-Q"
  engine = TextEmbedding(model, specific_model_path=str(fetch(model, offline=True)), local_files_only=True)
  long = " ".join(f"w{n}" for n in range(300))  # 830 tokens for nomic
  list(engine.embed(["def short(): return 1"] * 31 + [long], batch_size=32))
  ```
- **Batches:** padding in a batch moves the quantized bge vectors by up to 2e-4 per component, at a cosine
  similarity of 1.000000, so the seam test compares vectors by direction.
- **Tests:** they load bge-small offline from `.tools/models`, which `make models` fills. The fake embedder
  lives in the tests only, so no setting can select it in a deployment.

### 8. Postgres layout

```
repos(id, source, provider, owner, name, revision, status, phase, error, embedder, chunker_version,
      counts jsonb, created_at, finished_at)   -- at most one 'indexing' row and one 'ready' row
files(id, repo_id, path, content, line_count, sha256)
skipped_files(repo_id, path, reason, detail)
chunks(id, repo_id, file_id, start_line, end_line, symbol, kind, parent, part, header, text, flags text[],
       search tsvector, embedding vector)
```

- `embedding` has no fixed dimension, so models can be swapped. Search uses exact `<=>` cosine distance: at demo
  scale a scan takes milliseconds, and recall is exactly 1.0. The trigger for an HNSW expression index is
  about 100k chunks, or p95 search time above 50 ms.
- Files keep their full content. Citations and the agent's file tool read from the index, never from disk.
- The `.sql` files ship inside the package, so the image can migrate itself.

Rejected:
- A fixed `vector(N)` column: it ties the schema to one model.
- HNSW now: it makes recall a tuning knob before scale needs it.
- A second store for full-text search.

### 9. Full-text search that matches any word, ranked by coverage

The query is `plainto_tsquery('english', q)` with its `&` operators turned into `|`, ranked by `ts_rank_cd`.
Measured on 2026-11-26: under AND, "How are the passwords hashed before storing them?" does not match a chunk
about hashing passwords, because "store" is missing from it. Under OR it matches. Identifiers are split into
words before indexing, and the original identifier is kept too.

- Rejected: `plainto_tsquery` or `websearch_to_tsquery` as they are. Their AND semantics lose recall on whole
  questions.
- Rejected: a BM25 extension. Another extension and image; true BM25 is out of scope, and the ADR says so.

### 10. Hybrid: reciprocal rank fusion in Python, behind POST /search

Two SQL queries return the top 50 dense results and the top 50 full-text results. A pure function fuses them
with RRF (k = 60, [Cormack et al., 2009](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)), breaking
ties by chunk id. Each result keeps both ranks for the debug drawer and the ablation.

Search is `POST /search`, with the query in the body. The FastAPI instrumentation records request URLs in its
spans, and access logs and proxies do the same, so a query in the URL would leak there.

- Rejected: fusion inside one SQL statement. Harder to unit-test and to explain.
- Rejected: learned weights. There is no training data, and RRF needs none.
- Rejected: `GET /search?q=` with URL scrubbing in the span hooks. That depends on the instrumentation's
  attribute names, which change between semantic-convention versions.

### 11. Ordered SQL migrations, run before the API serves

Files `api/src/repolens/migrations/NNNN_name.sql` run in order, each in a transaction, under an advisory lock.
Each applied file is recorded in `schema_migrations`. Test fixtures run them on a throwaway database.

Found while building (2026-11-26): running the migrations in the image entrypoint, before uvicorn, would break
the service-health guarantee that the API starts without its database. They run instead as a one-shot
`migrate` service in compose (`python -m repolens.migrate`), which the API waits for. In production this is a
Container Apps Job that runs before a revision takes traffic. That also keeps several replicas from racing to
migrate, although the advisory lock would make such a race safe anyway.

- Rejected: Alembic. Its autogenerate needs SQLAlchemy models we do not have.
- Rejected: `CREATE IF NOT EXISTS` at startup. It keeps no history.

### 12. Background ingest inside the API process

`POST /repos` creates the row in `indexing` and starts an asyncio task. CPU-bound steps run in a worker thread.
A partial unique index allows only one row in `indexing`, so a concurrent request gets 409 from the database
itself. On success, one transaction deletes the previous index and marks the new one `ready`. At startup, any
row left in `indexing` is marked `failed`, with reason "interrupted". `GET /repos/current` returns the ready
index plus `last_attempt`, so a failure stays visible while the old index keeps serving.

- Rejected: a job queue. That is infrastructure for a second user who does not exist; the production write-up
  names Azure Service Bus or SQS.

Found while building (2026-11-26):
- **Model loading:** the embedding model loads on first use, so the API starts and reports health without
  it. A missing model fails that ingest, or that search with 503, naming the command that fetches it.
- **Recovery:** marking interrupted attempts at startup is best effort. While the database is down the API
  still starts, and an attempt left in `indexing` then blocks new ingests until the next start. It also
  assumes one API process, which is the M1 scope.
- **Report:** it counts the lines too long to embed, beside files, skips and chunks. `repolens ingest` prints
  the same JSON that `GET /repos/current` returns.
- **Full-text input:** Postgres splits snake_case at its underscores, but keeps `verifyToken` as one word, so
  mixed-case identifiers are split before indexing, and in queries too.
- **Errors:** an attempt's recorded reason is RepoLens's own message for the errors it explains (source,
  scan, walk, model). Any other error is recorded as "internal error" with its type, and logged with its
  type and the frames that raised it, never its message, because a library's message could quote repository
  content. The pipeline's spans never record exceptions. The FastAPI instrumentation's request spans still
  record an unhandled exception, which only an unexpected error reaches.
- **Guards:** an attempt is marked failed, or swapped in as ready, only while it is still `indexing`. An
  attempt that another process ended, by its startup recovery, keeps that reason and never replaces the
  served index.
- **Long lines in full-text search:** an elided line is indexed for full-text search as it is. Postgres skips
  words over 2 KB, and the 1 MiB file cap keeps a chunk's words under its 1 MB tsvector limit, as a test with
  100,000 distinct words on one line confirms.

### 13. Evals: an independent golden set, generated tables, pinned thresholds

- **Who writes the cases:** the demo-repository cases are written by a separate agent that reads only the demo
  repository at the pinned SHA, never RepoLens's retrieval code, so the questions cannot be shaped to the
  retriever.
- **Where each run happens:**
  - The full run (`make eval-retrieval`) clones over the network and stays local.
  - The CI smoke stays hermetic on the fixtures. Its job gets the test database through `make test-db`, and a
    cached model folder.
- **Results:** they go to `evals/results/retrieval.json`. The Markdown table is generated from it, and
  `report --check` runs in CI, so a hand-edited or stale table fails.
- **Thresholds:** they record a SHA-256 over `golden.yaml` and the fixture files, so changing the questions
  or the fixtures forces a re-measure.

Found while building (2026-11-26):
- **The smoke's model:** the smoke measures with the model its thresholds name, the test model bge-small,
  whatever the default is. CI then caches one 67 MB model. The full run measures every candidate.
- **Pinned checkouts:** a full run fetches exactly the pinned commit (`git fetch --depth 1 <url> <sha>`),
  checks every expected file there and prints that it did, then measures. The fetch takes any URL, so a test
  runs it against a local bare repository.
- **What is measured:** each answerable case's question goes through `search` in each mode, 10 results deep.
  A case scores by the first chunk from any of its expected files. Unanswerable cases are left for the answer
  evals in a later change.
- **Results:** the file records, per target, embedder and mode, the case count, hit@5, MRR@10, ingest time,
  and each case's first rank, so a weak score can be traced to its cases.

### 14. The image carries everything ingest needs

The API image installs git, copies gitleaks from the pinned official image, and downloads the default model
into a fixed cache folder. The grammars arrive with the Python packages. At run time it sets the fastembed
cache path there, plus `HF_HUB_OFFLINE=1`, so a missing file fails at once instead of downloading. CI caches
the model folder between runs.

Found while building (2026-11-26), by the compose smoke:
- **Offline loading:** the Hugging Face cache keeps a tree listing beside each model, written as owner-only
  by the build. The non-root app user could not read it, so loading fell back to listing the repository
  online, and offline mode refused. The image now makes `/opt/models` readable to all, and in offline mode
  `fetch` reads the cache alone, so the listing is never needed.
- **What the smoke proves:** the mounted folder's planted token is skipped as a secret despite an in-tree
  `.gitleaks.toml` and an inline allow; `/sources` cannot be written; and with `--network none` the image
  loads its model and the four grammars, and runs gitleaks and git.

### 15. Decision records in this change

ADR-0002 covers chunking, ADR-0003 covers storage and search, and ADR-0005 covers embeddings. ADR-0004 is
reserved for the agent framework, which arrives with the agent.

## Risks / Trade-offs

- [fastembed may cap the input length below the model's native limit] → The embeddings task reads each model's
  effective limit from its tokenizer. The chunker fits that limit, and a test fails if any chunk would be cut.
- [The instruction-like expressions miss paraphrases] → Flags are a signal, not the defense. The defense is
  fencing plus the injection suite in later changes, and the README says so.
- [gitleaks false positives skip legitimate files] → Each skip names the rule, and it appears in the ingest
  report and the UI.
- [An agent-written golden set can be wrong] → Every expected file is checked at the pinned SHA, and the cases
  are reviewed in their PR before thresholds are set from them.
- [The fixture is small, and flatters retrieval] → It is a regression gate only. Reported numbers come from the
  demo repository.
