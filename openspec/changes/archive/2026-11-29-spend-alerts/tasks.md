# Tasks: spend-alerts

One group, one pull request.

## 1. Spend and billing alerts (PR `feat/spend-alerts`)

- [x] 1.1 Write the failing tests first:
  - `api/tests/answering/test_llm.py::test_billing_failure_not_retried`: a 402 is `billing`, after one attempt;
  - `api/tests/answering/test_agent.py::test_account_failures_say_why`: both account failures carry a plain
    message;
  - `web/src/components/Chat.test.tsx`: the banner for each account failure, and none for others;
  - `web/src/app/page.test.tsx`: the header's spend near and over its limit.

  verify: they fail, and the Notes quote the failures.
- [x] 1.2 Map 402 to `billing`, add the two messages, the banner and the header's states, and the runbook row
  (design decisions 1 to 5). verify: `make check` passes.

## Notes

### 1.1, the failures

- `test_llm.py::test_billing_failure_not_retried` and `test_agent.py::test_account_failures_say_why`: `AssertionError:
  assert 'upstream' == 'billing'`. A 402 was an `upstream` failure, told to the reader as "The model's API could
  not be reached."
- `page.test.tsx` ("marks the spend near and over the limit"): `expected '<div class="flex items-center gap-2.5…'
  to contain '$4.10 of $5 this month · near the lim…'`.
- `Chat.test.tsx` ("announces answers paused by the account"): `Unable to find an element with the text: /reached
  its monthly spend limit/`.
- `Chat.test.tsx` ("announces nothing about the account for other failures") passed on its first run: it pins
  that no banner shows for an `upstream` failure, which held before any banner existed.

### 1.2, what ran

- The API's `test_llm.py`, `test_agent.py`, `test_ask_api.py` and tooling tests: 99 passed; ruff and mypy clean.
- The web's page, chat and contrast tests pass. The contrast check scans every component's colour classes, and
  the two pairs used, amber-900 on amber-50 and rose-800 on rose-50 with their dark forms, were already listed;
  only their notes on where they are used changed.

### Review

The reviewer agent found no blockers, three should-fix and notes. Fixed, each with a test that failed first:
- A limit of 0 never warned, since 0 is falsy. A limit of $0 is now reached at any spend.
- The thresholds had no test on their lines. With one, 2.4 of 3 missed "near the limit" by floating point
  (`expected … to contain '$2.40 of $3 this month · near the lim…'`); the page now compares whole cents as
  integers, with the threshold as a whole percent.
- The banner followed the latest turn, so it vanished while the next question ran (`Unable to find an element
  with the text: /has a billing problem/`). It now follows the latest finished answer.

Not changed: the banner and the failed answer's own message say nearly the same thing, so a screen reader hears
it twice; the spec accepts that, and the banner is what stays.
