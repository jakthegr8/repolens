# Spec Delta: local-stack

## ADDED Requirements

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

The API image SHALL contain git, gitleaks, the default embedding model and the parser grammars, so ingest and
search work with no network access. The grammars come inside their Python packages. The image SHALL set the
model cache to the model's files, and SHALL tell the model loader to stay offline.

#### Scenario: Offline check (negative)

- **WHEN** the API image runs with `docker run --network none`, loading the embedder and the four grammars and
  running `gitleaks version`
- **THEN** each one loads or runs from files in the image. A download attempt would fail without a network,
  so a pass proves none was needed.
- **AND** `scripts/compose-smoke.sh` proves it
