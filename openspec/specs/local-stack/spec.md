# local-stack Specification

## Purpose
Lets anyone run the whole RepoLens stack (database, API, web) on one machine with one command and no secrets,
exposed only to that machine.

## Requirements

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

### Requirement: Local sources are mounted read-only

The compose stack SHALL mount the host folder named by `REPOLENS_SOURCES` (default: the repository itself) at
`/sources` in the API container, read-only. `/sources` SHALL be the only local root the API accepts.

#### Scenario: Ingest a mounted folder

- **GIVEN** `REPOLENS_SOURCES` pointing at a temporary copy of tiny-shop, with a planted run-time token, a
  hostile `.gitleaks.toml` and a `gitleaks:allow` comment
- **WHEN** the stack is up and `/sources` is ingested
- **THEN** the ingest reaches ready, and the token's file is skipped with reason "secret"
- **AND** `scripts/compose-smoke.sh` proves it

#### Scenario: Sources cannot be written (negative)

- **WHEN** a process in the API container tries to create a file under `/sources`
- **THEN** the write fails
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: Ingest needs no download at run time

The API image SHALL contain git, gitleaks, the default embedding model, the voyage-code-4 tokenizer and the
parser grammars. Ingest and search SHALL then need no network, apart from a hosted embedder's own API. The
grammars come inside their Python packages. The image SHALL set the model cache to the model files, and SHALL
tell the model loader to stay offline.

#### Scenario: Offline check (negative)

- **WHEN** the API image runs with `docker run --network none`, loading the embedder, the voyage-code-4 tokenizer
  and the four grammars, and running `gitleaks version`
- **THEN** each one loads or runs from files in the image. A download attempt would fail without a network,
  so a pass proves none was needed.
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: The stack answers in search mode without keys

Compose SHALL give the API the keys in `.env.local` when that file exists, and SHALL start the stack without it.
Without an Anthropic API key, `/ask` SHALL answer in search mode.

#### Scenario: The stack with no keys (negative)

- **GIVEN** no key reaches the API: a clean checkout with no `.env.local`, or the smoke's override, which blanks
  both keys
- **WHEN** the stack is up and tiny-shop is ingested
- **THEN** `/health` reports `answers` "no_key", and `/ask` streams a `search` answer that ends in `done`
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: Other websites cannot drive the stack

The API SHALL refuse requests whose `Host` is outside `REPOLENS_ALLOWED_HOSTS`, and JSON bodies sent without a
JSON content type. The web app's proxy routes SHALL refuse a body that is not JSON, an `Origin` from another
site, and a `Host` outside the local names and the names listed in `WEB_ALLOWED_HOSTS`.

#### Scenario: A rebound host name reaches the API (negative)

- **WHEN** a request arrives with `Host: attacker.example:8000`
- **THEN** the API refuses it with 400, and no handler runs
- **AND** `api/tests/test_cross_site.py::test_untrusted_host_refused` proves it

#### Scenario: A body with no JSON content type (negative)

- **WHEN** `POST /repos` or `POST /ask` arrives with a JSON body sent as `text/plain`, or with no content type
- **THEN** the API answers 422, and starts neither an ingest nor a model call
- **AND** `api/tests/test_cross_site.py::test_non_json_posts_refused` proves it

#### Scenario: A cross-site page posts to the web app (negative)

- **WHEN** `POST /api/ask` or `POST /api/repos` arrives with an `Origin` from another site, a `text/plain` body,
  or a `Host` outside the local names
- **THEN** the route answers 403, 415 or 403, and forwards nothing to the API
- **AND** `web/src/app/api/guard.test.ts` ("refuses cross-site requests") proves it

#### Scenario: A host name the operator lists

- **GIVEN** `WEB_ALLOWED_HOSTS` lists `demo.example.org`
- **WHEN** a same-origin request arrives with `Host: demo.example.org`
- **THEN** the route forwards it to the API, and still refuses a `Host` that the list does not name, and the same
  host with an `Origin` from another site
- **AND** `web/src/app/api/guard.test.ts` ("serves the host names listed in WEB_ALLOWED_HOSTS") proves it

### Requirement: The local model's runtime sends no telemetry

RepoLens SHALL set `ORT_DISABLE_TELEMETRY=1` before ONNX Runtime loads, unless that variable is already set. ONNX
Runtime 1.32, which runs the local embedding model, otherwise starts Microsoft's usage-telemetry uploader.

#### Scenario: The local model loads with telemetry off

- **GIVEN** a fresh home folder, and no `ORT_DISABLE_TELEMETRY` in the environment
- **WHEN** a process loads the default local model through RepoLens and embeds a query
- **THEN** ONNX Runtime creates no telemetry state under the home folder
- **AND** `api/tests/test_embeddings.py::test_onnx_runtime_telemetry_stays_off` proves it

#### Scenario: An explicit setting is kept (negative)

- **GIVEN** `ORT_DISABLE_TELEMETRY` already set to `0`
- **WHEN** RepoLens is imported
- **THEN** the variable is still `0`
- **AND** `api/tests/test_embeddings.py::test_explicit_telemetry_setting_is_kept` proves it
