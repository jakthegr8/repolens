# Spec Delta: local-stack

## Purpose

Lets anyone run the whole RepoLens stack (database, API, web) on one machine with one command and no secrets,
exposed only to that machine.

## ADDED Requirements

### Requirement: One command brings the stack up healthy

Running `docker compose up --wait` from a clean checkout, with no `.env.local`, SHALL start the database, the
API and the web app, and return only when all three report healthy.

#### Scenario: Clean start

- **GIVEN** a clean checkout with no `.env.local`
- **WHEN** `docker compose up --wait --build` runs
- **THEN** it returns success, the API's `/health` returns `status` "ok", and the web home page is served and
  contains "RepoLens"
- **AND** `scripts/compose-smoke.sh` proves it

#### Scenario: Database stops while the stack runs (negative)

- **GIVEN** the stack is up and healthy
- **WHEN** the database container is stopped
- **THEN** the API stays up and `/health` returns 503 within its timeout
- **AND** the web home page shows "API degraded: database unavailable"
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: The stack is reachable only from the local machine

The API and the web app SHALL publish their ports on 127.0.0.1 only. The database SHALL publish no port.

#### Scenario: No port on a public interface (negative)

- **WHEN** the stack is up
- **THEN** every published port of the API and the web app is bound to 127.0.0.1, and the database has no
  published port
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: App containers run without root

The API and web containers SHALL run their processes as a non-root user.

#### Scenario: No root process (negative)

- **WHEN** the stack is up
- **THEN** `id -u` inside the API and web containers is not 0
- **AND** `scripts/compose-smoke.sh` proves it
