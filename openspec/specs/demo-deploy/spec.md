# demo-deploy Specification

## Purpose
Runs the local stack on one VM for a public demo, behind an HTTPS proxy that asks for a password, with
nothing else of the VM exposed and no folder of the VM indexed.

## Requirements

### Requirement: Only the password-protected HTTPS proxy faces the network

With `compose.demo.yml`, only Caddy SHALL publish ports beyond 127.0.0.1. Caddy SHALL serve the web app over HTTPS
only, redirect plain HTTP to HTTPS, answer 401 to a request without the demo's credentials, answer 413 to a body
over 2 MB, and add HSTS, `nosniff` and `Referrer-Policy` headers. The web app SHALL serve the demo's host name, and
SHALL still refuse a request from another site.

#### Scenario: A visitor without the password (negative)

- **GIVEN** the demo overlay is up under `demo.localhost`
- **WHEN** a request arrives with no credentials, or with a wrong password
- **THEN** Caddy answers 401, and the request never reaches the web app
- **AND** `scripts/demo-smoke.sh` proves it

#### Scenario: A visitor with the password

- **WHEN** a request with the demo's credentials asks for `/` and for `/api/repos/current`
- **THEN** the home page loads with HSTS, `nosniff` and the web app's Content-Security-Policy, and the API's own
  404 comes back through the guard, not the guard's 403
- **AND** `scripts/demo-smoke.sh` proves it

#### Scenario: Plain HTTP (negative)

- **WHEN** a request arrives over plain HTTP
- **THEN** Caddy redirects it to HTTPS with 308
- **AND** `scripts/demo-smoke.sh` proves it

#### Scenario: A page on another site, or a body over the cap (negative)

- **WHEN** a request with the demo's credentials posts to `/api/ask`, either with an `Origin` from another site or
  with a 3 MB body
- **THEN** the web app answers 403 to the first, and Caddy answers 413 to the second
- **AND** `scripts/demo-smoke.sh` proves it

#### Scenario: A port beyond the proxy (negative)

- **WHEN** the demo overlay is up
- **THEN** only Caddy publishes beyond 127.0.0.1, the API and the web app publish on 127.0.0.1 only, and the
  database publishes nothing
- **AND** `scripts/demo-smoke.sh` proves it

### Requirement: The demo indexes no folder of the VM, and survives a reboot

With `compose.demo.yml`, the API SHALL see an empty `/sources`, SHALL ingest within lower caps on a clone's size
and fetch time and on the number of files, and SHALL run within a memory limit. The database, the API, the web app
and Caddy SHALL restart after a reboot or a crash, and the one-shot migration SHALL NOT.

#### Scenario: A folder of the VM (negative)

- **WHEN** a visitor with the password asks to ingest a folder, such as `deploy`
- **THEN** the API answers 400, because `/sources` is empty
- **AND** `scripts/demo-smoke.sh` proves it

#### Scenario: The caps and the restart policies

- **WHEN** the demo overlay is up
- **THEN** the API's settings carry the lower caps and its memory limit; `db`, `api`, `web` and `caddy` restart
  unless stopped; and `migrate` has no restart policy
- **AND** `scripts/demo-smoke.sh` proves it
