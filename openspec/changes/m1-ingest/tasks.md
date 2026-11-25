# Tasks: m1-ingest

Each numbered group lands as one pull request.

## 1. Decisions and schema (PR `feat/ingest-schema`)

- [ ] 1.1 Write ADR-0002 (AST chunking) and ADR-0003 (pgvector, exact search and full-text search), with links to the cAST paper and to pgvector's index guidance. verify: each ADR lists options, the choice, the reasons and what would change it.
- [ ] 1.2 Write the failing tests first: migrations apply to an empty database, a re-run changes nothing, and two concurrent runs do not collide. verify: `api/tests/db/test_migrations.py` fails before 1.3.
- [ ] 1.3 Add the migration runner, migration `0001_index.sql` (repos, files, skipped_files, chunks, the one-ingest-at-a-time index) and the image entrypoint that migrates before serving. verify: `make api-test` passes and `make smoke` passes.

## 2. Sources (PR `feat/ingest-sources`)

- [ ] 2.1 Write the failing tests first in `api/tests/ingest/test_sources.py`: accepted and rejected URL tables, the local root including symlink escapes, and clone timeout through an injected runner. verify: they fail before 2.2.
- [ ] 2.2 Implement URL validation, the bounded shallow clone that records the commit SHA, and local-root resolution. verify: the source tests pass, with no network.

## 3. Walker and secret scan (PR `feat/ingest-walker`)

- [ ] 3.1 Add the `mixed` test tree, with one file per skip reason. Write the failing tests first: skip reasons, environment files never opened (open watched), and secret hits that log path and rule only. verify: they fail before 3.2.
- [ ] 3.2 Implement the walker, the binary and UTF-8 checks and the secret rules. verify: the walker and secret tests pass.

## 4. Chunker (PR `feat/ingest-chunker`)

- [ ] 4.1 Write the failing tests first: methods keep their class, chunks never span two parents, oversized functions split, the unparsable-file fallback, the header contents, and the coverage invariant over the fixtures and `api/src`. verify: they fail before 4.2.
- [ ] 4.2 Implement the chunker for Python, TS, TSX and JS, the markdown split, line windows and headers. verify: the chunker and invariant tests pass.

## 5. Embeddings (PR `feat/ingest-embeddings`)

- [ ] 5.1 Write the failing tests first: the embedder seam contract, shape and determinism of the fake, batching, and query embedding with the same model. verify: they fail before 5.2.
- [ ] 5.2 Implement the fastembed embedder. Measure both candidate models on tiny-shop: hit@5 per mode, ingest time and image size. Record the numbers and the choice in ADR-0005. verify: the embedding tests pass, and ADR-0005 shows the measured table.

## 6. Pipeline, API and CLI (PR `feat/ingest-pipeline`)

- [ ] 6.1 Write the failing tests first:
  - progress reporting, and 409 on a concurrent ingest;
  - re-ingest replaces the index, and a failed ingest keeps the previous one;
  - search results, embedder mismatch, missing index, invalid parameters, and HTTP and CLI agreement;
  - phase spans, and no content in telemetry.

  verify: they fail before 6.2.
- [ ] 6.2 Implement the pipeline, `POST /repos`, `GET /repos/current`, `GET /search`, the `repolens` CLI and the ingest spans. Mark interrupted ingests failed at startup. verify: all API tests pass.

## 7. Eval gate and stack (PR `feat/ingest-eval-gate`)

- [ ] 7.1 Write the failing tests first: the smoke reports hit@5 per mode, and fails below a threshold. verify: they fail before 7.2.
- [ ] 7.2 Extend `python -m repolens.evals smoke` to ingest the fixtures and gate on `evals/thresholds.yaml`, with thresholds set just under the measured values. Give the eval-smoke CI job a database and a model cache. verify: `make eval-smoke` passes locally and in CI, and the measured values are written in the PR.
- [ ] 7.3 Make these changes to the stack:
  - bake git, the model and the grammars into the API image;
  - mount `/sources` read-only;
  - extend the compose smoke to cover ingesting `/sources`, a failed write, and the offline embedder check.

  verify: `make smoke` passes locally and in CI.

## Workflow follow-up

- Archive this change once every group is merged and the milestone review is done.

## Notes
