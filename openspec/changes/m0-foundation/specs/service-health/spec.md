# Spec Delta: service-health

## Purpose

Lets the local stack, an operator or a load balancer tell whether the RepoLens API can serve requests, including
whether its database is reachable.

## ADDED Requirements

### Requirement: Health endpoint reports database reachability

The API SHALL expose `GET /health`. When a database round trip succeeds within the check timeout it SHALL
return HTTP 200 with JSON `{"status": "ok", "db": "ok", "version": <string>}`. When the round trip fails or
times out it SHALL return HTTP 503 with `{"status": "degraded", "db": "unavailable", "version": <string>}`.

#### Scenario: Database reachable

- **WHEN** a client calls `GET /health` and the database answers within the timeout
- **THEN** the response is 200 with `status` "ok", `db` "ok" and the package version
- **AND** the test `api/tests/test_health.py::test_health_ok` proves it

#### Scenario: Database unreachable (negative)

- **GIVEN** the configured database does not accept connections
- **WHEN** a client calls `GET /health`
- **THEN** the response is 503 with `status` "degraded" and `db` "unavailable", returned within the check
  timeout rather than hanging
- **AND** the test `api/tests/test_health.py::test_health_db_unavailable` proves it

### Requirement: API starts without its database

The API SHALL start and answer `GET /health` even when the database is unreachable at startup, so the stack
reports a degraded API instead of a crash loop.

#### Scenario: Startup with the database down (negative)

- **GIVEN** no database is listening at the configured address
- **WHEN** the API process starts and a client calls `GET /health`
- **THEN** the process keeps running and the response is 503
- **AND** the test `api/tests/test_health.py::test_health_db_unavailable` proves it, because it starts the
  app against an address where nothing listens
