# Tasks: api-coverage

One group, one pull request.

## 1. The API's coverage floor (PR `feat/api-coverage`)

- [ ] 1.1 Write the failing test first: `api/tests/tooling/test_coverage_gate.py` (design decisions 4 and 5).
  verify: `make api-test` fails on its four tests, and the Notes quote the failures.
- [ ] 1.2 Add `pytest-cov`, set what is measured and the floor in `api/pyproject.toml`, and put `--cov` on the
  `api-test` recipe (design decisions 1 to 3). verify: `make api-lint api-types api-test` passes, and the Notes
  give the measured total and the floor.
- [ ] 1.3 State the gate and its floor in the README's Development section, point at the gate's test from the
  "Where to look" table, and say what `make api-test` now does in the commands table of AGENTS.md. verify:
  `make api-test` passes, including the link check and the README's floor check.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows `api-coverage`,
  and `make spec` passes.

## Notes

- 2026-11-28, drafted at the maintainer's request for a coverage gate on the API. Measured once on `main` first,
  with `pytest-cov` added for that run only and nothing committed: 95% of lines and branches together, over 3,385
  statements and 794 branches.
