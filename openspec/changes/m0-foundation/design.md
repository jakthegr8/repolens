# Design: m0-foundation

## Context

The repository is empty apart from `openspec/`. See proposal.md (Why) for the motivation. Later changes build
ingest, retrieval and answering inside the API and the web app created here, so the choices below are the
conventions those changes inherit.

## Goals / Non-Goals

**Goals:**

- Every gate that later changes rely on exists and is green: lint, types, tests, secret scan, spec
  validation, eval smoke, compose smoke.
- `make check` runs the same checks as CI, so a green local run predicts a green PR. The compose smoke is
  the exception: `make smoke` runs it.
- Nothing needs a secret: a clean checkout reaches green with no `.env.local`.

**Non-Goals:**

- No feature code (ingest, retrieval, answers).
- No production deployment.

## Decisions

### 1. One repository, two apps: `api/` and `web/`

The two apps share specs, evals, CI and one compose file. ADR-0001 records the stack choice.

- Rejected: separate repositories. Every feature would need two PRs and two CI setups.
- Rejected: one TypeScript service for everything. The retrieval, evals and agent work belong in Python.

### 2. Python tooling: uv, a src layout, and mypy strict

`api/src/repolens/` is the package, and tests live in `api/tests/`. The lock is committed. uv is pinned to
0.12.13 in CI and in the image so the same uv writes and reads the lock.

- Rejected: Poetry. It is slower, adds a second resolver, and the lock format differs from the one the image
  installs from.
- Rejected: pip-tools. There is no project-level lock for dev groups.

### 3. Database access: psycopg 3 with an async pool opened without waiting

The pool opens with `wait=False`, so the API starts even when Postgres is down; `/health` then reports
degraded. The health check runs `SELECT 1` under a short timeout.

- Rejected: SQLAlchemy. Retrieval queries are hand-written SQL (vector distance plus full-text rank), and an
  ORM would only wrap them.
- Rejected: asyncpg. psycopg has first-class pgvector adapters.
- Rejected: a sync driver. Answer streaming in a later change is async end to end.

### 4. The request id is the OpenTelemetry trace id

FastAPI instrumentation starts a server span for each request. A small middleware copies the span's trace id
into `X-Request-ID`, and a JSON log formatter stamps it on every record written inside the span. There is one
id, and it is the same one a trace backend shows.

- Rejected: a separate UUID request id. That is a second id to correlate, and later spans would carry the
  wrong one.
- Rejected: structlog. It would be a new dependency for what is about 25 lines of formatter.
- Export uses the standard variable `OTEL_TRACES_EXPORTER` (`none`, `console`, `otlp`), with the OTLP endpoint
  taken from the standard `OTEL_EXPORTER_OTLP_ENDPOINT`. The default is none.

### 5. One `/health` endpoint that includes the database

Locally, a single probe is enough. The production write-up splits liveness from readiness for Container Apps.

- Rejected: separate `/livez` and `/readyz` now. That is two endpoints nothing in this change uses.

### 6. The web shell reads the API server-side at request time

The home page is a server component. It fetches `${API_URL}/health` with `cache: "no-store"`, and the
browser never calls the API directly. Because `API_URL` is a runtime variable, one image works anywhere.

- Rejected: `NEXT_PUBLIC_API_URL`. It is inlined at build time, so the image would be tied to one address.
- Rejected: `rewrites` in `next.config`. These are also resolved at build time.

The streaming chat in a later change adds a route handler for browser requests.

### 7. npm for the web app

A fresh clone needs nothing beyond Node.

- Rejected: pnpm. It is one more tool to install before the first run.

### 8. Golden set: YAML validated by Pydantic, against a committed fixture repo

`evals/fixtures/tiny-shop/` is a small hand-written Python and TypeScript app. The first golden cases target
it, and they are written before any retriever exists.

- Rejected: JSON. It allows no comments next to the cases.
- Rejected: synthetic questions generated from the code. Those test the generator rather than RepoLens.

### 9. CI: one workflow, one job per gate

The workflow is hardened in three ways:
- Actions are pinned by commit SHA.
- `permissions: contents: read` applies to every job.
- `concurrency` cancels superseded runs.

gitleaks runs from its official container image over the full history (`fetch-depth: 0`).

- Rejected: the gitleaks GitHub Action. It is a wrapper with its own licence check for organisations.
- Rejected: the pre-commit framework. It is an extra dev dependency, and `make check` is already the
  local gate.

### 10. Guards for tests and agents

- **pytest-socket** blocks Python sockets in tests, with localhost allowed for Postgres. Found while building
  (2026-11-26): libpq opens its own sockets in C, so database connections bypass the guard. The spec now says
  so, and test database URLs come only from the conftest fixtures. Rejected: a hand-written
  socket patch. The plugin is maintained and needs one line of config.
- **A Python stdlib hook** in `.claude/hooks/` blocks agent reads of `.env*` files other than `.env.example`.
  It blocks on any input it cannot parse. Rejected: bash with jq. jq is not guaranteed to be installed, and a
  hook that depends on a missing tool either fails open or blocks everything.

### 11. Merging without branch protection

Branch protection is unavailable on a private free-plan repository. Until the repository is public, "merge
only when every check is green" is a process rule: checks are confirmed green before each rebase-merge.

## Risks / Trade-offs

- [TypeScript 7 (npm `latest`) may not work with Next.js 16's type checking] → Pin TypeScript 5.9 if `tsc` or
  `next build` fails, and record it as a dated note below.
- [The compose smoke builds both images on every PR, which takes minutes] → Lockfile-first image layers. Found
  while building (2026-11-26): no CI layer cache yet. Add the GitHub Actions cache only if the job grows
  past about 5 minutes.
- [gitleaks default rules can flag test fixtures] → Fixtures hold no credential-shaped strings. The planted
  token in `scripts/check-secret-scan.sh` is generated at run time and never written into this repository.
- [The DB health timeout is too short on a cold CI runner] → The timeout is a setting (default 2 s), and the
  compose healthcheck has a `start_period`.
