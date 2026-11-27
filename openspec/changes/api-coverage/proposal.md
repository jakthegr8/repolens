# Proposal: api-coverage

## Why

The web tests fail below a coverage floor, and the README says so. The API's tests have none: the README states
that "the API's tests have no coverage gate". The API is the larger half of RepoLens, and it holds retrieval, the
citation check and the guardrails. Nothing measures how much of it the tests run, so a change can remove the
tests of a path and no gate notices. The maintainer asked for a coverage gate on the API too.

## What Changes

- **`make api-test` measures line and branch coverage** over the whole `repolens` package, prints the table, and
  fails below a floor set in `api/pyproject.toml`.
- **The floor is one total, a parameter:** what the suite covers today, rounded down to a whole percentage, less
  two.
- **A test proves the gate:** that the whole package is measured against a floor, and that a run which covers too
  little fails.
- **The README states the floor,** and a test keeps that sentence equal to the configuration. The sentence that
  says the API has no coverage gate goes.

## Capabilities

### Modified Capabilities

- `quality-gates`: the API tests fail below a coverage floor.
- `docs`: the README's API coverage floor is the gate's.

## Out of Scope

- **New tests to raise the coverage.** The first measurement is the baseline, and the Notes record it.
- **A floor for each file or module.**
- **Code that runs only in a child process,** such as a module started with `python -m`. It counts as unrun.
- **A coverage badge, or a report uploaded from CI.** The table is printed, and no report file is written.

## Assumptions Taken as Defaults

- **pytest-cov runs the measurement,** inside the same `pytest` run.
- **Branches are measured,** and count in the one total with the lines.
- **Nothing in the package is left out,** the eval runner and the command-line entry points included.

## Impact

- **Dependencies:** `pytest-cov`, a development dependency of the API. It brings `coverage`.
- **CI minutes:** the `api` job runs the same tests with tracing on. One run of each on the maintainer's machine
  took 57 s without coverage and 70 s with it.
- **Spend:** none. Nothing here calls a model.
