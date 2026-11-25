# Spec Delta: local-stack

## ADDED Requirements

### Requirement: Local sources are mounted read-only

The compose stack SHALL mount the folder named by `REPOLENS_SOURCES` (default: the repository itself) at
`/sources` in the API container, read-only. `/sources` SHALL be the only local root the API accepts.

#### Scenario: Ingest RepoLens itself

- **WHEN** the stack is up and `/sources` is ingested
- **THEN** the ingest reaches ready, with RepoLens's own files indexed
- **AND** `scripts/compose-smoke.sh` proves it

#### Scenario: Sources cannot be written (negative)

- **WHEN** a process in the API container tries to create a file under `/sources`
- **THEN** the write fails
- **AND** `scripts/compose-smoke.sh` proves it

### Requirement: Ingest needs no download at run time

The API image SHALL contain the embedding model and the parser grammars, so ingest and search work with no
network access.

#### Scenario: Offline embedder check (negative)

- **WHEN** the API image runs with networking disabled and loads the embedder and the three grammars
- **THEN** both load from files in the image
- **AND** `scripts/compose-smoke.sh` proves it, with `docker run --network none`
