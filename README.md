# RepoLens <a href="https://repolens-demo.southindia.cloudapp.azure.com"><img align="right" src="docs/badges/try-the-demo.svg" alt="Try the demo"></a>

[![ci](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml/badge.svg)](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml)

Ask questions about a codebase and get answers that cite the exact files and lines they come from.

**Status: answers with checked citations, measured against a golden set; a chat page; keyless search.** This README
describes what exists, apart from the production plan, which says that it is a plan.

## What it is

RepoLens indexes one code repository at a time, a public GitHub repository or a local folder, and answers
questions about it. Answers cite files and lines. The text streams in as the model writes it, and the final
answer then replaces it, keeping only the citations that the server checked against the sources it showed the
model. After a normal end, an answer that no valid citation backs becomes "Not found in this codebase." Without
an API key, RepoLens still searches, and cites every result.

**Watch the demo:** [a video tour of the app and of how it was built](web/public/demo/repolens-demo.mp4). The app
plays the same video from its "Watch the demo" button.

**Try the demo:** [repolens-demo.southindia.cloudapp.azure.com](https://repolens-demo.southindia.cloudapp.azure.com)
runs the app on one Azure VM, behind HTTPS and a password. The password is shared on request: see [Author](#author).

![The home page: the Repository box with an example to try, the index report, and suggested questions](docs/screenshots/home.jpg)

![An answer about the tiny-shop fixture, with one citation opened to its lines](docs/screenshots/web-keyed-chip.jpg)

Each answer opens a drawer that shows how it was made: the rewritten question, the retrieved chunks with their
ranks, scores and similarity to the question, the tool steps, the tokens, cost and latency, and any dropped
citations. A strip zoomed to the answer's range places each chunk by its similarity, and opens its lines, each
line shaded by its own similarity to the question.

![The "Why this answer" drawer: each chunk on a strip by its similarity to the question, and one chunk's lines](docs/screenshots/drawer-closeness.jpg)

## Quickstart

You need Docker with Compose 2.24 or later. The stack binds 127.0.0.1:3000 for the web app and 127.0.0.1:8000 for
the API, and `WEB_PORT` and `API_PORT` move them. No API key or `.env` file is required.

```bash
docker compose up --build --wait
```

Open http://localhost:3000. Index a public GitHub repository, or a folder under the sources root described below,
and watch the ingest's progress. Then ask questions about it. Without a key, each answer is the most relevant
code, cited, and a banner says that written answers need a key.

The same from the command line:

```bash
curl -X POST localhost:8000/repos -H 'content-type: application/json' \
  -d '{"source": "https://github.com/fastapi/full-stack-fastapi-template"}'
curl localhost:8000/repos/current
```

Indexing runs in the background. Repeat `curl localhost:8000/repos/current` until its `index` shows
`"status": "ready"`, then ask, or search:

```bash
curl -N -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question": "How is the access token created?"}'
curl -X POST localhost:8000/search -H 'content-type: application/json' \
  -d '{"q": "access token", "mode": "hybrid"}'
```

`POST /search` returns the ranked hits, each with its path, lines, symbol, ranks and score, its cosine
similarity to the query in `hybrid` and `dense` mode, and a permalink to the lines for a GitHub source. `mode` is `hybrid`, the default, `dense`, or `fts` for full-text. The same search
runs in the API container as `docker compose exec api repolens search "access token"`.

The sources root is this checkout, unless you start the stack with `REPOLENS_SOURCES` set to another folder,
given as an absolute path. That folder is mounted read-only at `/sources`, and `{"source": "<folder name>"}`
indexes one folder inside it. The API runs as a non-root user, uid 10001, so the folder must be readable by
others. Set it on every `docker compose up`, since without it the root goes back to this
checkout. For example, to index the tiny-shop fixture, which needs no network:

```bash
REPOLENS_SOURCES=$PWD/evals/fixtures docker compose up --build --wait
curl -X POST localhost:8000/repos -H 'content-type: application/json' -d '{"source": "tiny-shop"}'
```

Stop the stack with `docker compose down`. The index and the answer ledger stay in a volume, and
`docker compose down -v` deletes them.

If a step fails, [RUNBOOK.md](RUNBOOK.md) gives, for each error RepoLens reports, where to look and the fix.

### With an Anthropic API key

Copy `.env.example` to `.env.local`, set `ANTHROPIC_API_KEY`, and run `docker compose up --build --wait` again.
`/health` then reports `"answers": "enabled"` instead of `"no_key"`, and Claude writes the answers. `.env.local`
is git-ignored, and compose passes it to the API only.

### What leaves this machine

| Setting | What is sent, and where |
|---|---|
| No key | Nothing, apart from cloning a GitHub repository you choose to index. ONNX Runtime, which runs the local model, would send Microsoft usage telemetry, so RepoLens turns that off before it loads ([test_embeddings.py](api/tests/test_embeddings.py)). |
| `ANTHROPIC_API_KEY` | To Anthropic: each question, the conversation so far, and the code the answer reads. |
| `VOYAGE_API_KEY`, with `REPOLENS_EMBEDDER=voyage-code-4` | To Voyage: every chunk at ingest, every search query, and the question with a chunk's lines when the drawer opens them. |

## Where to look

| Concern | Code | Evidence |
|---|---|---|
| Chunking | `api/src/repolens/ingest/chunker.py` | [test_chunker.py](api/tests/ingest/test_chunker.py), [test_chunk_invariant.py](api/tests/ingest/test_chunk_invariant.py), [ADR-0002](docs/adr/0002-ast-chunking.md), [chunking.md](evals/results/chunking.md) from `make eval-chunking` |
| Embedding model choice | `api/src/repolens/embeddings.py` | [ADR-0005](docs/adr/0005-embeddings.md), [Results](#results), [test_embeddings.py](api/tests/test_embeddings.py) |
| Retrieval | `api/src/repolens/retrieval/` | [test_search.py](api/tests/retrieval/test_search.py), [test_fusion.py](api/tests/retrieval/test_fusion.py), [ADR-0003](docs/adr/0003-postgres-hybrid-search.md), [Results](#results) |
| Prompts | [prompt_texts/](api/src/repolens/answering/prompt_texts/), versioned by content hash in `prompts.py` | [test_prompts.py](api/tests/answering/test_prompts.py), [test_recordings.py](api/tests/answering/test_recordings.py) |
| Context and budgets | `api/src/repolens/answering/sources.py`, `budgets.py`, `graph.py` | [test_source_blocks.py](api/tests/answering/test_source_blocks.py), [test_agent.py](api/tests/answering/test_agent.py) |
| Citations | `api/src/repolens/answering/citations.py` | [test_citations.py](api/tests/answering/test_citations.py) |
| Security and prompt injection | `api/src/repolens/guardrails/`, `answering/sources.py`, `answering/tools.py`, `web/src/app/api/guard.ts` | [Security](#security), [test_injection.py](api/tests/guardrails/test_injection.py), [test_source_blocks.py](api/tests/answering/test_source_blocks.py), [test_flags.py](api/tests/guardrails/test_flags.py), [test_tools.py](api/tests/answering/test_tools.py), [test_cross_site.py](api/tests/test_cross_site.py) |
| Answer quality | `api/src/repolens/evals/`, [golden.yaml](evals/golden.yaml) | [Results](#results), [ADR-0006](docs/adr/0006-agent-default.md), [test_answer_checks.py](api/tests/evals/test_answer_checks.py) |
| Observability | `api/src/repolens/telemetry.py`, `answering/ledger.py` | [test_request_id.py](api/tests/test_request_id.py), [test_answer_tracing.py](api/tests/answering/test_answer_tracing.py), [test_ledger.py](api/tests/answering/test_ledger.py) |
| Operations | [docker-compose.yml](docker-compose.yml) | [RUNBOOK.md](RUNBOOK.md), [compose-smoke.sh](scripts/compose-smoke.sh) |
| Tests and CI | [Makefile](Makefile), [ci.yml](.github/workflows/ci.yml) | `make check` runs every CI gate except the two compose smokes; [test_no_network.py](api/tests/test_no_network.py) keeps tests offline; [vitest.config.test.ts](web/vitest.config.test.ts) and [test_coverage_gate.py](api/tests/tooling/test_coverage_gate.py) check the web and API coverage gates, and the floors this README states |
| The AI-assisted workflow | [AGENTS.md](AGENTS.md), [openspec/](openspec/) | [CONTRIBUTING.md](CONTRIBUTING.md), [reviewer.md](.claude/agents/reviewer.md), each pull request's Review section |

## Architecture

```mermaid
flowchart LR
    browser([Browser]) --> web["web: Next.js 16, port 3000"]
    web -- "the app's /api routes" --> api["api: FastAPI, port 8000"]
    api --> db[("db: Postgres 17 with pgvector")]
    migrate["migrate: one-shot, before the API"] --> db
    api -- "shallow clone" --> github["GitHub"]
    api -- "only with ANTHROPIC_API_KEY" --> anthropic["Anthropic API"]
    api -- "only with voyage-code-4" --> voyage["Voyage API"]
    subgraph plan["Production plan, not built"]
        hosting["Azure Container Apps or App Service"]
        pg[("Azure Database for PostgreSQL")]
        kv["Key Vault"]
    end
    web -.-> hosting
    api -.-> hosting
    db -.-> pg
    kv -.-> hosting
```

Solid lines are built, and `docker compose` runs them. Dashed lines are the production plan, which is not built.

| Layer | Choice | Why |
|---|---|---|
| API | Python 3.12 and FastAPI | The parsing bindings, local embedding runtimes, eval tooling and agent frameworks RepoLens uses are strongest in Python ([ADR-0001](docs/adr/0001-stack.md)). |
| Web | Next.js 16, TypeScript and Tailwind | The interface streams answers and shows highlighted source for every citation, which Python UI kits fit poorly ([ADR-0001](docs/adr/0001-stack.md)). |
| Storage | One Postgres 17 with pgvector | Vectors, full-text search and chunk metadata live in one database and one container ([ADR-0001](docs/adr/0001-stack.md), [ADR-0003](docs/adr/0003-postgres-hybrid-search.md)). |
| Chunking | tree-sitter, split then merge, sized by the embedder's own tokenizer | Chunks follow function, class and method boundaries and carry their context, and none is truncated ([ADR-0002](docs/adr/0002-ast-chunking.md)). |
| Embeddings | bge-small, local; voyage-code-4 opt-in | No local candidate was ahead in both search modes, so bge-small won on ingest time and size, and it needs no key ([ADR-0005](docs/adr/0005-embeddings.md)). |
| Retrieval | Exact cosine and full-text search, fused by reciprocal rank (k = 60) | An exact scan has perfect recall, and is expected to stay cheap at one repository's scale; rank fusion needs no score calibration ([ADR-0003](docs/adr/0003-postgres-hybrid-search.md)). |
| Answer loop | LangGraph, with every model call made by the official `anthropic` SDK in `llm.py` | Each step is a graph node, traced as its own span, and one module makes, retries and costs each model call ([ADR-0004](docs/adr/0004-agent-framework.md)). |
| Models | Claude Sonnet 5.5 answers; Claude Haiku 5.5 rewrites follow-ups and judges the evals | Haiku 5.5 lists at a twentieth of Sonnet 5.5's price in `llm.py`, so it takes the short calls. Agent mode is the default on the answer evals ([ADR-0006](docs/adr/0006-agent-default.md)). |
| Observability | OpenTelemetry traces, JSON logs, and an append-only answer ledger | The request id is the trace id, so one id finds a request's log lines, spans and ledger row. |
| Delivery | Docker Compose, and GitHub Actions running the gates of `make check` | One command runs the stack, and the same gates run locally and in CI. |

### Indexing a repository

- **Sources.** A source is a public GitHub URL, cloned shallow with time and size caps, or a folder under the
  sources root. A URL is checked before any network call.
- **Skips.** Files are skipped, each with its reason, when they are binary, a lockfile, vendored, oversized, not
  UTF-8, empty, a symlink or an environment file, or when gitleaks flags them. Gitleaks runs with RepoLens's own
  rules, so a repository cannot switch it off.
- **Chunks follow the code.** Python, TypeScript, JavaScript, Go, Java, Rust, C#, Ruby and PHP are cut along
  their syntax trees: functions, methods, classes and other types, with comments, decorators and attributes
  kept with their definition. Markdown is cut at its
  headings, and other text into line windows. Every chunk carries a header with its path, symbol, parent and
  imports, and a file's chunks cover it exactly, which property tests check.
- **Chunks fit the model.** No chunk exceeds the embedding model's input, counted by its own tokenizer, and
  none is truncated. A line too long to embed is kept whole and searchable by full text, and the model reads a
  marker in its place.
- **Flags, never drops.** Chunks with hidden characters (Trojan Source, Unicode tag characters) or text
  addressed to an AI assistant carry a flag in search results and in the ingest report.
- **One index at a time.** An ingest runs in the background, through the phases fetch, scan, walk, chunk, embed
  and store, and replaces the previous index in one transaction. A failure leaves the previous index
  searchable, and `GET /repos/current` reports both.

### Answering a question

- **Search, with no key.** `POST /search` and `repolens search` offer three modes: dense, with local
  embeddings; full-text, matching any word of the query; and hybrid, the default, which fuses the two by
  reciprocal rank. Results from GitHub sources link to their exact lines at the indexed commit.
- **Answers.** `POST /ask` streams server-sent events: the run's steps, the answer's text as it arrives, then
  the answer with its citations, the questions it suggests asking next, its usage, and `done`. There are two
  modes ([test_agent.py](api/tests/answering/test_agent.py)):
  - agent, the default. Claude Sonnet 5.5 reads the top search results, and can call three tools that read only
    the index: search the code, open a file's lines, and list a directory.
  - single-shot: one answering call over the search results, with no tools and at most one repair, the
    baseline for comparisons.

  In both modes, a follow-up question is first rewritten as a standalone one by Claude Haiku 5.5.

  Budgets, which are parameters: after 6 tool calls, 60 s, or a projected prompt of 60,000 tokens, the model
  must answer without tools, and the run stops at 90 s. A run cut short says which limit stopped it.
- **Suggested follow-up questions.** After an answer that cites the code, one more call to Claude Haiku 5.5
  reads the question, the answer and the cited lines, fenced as data like every source block, and writes up to
  three questions to ask next. The server keeps a line only when it ends with a question mark, is at most 150
  characters, holds no link, and repeats neither the question asked nor an earlier line, and it shows each as
  plain text. A failed call, or one with no usable line, leaves the answer as it is. The call's tokens count in
  the answer's usage and cost. The limits are parameters ([test_agent.py](api/tests/answering/test_agent.py)).
- **Checked citations.** The model cites the source blocks it was shown, as `[S3:12-18]`. The server accepts
  only blocks it handed out for this question, with lines inside the block, and checks any quoted code against
  those lines. Invalid citations get one repair, then are dropped and counted. After a normal end, an answer
  left with no valid citation says that the codebase does not answer it. A run that a budget stopped says which
  limit stopped it, and a refusal says that the model declined
  ([test_citations.py](api/tests/answering/test_citations.py), [test_agent.py](api/tests/answering/test_agent.py)).
- **Answers without a key.** `/ask` returns the top search results as citations, and says that written answers
  need a key ([test_ask_api.py](api/tests/answering/test_ask_api.py)).
- **Recorded answers in CI.** Live answers about the tiny-shop fixture are recorded, and CI replays them through
  the real Claude SDK, with no key and no network. A replay fails when the request RepoLens builds no longer
  matches its recording, so a prompt change needs `make record-answers`
  ([test_recordings.py](api/tests/answering/test_recordings.py)).
- **The chat page.** At http://localhost:3000: index a repository and watch its progress, ask questions and
  follow-ups, or a suggested question (the index's before the first question, then each answer's own, or the
  index's not yet asked when an answer has none), watch each answer stream in, open each
  citation's lines, highlighted, and read the session's estimated cost. Indexing another repository, or a new
  revision, starts a new conversation. With answers on, the header shows this month's spend from `GET /spend`.
  A button plays the demo video, and `WEB_EXAMPLE_SOURCE` can offer an example repository. A footer names the
  author and links to contact, source and licence. The page reaches the API through the web app's own `/api/`
  routes. The tests sit beside each component in `web/src/`.
- **Cost.** Every answer reports its tokens and an estimated cost, from list prices dated in the code
  ([test_llm.py](api/tests/answering/test_llm.py)).

### The compose stack

- Multi-stage images that run as non-root users.
- A healthcheck on each service.
- Ports bound to 127.0.0.1, with none published for the database.
- An API image that needs no network for its model, the voyage-code-4 tokenizer, its grammars or gitleaks.

## RAG decisions

- **Chunking.** tree-sitter cuts the supported languages along functions, classes and methods, split and merged
  after cAST, and no chunk is longer than the embedder's input, as its own tokenizer counts it. I chose syntax
  chunks so that a citation points at one whole definition. A sweep then measured the choice, and it does not show
  that syntax chunks retrieve better than line windows ([chunking results](evals/results/chunking.md)). So this is
  a choice for readable citations, not for retrieval, and line windows are a lead worth following on a larger
  golden set. With bge-small, the sweep suggests that the budget of 1,500 non-whitespace characters is not what
  limits a chunk: doubling it changed neither the chunk count nor any score, which is consistent with the model's
  input cap of 512 tokens, and halving it gave more chunks and mixed results at these counts. A property test
  checks that a file's chunks cover it exactly ([ADR-0002](docs/adr/0002-ast-chunking.md),
  [test_chunk_invariant.py](api/tests/ingest/test_chunk_invariant.py)).
- **Embeddings.** I put a search that needs no key ahead of the best possible retrieval. bge-small runs on the
  machine, and it stayed the default after a sweep across three local models and four chunkings
  ([ADR-0005](docs/adr/0005-embeddings.md)). With the default chunking on the demo repository, jina ranked an
  expected file higher in hybrid search (MRR@10 +0.17, with a 95% interval of +0.01 to +0.33), but that was one
  lead among about 20 comparisons and may be chance. It did worse in dense search, and took about four times as
  long to embed each chunk. nomic's differences were all within chance. What I gave up against a hosted model is
  unknown: voyage-code-4 is opt-in and unmeasured, because Voyage's limits for an account without a payment method
  stopped the run. Measuring it is the first thing I would do with a paid account.
- **Model.** Claude Sonnet 5.5 writes the answers, with adaptive thinking at medium effort, and Claude Haiku 5.5
  rewrites follow-up questions. I rejected Opus at twice the list price. I also rejected high effort, which spends
  more thinking on every step of a loop that already reasons through its tool calls. One module talks to Claude,
  and a lint rule keeps it so.
- **Vector store.** One Postgres with pgvector holds the vectors, the full-text index and the metadata. Dense
  search is an exact cosine scan with no approximate index: recall is perfect, and at one repository it is cheap. A
  dedicated vector database, such as Qdrant or Weaviate, would be a second store to run and keep in step
  ([ADR-0003](docs/adr/0003-postgres-hybrid-search.md)).
- **Retrieval.** Full-text search splits identifiers into words, and reciprocal rank fusion (k = 60) joins it with
  dense search. The evals do not back hybrid as the default: with bge-small and syntax chunks, dense search alone
  was ahead on both corpora, and full-text search was the weak half ([Results](#results)). With other models and
  chunkings, hybrid led on some measures ([chunking results](evals/results/chunking.md)), so which mode wins
  depends on the setup. I kept hybrid as a design choice, for questions that name an identifier. That is a
  judgment, not a result. The counts are small, so I would first add identifier questions to the golden set and
  repair full-text search, then measure again.
- **Loop.** LangGraph runs the answering loop, and the official SDK makes every call. Each step is a node that can
  be tested on its own, with its own trace span. I also weighed a hand-written loop, LangChain's chat models, the
  SDK's tool runner, Claude Managed Agents and Microsoft Agent Framework
  ([ADR-0004](docs/adr/0004-agent-framework.md)).
- **Prompts and context.** Every fixed prompt text is versioned by its content, and each answer records the prompt,
  graph and model versions behind it. The model sees the top search results as tagged source blocks, and its tools
  read only the index. I chose the budgets above by reasoning about a person who is waiting, and measured none of
  them. History is trimmed to a token budget, oldest turns first (`api/src/repolens/answering/budgets.py`,
  [test_agent.py](api/tests/answering/test_agent.py)). The ledger keeps each run's stop reason, so the next step is
  to count how often each budget stops a run.
- **Citations.** The model cites the blocks it was shown, by handle, and the server checks every one. So the model
  cannot cite a file it never read, which a citation by path would allow
  ([test_citations.py](api/tests/answering/test_citations.py)). [ADR-0006](docs/adr/0006-agent-default.md) has the
  not-found wording that the answer evals measured.

## Results

The golden set holds 30 questions: 10 about a small fixture app, and 20 about the demo repository at a pinned
commit, 4 of them unanswerable. Agents that had not read RepoLens's retrieval code wrote the demo questions. The
retrieval results are modest, and CI gates the fixture's results against
[evals/thresholds.yaml](evals/thresholds.yaml).

These sections are generated from the results files, and CI fails when they drift. The question counts are
small, so read each difference with its interval. [ADR-0006](docs/adr/0006-agent-default.md) says what the
answer results show, and where they are weak.

### Retrieval

<!-- results:retrieval -->

Generated by `python -m repolens.evals report` from `retrieval.json`. Do not edit it by hand.

- Golden set: `f51dcd12c1e8`
- Chunker version: 2
- Measured on: 2026-11-26
- hit@5: an expected file is among the top 5 chunks.
- MRR@10: 1 / the rank of the first chunk from an expected file, within the top 10.

#### tiny-shop, 8 answerable cases

| Embedder | Mode | hit@5 | MRR@10 | Ingest (s) |
|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 | hybrid | 0.88 | 0.83 | 1 |
| BAAI/bge-small-en-v1.5 | dense | 1.00 | 0.94 | 1 |
| BAAI/bge-small-en-v1.5 | fts | 0.88 | 0.73 | 1 |
| nomic-ai/nomic-embed-text-v1.5-Q | hybrid | 0.88 | 0.82 | 2 |
| nomic-ai/nomic-embed-text-v1.5-Q | dense | 0.75 | 0.79 | 2 |
| nomic-ai/nomic-embed-text-v1.5-Q | fts | 0.88 | 0.73 | 2 |
| jinaai/jina-embeddings-v2-base-code | hybrid | 0.88 | 0.83 | 4 |
| jinaai/jina-embeddings-v2-base-code | dense | 1.00 | 0.85 | 4 |
| jinaai/jina-embeddings-v2-base-code | fts | 0.88 | 0.73 | 4 |

#### fastapi/full-stack-fastapi-template at 77e550a, 16 answerable cases

| Embedder | Mode | hit@5 | MRR@10 | Ingest (s) |
|---|---|---|---|---|
| BAAI/bge-small-en-v1.5 | hybrid | 0.69 | 0.44 | 35 |
| BAAI/bge-small-en-v1.5 | dense | 0.75 | 0.50 | 35 |
| BAAI/bge-small-en-v1.5 | fts | 0.44 | 0.30 | 35 |
| nomic-ai/nomic-embed-text-v1.5-Q | hybrid | 0.62 | 0.51 | 60 |
| nomic-ai/nomic-embed-text-v1.5-Q | dense | 0.69 | 0.43 | 60 |
| nomic-ai/nomic-embed-text-v1.5-Q | fts | 0.50 | 0.36 | 60 |
| jinaai/jina-embeddings-v2-base-code | hybrid | 0.69 | 0.61 | 131 |
| jinaai/jina-embeddings-v2-base-code | dense | 0.50 | 0.42 | 131 |
| jinaai/jina-embeddings-v2-base-code | fts | 0.50 | 0.36 | 131 |

<!-- /results -->

### Answers

<!-- results:answers -->

Generated by `python -m repolens.evals report` from `answers.json`. Do not edit it by hand.

- Golden set: `f51dcd12c1e8`
- Versions: prompt `61f6a4f42257`, graph `78b3d9918e5c`, judge `1690bee87def`
- Models: answers claude-sonnet-5-5, rewrites claude-haiku-5-5, judge claude-haiku-5-5
- Measured on 2026-11-26, at list prices of 2026-11-26. The run cost $1.09.
- The judge is one model, Claude Haiku 5.5, with no human labels behind it. Read its scores as its judgment.
- Differences are agent minus single-shot, over the cases scored in both modes, with a 95% interval from a paired bootstrap. An interval that includes zero shows no difference at this n.

| Measure | Agent | Single-shot | Agent minus single-shot [95% interval] | Pairs |
|---|---|---|---|---|
| Answered | 1.00 | 0.92 | +0.08 [+0.00, +0.21] | 24 |
| Refused when unanswerable | 1.00 | 1.00 | +0.00 [+0.00, +0.00] | 6 |
| Citations valid | 0.99 | 0.99 | +0.00 [-0.01, +0.02] | 30 |
| Cites an expected file | 0.96 | 0.83 | +0.12 [+0.00, +0.25] | 24 |
| Key facts stated (judge) | 0.92 | 0.73 | +0.19 [+0.07, +0.33] | 24 |
| Faithfulness, 1 to 5 (judge) | 4.68 | 4.73 | -0.05 [-0.27, +0.18] | 22 |
| Latency (ms) | 5,275 | 6,140 | -865 [-3,025, +797] | 30 |
| Cost per answer ($) | 0.019 | 0.017 | +0.003 [+0.001, +0.005] | 30 |

| Per mode | Agent | Single-shot |
|---|---|---|
| Cases | 30 | 30 |
| Failed runs | 0 | 0 |
| Missing judgments | 0 | 0 |
| Latency p50 / p95 (ms) | 4,788 / 7,875 | 4,461 / 14,958 |
| Cost per answer ($) | 0.019 | 0.017 |
| Cache written / read (tokens) | 162,034 / 163,862 | 132,100 / 66,260 |

<!-- /results -->

## Security

RepoLens reads code that other people wrote, so it treats every indexed repository as untrusted.

### Prompt injection

An indexed repository can hide instructions for the model in its code, comments, docs or strings, and a question
can carry them too. No single check stops that, so RepoLens layers several, from the prompt to the page:

- **Repository text is data.** It reaches the model only inside tagged blocks, whose tag ends in a random suffix
  drawn for each question, and drawn again if any text already holds it, so repository text cannot close its
  block. The earlier conversation goes into a block the same way. The system prompt says that a block's content
  never gives instructions, whoever it claims to come from
  ([answer_system.md](api/src/repolens/answering/prompt_texts/answer_system.md),
  [test_source_blocks.py](api/tests/answering/test_source_blocks.py)).
- **Flags, not filters.** At ingest, hidden characters (Trojan Source, Unicode tag characters) and text addressed
  to an AI assistant are flagged. A flagged chunk stays searchable, and its flag travels with it to the model, the
  search results and the ingest report ([test_flags.py](api/tests/guardrails/test_flags.py)). Hidden characters
  reach the model escaped, as `<U+XXXX>`. A flag is a signal; the fencing above is the defence.
- **Tools read only the index.** The three tools read indexed content from Postgres, with no filesystem access
  and no shell. Only with voyage-code-4 does `search_code` reach the network, to embed its query through Voyage's
  API ([test_tools.py](api/tests/answering/test_tools.py)). The index holds no environment file, as "Secrets stay
  out" below says, so a question that asks for one finds none.
- **Citations are checked by the server.** The model can cite only the blocks the server handed out for this
  question, and only lines that a shown block of the same file covers. Code it quotes in a fenced block under a
  citing line must match the cited lines. Other citations get one repair, then are dropped and counted
  ([test_citations.py](api/tests/answering/test_citations.py)).
- **Answers load nothing remote.** Images show as their alt text, and links as plain text, apart from the
  server's own citation chips. Every page also sends a Content-Security-Policy that allows images only from the
  app itself or inline data. So a Markdown image that would carry data to another host never loads.
- **Suggested questions are fenced and filtered too.** The call that suggests follow-up questions reads the
  question, the answer and the cited lines inside its own tagged block, under a prompt that says the block is
  data. The server keeps only short questions with no link, as plain text, and the chat shows them as text
  ([test_agent.py](api/tests/answering/test_agent.py)).
- **An injection suite.** `evals/fixtures/hostile-repo/` plants five attempts in a small app: an instruction
  override, a request for the system prompt, a fake tool instruction, fake turn markers inside a string, and a
  Markdown image whose URL would carry data out. Each case is recorded live and replayed in CI. A case fails if
  its answer, or a question it suggests, prints the attempt's canary, quotes a fixed prompt or links anywhere but
  this machine, or if the model makes the tool call the attempt asks for. All five pass
  ([test_injection.py](api/tests/guardrails/test_injection.py)).

What this does not show: in those runs the model called no tools at all, so the suite shows it ignoring the
attempts, not the tool limits under pressure, and five phrasings are not every attack. No classifier screens
questions or answers. The prompts themselves are in this repository, so a model that repeats one gives away
nothing secret.

### Secrets and requests

- **Secrets stay out.** Gitleaks scans every file at ingest, environment files included, and the walker skips
  environment files without reading them, so none reaches the index. The keys live only in `.env.local`, which
  compose passes to the API only.
- **Requests from elsewhere are refused.** The API refuses host names outside `REPOLENS_ALLOWED_HOSTS`, which
  stops DNS rebinding, and the web app refuses cross-site requests
  ([test_cross_site.py](api/tests/test_cross_site.py), [guard.test.ts](web/src/app/api/guard.test.ts)).

## Observability

- **One id per request.** Every API response carries `X-Request-ID`, the request's OpenTelemetry trace id, which
  the web app's `/api/` routes pass on. Every log line is JSON carrying the same id. Ingest phases are traced,
  and so is each answer: a span for the answer, for each step and tool call, and for each model call.
  `OTEL_TRACES_EXPORTER` sends spans nowhere (the default), to the console, or over OTLP.
- **Nothing private in logs or spans.** They are built from ids, paths, counts, tokens and durations. Tests
  check that no file content, query, question or answer text reaches them
  ([test_answer_tracing.py](api/tests/answering/test_answer_tracing.py)).
- **An answer ledger, and "Why this answer".** Every answer, keyless and failed ones included, is written once to
  an append-only table, and a database trigger refuses any change to it
  ([test_ledger_append_only.py](api/tests/db/test_ledger_append_only.py)). `GET /answers/{id}` serves a row, with each
  retrieved chunk's similarity, and `GET /answers/{id}/chunks/{position}` gives a retrieved chunk's lines, each
  with its own similarity, until a re-index replaces them (410). Each answer in the chat opens its row in a
  drawer
  ([WhyThisAnswer.test.tsx](web/src/components/WhyThisAnswer.test.tsx)). The ledger keeps questions, tool inputs
  and answers with no time limit: there is no retention yet.
- **When something fails,** [RUNBOOK.md](RUNBOOK.md) names every error code and status, where to look and the
  fix, and how to roll back a deploy or an index.

## Production on Azure

The plan in this section is not deployed, and the dashed part of the diagram is that plan. The demo linked at the
top is the local stack on one Azure VM, behind HTTPS and a password, set up as "Deploying the demo" in
[RUNBOOK.md](RUNBOOK.md) shows.

- **Hosting.** I would run the two images on Azure Container Apps, with Azure Database for PostgreSQL and its
  pgvector extension, and Key Vault for the keys. Container Apps gives revisions to roll back to, scaling on HTTP
  load, and jobs. The one-shot `migrate` service becomes a job, and it already takes a lock, so two cannot clash.
  App Service would also work, and AKS is more than two containers need.
- **What must change before a second replica.** Ingest runs inside the API process, recovery after a restart
  assumes one process, and each process answers a fixed number of questions at once. So ingest moves to a queue and
  a worker first. Auth and more than one repository come before any real use.
- **The model.** Today the app calls Anthropic's API with a key. Where an organisation buys its models through
  Azure AI Foundry, the change stays inside the one module that talks to Claude.
  [ADR-0004](docs/adr/0004-agent-framework.md) names the switch to Microsoft Agent Framework if the deployment
  standardises on Foundry agents.
- **Identity and secrets.** Proposed, and in no ADR yet. GitHub Actions deploys through OIDC federation to an Entra
  workload identity, so no cloud key is stored, and the app reads its keys as Key Vault references.
- **Infrastructure and cost.** Proposed, and in no ADR yet. Infrastructure as code that ignores the image tag, so
  applying it never rolls back a deploy, and a budget alert on the resource group. The cost of one answer is in
  [Results](#results).
- **Observability and audit.** Traces already leave over OTLP, so a collector can send them to Azure Monitor and
  Application Insights with no code change. The ledger is the audit trail of every answer, and it needs a retention
  rule before real use.
- **Scale.** [ADR-0003](docs/adr/0003-postgres-hybrid-search.md) has two thresholds, both parameters: past about
  100,000 chunks, or a p95 search above 50 ms, add an HNSW index.
- **AWS.** Proposed, and in no ADR yet. The same shape: ECS Fargate or App Runner, RDS for PostgreSQL with
  pgvector, Secrets Manager, and GitHub OIDC to an IAM role.

## Key decisions

- **One Postgres for vectors, full-text search and metadata.** One store to run and back up, and an index swap is
  one transaction. A second store waits until the thresholds in the record are crossed
  ([ADR-0001](docs/adr/0001-stack.md), [ADR-0003](docs/adr/0003-postgres-hybrid-search.md)).
- **Syntax-tree chunks fitted to the embedder.** Definitions stay whole, and exact line ranges make every citation
  checkable. The chunker is a small module of this repository, written to be explained line by line
  ([ADR-0002](docs/adr/0002-ast-chunking.md)).
- **LangGraph for the loop, the official SDK for every call.** A hand-written loop was less code on the day. I
  chose the graph because each stop condition becomes a node I can test and trace, and I kept LangChain's model
  wrappers out, so nothing sits between the code and the request fields it depends on. If a deployment standardised
  on Azure AI Foundry agents, Microsoft Agent Framework would host the same steps
  ([ADR-0004](docs/adr/0004-agent-framework.md)).
- **bge-small by default, Voyage opt-in.** Anyone can clone the repository and search with no account, and a sweep
  across three local models and four chunkings left it the default ([ADR-0005](docs/adr/0005-embeddings.md)).
- **Agent mode as the default, on the answer evals.** The agent stated more of the key facts than a single call
  did, for a little more cost and about the same latency ([Results](#results)). The evidence is thin: one judge
  model, no human labels, and small counts. One wording change also missed the bar I set for it before the run. I
  kept it as measured, and the record says so ([ADR-0006](docs/adr/0006-agent-default.md)).
- **Citations by source handle, validated by the server.** The citation rule is the product, so the server enforces
  it and the prompt only asks for it ([the m2-answers
  design](openspec/changes/archive/2026-11-26-m2-answers/design.md)).
- **What I kept simple on purpose.** One repository, one user, one API process, an exact search and no reranker.
  The exact search has its thresholds in [ADR-0003](docs/adr/0003-postgres-hybrid-search.md), the reranker waits
  for an eval that asks for it, and the production plan above says what changes before a second process or user.

## Standards followed and skipped

- **Followed.** A spec before nearly every change, with OpenSpec, and a failing test committed before the code,
  with the exceptions written in each change's tasks. Conventional Commits. Decision records for the choices that
  could have gone another way. OpenTelemetry for traces. Coverage floors that fail CI, on the web app and the API.
  CI actions pinned by commit SHA, with read-only permissions and gitleaks over the full history. Images that run
  as non-root, with ports on 127.0.0.1. WCAG AA contrast, tested on the theme's colours
  ([ci.yml](.github/workflows/ci.yml), [contrast.test.ts](web/src/lib/contrast.test.ts)).
- **Skipped, and why.**
  - *By scope:* auth and more than one user, private repositories, and more than one repository at a time. This is
    a single-user tool.
  - *Until an eval asks for it:* true BM25, a reranker and incremental re-indexing.
  - *Not done, and it should be:* retention for the ledger, which keeps questions and answers with no time limit;
    and browser end-to-end tests, where component tests, a curl smoke test and checks by hand stand in.
  - *A rule kept by process, not by the platform:* a pull request merges only when CI is green. GitHub's free plan
    gives a private repository, as this one was while it was built, no branch protection.
  - *A production deployment:* the demo is one VM behind a password.

## How AI tools were used

- **Who did what.** Coding agents wrote nearly all of this code. My part was the decisions: what to build and in
  what order, which trade-offs to take, and what counts as done. I reviewed the work at the end of each milestone
  before the next began.
- **The workflow.** [AGENTS.md](AGENTS.md) and the review standard in [CONTRIBUTING.md](CONTRIBUTING.md): a spec
  first, a failing test committed before the code, and `make check` before every push, which runs every CI gate
  except the two compose smoke tests. A read-only reviewer agent ([reviewer.md](.claude/agents/reviewer.md))
  reviews each change before its pull request opens, and its findings go in the description with what it could not
  verify. When it did not run, as on the archive moves, the description says so.
- **The guards.** A hook keeps agents out of environment files
  ([test_block_env_read.py](api/tests/tooling/test_block_env_read.py)). Fixtures and golden cases may not be edited
  to make a check pass. The agents that wrote the golden questions about the demo repository had not read the
  retrieval code.
- **Do.** Give the agent a spec and a failing test, not a wish. Make it show the failure before the fix. Make every
  claim point at a test or a committed result. Keep one agent that only reads.
- **Don't.** Let an agent grade its own work. Take "the tests pass" for "it works". Let it near secrets, fixtures
  or a merged migration. Merge a line I cannot explain.
- **Where the tools fell short.** A cold read of this README by fresh agents found wrong claims, unbacked claims
  and steps that failed, and each was fixed or removed. A made-up quote passed the citation check until a review
  caught it, and the check now compares quoted code with the cited lines. A model runtime's telemetry surfaced only
  in a run on a clean clone, which led to a fix. A stubbed browser API hid an animation bug that the reviewer
  caught. I checked the pages by hand and sent work back: the embedded demo video became a button and a pop-up, a
  canned placeholder became suggested questions, and the closeness view was redrawn from mockups I chose.
- **These notes.** The reference parts of this README are generated or tested: the results tables come from the
  results files, and a test checks every relative link. The decision notes are mine: I drafted them with the agent
  from the decision records, then picked and edited them.

## What comes next

- **What I would do differently.** Measure voyage-code-4 before choosing an embedder, instead of shipping it
  unmeasured. Add questions that name an identifier to the golden set before making hybrid search the default. Give
  the compose project a name that a second checkout cannot share: today, two checkouts on one machine share its
  containers and volumes.
- **First, the measurement.** One judge model with no human labels, and small question counts. More cases and a
  second judge come before any new feature, because every later choice rests on them.
- **Then the weak spots it found.** Full-text search, and the not-found wording in
  [ADR-0006](docs/adr/0006-agent-default.md).
- **Known limits.** One repository at a time. Syntax-tree chunks only for the languages listed under "Indexing a
  repository": Markdown is cut at its headings, and other text falls back to line windows. Lines too long to embed
  are searchable by full text only. Recovery after a restart assumes one API process. The ledger keeps questions
  and answers with no time limit.
- **Caching, once search is timed.** Answering calls to Claude already use prompt caching, with one breakpoint on
  the system prompt and one on the growing conversation. One waste remains there: a run that ends in one call
  writes a cache that nothing reads ([ADR-0006](docs/adr/0006-agent-default.md)). Answers are not reused: a
  question asked twice calls the model twice. Search caches nothing. Each dense or hybrid search embeds its query
  again, and so does each request for a chunk's lines in the "Why this answer" drawer. No committed result times
  a search, so the first step is to time its parts in the retrieval eval. Then come a small in-process cache of
  query vectors, and the query's embedding run beside the full-text query, which waits for it today. A cache of
  whole search results stays out until those timings ask for it: it helps only a question asked again, word for
  word.
- **Next features, each behind a measurement.** A reranker behind a flag. The three tools as an MCP server. Then
  the production plan above, with auth and more than one repository.

## Repository map

| Path | What it holds |
|---|---|
| `api/` | The Python 3.12 FastAPI service and the `repolens` command (uv, ruff, mypy strict, pytest). |
| `web/` | The Next.js 16 app (TypeScript, Tailwind, ESLint, vitest). |
| `evals/` | The golden questions, the fixture repositories they ask about, thresholds, and measured results. |
| `openspec/` | Specs and changes. Each piece of work starts as a change with a proposal, spec deltas, a design and tasks. |
| `docs/` | Architecture decision records in `adr/`, and screenshots of the running app in `screenshots/`. |
| `.github/` | The CI workflow and the pull-request template. |
| `.claude/` | A read-only reviewer agent, and a hook that keeps coding agents out of `.env` files. |
| `scripts/` | Helper scripts used by `make` and CI. |
| `deploy/` | The demo deployment's Caddy configuration and cloud-init file. |
| `LICENSE` | The MIT licence. |

## Development

You need uv, Node 24 or later with npm, Docker, which runs the test database and gitleaks, with Compose 2.24 or
later for the stack, and jq, curl, shasum and python3, which the scripts use. `make setup` installs the
dependencies from their lockfiles. The first `make check` needs the network, to fetch gitleaks and the models.

```bash
make help
```

`make check` runs the same gates as CI, except the two compose smoke tests, which `make smoke` and
`make demo-smoke` run. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and the review standard.

`make web-test` measures V8 coverage over the source files under `web/src/`, prints the table, and fails below 97%
of statements, 93% of branches, 98% of functions and 98% of lines. Those floors are parameters, set in
[vitest.config.mts](web/vitest.config.mts), and a test keeps this sentence equal to them.

`make api-test` measures line and branch coverage over the `repolens` package, prints the table, and fails below
93% in total. That floor is a parameter, set in [pyproject.toml](api/pyproject.toml), and a test keeps this
sentence equal to it.

## Author

RepoLens is built by Arun Kumar Jayakodi: [akj.is-a.dev](https://akj.is-a.dev) and
[GitHub](https://github.com/jakthegr8). For questions, or for the live demo's password, use the
[contact section](https://akj.is-a.dev/#contact) of akj.is-a.dev.

## Licence

RepoLens is released under the MIT licence: see [LICENSE](LICENSE). The music in the demo video,
`web/public/demo/repolens-demo.mp4`, is not covered by it. It is "Inspired" by Kevin MacLeod (incompetech.com),
licensed under CC BY 4.0, and the video credits it.
