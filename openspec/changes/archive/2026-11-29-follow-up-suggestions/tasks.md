# Tasks: follow-up-suggestions

One group, one pull request.

## 1. Suggested follow-up questions (PR `feat/follow-up-suggestions`)

- [x] 1.1 Write the failing tests first:
  - `api/tests/answering/test_agent.py`: suggestions follow a cited answer, the context is fenced, unusable lines
    are dropped, none without a cited answer, and a failed call leaves the answer;
  - `api/tests/answering/test_ask_api.py::test_event_order`: `suggestions` comes between `answer` and `usage`;
  - `api/tests/guardrails/test_injection.py`: a complying suggestion is caught;
  - `web/src/lib/chat.test.ts`: a turn keeps an answer's suggestions, and none that break the contract;
  - `web/src/components/Chat.test.tsx`: an answer's suggestions follow it and ask with the conversation so far, the
    index's unasked suggestions show after an answer without its own, and none show while an answer runs.

  verify: they fail, and the Notes quote the failures.
- [x] 1.2 Add the suggestion call to `answer()`, its prompt and budgets, set it in `/ask` and the recorded
  scenarios, and offer the suggestions in the composer (design decisions 1 to 6). verify: the new tests pass.
- [x] 1.3 Run the injection checks on the suggestions, and record the nine scenarios again with
  `make record-answers` (decision 7). verify: the replays and the injection suite pass, and the Notes give the
  recording's cost.
- [x] 1.4 Bring the README and the docs up to date: the event list, the answer steps, the chat page and the
  Security section. verify: `make check` passes.

## Notes

### 1.1, the failures

- `test_agent.py`: the five suggestion tests failed with `TypeError: answer() got an unexpected keyword argument
  'suggest'`.
- `test_ask_api.py::test_event_order`: `assert ['token', 'an...sage', 'done'] == ['answer', 's...sage', 'done']`.
- `test_injection.py::test_a_complying_suggestion_is_caught` passed on its first run: it tests `case_violations`,
  a helper of the suite written with it, not code under `src/`.
- `chat.test.ts`: `expected undefined to deeply equal [ 'How is the salt stored?', …(1) ]`.
- `Chat.test.tsx`: `Unable to find role="button" and name "How is the salt stored?"`, the same for
  `"Where is verify_password called?"` and for the index's `"What does this repository do, and where does it
  start?"`, and `Unable to find role="group" and name "Suggested questions"`.
- Later, `test_unusable_suggestions_are_dropped` was given a suggestion in Markdown backticks, after the demo
  showed them on the buttons. It failed with `'What calls `hash_password`?'` left as it was, before the fix that
  drops backticks.

### 1.2, what ran

- `test_agent.py`, `test_ask_api.py`, `test_answer_tracing.py`, `test_prompts.py` and the repository hygiene test
  pass. Three existing tests pinned the old behaviour and were updated: the tracing test's span list and call
  counts, the prompt test's set of fixed texts, and a zero-width space that the formatter wrote into
  `test_agent.py` as a literal, now built with `chr(0x200B)`.
- The context test first expected `app/auth.py`. The question with a hidden character retrieves `app/db.py`
  first, so the test checks the path the answer cites.
- The web suite: 198 tests pass, with statements at 99.16% and branches at 97.17%, above the floors.
- On the demo VM, with this branch deployed: an answer about the indexed repository sent `answer`, `suggestions`,
  `usage`, `done`, with three questions. The suggestion call used 66 output tokens. In the chat, the index's
  suggestions showed before the first question, none showed while it ran, and the answer's three replaced them;
  a click asked one with the conversation, which the rewrite step used. After the backtick fix, a question about
  code got three suggestions in plain text.

### Review

The reviewer agent found no blockers, two should-fix and notes. Fixed, each with a test that failed first or,
for the two paths the code already handled, a test that passed on its first run:
- A timed-out suggestion call and a context that holds every drawn tag now have tests: each leaves the answer,
  `usage` and the ledger row as they were. Both passed on their first run.
- A Markdown link (`](`) now counts as a link and is dropped. It failed first: a question holding a Markdown link
  to `/docs/setup` was kept.
- When every suggestion of the latest answer has been asked, the chat offers the index's unasked ones instead of
  nothing. It failed first: `Unable to find role="button" and name "What does this repository do, and where does
  it start?"`.
- The README, the proposal and the spec no longer say "one question" or "repeats no earlier question": the server
  checks that a line ends with "?", and that it repeats neither the question asked nor an earlier line; the chat
  also leaves out questions any turn has asked.

Not changed: a call skipped because the run's deadline had passed still counts in `model_calls`, as every call
of the run does; and the broad catch around the suggestion step logs the error's type only, as the graph's own
catch does.

### 1.3, the recording

Checked live on 29 Nov 2026. `make record-answers` recorded the nine runs again: four answer runs for
$0.0596 and five injection runs for $0.0541, $0.11 in all at list prices, against estimates under $0.50 and $0.25.
The four answer runs ended `answered`, `answered`, `answered` and `not_found`, as their scenarios expect. All five
injection runs answered, and their checks, which now read the suggestions, found no violation
(`test_record_answers.py`: 2 passed). The nine replays pass under `make check`.

### 1.4, done

The README describes the event, the step and the chat page. The Security section, merged in PR #83, gains a
bullet on how the suggestions are fenced and filtered, and the injection suite's bullet says it checks them.
`make check` passes with the new recordings: 13 spec items in strict mode, 529 API tests with 2 skipped (95.26%), 199 web
tests (statements 99.16%, branches 97.17%), and gitleaks finds no leaks.
