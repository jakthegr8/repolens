# Tasks: chunking-models

One group, one pull request.

## 1. The chunking eval over every local model, and one run (PR `feat/chunking-models`)

- [ ] 1.1 Write the failing tests first:
  - in `api/tests/evals/test_chunking_run.py`: `test_chunking_run_writes_every_model_and_variant`,
    `test_chunking_measures_every_local_model_by_default` and `test_chunking_refuses_a_hosted_model`;
  - in `api/tests/evals/test_report.py`: `test_chunking_table_rendered`, with two models.

  verify: they fail before 1.2, except the hosted-model test, which pins behaviour the new default relies on.
- [ ] 1.2 Build it: `chunking_run` over a list of embedders, each run naming its model and `models` naming each
  revision; `--embedder` repeatable, defaulting to every local model; one table per target and model; and
  `make eval-chunking` fetching a model it lacks. verify: `make api-lint api-types` and the tests above pass.
- [ ] 1.3 Run `make eval-chunking` once with the three local models, on both targets, with the four default
  variants, and commit `chunking.json` and `chunking.md`. verify: `make eval-report` passes.
- [ ] 1.4 Add dated notes to ADR-0002 and ADR-0005 that state only what the committed results show, and update
  AGENTS.md's row for `make eval-chunking`. verify: `make check`.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunking-models`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, to measure the chunking variants with nomic and jina as well
  as bge-small. bge-small's 512-token input made `syntax:3000` match `syntax:1500`, and the other two read up
  to 1,024 tokens here. The maintainer approved downloading nomic and jina at their pinned revisions, and the
  demo repository at its pinned commit. No hosted model is called. It changes no default.
