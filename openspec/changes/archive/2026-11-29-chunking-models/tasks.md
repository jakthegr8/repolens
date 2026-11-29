# Tasks: chunking-models

One group, one pull request.

## 1. The chunking eval over every local model, and one run (PR `feat/chunking-models`)

- [x] 1.1 Write the failing tests first:
  - in `api/tests/evals/test_chunking_run.py`: `test_chunking_run_writes_every_model_and_variant`,
    `test_chunking_measures_every_local_model_by_default` and `test_chunking_refuses_a_hosted_model`;
  - in `api/tests/evals/test_report.py`: `test_chunking_table_rendered`, with two models.

  verify: they fail before 1.2, except the hosted-model test, which pins behaviour the new default relies on.
- [x] 1.2 Build it: `chunking_run` over a list of embedders, each run naming its model and `models` naming each
  revision; `--embedder` repeatable, defaulting to every local model; one table per target and model; and
  `make eval-chunking` fetching a model it lacks. verify: `make api-lint api-types` and the tests above pass.
- [x] 1.3 Run `make eval-chunking` once with the three local models, on both targets, with the four default
  variants, and commit `chunking.json` and `chunking.md`. verify: `make eval-report` passes.
- [x] 1.4 Add dated notes to ADR-0002 and ADR-0005 that state only what the committed results show, and update
  AGENTS.md's row for `make eval-chunking`. verify: `make check`.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunking-models`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, to measure the chunking variants with nomic and jina as well
  as bge-small. bge-small's 512-token input made `syntax:3000` match `syntax:1500`, and the other two read up
  to 1,024 tokens here. The maintainer approved downloading nomic and jina at their pinned revisions, and the
  demo repository at its pinned commit. No hosted model is called. It changes no default.
- 2026-11-29, built. At the test commit ten tests failed: the run test and the five unknown-variant cases on
  the missing `embedders` argument, the default-models test because the command still passed one `embedder`,
  and the table test with two other chunking report tests on the missing `model_revision`, since their results
  now name `models`. `test_chunking_refuses_a_hosted_model` passed already: `--embedder` took only local models
  before, and the test keeps it so now that they are the default. The run test pairs the test model with a
  fake whose input is 128 tokens: on tiny-shop the fake cut 38 and 28 chunks where bge-small cut 14, so each
  ingest used its own model.
- 2026-11-29, measured with `make eval-chunking`, here, with gitleaks 8.30.1 and the three models at their
  pinned revisions, from 17:57 to 18:14. `REPOLENS_EVAL_DATABASE_URL` pointed it at a database of its own on
  the test server, dropped afterwards, so no other session's eval could replace its index mid-run. The
  machine was busy: load averages 5.88, 4.69 and 4.83 at the start, 17.21 two minutes in, mostly the eval's
  own threads, and 7.50, 9.36 and 8.86 just after. bge-small's demo ingests took 39 to 43 s, against 34 to
  38 s in the first sweep, so the ingest column runs slower than on an idle machine.
- 2026-11-29, checked against the committed results. With `syntax:1500`, each model gave every case the same
  rank, in every mode on both targets, as its rows in `retrieval.json`, measured at chunker version 2. All 24
  bge-small rows match the first sweep's ranks and chunk counts, so chunker version 3 changed nothing on these
  targets. Full-text ranks depend only on the chunks, and they are the same, case by case, wherever two
  models cut the same number of chunks: nomic and jina with every variant on tiny-shop and all but
  `syntax:3000` on the demo, and all three at `syntax:750`.
- 2026-11-29, what the tables show, read from the committed ranks; the ADRs' notes give the headline. With
  nomic and jina, `syntax:3000` cut fewer chunks than `syntax:1500` on both targets: 11 against 13 on
  tiny-shop, and on the demo 506 against 637 with nomic and 470 against 637 with jina. On the demo, jina's
  hybrid MRR@10 fell from 0.61 to 0.52, lower on 5 questions and higher on 1. nomic's stayed at 0.51, higher on
  3 and lower on 4. `lines:1500` against `syntax:1500` in hybrid mode on the demo: bge-small higher on 6 and
  lower on 2, MRR@10 0.58 against 0.44; nomic higher on 4 and lower on 5, 0.52 against 0.51; jina higher on 3
  and lower on 4, 0.55 against 0.61. hit@5 is the same for each model. Each model has 18 comparisons with
  the default, 3 variants in 3 modes on 2 targets, 54 in all, on 8 and 16 questions, so these are leads to
  measure on more questions, not findings to change a default on.
- 2026-11-29, review by the reviewer agent, in two passes. The first, on the code, tests and spec, found no
  blockers and one should-fix, now fixed: a comment said a missing model stops the run, but `make
  eval-chunking` now fetches it, and only a failed fetch stops the run. The design and the proposal said the
  same and were reworded too. Not changed, from its notes: `chunking_run` does not merge a model given twice,
  or refuse an empty list, and the command passes it neither. The second pass, on the results and these notes,
  found no blockers or should-fix, and re-derived the figures in the ADRs' notes and in these from the
  committed results. Of its notes, fixed: ADR-0005's note names the chunker versions behind its claim that the
  ranks match, and the count of comparisons above shows how it is made.
- 2026-11-29, `make check` passed here, with the results committed: 522 API tests passed and 2 skipped, at
  95.13% coverage against a floor of 93%, the web's 194 tests, the eval smoke, and `make eval-report` with the
  new tables. In a git worktree its secret scan sees no history, since the container mounts only the
  worktree, whose `.git` points outside it: gitleaks scanned 0 commits. The same image, run with the main
  `.git` mounted too, scanned 583 commits and found no leaks. No web file changed, so `npx next build` was not
  run.
