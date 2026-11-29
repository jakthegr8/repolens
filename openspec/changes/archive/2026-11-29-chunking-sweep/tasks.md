# Tasks: chunking-sweep

One group, one pull request.

## 1. Chunking options, an eval and one run (PR `feat/chunking-sweep`)

- [x] 1.1 Write the failing tests first:
  - in `api/tests/ingest/test_chunker.py`: `test_code_in_line_windows_when_syntax_is_off` and
    `test_only_the_default_chunking_keeps_the_plain_version`;
  - in `api/tests/ingest/test_pipeline.py`: `test_a_chunking_variant_is_named_in_its_index`;
  - in `api/tests/evals/test_chunking_run.py`: `test_chunking_run_writes_every_variant` and
    `test_unknown_variant_refused`;
  - in `api/tests/evals/test_report.py`: `test_chunking_table_rendered` and `test_stale_chunking_table_fails`.

  verify: they fail before 1.2.
- [x] 1.2 Build it: `Chunking` and its version, the options through ingest, the line-window baseline, the
  `chunking` eval command, its table in the report, and `make eval-chunking`. verify: `make api-lint api-types`
  and the tests above pass.
- [x] 1.3 Run `make eval-chunking` once with bge-small, on both targets, for `lines:1500`, `syntax:750`,
  `syntax:1500` and `syntax:3000`, and commit `chunking.json` and `chunking.md`. verify: `make eval-report`
  passes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunking-sweep`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, to measure the chunk budget that ADR-0002 left untuned, and
  syntax chunks against line windows. It changes no default. No model is called.
- 2026-11-29, built. At the test commit every new test failed: the two chunker tests and the pipeline test on
  the missing `Chunking` and `syntax` option, the six chunking-run tests on the missing
  `repolens.evals.chunking`, and the two table tests on the missing `render_chunking`. The report's other tests
  failed too, since their helper now passes `--chunking-results` and `--chunking-table`, which keep each
  test's chunking files in its own folder. `measure` and the GitHub checkouts moved out of the retrieval run,
  so both evals share them.
- 2026-11-29, measured with `make eval-chunking`, here, with gitleaks 8.30.1 and bge-small at its pinned
  revision. `syntax:1500` gave every case, in every mode on both targets, the same rank as the bge-small rows
  of `retrieval.json`, so the variant reproduces a default index. `syntax:3000` gave the same 804 demo chunks,
  and the same ranks, as `syntax:1500`: with bge-small, the model's 512-token input stops chunks before either
  budget does. A one-off run, not committed, chunked the demo at its pinned commit with the same tokenizer and
  an 8192-token input instead: 637 chunks at a budget of 1500, and 446 at 3000.
- 2026-11-29, what the table shows, read from the committed ranks. On the demo, `lines:1500` and `syntax:1500`
  have the same hit@5 in hybrid and dense mode. In hybrid mode `lines:1500` ranks the expected file higher on
  6 of the 16 questions and lower on 2, for an MRR@10 of 0.58 against 0.44; in dense and full-text mode their
  MRR@10 is within 0.01. That is one of 18 comparisons with the default on 8 and 16 questions, so it is a lead
  to measure on more questions, not a finding to change the default on.
- 2026-11-29, review by the reviewer agent: no blockers, two should-fix and notes. Fixed: these tasks are
  ticked with these notes, and `test_ingest_builds_the_index` now asserts that a default ingest records the
  plain chunker version; the default chunk spans were already pinned by the chunker's other tests, and the
  run above reproduced the default index's ranks. Of the notes, fixed: tests for the chunking results' golden
  set check and for `chunking.md` without `chunking.json`, the dropped empty-variants guard, which no command
  could reach, and a legend that says Markdown is cut at its headings in both methods. Not changed: a variant
  given twice is measured once, and a hand-edited results file that lacks a mode fails with a KeyError.
- 2026-11-29, `make check` passed here, with the results committed: 496 API tests passed and 2 skipped, at
  95.22% coverage against a floor of 93%, the web's 188 tests, the eval smoke, and `make eval-report` with the
  new table. No web file changed, so `npx next build` was not run.
