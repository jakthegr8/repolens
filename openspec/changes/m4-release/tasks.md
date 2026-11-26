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

- [x] 4.1 Once group 3 is merged, run the clean clone of `main` (design decision 6): a fresh agent follows only
  the README, keyless first, then one keyed question. Fix every step it reports as failing or unclear. verify: the
  Notes give the commit cloned, the agent's step log in short, and each finding with its fix, and `make smoke`
  passes on the clean clone.
- [x] 4.2 Run the cold read (design decision 7). Fix or remove every claim it finds unbacked. verify: the Notes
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
- Found while building: compose keeps no earlier image, so the deploy rollback rebuilds the last good commit. Design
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

### 2026-11-26: the clean-clone run (task 4.1)

- **Cloned:** the head of #37, 14550e8, whose tree is identical to `main` at 0ed0137 after the merge. It was a
  plain clone, with no `.env.local`, no `.tools` and no installed dependencies, and its images were built with
  `--no-cache`.
- **Two steps not from the README.** Every compose command ran as `COMPOSE_PROJECT_NAME=repolens-clean`,
  because `docker-compose.yml` names its project `repolens`, and the maintainer's own stack and data use that
  name. The keyed stack also took a compose override that points the API at the maintainer's key file, which
  no agent read.
- **Checked live:** a fresh agent followed only the README.
  - Without a key: the stack came up healthy, tiny-shop indexed (10 files, 14 chunks), `/ask` returned 8 cited
    search results, and the web app indexed, answered and opened its drawer.
  - With a key: `/health` reported `enabled`, and the one question, "How are passwords hashed and checked?",
    was answered in agent mode with 7 valid citations, for $0.0179.
  - The step log ran 24 steps, from the isolation checks through `down -v`, each tied to the README section it
    came from.
- **Findings, each fixed:**
  - `POST /search` had no example body, and its full-text mode is `fts`. The README now shows the body, the
    three modes, what a hit holds, and how to run `repolens search`.
  - Asking straight after `POST /repos` reaches the index before it is ready. The README now says to repeat
    `GET /repos/current` until `index.status` is `ready`.
  - The README used the sources root before defining it, never gave its default, and did not say to set
    `REPOLENS_SOURCES` on every `up`. It now does all three, with the tiny-shop fixture as the example.
  - `/health`'s `no_key`, and what `down` keeps, were not documented. Both are now.
  - The API's first log line was not JSON. It came from ONNX Runtime's telemetry, which led to the
    `local-stack` fix. Checked on this branch, not on the clean clone: the API, started from it, wrote 9 log
    lines, all JSON.
  - The RUNBOOK's 422 row said unknown fields fail everywhere. Only `POST /ask` refuses them.
- `make smoke` passed on the clean clone at 14550e8, before these fixes. CI's `compose-smoke` job runs it on this
  branch.
- M4's spend: $1.2269 in all, with this run's $0.0179.

### 2026-11-26: the cold read (task 4.2)

- A fresh agent read the README, RUNBOOK, AGENTS.md, CONTRIBUTING.md, the ADRs and the results in the clean
  clone. It checked each claim against the code, the tests and the committed results. It found 15 wrong claims,
  7 unbacked claims and 8 steps that would fail or were unclear. It found no broken relative link.
- **Fixed in code:** the web app's `/api/` routes now pass on `X-Request-ID`, with a failing test first. `make
  check` now runs `secrets-selftest`, as CI does.
- **Fixed in the README:**
  - The answer streams as a draft before the final answer replaces it.
  - "Not found in this codebase." comes only after a normal end.
  - Vectors and full-text search live in one database, not one query.
  - Chunks follow syntax boundaries rather than being whole definitions.
  - No local embedding model was ahead in both search modes.
  - The exact scan's cost is an expectation, not a measurement.
  - The loop's steps are nodes, not edges.
  - Single-shot can make one repair, and the rewrite runs in both modes.
  - With voyage-code-4, `search_code` reaches the network.
  - Gitleaks reads environment files, and the walker skips them.
  - The prerequisites are complete, and a local folder needs the non-root uid.
- **Fixed in the RUNBOOK:**
  - The `upstream` cause is in `model call failed` log lines.
  - The API container must be recreated after the key file changes.
  - Voyage's 503 cause applies to `/search` only.
  - Compose names and replaces the images.
  - The smoke needs the stack stopped.
  - A local clone's revision is a content hash.
- **Fixed elsewhere:**
  - AGENTS.md and the Makefile: `eval-retrieval` needs the network on every run, and `record-answers` gives its
    estimate and measured cost.
  - CONTRIBUTING: each task ends with its verify step.
  - The ADRs, with dated amendments:
    - 0001: two queries, fused in Python.
    - 0003: expectations, not measurements.
    - 0004: the budgets sit inside the `model` node.
    - 0005: cites c2995f5, gives the measured image size, notes that no later change took up ranking, and
      says the answer question is still open.
    - 0006: single-shot's repair, and the `git show` form of its link.
- **Not changed:** the CI badge and ADR-0006's blob link point at a private repository today. Both resolve once
  it is public, and ADR-0006 also gives the `git show` form.
- `make check` passes on 8ded139, the commit with every fix, and again at the head of this group's branch, after
  the reviewer's wording fixes.

