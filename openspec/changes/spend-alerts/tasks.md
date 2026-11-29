# Tasks: spend-alerts

One group, one pull request.

## 1. Spend and billing alerts (PR `feat/spend-alerts`)

- [ ] 1.1 Write the failing tests first:
  - `api/tests/answering/test_llm.py::test_billing_failure_not_retried`: a 402 is `billing`, after one attempt;
  - `api/tests/answering/test_agent.py::test_account_failures_say_why`: both account failures carry a plain
    message;
  - `web/src/components/Chat.test.tsx`: the banner for each account failure, and none for others;
  - `web/src/app/page.test.tsx`: the header's spend near and over its limit.

  verify: they fail, and the Notes quote the failures.
- [ ] 1.2 Map 402 to `billing`, add the two messages, the banner and the header's states, and the runbook row
  (design decisions 1 to 5). verify: `make check` passes.

## Notes
