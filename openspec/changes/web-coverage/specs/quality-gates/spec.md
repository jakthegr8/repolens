# Spec Delta: quality-gates

## ADDED Requirements

### Requirement: The web tests fail below a coverage floor

`make web-test` SHALL run the web tests with V8 coverage over every file under `web/src/`, leaving out only test
files and test data. It SHALL fail when statement, branch, function or line coverage falls below its floor. The
floors are parameters, set in `web/vitest.config.mts`.

#### Scenario: Every source file is measured

- **WHEN** the web test configuration is read
- **THEN** coverage uses the V8 provider, includes `src/**/*.{ts,tsx}`, excludes only the test files and
  `src/lib/events.fixture.ts`, sets a floor for each of the four metrics, and the `test` script runs with coverage
- **AND** `web/vitest.config.test.ts` ("measures every source file against four floors") proves it

#### Scenario: Coverage below a floor (negative)

- **GIVEN** a run of one test file alone, which leaves most of `web/src/` unrun
- **WHEN** it runs with the same configuration
- **THEN** vitest exits non-zero and names a metric below its floor
- **AND** `web/vitest.config.test.ts` ("fails a run that covers too little") proves it
