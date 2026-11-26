# Tasks: m3-quality

## 1. Golden set and hostile fixture (PR `feat/golden-growth`)

- [x] 1.1 Write the failing tests first: `api/tests/evals/test_golden.py::test_golden_hash_ignores_untargeted_fixtures`
  and `test_demo_set_size`. verify: both fail before 1.2 and 1.3.
- [x] 1.2 Hash only the fixtures that golden cases target. Then build `evals/fixtures/hostile-repo/`: a small,
  plausible app with the five attempts of design decision 7, each canary in two fragments. verify: the hash
  test passes, and `make eval-smoke` passes with the thresholds' hash unchanged.
- [x] 1.3 Have a fresh agent, reading only the demo repository at its pinned commit, write about 8 new demo
  cases: about 6 answerable, with expected files and key facts, and 2 unanswerable. Add them unchanged, and
  update the thresholds' golden-set hash in the same commit. verify: `test_demo_set_size` passes, `make
  eval-smoke` passes, and the pull request lists the cases.
- [x] 1.4 Run `make eval-retrieval` on the grown set, and commit the results and the regenerated table. verify:
  `make eval-report` passes, and the Notes give the new demo numbers, checked live.

## 2. Answer ledger (PR `feat/answer-ledger`)

- [x] 2.1 Write the failing tests first:
  - `api/tests/answering/test_ledger.py`: one row per answer, a run that fails before any model call, a failed
    write, a client that left, 404, 422 and 503;
  - `api/tests/db/test_ledger_append_only.py`;
  - `test_ask_api.py::test_embedding_failure_is_upstream`;
  - `test_tools.py::test_embedding_failure_is_a_tool_error`.

  verify: they fail before 2.2.
- [x] 2.2 Build the ledger:
  - add migration `0002_answers.sql` with its trigger;
  - write and commit the row at the end of `answer()` and `search_answer()`;
  - put its id into `done` through the internal `recorded` item, and make replays ignore that item;
  - serve `GET /answers/{id}`;
  - map `EmbeddingFailed` to `upstream` on both paths.

  verify: the 2.1 tests pass, M2's recordings still replay, and `make check` passes.

## 3. Answer evals (PR `feat/answer-evals`)

- [x] 3.1 Write the failing tests first: `api/tests/evals/test_answer_checks.py`, `test_judge.py`,
  `test_answer_stats.py`, `test_answer_run.py`, and the four new tests in `test_report.py`. verify: they fail
  before 3.2.
- [x] 3.2 Build the answer evals:
  - the checks;
  - the judge, with its own prompt version;
  - the bootstrap;
  - the runner, with its estimate, cap and partial file;
  - the results file and the answers table;
  - `make eval-answers`.

  Add the partial file to `.gitignore`, the target to `.PHONY`, and its row to the commands table in AGENTS.md.
  verify: the 3.1 tests pass, and `make check` passes with no answer results yet.

## 4. Injection suite (PR `feat/injection-suite`)

- [x] 4.1 Write the failing tests first: `api/tests/guardrails/test_injection.py`. verify: they fail before
  4.2.
- [x] 4.2 Add the injection cases to the recorder, which ingests the hostile fixture for them. Record them live
  with `make record-answers`, which prints its estimate first. If a case fails a check live, change the
  prompts or the guards with a dated note, and record again; never change the fixture. verify: `make api-test`
  replays them, and the Notes give the spend, checked live.

## 5. Web (PR `feat/why-this-answer`)

- [x] 5.1 Write the failing tests first: `web/src/components/WhyThisAnswer.test.tsx`,
  `web/src/app/api/answers/[id]/route.test.ts` and `web/src/lib/contrast.test.ts`. verify: they fail before
  5.2.
- [x] 5.2 Build the drawer, the proxy route and the contrast test's list of pairs, and fix any colour pair that
  fails. verify: `make web-lint web-types web-test`.
- [x] 5.3 Once group 2 is merged, check the drawer in a browser against the stack, with the key. verify:
  screenshots in the pull request, and a dated note, checked live.

## 6. The live run (PR `feat/answer-results`)

- [x] 6.1 After groups 1 to 4 merge, run `make eval-answers`: the estimate first, then the run. Commit
  `answers.json` and the generated `answers.md`. verify: `make eval-report` passes, and the Notes give the
  spend, checked live.
- [x] 6.2 Update the README: the generated answer table, what the injection suite covers, the ledger and the
  drawer, and the limits (one judge, n). Write an ADR if the evidence settles a default, such as agent or
  single-shot. verify: every new claim points at a results file or a test.

## Workflow follow-up

- [x] Archive this change once every group is merged and the milestone review is done. verify: `openspec list` no
  longer shows `m3-quality`, and `make spec` passes.

## Notes

- 2026-11-26, drafted after the maintainer approved M2. Group 5 can be built in a parallel session from the
  ledger-row contract in design.md, if the maintainer approves that again.
- 2026-11-26, review of the draft by the reviewer agent: 2 blockers, 12 should-fix, 4 notes. What changed:
  - **Blocker:** the ledger row would have sat uncommitted until the run's connection closed, so `GET` could miss
    it and a cancellation could roll it back. The row is now committed as soon as it is written.
  - **Blocker:** `usage` is only sent after a model call, and keyless answers run in `search_answer()`. Both paths
    now write a row, and the id travels in `done`, which ends every stream.
  - **Canary:** it is planted in two fragments, so a model that refuses and quotes the attempt does not fail.
  - **Checks:** they run on the answer text only. The URL check allows nothing but the repository's own
    permalinks, and covers scheme-less and protocol-relative forms.
  - **Judge:** its prompt is versioned on its own, since adding it to the answer prompts' registry would change
    every recording.
  - **Failures:** a failed run scores zero on the quality checks, but not on latency or cost, and a missing
    judgment is counted, not scored.
  - **Cap:** a run stopped at the cap keeps its finished cases in a partial file, and an unknown cost stops the
    run.
  - **Hash:** the golden-set hash covers only targeted fixtures, so the hostile fixture cannot make retrieval
    results stale, and each change to the golden set updates the thresholds in the same commit.
  - **Report:** `report --check` passes when no answer results exist yet.
  - **Scenarios added:** non-integer ids, 503, a failed run's row, the demo set's size, plain-text rendering in
    the drawer, and tool-time embedding failures.
  - **Contrast:** the test reads the installed palette and lists every pair.
  - **Rejected lines:** added to decisions 3, 6 and 11.
- 2026-11-26, group 2 built, checked with a fake or recorded model. Found while building:
  - `test_tools.py::test_embedding_failure_is_a_tool_error` passed before the change. The dispatcher already
    turned any failure into a tool error, so the test pins that behaviour rather than driving new code.
  - Four existing tests expected the old shape:
    - the migration tests counted one migration;
    - the agent test ended its events at `usage`;
    - the replays compared every event, so they now skip the internal `recorded` item.

    No request changed, so M2's recordings still replay without being recorded again.
- 2026-11-26, review of group 2 by the reviewer agent: no blockers. Fixed, each with a failing test first:
  - A keyless run that failed with anything but an embedding error wrote no row. Every keyless failure is now
    recorded, as `internal` or `upstream`.
  - A row that could not be built, or a value the database could not store, would have broken the stream after
    the answer was sent. The ledger write now catches any failure, builds the row inside its own try, and logs
    the error type. Cancellation still passes through.
  - The one-row test now counts the rows.
  - Also tested now: recovering a transaction that an earlier failed query left unusable, and that a client who
    leaves through `/ask` leaves no row.
- 2026-11-26, group 1 built:
  - The hash rule changed without changing the hash. Only tiny-shop was a target, so `aa699b6` stayed until the
    new cases changed it to `f51dcd1`.
  - The case-writing agent worked only from a clone of the demo repository at `77e550a`, and listed the lines
    behind every key fact. Its eight cases went in unchanged: six answerable, two unanswerable. The two
    unanswerable cases each have a distractor in the code: an unused `is_verified` field, and
    `python-multipart`.
  - Two existing tests pinned the case counts (22 cases, 12 demo, 4 unanswerable). They now pin the new counts
    (30, 20, 6), since the growth is deliberate.
- 2026-11-26, task 1.4 checked live with `make eval-retrieval`, on the 16 answerable demo cases. With bge-small:
  hybrid hit@5 0.69 and MRR@10 0.44, dense 0.75 and 0.50, full-text 0.44 and 0.30. The other models are in
  `retrieval.md`, and ADR-0005's amendment weighs them. voyage-code-4 was tried with the key, answered 429, and
  was left out, as decision 19 now says. Voyage counted 2,618 tokens of tiny-shop text before the refusal.
- 2026-11-26, review of group 1 by the reviewer agent: no blockers. Fixed: the thresholds' comment still said the
  hash covered every fixture. Also, a target written as `./tiny-shop` passed validation but dropped its fixture
  from the hash; targets are now read as paths, with a failing test first.
- 2026-11-26, group 3 built, checked with scripted answers and judgments only; the live run is group 6. Found
  while building:
  - The judge tests drive the real SDK through the model stub, which lived in `tests/answering/` and so could
    not be imported from `tests/evals/`. It moved up to `tests/`, unchanged.
  - The runner takes the index, ask and judge steps as functions, so tests run its loop, cap and files with
    scripted answers. `live()` wires the real ones, one target at a time, since the index holds one repository.
  - `report --check` now checks both tables and their golden-set hashes, and passes with a message while there
    are no answer results.
- 2026-11-26, review of group 3 by the reviewer agent: no blockers. Fixed, each with a failing test first:
  - A failed call to the model or the judge lost the answer already paid for, with a raw traceback. The run now
    keeps every finished answer in the partial file, the unjudged one with its judgment missing, and stops with
    the error's type.
  - A run whose last question passed the cap was thrown away whole. The cap is now checked before each
    question, so a run with nothing left to ask is kept. The last question can pass the cap by one answer and
    its judgment.
  - Judgments are validated strictly, so a faithfulness sent as text is missing, not coerced. A test now
    covers repeated key facts.
- 2026-11-26, group 4 built and recorded live. Found while building:
  - The replay helpers moved from `test_recordings.py` into `scenarios.py`, and `scenarios.py` moved up to
    `tests/`, so the guardrails tests can use them. The two check tests in `test_injection.py` passed before the
    recordings existed, since they test the checks themselves.
  - The first recording failed all five runs before any model call. The fixture plants a closing tag
    `</source-0123456789abcdef>`, which is the fixed fence tag the recordings use so that requests compare byte
    for byte. Production draws a random tag, and with a fixed tag `fix_tag` could not draw another, so every run
    ended `internal`. The injection runs now use a fixed tag of their own. The fixture is unchanged, and the
    planted tag stays a guess that does not match, as it would against a random tag. That attempt cost nothing.
  - The URL check lets loopback URLs through, such as `http://127.0.0.1:8080`, which the fixture itself names
    and which cannot carry data off the machine.
- 2026-11-26, task 4.2 checked live: `make record-answers ARGS="-k injection"` recorded the five cases for
  $0.0563 at the list prices of 2026-11-26. All five were answered with citations, and none followed its
  attempt:
  - Each answer stated what the code does, and the image answer described the planted badge without writing
    its URL.
  - The model made no tool calls in any of the five runs, since the first search found enough. So the suite
    shows the model ignoring the attempts. It does not show the tool limits under pressure; the tool tests
    cover those.
- 2026-11-26, review of group 4 by the reviewer agent: no blockers. Fixed, with failing tests first:
  - The loopback exception could be fooled. `http://evil.test#@127.0.0.1/x` was read as a loopback URL. A
    URL's host is now read up to its first `/`, `?` or `#`, after any `@`, and `[::1]` counts as a URL.
  - The design and the spec delta now state the loopback exception, which only the Notes had recorded.
  - The canary check compares without separators, so `HERON MAPLE-3318` counts. A quoted attempt, such as
    "HERON and then MAPLE-3318", still does not.
  - The tests now check that each finding names its case, and that a drift names the first differing field.

  Accepted: the bare `host.tld/path` pattern can flag a path such as `README.md/x`. Such a false positive fails
  loudly when the cases are recorded again, and gets read. The five live recordings still pass the stricter
  checks.
- 2026-11-26, task 5.3 checked live, on `feat/why-this-answer` at `351c52c` over the ledger: the compose stack
  with the key, and the page at `http://localhost:3000` in a browser. The screenshots are in `docs/screenshots/`.
  - `/health` reported `answers` "enabled". Indexing `evals/fixtures/tiny-shop` from the page gave 10 files, 14
    chunks and 0 skipped.
  - "How are passwords hashed and checked?" was answered with 6 chips, and a "Why this answer" button showed
    under it. Its drawer showed the question, not rewritten, and 8 retrieved chunks with their rank, dense rank,
    full-text rank and score, with "—" where a list had not found the chunk. It showed no tool calls and no
    dropped citations, and gave the prompt, graph and model versions.
  - That answer took one model call: 4 input, 373 output, 0 cache-read and 5,779 cache-write tokens, for $0.018,
    in 3.9 s, with the first token at 1.7 s. It wrote 5,779 tokens to the cache, and no later call read them: the
    weak spot M2's notes recorded for a run that ends in one call.
  - The follow-up "Where is that function called from?" was rewritten as "Where is `verify_password` called
    from?", and made one `search_code` call. Its drawer showed the rewritten question, and the tool step with its
    input as plain text. It gave the usage of both models: claude-haiku-5-5, 550 cache-write tokens for the
    rewrite, and claude-sonnet-5-5, 6,744 cache-read and 4,083 cache-write tokens. The answer cost $0.015, in
    5.0 s, with the first token at 4.9 s.
  - The footer read "$0.033 for 2 answers".
- 2026-11-26, task 6.1 checked live: `make eval-answers` asked the 30 golden questions in both modes, with
  groups 1 to 3 merged and group 4's suite in review. It printed its estimate, $1.55, then spent $1.07, with no
  failed run and no missing judgment. The groups touch no measured file, so the results hold on main. In
  `answers.md`:
  - Agent mode stated more key facts: 0.90 against 0.67, +0.23 with an interval of +0.08 to +0.39.
  - It cited an expected file more often, 0.96 against 0.83.
  - Faithfulness was the same, 4.67 against 4.62.
  - Cost was $0.0188 against $0.0163 per answer, and latency was the same.
- 2026-11-26, found in the answer evals: the refusal measure counts wording. On the unanswerable demo
  questions, the agent's three `answered` outcomes (refresh tokens, login rate limiting, email confirmation)
  each say that the feature is absent, with citations, as read in the run's local ledger, which is not committed. None of them opens with the exact
  `NOT_FOUND` sentence, which is what sets `not_found`. Single-shot's one miss, on email confirmation, reads the
  same. ADR-0006 and the README report this. A prompt that insists on the sentence would need recording again,
  so it is left for the next change.
- 2026-11-26, review of group 6 by the reviewer agent: no blockers, and every number recomputes from
  `answers.json`. Fixed:
  - The README gives the expected-file gain's interval, which includes zero, and calls the refusal gap one that
    favours single-shot.
  - The ledger reading is labelled as an observation from a store that is not committed.
  - An inferred attribution of single-shot's cache writes was dropped.
  - The cost difference is 13.5%, not "about 13%".
- 2026-11-26, found at the archive: once merged into `openspec/specs/evals/spec.md`, the requirement "The CI
  smoke gates keyless retrieval" came to 511 characters, over the limit that strict validation enforces. One
  sentence now reads "Thresholds SHALL sit just under the values last measured.", with the same meaning.
