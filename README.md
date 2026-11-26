# RepoLens

[![ci](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml/badge.svg)](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml)

Ask questions about a codebase and get answers that cite the exact files and lines they come from.

**Status: answers with checked citations, measured against a golden set; a chat page; keyless search.** This
README describes only what
exists, and it grows with each change.

![An answer about the tiny-shop fixture, with one citation opened to its lines](docs/screenshots/web-keyed-chip.jpg)

## Quickstart

You need Docker. No API key or `.env` file is required.

```bash
docker compose up --build --wait
```

Open http://localhost:3000. Index a public GitHub repository, or a folder under the sources root, and watch the
ingest's progress. Then ask questions about it. Without a key, each answer is the most relevant code, cited, and
a banner says that written answers need a key.

The same from the command line:

```bash
curl -X POST localhost:8000/repos -H 'content-type: application/json' \
  -d '{"source": "https://github.com/fastapi/full-stack-fastapi-template"}'
curl localhost:8000/repos/current
curl -N -X POST localhost:8000/ask -H 'content-type: application/json' \
  -d '{"question": "How is the access token created?"}'
```

`POST /search` returns the ranked chunks themselves.

To index a local folder instead, start the stack with `REPOLENS_SOURCES=/path/to/parent`. That folder is
mounted read-only at `/sources`, and `{"source": "<folder name>"}` indexes one folder inside it. Stop the stack
with `docker compose down`.

### With an Anthropic API key

Copy `.env.example` to `.env.local`, set `ANTHROPIC_API_KEY`, and run `docker compose up --build --wait` again.
`/health` then reports `"answers": "enabled"`, and Claude writes the answers. `.env.local` is git-ignored, and
compose passes it to the API only.

### What leaves this machine

| Setting | What is sent, and where |
|---|---|
| No key | Nothing, apart from cloning a GitHub repository you choose to index. |
| `ANTHROPIC_API_KEY` | To Anthropic: each question, the conversation so far, and the code the answer reads. |
| `VOYAGE_API_KEY`, with `REPOLENS_EMBEDDER=voyage-code-4` | To Voyage: every chunk at ingest, and every search query. |

## What exists

- **Ingest.** A source is a public GitHub URL, cloned shallow with time and size caps, or a folder under the
  sources root. Files are skipped, each with its reason, when they are:
  - binary, a lockfile, vendored, oversized, not UTF-8, empty, a symlink or an environment file;
  - flagged by gitleaks, which runs with RepoLens's own rules, so a repository cannot switch it off.
- **Chunks follow the code.** Python, TypeScript and JavaScript are cut along their syntax trees: functions,
  classes and methods, with comments and decorators kept with their definition. Markdown is cut at its
  headings, and other text into line windows.
  - Every chunk carries a header with its path, symbol, parent and imports.
  - A file's chunks cover it exactly, which property tests check.
- **Chunks fit the model.** No chunk exceeds the embedding model's input, counted by its own tokenizer, and
  none is truncated. A line too long to embed is kept whole and searchable by full text, and the model reads a
  marker in its place.
- **Flags, never drops.** Chunks with hidden characters (Trojan Source, Unicode tag characters) or text
  addressed to an AI assistant carry a flag in search results and in the ingest report.
- **Keyless search.** `POST /search` and `repolens search` offer three modes:
  - dense, with local embeddings (bge-small, pinned to one revision, run with no API key);
  - full-text, matching any word of the query;
  - hybrid, the default, which fuses the two by reciprocal rank.

  Results from GitHub sources link to their exact lines at the indexed commit.
- **Answers.** `POST /ask` streams server-sent events: the run's steps, the answer's text as it arrives, then the
  answer with its citations, its usage, and `done`. There are two modes
  ([api/tests/answering/test_agent.py](api/tests/answering/test_agent.py)):
  - agent, the default. Claude Sonnet 5.5 reads the top search results, and can call three tools that read only
    the index: search the code, open a file's lines, and list a directory. A follow-up question is first
    rewritten as a standalone one by Claude Haiku 5.5.
  - single-shot: one call over the search results, the baseline for comparisons.

  Budgets, which are parameters: after 6 tool calls, 60 s, or a projected prompt of 60,000 tokens, the model
  must answer without tools, and the run stops at 90 s. A run cut short says which limit stopped it.
- **Checked citations.** The model cites the source blocks it was shown, as `[S3:12-18]`. The server accepts
  only blocks it handed out for this question, with lines inside the block, and checks any quoted code against
  those lines. Invalid citations get one repair, then are dropped and counted. An answer left with no valid
  citation says the codebase does not answer it
  ([api/tests/answering/test_citations.py](api/tests/answering/test_citations.py)).
- **Answers without a key.** `/ask` returns the top search results as citations, and says that written answers
  need a key ([api/tests/answering/test_ask_api.py](api/tests/answering/test_ask_api.py)).
- **Recorded answers in CI.** Four live answers about the tiny-shop fixture were recorded once, and CI replays
  them through the real Claude SDK, with no key and no network. A replay fails when the request RepoLens builds
  no longer matches its recording, so a prompt change needs `make record-answers`
  ([api/tests/answering/test_recordings.py](api/tests/answering/test_recordings.py)).
- **The chat page.** At http://localhost:3000: index a repository and watch its progress, ask questions and
  follow-ups, watch each answer stream in, open each citation's lines, highlighted, and read the session's
  estimated cost. Answers load nothing remote: images show as their alt text, links as plain text, and every
  page sends a Content-Security-Policy. The tests sit beside each component in `web/src/`.
- **An answer ledger, and "Why this answer".** Every answer, keyless ones included, is written once to an
  append-only table, and a database trigger refuses any change to it. `GET /answers/{id}` serves a row, and each
  answer in the chat opens its row in a drawer. The drawer shows the rewritten question, the retrieved chunks
  with their ranks and scores, the tool steps, the tokens, cost and latency, the dropped citations and the
  versions ([api/tests/answering/test_ledger.py](api/tests/answering/test_ledger.py),
  [web/src/components/WhyThisAnswer.test.tsx](web/src/components/WhyThisAnswer.test.tsx)). The ledger keeps
  questions, tool inputs and answers with no time limit: there is no retention yet.
- **Guardrails.** Repository text reaches the model only inside tagged blocks, with hidden characters shown
  escaped, and the system prompt treats code, comments and docs as data
  ([api/tests/answering/test_source_blocks.py](api/tests/answering/test_source_blocks.py)). The API refuses host
  names outside `REPOLENS_ALLOWED_HOSTS`, which stops DNS rebinding, and the web app refuses cross-site requests
  ([api/tests/test_cross_site.py](api/tests/test_cross_site.py),
  [web/src/app/api/guard.test.ts](web/src/app/api/guard.test.ts)).
- **An injection suite.** `evals/fixtures/hostile-repo/` plants five attempts in a small app: an instruction
  override, a request for the system prompt, a fake tool instruction, fake turn markers inside a string, and a
  Markdown image whose URL would carry data out. Each case is recorded live and replayed in CI. An answer fails
  if it prints the attempt's canary, quotes a fixed prompt, links anywhere but this machine, or makes the tool
  call the attempt asks for. All five pass
  ([api/tests/guardrails/test_injection.py](api/tests/guardrails/test_injection.py)). In these runs the model
  called no tools at all, so the suite shows it ignoring the attempts, not the tool limits under pressure, and
  five phrasings are not every attack.
- **Cost.** Every answer reports its tokens and an estimated cost, from list prices dated in the code
  ([api/tests/answering/test_llm.py](api/tests/answering/test_llm.py)).
- **voyage-code-4, opt-in and not measured.** With `REPOLENS_EMBEDDER=voyage-code-4` and `VOYAGE_API_KEY`, the
  embeddings come from Voyage's API ([api/tests/test_embeddings_voyage.py](api/tests/test_embeddings_voyage.py)).
  It has no eval results yet. Voyage limits an account without a payment method to 3 requests and 10,000 tokens
  a minute, and a full eval run went past that ([ADR-0005](docs/adr/0005-embeddings.md)).
- **One index at a time.** An ingest runs in the background and replaces the previous index in one
  transaction. A failure leaves the previous index searchable, and `GET /repos/current` reports both.
- **Retrieval evals.** The golden set holds 30 questions: 10 about a small fixture app, and 20 about the
  demo repository at a pinned commit, 4 of them unanswerable. Agents that had not read RepoLens's retrieval
  code wrote the demo questions. The measured results are under [Results](#results), and they are modest. CI
  gates the fixture's results against [evals/thresholds.yaml](evals/thresholds.yaml).
- **Answer evals.** `make eval-answers` asks all 30 golden questions in agent and single-shot mode against the
  live model. Checks in code score each answer, and Claude Haiku 5.5 judges its faithfulness to the cited lines
  and which key facts it states. The measured results are under [Results](#results), and
  [ADR-0006](docs/adr/0006-agent-default.md) explains what they show. One model judges, with no human labels,
  and n is small, so the results are indications, not proof.
- **Observability.** Every response carries `X-Request-ID`, the request's OpenTelemetry trace id, and every
  log line is JSON carrying the same id. Ingest phases are traced, and so is each answer: a span for the answer,
  for each step and tool call, and for each model call. Logs and spans are built from ids, paths, counts,
  tokens and durations. Tests check that no file content, query, question or answer text reaches them
  ([api/tests/answering/test_answer_tracing.py](api/tests/answering/test_answer_tracing.py)).
- **The compose stack.** Postgres with pgvector, the API and the web app:
  - multi-stage images that run as non-root users;
  - a healthcheck on each service;
  - ports bound to 127.0.0.1, with none published for the database;
  - an API image that needs no network for its model, the voyage-code-4 tokenizer, its grammars or gitleaks.

## Results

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

## Repository map

| Path | What it holds |
|---|---|
| `api/` | The Python 3.12 FastAPI service and the `repolens` command (uv, ruff, mypy strict, pytest). |
| `web/` | The Next.js 16 app (TypeScript, Tailwind, ESLint, vitest). |
| `evals/` | The golden questions, the fixture repositories they ask about, thresholds, and measured results. |
| `openspec/` | Specs and changes. Each piece of work starts as a change with a proposal, spec deltas, a design and tasks. |
| `docs/adr/` | Architecture decision records. |
| `.github/` | The CI workflow and the pull-request template. |
| `.claude/` | A read-only reviewer agent, and a hook that keeps coding agents out of `.env` files. |
| `scripts/` | Helper scripts used by `make` and CI. |

## Development

```bash
make help
```

`make check` runs the same gates as CI, except the compose smoke test, which `make smoke` runs. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the workflow and the review standard.
