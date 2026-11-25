# Tasks: m0-foundation

Each numbered group lands as one pull request.

## 1. Repository foundation (PR `chore/repo-foundation`)

- [x] 1.1 Add `.gitignore`, `.env.example`, `Makefile`, a README that claims only what exists, and ADR-0001 (stack). verify: `make help` lists every target, and `git status` shows no ignored artifact tracked.
- [x] 1.2 Add `AGENTS.md`, a `CLAUDE.md` that imports it, `CONTRIBUTING.md` with the review standard for AI-written code, and the PR template. verify: every command named in `AGENTS.md` exists in the `Makefile`.
- [x] 1.3 Add the read-only reviewer agent (`.claude/agents/reviewer.md`) and the `.env*` read guard (`.claude/settings.json`, `.claude/hooks/block_env_read.py`). verify: `api/tests/tooling/test_block_env_read.py` passes (it lands with group 2's pytest setup and is run by hand in this group).
- [x] 1.4 Add the CI workflow with jobs `spec` (OpenSpec strict validation) and `secrets` (gitleaks over full history), plus `scripts/check-secret-scan.sh`. verify: both jobs are green on the PR, and the script exits 0 because the scan fails on its planted token.

## 2. API skeleton (PR `feat/api-skeleton`)

- [x] 2.1 Create the uv project (`api/pyproject.toml`, lock, Python 3.12 pin) with ruff, mypy strict, pytest and pytest-socket configured. verify: `uv sync --locked` then `uv run pytest` runs, and `test_no_network.py::test_external_connection_is_refused` passes.
- [x] 2.2 Write the failing tests first: `test_health.py` (ok and unavailable), `test_request_id.py` (fresh id, traceparent, malformed header, log line inside and outside a request) and `test_telemetry.py` (no exporter by default, unknown exporter rejected). verify: they fail before 2.3, and the failing commit lands first.
- [x] 2.3 Implement settings, the async pool, the app factory with `/health`, the OpenTelemetry bootstrap, the request-id middleware and the JSON formatter. verify: all API tests pass, and `ruff check`, `ruff format --check` and `mypy` are clean.
- [x] 2.4 Add CI job `api`. It runs the same make targets as a local run: `make api-lint`, `make api-types`, and `make api-test`, which starts its own pgvector container. verify: the job is green on the PR.

## 3. Web shell (PR `feat/web-shell`)

- [x] 3.1 Scaffold Next.js 16 with TypeScript, Tailwind 4, ESLint and vitest with Testing Library. verify: `npm run lint`, `npm run typecheck` and `npm test` run.
- [x] 3.2 Write the failing tests first: `src/lib/api.test.ts` (ok, 503 degraded, network failure, malformed body) and `src/components/HealthBadge.test.tsx` (ok, degraded, unavailable). verify: they fail before 3.3.
- [x] 3.3 Implement `getApiHealth`, `HealthBadge` and the home page. verify: the web tests pass, and lint and typecheck are clean.
- [x] 3.4 Add CI job `web` (npm ci, lint, typecheck, test). verify: the job is green on the PR.

## 4. Golden set (PR `test/golden-set`)

- [x] 4.1 Write the failing tests first in `api/tests/evals/test_golden.py`: the committed set is valid; duplicate ids, a missing expected file and an unknown target are rejected; an unanswerable case needs no files. verify: they fail before 4.2.
- [x] 4.2 Add the `evals/fixtures/tiny-shop/` fixture, ten cases in `evals/golden.yaml` (eight answerable, two not), the loader and `python -m repolens.evals smoke`. verify: the eval tests pass, and the smoke prints the case count.
- [x] 4.3 Add CI job `eval-smoke` and the `make eval-smoke` target. verify: the job is green on the PR.

## 5. Local stack (PR `build/compose`)

- [x] 5.1 Write `scripts/compose-smoke.sh` first. It runs `up --wait`, checks that `/health` is ok and the home page contains "RepoLens", checks loopback-only ports with no DB port, checks non-root users, then stops the DB and checks for 503 and the degraded page, then runs `down -v`. verify: it fails while no compose file exists.
- [x] 5.2 Add the multi-stage, non-root `api/Dockerfile` and `web/Dockerfile` with healthchecks, the `.dockerignore` files and `docker-compose.yml`. verify: `make smoke` passes locally.
- [x] 5.3 Add CI job `compose-smoke`. verify: the job is green on the PR.
- [x] 5.4 Check the running shell in a browser: "API ok", then "API degraded: database unavailable" with the DB stopped. verify: screenshots of both states.

## Workflow follow-up

- Archive this change once every group is merged and the milestone review is done.
- Draft the next change (ingest) for review at the milestone checkpoint.

## Notes

- 2026-11-26, review of groups 1 and 2 by the read-only reviewer agent. What changed:
  - Task 2.4 now uses the same make targets as a local run, instead of a CI service container, so local
    and CI cannot drift.
  - The test-database wait is capped at 60 s.
  - The no-network requirement is narrowed to Python sockets, because libpq opens its own (design 10).
  - Two findings were checked and dropped:
    - "Dubious ownership" in the gitleaks container does not happen: the image sets
      `safe.directory='*'`.
    - `make help` already lists itself.
- 2026-11-26, review of groups 3 to 5. What changed:
  - A missing-field golden test was added. It forced validation errors onto one line that names the field.
  - The compose smoke now captures pages before it greps them, so a SIGPIPE under `pipefail` can no
    longer fail a correct page.
  - The smoke also asserts that api and web each publish a loopback port, so the port checks cannot
    pass vacuously.
  - The compose-smoke CI job is capped at 15 minutes.
  - Dropped: the leftover scaffold comment in `next.config.ts` flagged for group 3. Group 5 already
    removes it.
- 2026-11-26, task 5.4, checked live in the browser pane against `docker compose up`:
  - The home page showed "API ok".
  - With the DB stopped it first showed "Checking the API…" (the Suspense fallback during the 2 s DB
    check), then "API degraded: database unavailable".
  - After the DB restarted, `/health` returned 200 within about 2 s.
  - Screenshots were taken in the pane and not saved to the repository.
- 2026-11-26, landed. Each group merged by pull request, and every CI job passed on GitHub before its merge:
  #1 foundation, #2 API, #3 web, #4 golden set, #5 local stack. The jobs were spec, secrets, api, web,
  eval-smoke and compose-smoke.
