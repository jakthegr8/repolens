# Tasks: web-coverage

One group, one pull request, from the branch `worktree-web-coverage`.

## 1. The coverage floor, and the tests it called for

- [ ] 1.1 Write the failing gate first:
  - add `@vitest/coverage-v8`;
  - set the coverage scope and the floors in `web/vitest.config.mts` (design decisions 2 and 3);
  - put `--coverage` on the `test` script;
  - write `web/vitest.config.test.ts` (design decision 4).

  verify: `make web-test` fails on the floors, and the Notes quote the failure, checked live.
- [ ] 1.2 Add the test cases of design decision 5. Fix any defect one of them finds, with its failing test first.
  verify: `make web-lint web-types web-test` passes, and the Notes give the coverage before and after, and what
  stays uncovered.
- [ ] 1.3 Say what `make web-test` now does, in the Makefile and in the commands table of AGENTS.md. verify:
  `make spec` passes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `web-coverage`, and `make spec`
  passes.

## Notes

- 2026-11-27, drafted at the maintainer's request for test cases and code coverage. The proposal and the work are
  in one pull request, for the maintainer to review together. Measured on `main` first, with 66 tests: 91.54% of
  statements, 84.63% of branches, 90.08% of functions and 92.55% of lines of `web/src/`.
