# Proposal: m0-foundation

## Why

RepoLens needs a runnable, gated skeleton before any feature lands. Ingest, retrieval and answering are each
built test-first, so the API, the web app, the local stack and the CI gates must exist first and be green.
Then every later change starts from a known-good state, and a failing check means the new code broke it.

## What Changes

- A Python API skeleton exposes `GET /health`. The health response reports whether the database is
  reachable.
- Every API response carries a request id equal to the OpenTelemetry trace id. Every API log line is JSON and
  carries that trace id when it is written during a request.
- A Next.js web shell shows whether the API is ok, degraded or unreachable.
- A small fixture repository and a first golden set of questions are added before any retriever exists. An
  eval smoke command validates the golden set on every run.
- A docker compose stack (database, API, web) comes up healthy with one command. It binds ports to
  localhost only and runs the app containers as non-root users.
- CI gates run on every pull request:
  - OpenSpec validation and a secret scan over the full history.
  - For the API: lint, format check, strict type check and tests.
  - For the web app: lint, type check and tests.
  - The eval smoke and a compose smoke test.
- Unit tests cannot reach the network. A repo-level hook stops coding agents from reading `.env` files.

## Capabilities

### New Capabilities

- `service-health`: whether the API can serve, including database reachability.
- `observability`: request correlation across responses, logs and traces.
- `web-ui`: the browser interface. In this change it only shows API status.
- `evals`: integrity of the golden set and fixtures that RepoLens is measured against.
- `local-stack`: the one-command local deployment of database, API and web.
- `quality-gates`: the automated checks every change must pass, locally and in CI.

### Modified Capabilities

None. This is the first change.

## Out of Scope

Ingest, chunking, embeddings, retrieval, answering, the chat UI and the answer ledger. Each arrives in a later
change.

## Assumptions Taken as Defaults

- The runtimes are Python 3.12, Node 24 LTS, and Postgres 17 with pgvector 0.8.7.
- uv is pinned to 0.12.13 in CI and in the API image, so the lockfile writer and readers match.
- The compose database uses a fixed local-only password. Its port is not published, and the API and web
  ports bind to 127.0.0.1.
- Trace export is off unless `OTEL_TRACES_EXPORTER` asks for it.

## Impact

- **New API dependencies:**
  - FastAPI, uvicorn, pydantic-settings.
  - psycopg 3 with its connection pool.
  - The OpenTelemetry SDK, the FastAPI instrumentation and the OTLP exporter.
  - PyYAML.
  - Development only: ruff, mypy, pytest, pytest-socket.
- **New web dependencies:**
  - Next.js, React and Tailwind.
  - Development only: vitest and Testing Library.
- **CI cost:** about six jobs per pull request. The compose smoke takes a few minutes. Everything stays
  within the free monthly Actions allowance at the expected pace.
- **API spend:** none. No model is called in this change.
