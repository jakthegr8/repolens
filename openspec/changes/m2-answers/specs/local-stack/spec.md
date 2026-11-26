# Spec Delta: local-stack

## ADDED Requirements

### Requirement: Keys come from the local env file when it exists

Compose SHALL give the API the keys in `.env.local` when that file exists, and SHALL start the stack without it.
Without an Anthropic API key, `/ask` SHALL answer in search mode.

#### Scenario: The stack with no keys (negative)

- **GIVEN** a clean checkout with no `.env.local`
- **WHEN** the stack is up and tiny-shop is ingested
- **THEN** `/health` reports `answers` "no_key", and `/ask` streams a `search` answer that ends in `done`
- **AND** `scripts/compose-smoke.sh` proves it

## MODIFIED Requirements

### Requirement: Ingest needs no download at run time

The API image SHALL contain git, gitleaks, the default embedding model, the voyage-code-3 tokenizer and the
parser grammars. Ingest and search SHALL then need no network, apart from a hosted embedder's own API. The
grammars come inside their Python packages. The image SHALL set the model cache to the model files, and SHALL
tell the model loader to stay offline.

#### Scenario: Offline check (negative)

- **WHEN** the API image runs with `docker run --network none`, loading the embedder, the voyage-code-3 tokenizer
  and the four grammars, and running `gitleaks version`
- **THEN** each one loads or runs from files in the image. A download attempt would fail without a network,
  so a pass proves none was needed.
- **AND** `scripts/compose-smoke.sh` proves it
