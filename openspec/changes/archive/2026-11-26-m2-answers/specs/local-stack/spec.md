# Spec Delta: local-stack

## ADDED Requirements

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
site, and a `Host` outside the local names.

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

## MODIFIED Requirements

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
