# RepoLens

[![ci](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml/badge.svg)](https://github.com/jakthegr8/repolens/actions/workflows/ci.yml)

Ask questions about a codebase and get answers that cite the exact files and lines they come from.

**Status: foundation.** This README describes only what exists, and it grows with each change. The API, the
web app, the evals and the local stack arrive in the next changes.

## Repository map

| Path | What it holds |
|---|---|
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
