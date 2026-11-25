# RepoLens

[![ci](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml/badge.svg)](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml)

Ask questions about a codebase and get answers that cite the exact files and lines they come from.

**Status: foundation.** This README describes only what exists, and it grows with each change. Indexing,
search and answers arrive in the next changes.

## Quickstart

You need Docker. No API key or `.env` file is required.

```bash
docker compose up --build --wait
```

Open http://localhost:3000. The home page shows whether the API and its database are healthy. Stop the stack
with `docker compose down`.

## What exists

- An API skeleton. `GET /health` reports whether the database answers, returning 200 when it does and 503
  when it does not.
- Every response carries `X-Request-ID`, which is the request's OpenTelemetry trace id.
- Every log line is JSON and carries that same id.
- A web shell whose home page shows whether the API is ok, degraded or unreachable.
- A first golden set: ten questions about a small fixture app, two of them deliberately unanswerable. They
  were written before any retriever exists. Each CI run validates them against the fixture.
- A compose stack of Postgres with pgvector, the API and the web app. The images are multi-stage and run
  as non-root users. Each service has a healthcheck. Ports are bound to 127.0.0.1, and the database
  publishes none.

## Repository map

| Path | What it holds |
|---|---|
| `api/` | The Python 3.12 FastAPI service (uv, ruff, mypy strict, pytest). |
| `web/` | The Next.js 16 app (TypeScript, Tailwind, ESLint, vitest). |
| `evals/` | The golden questions (`golden.yaml`), and the fixture repositories they are asked about. |
| `openspec/` | Specs and changes. Each piece of work starts as a change with a proposal, spec deltas, a design and tasks. |
| `docs/adr/` | Architecture decision records. |
| `.github/` | The CI workflow and the pull-request template. |
| `.claude/` | A read-only reviewer agent, and a hook that keeps coding agents out of `.env` files. |
| `scripts/` | Helper scripts used by `make` and CI. |

## Development

```bash
make help
```

`make check` runs the same gates as CI, except the compose smoke test. See [CONTRIBUTING.md](CONTRIBUTING.md)
for the workflow and the review standard.
