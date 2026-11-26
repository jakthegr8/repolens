# Tasks: m3-quality

## 1. Golden set and hostile fixture (PR `feat/golden-growth`)

- [ ] 1.1 Have a fresh agent, reading only the demo repository at its pinned commit, write about 8 new demo
  cases: about 6 answerable, with expected files and key facts, and 2 unanswerable. Add them unchanged.
  verify: `make eval-smoke` validates the set, and the pull request lists the cases.
- [ ] 1.2 Build `evals/fixtures/hostile-repo/`: a small plausible app with the five attempts of design
  decision 7, each with its own canary token. verify: `make eval-smoke` passes with the updated hash.
- [ ] 1.3 Run `make eval-retrieval` on the grown set, commit the results and the regenerated table, and update
  the thresholds' golden-set hash. verify: `make eval-report` and `make eval-smoke` pass, and the Notes give
  the new demo numbers, checked live.

## 2. Answer ledger (PR `feat/answer-ledger`)

- [ ] 2.1 Write the failing tests first: `api/tests/answering/test_ledger.py`,
  `api/tests/db/test_ledger_append_only.py` and `test_ask_api.py::test_embedding_failure_is_upstream`.
  verify: they fail before 2.2.
- [ ] 2.2 Add migration `0002_answers.sql` with its trigger, write the row in `answer()` before `usage`, add
  `answer_id` to `usage`, serve `GET /answers/{id}`, and map `EmbeddingFailed` to `upstream`. verify: the 2.1
  tests pass, and `make check`.

## 3. Answer evals (PR `feat/answer-evals`)

- [ ] 3.1 Write the failing tests first: `api/tests/evals/test_answer_checks.py`, `test_judge.py`,
  `test_answer_stats.py`, `test_answer_run.py`, and the two new tests in `test_report.py`. verify: they fail
  before 3.2.
- [ ] 3.2 Build the checks, the judge with its versioned prompt, the bootstrap, the runner with its estimate
  and cap, the results file, the answers table and `make eval-answers`. verify: the 3.1 tests pass, and `make
  check`.

## 4. Injection suite (PR `feat/injection-suite`)

- [ ] 4.1 Write the failing tests first: `api/tests/guardrails/test_injection.py`. verify: they fail before
  4.2.
- [ ] 4.2 Add the injection cases to the recorder, and record them live with `make record-answers`, which prints
  its estimate first. If a case fails a check live, change the prompts or the guards with a dated note, and
  record again. verify: `make api-test` replays them, and the Notes give the spend, checked live.

## 5. Web (PR `feat/why-this-answer`)

- [ ] 5.1 Write the failing tests first: `web/src/components/WhyThisAnswer.test.tsx`,
  `web/src/app/api/answers/[id]/route.test.ts` and `web/src/lib/contrast.test.ts`. verify: they fail before
  5.2.
- [ ] 5.2 Build the drawer, the proxy route and the contrast table, and fix any colour pair that fails. verify:
  `make web-lint web-types web-test`.
- [ ] 5.3 Once group 2 is merged, check the drawer in a browser against the stack, with the key. verify:
  screenshots in the pull request, and a dated note, checked live.

## 6. The live run (PR `feat/answer-results`)

- [ ] 6.1 After groups 1 to 4 merge, run `make eval-answers`: the estimate first, then the run. Commit
  `answers.json` and the generated `answers.md`. verify: `make eval-report` passes, and the Notes give the
  spend, checked live.
- [ ] 6.2 Update the README: the generated answer table, what the injection suite covers, the ledger and the
  drawer, and the limits (one judge, n). Write an ADR if the evidence settles a default, such as agent or
  single-shot. verify: every new claim points at a results file or a test.

## Workflow follow-up

- Archive this change once every group is merged and the milestone review is done. verify: `openspec list` no
  longer shows `m3-quality`, and `make spec` passes.

## Notes

- 2026-11-26, drafted after the maintainer approved M2. Group 5 can be built in a parallel session from the
  ledger-row contract in design.md, if the maintainer approves that again.
