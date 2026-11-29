# Tasks: chunking-sweep

One group, one pull request.

## 1. Chunking options, an eval and one run (PR `feat/chunking-sweep`)

- [ ] 1.1 Write the failing tests first:
  - in `api/tests/ingest/test_chunker.py`: `test_code_in_line_windows_when_syntax_is_off` and
    `test_only_the_default_chunking_keeps_the_plain_version`;
  - in `api/tests/ingest/test_pipeline.py`: `test_a_chunking_variant_is_named_in_its_index`;
  - in `api/tests/evals/test_chunking_run.py`: `test_chunking_run_writes_every_variant` and
    `test_unknown_variant_refused`;
  - in `api/tests/evals/test_report.py`: `test_chunking_table_rendered` and `test_stale_chunking_table_fails`.

  verify: they fail before 1.2.
- [ ] 1.2 Build it: `Chunking` and its version, the options through ingest, the line-window baseline, the
  `chunking` eval command, its table in the report, and `make eval-chunking`. verify: `make api-lint api-types`
  and the tests above pass.
- [ ] 1.3 Run `make eval-chunking` once with bge-small, on both targets, for `lines:1500`, `syntax:750`,
  `syntax:1500` and `syntax:3000`, and commit `chunking.json` and `chunking.md`. verify: `make eval-report`
  passes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunking-sweep`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, to measure the chunk budget that ADR-0002 left untuned, and
  syntax chunks against line windows. It changes no default. No model is called.
