# Tasks: follow-up-suggestions

One group, one pull request.

## 1. Suggested follow-up questions (PR `feat/follow-up-suggestions`)

- [ ] 1.1 Write the failing tests first:
  - `api/tests/answering/test_agent.py`: suggestions follow a cited answer, the context is fenced, unusable lines
    are dropped, none without a cited answer, and a failed call leaves the answer;
  - `api/tests/answering/test_ask_api.py::test_event_order`: `suggestions` comes between `answer` and `usage`;
  - `api/tests/guardrails/test_injection.py`: a complying suggestion is caught;
  - `web/src/lib/chat.test.ts`: a turn keeps an answer's suggestions, and none that break the contract;
  - `web/src/components/Chat.test.tsx`: an answer's suggestions follow it and ask with the conversation so far, the
    index's unasked suggestions show after an answer without its own, and none show while an answer runs.

  verify: they fail, and the Notes quote the failures.
- [ ] 1.2 Add the suggestion call to `answer()`, its prompt and budgets, set it in `/ask` and the recorded
  scenarios, and offer the suggestions in the composer (design decisions 1 to 6). verify: the new tests pass.
- [ ] 1.3 Run the injection checks on the suggestions, and record the nine scenarios again with
  `make record-answers` (decision 7). verify: the replays and the injection suite pass, and the Notes give the
  recording's cost.
- [ ] 1.4 Bring the README and the docs up to date: the event list, the answer steps, the chat page and the
  Security section. verify: `make check` passes.

## Notes
