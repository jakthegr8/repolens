# Tasks: web-coverage

Two groups, one pull request each.

## 1. The coverage floor, and the tests it called for (PR `worktree-web-coverage`)

- [x] 1.1 Write the failing gate first:
  - add `@vitest/coverage-v8`;
  - set the coverage scope and the floors in `web/vitest.config.mts` (design decisions 2 and 3);
  - put `--coverage` on the `test` script;
  - write `web/vitest.config.test.ts` (design decision 4).

  verify: `make web-test` fails on the floors, and the Notes quote the failure, checked live.
- [x] 1.2 Add the test cases of design decision 5. Fix any defect one of them finds, with its failing test first.
  verify: `make web-lint web-types web-test` passes, and the Notes give the coverage before and after, and what
  stays uncovered.
- [x] 1.3 Say what `make web-test` now does, in the Makefile and in the commands table of AGENTS.md. verify:
  `make spec` passes.

## 2. The README (PR `docs/readme-coverage`)

- [x] 2.1 Write the failing tests first, in `web/vitest.config.test.ts`: "states the same floors in the README"
  and "tells a README that states other floors, or none" (design decision 7). verify: the first fails before
  2.2, because the README has no such sentence yet.
- [x] 2.2 State the gate and its four floors in the README's Development section, and point at the gate's test
  from the "Where to look" table. verify: `make web-lint web-types web-test` passes, and so does the link check,
  `api/tests/tooling/test_docs.py::test_relative_links_resolve`.

## Workflow follow-up

- Archive this change once both groups are merged. verify: `openspec list` no longer shows `web-coverage`, and
  `make spec` passes.

## Notes

- 2026-11-27, drafted at the maintainer's request for test cases and code coverage. The proposal and the work are
  in one pull request, for the maintainer to review together. Measured on `main` first, with 66 tests: 91.54% of
  statements, 84.63% of branches, 90.08% of functions and 92.55% of lines of `web/src/`.
- 2026-11-27, task 1.1 checked live. The gate commit was exported on its own and its tests run. All 68 tests
  passed, the 66 and the gate's two, and `npm test` then failed on every floor:

  ```text
  ERROR: Coverage for lines (92.55%) does not meet global threshold (98%)
  ERROR: Coverage for functions (90.08%) does not meet global threshold (98%)
  ERROR: Coverage for statements (91.54%) does not meet global threshold (97%)
  ERROR: Coverage for branches (84.63%) does not meet global threshold (93%)
  ```
- 2026-11-27, task 1.2 done: 32 test cases, 100 tests in all. No case found a defect, so no source file changed.

  | Metric | Before | After | Floor |
  |---|---|---|---|
  | Statements | 91.54% | 99.36% (470 of 473) | 97% |
  | Branches | 84.63% | 95.71% (380 of 397) | 93% |
  | Functions | 90.08% | 100% (121 of 121) | 98% |
  | Lines | 92.55% | 100% (403 of 403) | 98% |

  Each floor is its "After" figure rounded down to a whole percentage, less two (design decision 3). The suite
  took 2.4 to 3.9 s on this machine, against 1.8 to 2.2 s for the 66 tests. The child run that proves the gate
  takes about 1.5 s of that, and loading ten grammars about 0.5 s.
- What stays uncovered, 3 statements and 17 branches, and why:
  - `lib/contrast.ts`, 3 statements and 10 branches. A separate branch, `fix/why-this-answer-review`, is changing
    this file and its tests, so this change adds none.
  - `components/IngestPanel.tsx`, 3 branches: a panel removed from the page before an error message or an empty
    report arrives. It then has nothing to show, and no test could tell the difference. The case that matters, a
    late report that must not start polling again, is tested.
  - `components/WhyThisAnswer.tsx`, 1 branch: a usage that names no model. The ledger writes a usage only after a
    model call.
  - `components/Answer.tsx`, `components/CostFooter.tsx` and `lib/sse.ts`, 1 branch each: defaults the type checker
    asks for and no input reaches. They are a link with no `href`, a null cost after null costs are filtered out,
    and no last element after a split.
- That fix branch also changes `WhyThisAnswer.tsx` and its tests. This change leaves the component alone, and adds
  its two drawer cases at the end of the test file. Whichever of the two merges second rebases and runs the gate
  again.
- 2026-11-27, review by the reviewer agent: no blockers. Fixed:
  - the proposal's run-time claim was measured on the 66 tests, so it now says that and points here for the
    finished suite;
  - the floors' rule is stated exactly, as the measured figure rounded down, less two;
  - a comment says the child run needs a test file that covers little.
- 2026-11-27, checked live that the new tests fail when the behaviour they cover breaks. A throwaway script made
  33 single breaks to the source, one at a time, ran the test file for each, and restored the file. 32 failed a
  test. They covered:
  - the ingest panel's polling after removal, its failure message and its missing phase;
  - the chat's two guards on sending, its failed tool step and its banner;
  - the health mapping and the error messages;
  - the parser's event name, array data and lock;
  - the reducer's kept error, missing code and citation check;
  - one grammar and one file extension;
  - the proxy's headers and address, and the guard's content type;
  - the drawer's missing rank and its line for no usage;
  - the page's health wiring and address, and the layout's background;
  - the answer's notices and the one-line label;
  - the `--coverage` flag and the list of measured files.

  The one that passed lowered all four floors to 1%. No test pins the floors' values, because they are
  parameters. A lowering shows in the diff of `web/vitest.config.mts`, and needs its reason in the pull request.
- 2026-11-27, group 1 merged as pull request 41. The maintainer then asked whether the README gave the coverage,
  and for the floors to be added to it. Group 2 does that:
  - The README's Development section states the gate and its four floors, and its "Where to look" table points
    at the gate's test. The sentence gives the floors, which are parameters, and no measured figure.
  - Checked live: with the new test and no sentence in the README, "states the same floors in the README" failed
    with `expected null to deeply equal { statements: 97, branches: 93, …(2) }`. With the sentence, the 102 web
    tests pass. So do the four docs tests, the link check among them, and `make eval-report`.
  - From now on, a floor changed in `web/vitest.config.mts` must change in the README too, or the web tests fail.
  - Review by the reviewer agent: no blockers. Made exact: the README says coverage is measured over the source
    files under `web/src/`, and its table says what the gate's test checks. The test's failure now gives the
    sentence it looks for.
