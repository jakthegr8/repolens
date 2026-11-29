# Spec Delta: answering

## MODIFIED Requirements

### Requirement: Model calls retry transient failures only

A model call SHALL be retried, up to 3 attempts in all, after a connection failure, a timeout, 408, 429, a status
of 500 or above, or an error event in the middle of a stream. It SHALL NOT be retried after any other 4xx, a
spend-limit 429, or a `retry-after` over 10 s. No attempt SHALL start after the 90 s stop. A retry after forwarded
text SHALL emit `reset`.

#### Scenario: Overloaded mid-stream, then success

- **GIVEN** a first attempt that streams tokens and then an `overloaded_error` event, and a second attempt that
  succeeds
- **WHEN** the call runs
- **THEN** one `reset` is emitted, the answer comes from the second attempt, and the usage sums what both
  attempts reported
- **AND** `api/tests/answering/test_llm.py::test_midstream_overload_retried` proves it

#### Scenario: The server asks for a pause

- **GIVEN** a 429 with `retry-after: 2`, then a success
- **WHEN** the call runs with an injected sleep
- **THEN** the call asks to sleep exactly 2 s before its second attempt
- **AND** `api/tests/answering/test_llm.py::test_retry_after_honoured` proves it

#### Scenario: A pause too long to wait for (negative)

- **GIVEN** a 429 with `retry-after: 30`
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `upstream`, naming the wait the API asked for
- **AND** `api/tests/answering/test_llm.py::test_long_retry_after_not_waited` proves it

#### Scenario: Spend limit (negative)

- **GIVEN** a 429 whose error code is `enforced_spend_limit_reached`
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `spend_limit`
- **AND** `api/tests/answering/test_llm.py::test_spend_limit_not_retried` proves it

#### Scenario: Billing problem (negative)

- **GIVEN** a 402 `billing_error`, such as an account with no credit left
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `billing`
- **AND** `api/tests/answering/test_llm.py::test_billing_failure_not_retried` proves it

#### Scenario: Rejected key (negative)

- **GIVEN** a 401
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `auth`
- **AND** `api/tests/answering/test_llm.py::test_auth_failure_not_retried` proves it

## ADDED Requirements

### Requirement: An account that stops answering says why

When a run fails because the account reached its spend limit or has a billing problem, its `error` event SHALL
carry the code `spend_limit` or `billing` and a plain message that says answers are paused, and why, never the
API's raw error code.

#### Scenario: Spend limit and billing, in plain words

- **GIVEN** a model that answers 429 `enforced_spend_limit_reached`, or 402 `billing_error`
- **WHEN** a question is asked
- **THEN** the stream carries `error` with the code `spend_limit` or `billing`, and a message that says answers
  are paused, names the spend limit or the billing problem, and does not hold the raw code
- **AND** `api/tests/answering/test_agent.py::test_account_failures_say_why` proves it
