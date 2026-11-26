# Design: web-coverage

## Context

The web app has 66 vitest tests, each named by a spec scenario or added for a review finding. The suite has never
been measured. `make web-test` runs it locally and in CI's `web` job.

## Goals / Non-Goals

Goals: a measured floor under the web tests that fails a change which lowers it, and tests for the behaviour the
first measurement found unrun.

Non-goals: coverage for the API, full coverage, and a coverage figure in the docs.

## Decisions

### 1. Coverage runs inside `make web-test`

The web app's `test` script becomes `vitest run --coverage`. So every run of `make web-test` measures coverage and
checks the floors, locally, in `make check` and in CI, with no change to the workflow file.

- Rejected: a separate `make web-coverage` target. CI would need a new step, and until it had one, `make check`
  and CI would no longer run the same gates.
- Rejected: turning coverage on in the configuration instead of the script. `vitest` in watch mode would then
  measure on every change.

### 2. What is measured

Coverage includes `src/**/*.{ts,tsx}`, so a file that no test loads counts as uncovered instead of being left out.
It excludes only the test files and `src/lib/events.fixture.ts`, which is test data.

`src/lib/contrast.ts` stays in, although only its test imports it. It holds the logic of the contrast gate, and its
own tests should cover it.

The provider is V8, vitest's default. The report is the text table on the terminal. No report file is written.

- Rejected: Istanbul. It instruments the code first, which is slower, for the same four numbers.

### 3. The floors

`web/vitest.config.mts` sets one floor each for statements, branches, functions and lines, over the whole of
`web/src/`. Each is what the suite covers once the tests of decision 5 are in, rounded down to a whole percentage,
less two. On about 400 lines, that leaves room for a small refactor, and none for a new component without tests.
They are parameters. Raising one needs no reason. Lowering one needs a reason in the pull request.

- Rejected: 100%. Decision 6 lists branches no test can reach without changing code to suit the test.
- Rejected: a floor per file. One small file with one unreachable branch would set its own rule.
- Rejected: `thresholds.autoUpdate`. It rewrites the configuration during a test run.

### 4. Proving the gate

`web/vitest.config.test.ts` sits beside the configuration it covers. It checks two things:
- **The wiring:** the provider, the include and exclude lists, a floor for each of the four metrics, and
  `--coverage` on the `test` script. A change that drops a directory from the measurement, or drops the flag,
  fails it.
- **That the floor bites:** it runs vitest as a child process on one test file alone, with the same configuration
  and its report directory in a temporary folder. One file covers little of `web/src/`, so the run must exit
  non-zero and name a metric below its floor. This is the same idea as `make secrets-selftest`.

- Rejected: trusting the configuration. A renamed option in a later vitest would switch the gate off silently.

### 5. The test cases

Each covers behaviour the first measurement found unrun:

| File under test | Cases |
|---|---|
| `app/page.tsx`, `app/layout.tsx` | The home page rendered on the server with the API healthy, degraded and unreachable, and with and without a key; the layout's language, base colours and title. |
| `components/Chat.tsx` | Every kind of step, and a tool step that failed; a run's error shown in the page, and the next question taken; the banner after a search-mode answer; a question submitted while a run is going, or made only of spaces, is not sent. |
| `components/IngestPanel.tsx` | The web server unreachable on load and on submit; a 503 on load; an attempt with no phase or no reason yet; no polling after the panel is removed. |
| `components/WhyThisAnswer.tsx` | A row from a run that called no model; values a row leaves out. |
| `components/Answer.tsx`, `CitationChip.tsx` | The notice for each limit that stops a run, and for several dropped citations; a one-line citation's label. |
| `lib/api.ts` | A health report with an unknown status, or that is not a report; every shape of error body `errorMessage` reads. |
| `lib/chat.ts` | An event of an unknown kind, an event with no turn to take it, a token with no text, an error with no code, a citation that is not an object, and an API error kept when the stream then stops short. |
| `lib/sse.ts` | Fields the parser ignores, the default event name, data over several lines, data that is not an object, an event with no data, and a reader that stops early. |
| `lib/highlight.ts` | Every bundled grammar loads and colours a line, reached through every file extension the chips know. |
| `app/api/guard.ts`, `proxy.ts` | A POST with no body and no content type; the API address used when `API_URL` is not set; the response headers passed on. |

The home page is rendered with `prerender` from `react-dom/static`, which waits for the health check inside
`Suspense`, so the test reads the finished HTML.

### 6. What stays uncovered

Task 1.2 records in the Notes each branch that is left uncovered, and why. Expected: defensive defaults that their
own callers never trigger, such as the empty string after `lines.pop()` in the event-stream parser.

### 7. The README states the floors, and a test keeps them true

The README's Development section says that `make web-test` measures coverage, and gives the four floors in one
sentence. The "Where to look" table points at the test that proves the gate.

The floors then stand in two places, so `web/vitest.config.test.ts` reads that sentence from the README and
requires its four numbers to equal the configuration's. Raising a floor in one place and not the other fails the
web tests.

- Rejected: a measured figure in the README. It is true only on the day it is typed.
- Rejected: a generated section between markers, like the results sections. Those are written from results
  files, and no coverage results file is committed.
- Rejected: naming the configuration file without the numbers. The maintainer asked for the floors.

## Risks / Trade-offs

- [The floors are set on this suite, on this code] → They are parameters, and a pull request that must lower one
  says why.
- [A child vitest run inside a test is slower than a unit test] → It runs one file, and the Notes give its time.
- [The fix branch for the review findings changes the drawer and the contrast checker] → This change adds no
  contrast tests, and its drawer tests are new cases at the end of the file.
