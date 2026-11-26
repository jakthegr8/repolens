# Tasks: m4-release

## 1. The not-found wording (PR `fix/not-found-wording`)

- [ ] 1.1 Write the failing tests first: `api/tests/answering/test_prompts.py::test_not_found_rule_covers_absent_features`,
  and tighten `test_recordings.py::test_recordings_replay` so the `unanswerable` run must end `not_found`, not
  `incomplete`. verify: the prompt test fails before 1.2, and the replay test still passes on M2's recording.
- [ ] 1.2 Change the not-found rule in `api/src/repolens/answering/prompt_texts/answer_system.md` (design decision
  1). Print the estimate, then run `make record-answers` for all 9 runs. verify: the 1.1 tests pass,
  `tests/guardrails/test_injection.py` passes on the new recordings, and the Notes give the spend, checked live.
- [ ] 1.3 Print the estimate, then run `make eval-answers` once, and commit `answers.json` and `answers.md`. Add
  the new refusal numbers to ADR-0006 beside M3's, with any change in the other measures. verify: `make
  eval-report` passes, and the Notes give both runs' refusal counts and the spend, checked live.

## 2. Generated README sections and the link check (PR `feat/readme-results`)

- [ ] 2.1 Write the failing tests first: `api/tests/evals/test_report.py::test_readme_sections_written`,
  `test_stale_readme_section_fails` and `test_missing_readme_marker_fails`, and
  `api/tests/tooling/test_docs.py::test_relative_links_resolve` and `test_broken_link_is_named`. verify: they
  fail before 2.2 and 2.3, except `test_relative_links_resolve` if every link already resolves.
- [ ] 2.2 Have `python -m repolens.evals report` write and check the two README sections (design decision 2).
  Add the markers to `README.md`, and replace the numbers its prose quotes with pointers to those sections.
  verify: the report tests pass, and `make eval-report` passes.
- [ ] 2.3 Add the link check (design decision 3), and fix any link it finds broken. verify: both
  `test_docs.py` link tests pass, and `make check` passes.

## 3. README, diagram and runbook (PR `docs/readme-runbook`)

- [ ] 3.1 Write the failing tests first: `test_docs.py::test_runbook_covers_every_failure` and
  `test_unexplained_code_is_named`. verify: both fail before 3.2.
- [ ] 3.2 Write `RUNBOOK.md` (design decision 4), with its two rollbacks. verify: the 3.1 tests pass.
- [ ] 3.3 Rewrite `README.md` in the order of the proposal, with the Mermaid diagram, the Layer / Choice / Why
  table, and `[ARUN: …]` skeletons for sections 5 and 8 to 12 (design decision 5). Keep the generated sections
  and the screenshots, and add a short recording of an answer streaming if the browser tools can make one.
  verify: `test_relative_links_resolve` and `make eval-report` pass, and the pull request's rendered README
  shows the diagram, checked in the browser.

## 4. Clean-clone run and cold read (PR `docs/release-fixes`)

- [ ] 4.1 Run the clean clone (design decision 6): a fresh agent follows only the README, keyless first, then one
  keyed question. Fix every step it reports as failing or unclear. verify: the Notes list each finding and its
  fix, and `make smoke` passes on the clean clone.
- [ ] 4.2 Run the cold read (design decision 7). Fix or remove every claim it finds unbacked. verify: the Notes
  list each finding and what changed, and `make check` passes.

## Notes
