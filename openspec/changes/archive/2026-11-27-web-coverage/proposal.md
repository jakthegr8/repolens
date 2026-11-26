# Proposal: web-coverage

## Why

The web tests were written one scenario at a time, so nothing measures what they leave unrun, and nothing stops
that share from growing. Measured on `main` on 2026-11-27, with vitest's V8 coverage over `web/src/`, the 66 tests
cover 91.5% of statements, 84.6% of branches, 90.1% of functions and 92.6% of lines. What they miss:
- the home page and the layout, which no test renders;
- five of the eight kinds of step the chat prints;
- nine of the ten syntax grammars the citation chips load;
- failure paths in the ingest panel, the health check and the error messages;
- a ledger row from a run that called no model, in the "Why this answer" drawer;
- event-stream fields the parser is meant to ignore.

## What Changes

- **A coverage floor.** `make web-test` runs vitest with V8 coverage over every file under `web/src/`, except
  tests and test data. It prints the table, and fails when statements, branches, functions or lines fall below
  their floor.
- **A check that the floor bites.** A test reads the configuration, then runs one test file alone with it and
  expects the run to fail on the floors.
- **Test cases** for what the measurement found unrun, listed in design decision 5. A defect one of them finds is
  fixed in this change, with its failing test first.
- **One development dependency:** `@vitest/coverage-v8`, vitest's own V8 coverage provider. Vitest cannot report
  coverage without a provider package.
- **The README states the gate.** Its Development section gives the four floors, and a test keeps them equal to
  the configuration. The maintainer asked for this after the gate merged.

## Capabilities

### Modified Capabilities

- `quality-gates`: the web tests fail below a coverage floor.
- `docs`: the coverage floors the README states are the gate's.

## Out of Scope

- **Coverage for the API.** Its tests have no coverage plugin installed, and they belong with the API's gates.
- **Full coverage.** A few branches cannot be reached from a test, and design decision 6 names them.
- **A measured coverage figure in the README.** It would go stale with the next test. The README states the
  floors instead, which hold as long as the gate does.
- **The review findings on the drawer and the contrast test.** A separate branch fixes them, so this change adds
  no test to the contrast checker.

## Assumptions Taken as Defaults

- **The floors** are what the suite covers when this change lands, rounded down to a whole percentage, less two.
  They are parameters, not findings.
- **Coverage runs on every `make web-test`,** with no separate target, so `make check` and CI keep the same list
  of gates.
- **V8 coverage, not Istanbul:** it needs no instrumentation step.

## Impact

- **Dependencies:** `@vitest/coverage-v8`, for development only. The web image does not carry it.
- **CI:** no new job, and no change to the workflow. The `web` job's `make web-test` now also checks the floors.
- **Run time:** measuring coverage made no difference that shows. On this machine on 2026-11-27 the 66 tests took
  1.8 to 2.2 s both with coverage and without. The new tests do add time, and the Notes in tasks.md give the
  figure for the finished suite.
- **Spend:** none. Nothing here calls a model.
