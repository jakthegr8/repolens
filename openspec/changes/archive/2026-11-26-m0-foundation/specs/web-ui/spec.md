# Spec Delta: web-ui

## Purpose

The browser interface to RepoLens. In this change it only tells the user whether the API behind it can serve.

## ADDED Requirements

### Requirement: Home page shows API status

The web app SHALL render a home page whose status shows one of three values:
- "API ok" when the API's `/health` reports ok;
- "API degraded: database unavailable" when `/health` reports degraded;
- "API unavailable" when the API cannot be reached or answers with anything else.

In every case the page SHALL render.

#### Scenario: API healthy

- **GIVEN** `/health` returns 200 with `status` "ok"
- **WHEN** the home page renders
- **THEN** it shows "API ok"
- **AND** the tests `web/src/lib/api.test.ts` ("maps ok") and `web/src/components/HealthBadge.test.tsx`
  ("shows ok") prove it

#### Scenario: Database down behind the API (negative)

- **GIVEN** `/health` returns 503 with `status` "degraded"
- **WHEN** the home page renders
- **THEN** it shows "API degraded: database unavailable"
- **AND** the tests `web/src/lib/api.test.ts` ("maps 503 degraded") and
  `web/src/components/HealthBadge.test.tsx` ("shows degraded") prove it

#### Scenario: API unreachable (negative)

- **GIVEN** the API cannot be reached, or answers with a body that is not a health report
- **WHEN** the home page renders
- **THEN** it shows "API unavailable" instead of an error page
- **AND** the tests `web/src/lib/api.test.ts` ("maps a network failure" and "maps a malformed body") and
  `web/src/components/HealthBadge.test.tsx` ("shows unavailable") prove it
