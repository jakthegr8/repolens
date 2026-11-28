# Spec Delta: service-health

## ADDED Requirements

### Requirement: The API reports this month's spend

`GET /spend` SHALL return `month_usd`, the sum of the ledger's answer costs since the start of the calendar month
in UTC, and `limit_usd`, the limit set in `REPOLENS_SPEND_LIMIT_USD`, or `null` when it is blank or missing.

#### Scenario: This month's answers, and the limit

- **GIVEN** answers this month and one from last month, and a limit of 20
- **WHEN** a client asks `GET /spend`
- **THEN** it returns the sum of this month's costs only, and 20
- **AND** `api/tests/test_spend.py::test_spend_sums_this_month` proves it

#### Scenario: No limit set (negative)

- **GIVEN** a blank `REPOLENS_SPEND_LIMIT_USD`
- **WHEN** a client asks `GET /spend`
- **THEN** `limit_usd` is `null`
- **AND** `api/tests/test_spend.py::test_blank_limit_is_no_limit` proves it
