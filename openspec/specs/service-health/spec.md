# service-health Specification

## Purpose
Lets the local stack, an operator or a load balancer tell whether the RepoLens API can serve requests, including
whether its database is reachable.

## Requirements

### Requirement: Health endpoint reports database reachability

`GET /health` SHALL return 200 with `{"status": "ok", "db": "ok", "answers", "version"}` when a database round
trip succeeds within the check timeout. When it fails or times out, it SHALL return 503 with `{"status":
"degraded", "db": "unavailable", "answers", "version"}`. `answers` SHALL be "enabled" when an Anthropic API key
is set, and "no_key" otherwise.

#### Scenario: Database reachable

- **WHEN** a client calls `GET /health` and the database answers within the timeout
- **THEN** the response is 200 with `status` "ok", `db` "ok", `answers`, and the package version
- **AND** the test `api/tests/test_health.py::test_health_ok` proves it

#### Scenario: Database unreachable (negative)

- **GIVEN** the configured database does not accept connections
- **WHEN** a client calls `GET /health`
- **THEN** the response is 503 with `status` "degraded", `db` "unavailable", `answers` and the package version,
  returned within the check timeout rather than hanging
- **AND** the test `api/tests/test_health.py::test_health_db_unavailable` proves it

#### Scenario: No API key (negative)

- **GIVEN** no Anthropic API key is set, and the database is reachable
- **WHEN** a client calls `GET /health`
- **THEN** the response is 200 with `answers` "no_key"
- **AND** the test `api/tests/test_health.py::test_health_reports_no_key` proves it

#### Scenario: API key set

- **GIVEN** an Anthropic API key is set
- **WHEN** a client calls `GET /health`
- **THEN** `answers` is "enabled", and no request is made to the model's API
- **AND** the test `api/tests/test_health.py::test_health_reports_answers_enabled` proves it

### Requirement: API starts without its database

The API SHALL start and answer `GET /health` even when the database is unreachable at startup, so the stack
reports a degraded API instead of a crash loop.

#### Scenario: Startup with the database down (negative)

- **GIVEN** no database is listening at the configured address
- **WHEN** the API process starts and a client calls `GET /health`
- **THEN** the process keeps running and the response is 503
- **AND** the test `api/tests/test_health.py::test_health_db_unavailable` proves it, because it starts the
  app against an address where nothing listens
