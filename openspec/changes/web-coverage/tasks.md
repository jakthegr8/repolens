# Tasks: web-coverage

One group, one pull request, from the branch `worktree-web-coverage`.

## 1. The coverage floor, and the tests it called for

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

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `web-coverage`, and `make spec`
  passes.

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

  The floors are two whole points under the "After" column (design decision 3). The suite took 2.4 to 3.9 s on
  this machine, against 1.8 to 2.2 s for the 66 tests. The child run that proves the gate takes about 1.5 s of
  that, and loading ten grammars about 0.5 s.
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
