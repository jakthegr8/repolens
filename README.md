# RepoLens

[![ci](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml/badge.svg)](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml)

Ask questions about a codebase and get answers that cite the exact files and lines they come from.

**Status: indexing and keyless search.** This README describes only what exists, and it grows with each
change. Answers written by a model arrive in the next change.

## Quickstart

You need Docker. No API key or `.env` file is required.

```bash
docker compose up --build --wait
```

Open http://localhost:3000 to see whether the API and its database are healthy. Then index a public GitHub
repository and search it:

```bash
curl -X POST localhost:8000/repos -H 'content-type: application/json' \
  -d '{"source": "https://github.com/fastapi/full-stack-fastapi-template"}'
curl localhost:8000/repos/current
curl -X POST localhost:8000/search -H 'content-type: application/json' \
  -d '{"q": "how is the access token created"}'
```

To index a local folder instead, start the stack with `REPOLENS_SOURCES=/path/to/parent`. That folder is
mounted read-only at `/sources`, and `{"source": "<folder name>"}` indexes one folder inside it. Stop the stack
with `docker compose down`.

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
- **One index at a time.** An ingest runs in the background and replaces the previous index in one
  transaction. A failure leaves the previous index searchable, and `GET /repos/current` reports both.
- **Retrieval evals.** The golden set holds 22 questions: 10 about a small fixture app, and 12 about the
  demo repository at a pinned commit, written by an agent that had not read the retrieval code. The results
  are in [evals/results/retrieval.md](evals/results/retrieval.md), and they are modest. On the demo
  repository, hit@5 is 0.70 in hybrid and dense modes, and full-text search is weak. CI gates the fixture's
  results against [evals/thresholds.yaml](evals/thresholds.yaml).
- **Observability.** Every response carries `X-Request-ID`, the request's OpenTelemetry trace id, and every
  log line is JSON carrying the same id. Ingest phases are traced. Logs and spans are built from ids, paths,
  counts and durations, and a test checks that no file content or query text reaches them.
- **The compose stack.** Postgres with pgvector, the API and the web app:
  - multi-stage images that run as non-root users;
  - a healthcheck on each service;
  - ports bound to 127.0.0.1, with none published for the database;
  - an API image that needs no network for its model, its grammars or gitleaks.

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
