# ADR-0001: Python API and Next.js UI over one Postgres

Status: accepted, 2026-11-26

## Context

RepoLens parses source code, embeds it, retrieves from it, runs an agent loop over it and measures itself
with evals. It also needs a browser UI that streams answers and shows highlighted source for every citation.

## Decision

- The API is Python 3.12 with FastAPI.
- The UI is Next.js (App Router, TypeScript).
- Postgres 17 with pgvector is the only datastore.
- Docker compose runs all three.

## Options considered

- **TypeScript end to end** (Fastify, or Next.js route handlers). Rejected: the code-parsing bindings, the local
  embedding runtimes, the eval tooling and the agent frameworks RepoLens relies on are strongest in Python.
- **Python with a Python UI** (Streamlit, Gradio). Rejected: quick to build, but a poor fit for a designed,
  streaming, citation-heavy interface.
- **A dedicated vector database beside Postgres.** Rejected: one database keeps vectors, full-text search and
  chunk metadata together, and runs as one container. (Amended 2026-11-26: dense and full-text search are two
  queries, each joined to the chunk metadata, and fused in Python.)

## Consequences

- There are two toolchains (uv and npm) and two test runners.
- The apps meet at a typed boundary: JSON over HTTP, and server-sent events.

## Would change if

- The team standardised on one language for every service.
- The vector index outgrew Postgres: tens of millions of vectors, or ANN query latency becoming the
  bottleneck.
