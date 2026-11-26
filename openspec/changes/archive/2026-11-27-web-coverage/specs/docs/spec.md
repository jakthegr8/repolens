# Spec Delta: docs

## ADDED Requirements

### Requirement: The README's coverage floors are the gate's

The README SHALL state the four coverage floors that `make web-test` enforces, and the floors it states SHALL
equal those set in `web/vitest.config.mts`.

#### Scenario: The floors match

- **WHEN** the check reads the floors from the README and from the web test configuration
- **THEN** the README's four floors, for statements, branches, functions and lines, equal the configuration's
- **AND** `web/vitest.config.test.ts` ("states the same floors in the README") proves it

#### Scenario: A README with other floors, or none (negative)

- **GIVEN** a README whose sentence gives a floor that differs from the configuration's, or that has no such
  sentence
- **WHEN** the check reads it
- **THEN** what it reads does not equal the configuration's floors, so the check fails
- **AND** `web/vitest.config.test.ts` ("tells a README that states other floors, or none") proves it
