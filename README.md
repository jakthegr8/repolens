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
  no longer matches its recording, so a prompt change needs `make record-answers`, which cost $0.06 for the four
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
  code wrote the demo questions. The results are in [evals/results/retrieval.md](evals/results/retrieval.md),
  and they are modest. On the demo repository's 16 answerable cases, with bge-small, hit@5 is 0.69 in hybrid
  mode and 0.75 in dense mode, and full-text search is weak at 0.44. CI gates the fixture's results against
  [evals/thresholds.yaml](evals/thresholds.yaml).
- **Answer evals.** `make eval-answers` asks all 30 golden questions in agent and single-shot mode against the
  live model. Checks in code score each answer, and Claude Haiku 5.5 judges its faithfulness to the cited lines
  and which key facts it states. The results are in [evals/results/answers.md](evals/results/answers.md), from
  one run on 2026-11-26 that cost $1.07 ([ADR-0006](docs/adr/0006-agent-default.md)):
  - Agent mode stated more of the key facts: 0.90 against 0.67, a difference of +0.23 with a 95% interval of
    +0.08 to +0.39 over 24 cases.
  - It cited an expected file in 0.96 of answers against 0.83, but that interval, +0.00 to +0.25, includes
    zero. It cost $0.003 more per answer, at the same median latency of about 5 s.
  - Faithfulness was 4.7 and 4.6 of 5, and 99% of citations were valid in both modes.
  - On the 6 unanswerable questions, agent mode gave the not-found outcome 3 times and single-shot 5 times,
    a measured gap that favours single-shot. Read in the run's local ledger, which is not committed, the agent's
    other three answers also say the feature is absent, but without the sentence the outcome rule looks for.

  One model judged, with no human labels, and n is small, so these are indications, not proof.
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
