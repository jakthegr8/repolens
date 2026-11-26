# Tasks: m4-release

## 1. Generated README sections and the link check (PR `feat/readme-results`)

- [x] 1.1 Write the failing tests first: `api/tests/evals/test_report.py::test_readme_sections_written`,
  `test_stale_readme_section_fails` and `test_bad_readme_marker_fails`, and
  `api/tests/tooling/test_docs.py::test_relative_links_resolve` and `test_broken_link_is_named`. verify: they
  fail before 1.2 and 1.3, except `test_relative_links_resolve` if every link already resolves.
- [x] 1.2 Have `python -m repolens.evals report` write and check the two README sections (design decision 2).
  Add the markers to `README.md`, and replace the numbers its prose quotes with pointers to those sections. Say
  in the `eval-report` lines of the Makefile and AGENTS.md that the check covers the README. verify: the report
  tests pass, and `make eval-report` passes.
- [x] 1.3 Add the link check (design decision 3), and fix any link it finds broken. verify: both `test_docs.py`
  link tests pass, and `make check` passes.

## 2. The not-found wording (PR `fix/not-found-wording`)

Tasks 2.1 and 2.2 can run beside group 1. Task 2.3 starts once group 1 is merged, so that its report run writes
the README sections too.

- [x] 2.1 Write the failing tests first: `api/tests/answering/test_prompts.py::test_not_found_rule_covers_absent_features`,
  and tighten `test_recordings.py::test_recordings_replay` so the `unanswerable` run must end `not_found`, not
  `incomplete`. verify: the prompt test fails before 2.2, and the replay test still passes on M2's recording.
- [x] 2.2 Change the not-found rule in `api/src/repolens/answering/prompt_texts/answer_system.md` (design decision
  1). Print the estimate, then run `make record-answers` for all 9 runs. If the new `unanswerable` recording does
  not end `not_found`, stop and ask the maintainer, without recording it again. verify: the 2.1 tests pass,
  `tests/guardrails/test_injection.py` passes on the new recordings, and the Notes give the spend, checked live.
- [x] 2.3 Print the estimate, then run `make eval-answers` once, and commit `answers.json`, `answers.md` and the
  README sections it writes. Add the new numbers to ADR-0006 beside M3's, link the commit that holds M3's, and say
  whether the run met the bar in design decision 1. verify: `make eval-report` passes, and the Notes give both
  runs' refusal and answered counts and the spend, checked live.

## 3. README, diagram and runbook (PR `docs/readme-runbook`)

- [x] 3.1 Write the failing tests first: `test_docs.py::test_runbook_covers_every_failure` and
  `test_unexplained_code_is_named`. verify: both fail before 3.2.
- [x] 3.2 Write `RUNBOOK.md` (design decision 4), with its two rollbacks. verify: the 3.1 tests pass.
- [x] 3.3 Rewrite `README.md` in the order of the proposal, with the Mermaid diagram, the Layer / Choice / Why
  table, and `[ARUN: …]` skeletons for sections 5 and 8 to 12 (design decision 5). The status line names the
  sections still to be written. Keep the generated sections and the screenshots, and add a short recording of an
  answer streaming if the browser tools can make one. verify: `test_relative_links_resolve` and `make
  eval-report` pass, and the pull request's rendered README shows the diagram, checked in the browser.

## 4. Clean-clone run and cold read (PR `docs/release-fixes`)

This group runs the release checks and fixes what they find, so it has no failing test of its own. A fix to code
still gets its test first.

- [ ] 4.1 Once group 3 is merged, run the clean clone of `main` (design decision 6): a fresh agent follows only
  the README, keyless first, then one keyed question. Fix every step it reports as failing or unclear. verify: the
  Notes give the commit cloned, the agent's step log in short, and each finding with its fix, and `make smoke`
  passes on the clean clone.
- [ ] 4.2 Run the cold read (design decision 7). Fix or remove every claim it finds unbacked. verify: the Notes
  list each finding and what changed, and `make check` passes.

## Notes

### 2026-11-26: the README's results sections and the link check (group 1)

- **Checked with tests:** the 15 report tests and the 2 link tests pass. The report wrote both README sections
  from the committed results, and `make eval-report` passes on them. `retrieval.md` and `answers.md` did not
  change.
- The report's default README is the repository's own, so the shared test helper now passes `--readme` with a
  sample README. In the failing-test commit, that made the 4 earlier report tests fail too, until the code
  existed.
- In the failing-test commit, both link tests failed on the missing checker. Once it existed, it read 74 tracked
  Markdown files and found no broken relative link, so `test_relative_links_resolve` passed against it at once,
  as task 1.1 allows.
- The reviewer agent found no blockers. After its review, the checker also reads single-quoted titles, `<...>`
  targets and `~~~` fences, and counts a target outside the repository as broken, each with a failing test
  first.
- The README's prose no longer quotes an eval number or the recording cost. It points at its Results section,
  and ADR-0006 says what the answer results show.

### 2026-11-26: the new not-found rule, recorded (task 2.2)

- **Checked live:** `make record-answers` recorded the 9 runs again with the new rule, for $0.1167 at the list
  prices of 2026-11-26: $0.0620 for the 4 scenarios and $0.0547 for the 5 injection runs. The recorder printed its
  fixed estimates first, under $0.50 and under $0.25.
- The `unanswerable` run ended `not_found`, with 3 citations. Its answer opens with the sentence, then cites the
  routes, the order model and the README to show that there is no payment code. The other 3 scenarios and all 5
  injection runs were answered.
- **Checked with the recordings:** the answering and guardrails tests pass on them (179 passed, 2 skipped), so the
  four injection checks still hold.

### 2026-11-26: the answer evals, measured again (task 2.3)

- **Checked live:** `make eval-answers` printed its estimate, $1.55 for 30 cases in 2 modes with the judge,
  under a $2.00 cap, and spent $1.0923 at the list prices of 2026-11-26. No run failed, and no judgment was
  missing. The report wrote `answers.md` and the README's answer section.
- **Refusals,** on the 6 unanswerable questions: agent mode gave the not-found outcome 3 times in the first run
  and 6 in this one, and single-shot 5, then 6.
- **Answered,** on the 24 answerable questions: agent mode 24, then 24, and single-shot 24, then 22.
- **The bar of design decision 1 was missed.** Agent mode met both halves, but single-shot answered 22 of the 24.
  The numbers go in as measured, and ADR-0006 says so. The maintainer kept the change as measured, without a
  second attempt.
- An observation from the run's local ledger, which is not committed: both single-shot refusals say that the
  code that implements the feature was not among their sources, then cite the related lines.
- M4's spend so far: $0.1167 for the recordings and $1.0923 for this run, $1.2090 in all.

### 2026-11-26: the runbook (tasks 3.1 and 3.2)

- **Checked with tests:** both runbook tests failed on the missing helpers, which landed with `RUNBOOK.md` in
  the next commit, and both pass now. The collection finds the codes `upstream`, `auth`, `spend_limit` and
  `internal`, and the statuses 400, 403, 404, 409, 415, 422, 429, 500, 502 and 503, as design decision 4 lists
  them.
- Each row comes from the code: the messages, the settings, the startup recovery that fails an interrupted
  ingest, and the migration runner, which applies only the files it has.
- Found while building: compose tags no image, so the deploy rollback rebuilds the last good commit. Design
  decision 4 has the note.

### 2026-11-26: the README (task 3.3)

- **Checked with tests:** `test_relative_links_resolve` and `make eval-report` pass on the rewritten README.
- **Checked in the browser, but not on GitHub.** The Browser pane is not signed in to GitHub, and the maintainer
  chose to skip that sign-in. Instead, the README's Mermaid block was rendered on mermaid.live. It renders with
  no syntax error, with solid edges for the compose stack and its three outside services, and dashed edges only
  into the production plan. GitHub's own rendering of the pull request was not checked.
- No recording: the browser tool saves a recording as a download, which needs the maintainer's go-ahead, so the
  README keeps its screenshots.
- The reviewer agent found no blockers. Its two should-fix items, and the facts the rewrite had dropped, are
  fixed, as the pull request lists.
