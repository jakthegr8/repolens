# quality-gates Specification

## Purpose
Keeps every change to RepoLens behind the same automated checks, locally and in CI. This includes checks that
protect secrets from both the repository and the coding agents working in it.

## Requirements

### Requirement: Every pull request runs the gate set

CI SHALL run these gates on every pull request and every push to `main`, and a run SHALL fail when any gate
fails:
- OpenSpec validation in strict mode;
- a secret scan over the full git history;
- the API's lint, format check, strict type check and tests;
- the web app's lint, type check and tests;
- the eval smoke;
- the compose smoke.

#### Scenario: All gates pass

- **WHEN** a pull request is opened against `main`
- **THEN** jobs `spec`, `secrets`, `api`, `web`, `eval-smoke` and `compose-smoke` run, and the run is green
  only if all of them pass
- **AND** the CI run on the pull request proves it

#### Scenario: A credential in history fails the scan (negative)

- **GIVEN** a throwaway repository with one commit that contains a credential-shaped token, generated at
  test time and never stored in this repository
- **WHEN** the secret scan runs with this repository's configuration
- **THEN** the scan exits non-zero
- **AND** `scripts/check-secret-scan.sh` proves it

### Requirement: Unit tests cannot reach the network

The API test suite SHALL fail any test whose Python code opens a socket to a host other than localhost.
Native libraries that open their own sockets are outside this guard; libpq, used by the database driver, is
one. Test database addresses therefore come only from fixtures that point at 127.0.0.1.

#### Scenario: External connection refused (negative)

- **WHEN** a test's Python code tries to connect to a host other than localhost
- **THEN** the connection is refused with a socket-blocked error, and the test fails
- **AND** the test `api/tests/test_no_network.py::test_external_connection_is_refused` proves it

### Requirement: Coding agents cannot read secret files

A coding agent working in this repository SHALL be blocked from reading any `.env` file other than
`.env.example`. The guard SHALL block, never allow, when it cannot read or parse the request it is checking.

#### Scenario: Reading `.env.local` is blocked (negative)

- **WHEN** an agent asks to read `.env.local`, `.env`, or `api/.env.production`
- **THEN** the guard exits with the blocking status and names the file
- **AND** the test `api/tests/tooling/test_block_env_read.py::test_env_files_blocked` proves it

#### Scenario: Reading `.env.example` is allowed

- **WHEN** an agent asks to read `.env.example`
- **THEN** the guard allows it
- **AND** the test `api/tests/tooling/test_block_env_read.py::test_env_example_allowed` proves it

#### Scenario: Unreadable request (negative)

- **WHEN** the guard receives input that is not valid JSON
- **THEN** it blocks
- **AND** the test `api/tests/tooling/test_block_env_read.py::test_malformed_input_blocks` proves it

### Requirement: Only one module imports the Claude SDK

The API lint gate SHALL fail when any module other than `repolens/llm.py` imports `anthropic`.

#### Scenario: An import outside the client module (negative)

- **WHEN** ruff, with the API's configuration, checks `import anthropic` as `src/repolens/other.py`
- **THEN** it reports the banned import, and the same text checked as `src/repolens/llm.py` passes
- **AND** `api/tests/tooling/test_banned_imports.py::test_sdk_import_confined` proves it

### Requirement: Recorded answers replay offline and fail on drift

CI SHALL replay the recorded answers through the Claude SDK, with no network and no key. A replay SHALL fail when
a request RepoLens builds differs from its recording, naming the first difference and the command that records
again.

#### Scenario: Replay passes

- **WHEN** the API tests run without a key
- **THEN** each recorded run is rebuilt, and its answer, citations and usage match the recording
- **AND** `api/tests/answering/test_recordings.py::test_recordings_replay` proves it

#### Scenario: A changed prompt without a new recording (negative)

- **GIVEN** a system prompt changed after the recordings were made
- **WHEN** the replay runs
- **THEN** it fails, naming the first differing request field and `make record-answers`
- **AND** `api/tests/answering/test_recordings.py::test_drift_fails_replay` proves it

### Requirement: The web tests fail below a coverage floor

`make web-test` SHALL run the web tests with V8 coverage over every file under `web/src/`, leaving out only test
files and test data. It SHALL fail when statement, branch, function or line coverage falls below its floor. The
floors are parameters, set in `web/vitest.config.mts`.

#### Scenario: Every source file is measured

- **WHEN** the web test configuration is read
- **THEN** coverage uses the V8 provider, includes `src/**/*.{ts,tsx}`, excludes only the test files and
  `src/lib/events.fixture.ts`, sets a floor for each of the four metrics, and the `test` script runs with coverage
- **AND** `web/vitest.config.test.ts` ("measures every source file against four floors") proves it

#### Scenario: Coverage below a floor (negative)

- **GIVEN** a run of one test file alone, which leaves most of `web/src/` unrun
- **WHEN** it runs with the same configuration
- **THEN** vitest exits non-zero and names a metric below its floor
- **AND** `web/vitest.config.test.ts` ("fails a run that covers too little") proves it

### Requirement: The API tests fail below a coverage floor

`make api-test` SHALL run the API tests with line and branch coverage over the whole `repolens` package. It SHALL
fail when the total coverage falls below its floor. The floor is a parameter, set in `api/pyproject.toml`.

#### Scenario: The whole package is measured

- **WHEN** the API's test configuration is read
- **THEN** coverage measures the `repolens` package with branches, omits nothing, sets a floor above 0 and at most
  100, and the `api-test` recipe runs pytest with coverage
- **AND** `api/tests/tooling/test_coverage_gate.py::test_whole_package_is_measured_against_a_floor` proves it

#### Scenario: Coverage below the floor (negative)

- **GIVEN** a run of one test file alone, which leaves most of the package unrun
- **WHEN** it runs with the same configuration
- **THEN** pytest exits non-zero and says that the required coverage was not reached
- **AND** `api/tests/tooling/test_coverage_gate.py::test_a_run_that_covers_too_little_fails` proves it

### Requirement: The secret scan reads the history from a clone or a worktree

`make secrets` SHALL scan the full git history of the checkout it runs in, whether that checkout is a clone or a
git worktree. It SHALL fail when gitleaks fails, and when gitleaks does not report that it scanned at least one
commit.

#### Scenario: A credential in a worktree's history fails the scan (negative)

- **GIVEN** a worktree of a throwaway repository whose one commit contains a credential-shaped token, generated at
  test time and never stored in this repository
- **WHEN** the secret scan runs in the worktree
- **THEN** the scan exits non-zero and reports the one leak
- **AND** `scripts/check-secret-scan.sh` proves it

#### Scenario: A scan of no commits fails (negative)

- **GIVEN** a throwaway repository with no commits, from which gitleaks scans 0 commits and exits 0
- **WHEN** the secret scan runs on it
- **THEN** the scan exits non-zero and says that it scanned no commits
- **AND** `scripts/check-secret-scan.sh` proves it

#### Scenario: This repository's history is scanned

- **WHEN** `make secrets` runs in a clone or a worktree of this repository
- **THEN** gitleaks reports more than 0 commits scanned and no leaks, and the target passes
- **AND** `make secrets` proves it: in CI's `secrets` job from a clone, and in `make check` from a worktree
