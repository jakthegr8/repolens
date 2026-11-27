# Design: api-coverage

## Context

The API has 460 pytest tests, each named by a spec scenario or added for a review finding. The suite has never
been measured in the repository. `make api-test` runs it locally and in CI's `api` job. The web app already has
this gate, from the change `web-coverage`, and this design follows it where the tools allow.

## Goals / Non-Goals

Goals: a measured floor under the API tests that fails a change which lowers it, and a README that states it.

Non-goals: new tests, full coverage, and a floor for each file.

## Decisions

### 1. Coverage runs inside `make api-test`

The target's recipe gains `--cov`. So every run of `make api-test` measures coverage and checks the floor,
locally, in `make check` and in CI, with no change to the workflow file.

- Rejected: `--cov` in pytest's `addopts`. A run of one test file by hand would then fail on the floor.
- Rejected: a separate `make api-coverage` target. CI would need a new step, and until it had one, `make check`
  and CI would no longer run the same gates.
- Rejected: `coverage run -m pytest`, then `coverage report`. That is two commands and a data file between them,
  for what one flag does.

### 2. What is measured

`[tool.coverage.run]` in `api/pyproject.toml` names the package, `source_pkgs = ["repolens"]`, and turns branch
measurement on. Naming the package makes a module that no test imports count as unrun, instead of leaving it out.
Nothing is omitted: the eval runner and the command-line entry points are shipped code. The migrations are SQL, so
they are not measured.

The report is the text table on the terminal. No report file is written, and the data file `.coverage` is already
ignored by Git.

- Rejected: omitting `repolens/evals/` and `repolens/cli.py`. They are the least covered files, so leaving them
  out would raise the figure without a test being written.
- Rejected: lines only. A branch that no test takes is the more useful gap to see.

### 3. The floor

`[tool.coverage.report]` sets `fail_under`, one floor for the total of lines and branches. It is what the suite
covers today, rounded down to a whole percentage, less two: the rule the web floors follow. On about 4,200 lines
and branches, two points leave room for a small refactor, and none for a new module without tests. It is a
parameter. Raising it needs no reason. Lowering it needs a reason in the pull request.

- Rejected: 100%. The uncovered lines include the live paths of the eval runner, which only a paid run reaches.
- Rejected: a floor for each file. One small file with one unreachable branch would set its own rule.
- Rejected: separate floors for lines and branches. `coverage` checks one total.

### 4. Proving the gate

`api/tests/tooling/test_coverage_gate.py` checks two things:
- **The wiring:** the package, the branch setting, a floor, and `--cov` on the `api-test` recipe. A change that
  drops the flag, or narrows the measurement, fails it.
- **That the floor bites:** it runs pytest as a child process on one test file alone, with the same configuration
  and its data file in a temporary folder. One file covers little of the package, so the run must exit non-zero
  and say that the required coverage was not reached. This is the same idea as `make secrets-selftest`.

The child process gets none of the parent's coverage settings from the environment, so it cannot write into the
data of the run around it.

- Rejected: trusting the configuration. A renamed option in a later release would switch the gate off silently.

### 5. The README

The README's Development section states what `make api-test` measures and the floor, in place of the sentence
that says the API has no gate. The same test file reads the floor from that sentence and from
`api/pyproject.toml`, and fails when they differ, or when the sentence is missing.

- Rejected: stating the measured figure in the README. It changes with every test, and the floor is what the
  gate enforces.
