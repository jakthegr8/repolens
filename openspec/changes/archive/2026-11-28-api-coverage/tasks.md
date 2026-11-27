# Tasks: api-coverage

One group, one pull request.

## 1. The API's coverage floor (PR `feat/api-coverage`)

- [x] 1.1 Write the failing test first: `api/tests/tooling/test_coverage_gate.py` (design decisions 4 and 5).
  verify: three of its four tests fail, and the Notes quote the failures. The fourth tests the README reader on
  its own, so it passes from the start.
- [x] 1.2 Add `pytest-cov`, set what is measured and the floor in `api/pyproject.toml`, and put `--cov` on the
  `api-test` recipe (design decisions 1 to 3). verify: `make api-lint api-types api-test` passes, and the Notes
  give the measured total and the floor.
- [x] 1.3 State the gate and its floor in the README's Development section, point at the gate's test from the
  "Where to look" table, and say what `make api-test` now does in the commands table of AGENTS.md. verify:
  `make api-test` passes, including the link check and the README's floor check.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows `api-coverage`,
  and `make spec` passes.

## Notes

- 2026-11-28, drafted at the maintainer's request for a coverage gate on the API. Measured once on `main` first,
  with `pytest-cov` added for that run only and nothing committed: 95% of lines and branches together, over 3,385
  statements and 794 branches.
- 2026-11-28, task 1.1, checked on the maintainer's machine at `c3e6633`. Three tests failed as they should:
  - `test_whole_package_is_measured_against_a_floor`: "assert None == {'source_pkgs': ['repolens'], 'branch': True}".
  - `test_a_run_that_covers_too_little_fails`: the child run stopped with "pytest: error: unrecognized arguments:
    --cov".
  - `test_readme_states_the_floor`: "assert None is not None".
- 2026-11-28, task 1.2, checked on the same machine. With the floor still at 1, `make api-test` measured 95.05% of
  lines and branches together: 3,385 statements with 143 missed, and 794 branches with 54 taken one way only. The
  floor is therefore 93. The least covered files are `evals/answers.py` (81.28%), `migrate.py` (82.50%), `cli.py`
  (85.37%) and `ingest/sources.py` (86.67%). With the floor at 93, the child run of one test file fails with
  "Required test coverage of 93% not reached", which is what the second test asserts.
- 2026-11-28, task 1.3, checked on the same machine: the tooling tests pass, 24 of 24, with the link check and the
  README's floor check among them.
- 2026-11-28, review by the reviewer agent: no blocker. Two points fixed in the gate's test:
  - "omits nothing" was only half checked. The test now allows the two coverage tables and their four settings
    and nothing else, so an `omit`, an exclusion or a path map fails it.
  - The recipe check demanded that the line end with `pytest --cov`. It now asks for a bare `--cov` after
    `pytest`, so a report flag may follow, and `--cov=<path>`, which would set the source itself, still fails.

  The child run also no longer inherits `PYTEST_ADDOPTS`.
