# Tasks: m2-answers

Each numbered group lands as one pull request. A group starts on a branch stacked on the previous group's
branch while that pull request's CI and review run, and is rebased onto `main` once the previous one merges.
Group 3 is built in a parallel session, in a separate clone, from the event contract in design.md.

## 1. Answer core (PR `feat/answer-core`)

- [x] 1.1 Write ADR-0004 (the agent framework): LangGraph with the SDK inside its nodes, the alternatives, and
  what would switch it to Microsoft Agent Framework. verify: the ADR lists the options, the choice, the reasons
  and what would change it.
- [x] 1.2 Write the failing tests first:
  - `api/tests/answering/model_stub.py`: the stub transport and the scripted-stream builder;
  - `api/tests/answering/test_llm.py`: the retry table, `retry-after` (honoured, and too long to wait), the
    spend limit, the rejected key, the overload mid-stream with its `reset`, usage summed over attempts, the
    price table, the longest prefix and the unknown model;
  - `api/tests/tooling/test_banned_imports.py`.

  verify: they fail before 1.3.
- [x] 1.3 Add `anthropic`, pinned, and write `repolens/llm.py`, the settings for the key and the two models, and
  the ruff TID251 rule. Check the price table against the pricing page on the day it is written. verify: the
  1.2 tests pass, and `make api-lint` passes.
- [x] 1.4 Write the failing tests first:
  - `test_prompts.py`: both versions, and every fixed instruction text inside the prompt version;
  - `test_source_blocks.py`: tags, collisions, hostile file names, escaping and handles;
  - `test_citations.py`: the grammar, validity with its Hypothesis property, re-pointing, quoted code,
    rendering, and references the model wrote.

  verify: they fail before 1.5.
- [x] 1.5 Write the prompt files and the prompt version, the source registry and its blocks, and the citation
  parser, validator and renderer. verify: the 1.4 tests pass.
- [x] 1.6 Write the failing tests first in `test_tools.py`:
  - clamped ranges;
  - unknown paths, and paths outside the repository, with file opens watched;
  - invalid input, a tool that hangs and a tool that raises;
  - the result cap;
  - skipped files;
  - the repository id pinned for the question.

  verify: they fail before 1.7.
- [x] 1.7 Give `search()` the question's repository id, add the lookup of chunk rows by id, and write the three
  tools and the dispatcher on top of them. verify: the 1.6 tests and the existing retrieval tests pass, and
  `make check` passes.

## 2. Agent, API and recordings (PR `feat/answer-agent`)

- [x] 2.1 Write the failing tests first in `test_agent.py`:
  - every budget, the final pass, and `incomplete` after a budget stop;
  - excess tool calls, and the tool turn cut off at `max_tokens`;
  - the refusal;
  - the repair (its request keeps the tools, with `tool_choice` `none`), the drop, and "not found";
  - append-only requests, thinking blocks and cache markers included, and cut results that never change;
  - the rewrite and its fallback;
  - trimmed, fenced history, and the oversized turn;
  - single-shot mode.

  verify: they fail before 2.2.
- [x] 2.2 Add `langgraph`, pinned, and build the graph, its budgets and the graph version, with LangSmith tracing
  off. verify: the 2.1 tests pass.
- [x] 2.3 Write the failing tests first:
  - `test_ask_api.py`: the event order, invalid requests, no index, embedder errors, an upstream failure, a
    disconnect under uvicorn, keyless answers, and ignored SDK credentials;
  - `api/tests/test_cross_site.py`: the host check, and JSON bodies without a JSON content type;
  - the new cases in `test_health.py`;
  - `test_answer_tracing.py`: the spans, no content, the content mode pinned in code, and LangSmith off.

  verify: they fail before 2.4.
- [x] 2.4 Write `POST /ask` and the model-client factory that `create_app` takes, the keyless answer, the health
  field, the allowed-hosts check and the tracing. verify: the 2.3 tests pass, and `make check` passes.
- [x] 2.5 Ask the maintainer for `ANTHROPIC_API_KEY`, with the cost estimate. Then:
  - add `make record-answers`, which prints its estimate before any call;
  - record the four runs, with the chunk ids each search returned;
  - write `test_recordings.py`: the replay, and drift.

  verify: the replay passes with no network and no key, the drift test fails on a changed prompt, and the
  Notes give the measured tokens and cost, checked live.
- [x] 2.6 Run the API with the key against tiny-shop and the demo repository. Ask questions in both modes, and
  ask follow-ups. verify: the Notes record what was asked and what came back, checked live.

## 3. Web chat (PR `feat/web-chat`, built in a parallel session)

- [x] 3.1 Write the failing tests first, on event text taken from the contract in design.md:
  - `sse.test.ts`, `chat.test.ts`, `ask.test.ts` and `security.test.ts` in `web/src/lib/`;
  - `Answer.test.tsx`, `CitationChip.test.tsx`, `IngestPanel.test.tsx`, `SearchModeBanner.test.tsx` and
    `CostFooter.test.tsx` in `web/src/components/`;
  - `guard.test.ts` and `ask/route.test.ts` in `web/src/app/api/`.

  verify: they fail before 3.2.
- [x] 3.2 Add `react-markdown` and `shiki`. Build:
  - the proxy routes and their cross-site guard, with compression off;
  - the ingest panel and the chat;
  - the chips;
  - the banner and the cost footer;
  - the security headers.

  verify: `make web-lint web-types web-test` passes.
- [x] 3.3 Once group 2 is merged, rebase, run the stack, and check it in a browser without a key and then with
  one: ingest tiny-shop, ask a question, watch it stream, open a chip, read the cost. verify: screenshots in the
  pull request, and a dated note, checked live.

## 4. voyage-code-4, stack and README (PR `feat/answer-stack`)

- [x] 4.1 Write the failing tests first: `api/tests/test_embeddings_voyage.py` (the request shape, no key, the
  transient and permanent failures) and `api/tests/evals/test_full_run.py::test_hosted_embedder_skipped_without_key`. verify: they fail
  before 4.2.
- [x] 4.2 Put the Voyage key setup to the maintainer as a choice, with its rate limits and free allowance. Then
  build `VoyageEmbedder`, pin its tokenizer, and add both to the image and to the full run. verify: the 4.1
  tests pass.
- [x] 4.3 Run `make eval-retrieval` with the key. If Voyage measures, commit the results and add the comparison to
  ADR-0005; if not, ADR-0005 says why there is none. verify: `make eval-report` passes, and the Notes give the
  outcome, checked live. (Reworded on 2026-11-26; see the Notes.)
- [x] 4.4 Once group 3 is merged, extend the smoke test:
  - `answers` reports "no_key";
  - a keyless `/ask` streams to `done`;
  - the home page sends the Content-Security-Policy;
  - the voyage-code-4 tokenizer loads offline.

  verify: `make smoke` passes locally and in CI, and the pull request gives the image's growth, measured.
- [x] 4.5 Update the README (what exists, the quickstart with and without a key, and what leaves the machine
  with each key), `.env.example`, and the commands table in AGENTS.md. verify: every new claim points at a test,
  a recording or a results file.

## Workflow follow-up

- [x] Archive this change once every group is merged and the milestone review is done. At the archive, rewrite the
  web-ui Purpose line, which still describes only the health badge. verify: `openspec list` no longer shows
  `m2-answers`, and `make spec` passes.

## Notes

- 2026-11-26, drafted. The maintainer chose the delivery before implementation:
  - four groups instead of nine, one pull request each;
  - each group starts on a stacked branch while the previous pull request's CI and review run;
  - the web chat is built in a parallel session, in a separate clone, from the event contract.
- 2026-11-26, review of the draft by the reviewer agent. What changed:
  - The repair call in agent mode keeps the tool definitions and sets `tool_choice` to `none`. Sending it with
    no tools would be rejected, because the history holds tool calls and thinking blocks.
  - The Content-Security-Policy now names `script-src` and `style-src`, without which the page would not
    hydrate, and `frame-ancestors`.
  - A failed run ends in `error` and no `answer`. A budget stop with nothing cited is `incomplete`, never
    "not found".
  - Paths and directory listings are fenced and written as JSON strings, and references the model writes are
    neutralised.
  - The time budget is checked before each tool call too.
  - Cross-site requests: the API checks the host, and the proxy routes check the origin, the host and the
    content type. Checked on FastAPI 0.165.0: a JSON body sent as `text/plain`, or with no content type,
    already gets 422, and a test keeps it so.
  - Compose already passes `.env.local` to the API, so this change adds only tests for it.
  - The prompt version covers every fixed instruction text. History turns have size limits.
  - Replays use the recorded chunk ids for every search, so CPU differences cannot reorder results.
  - LangSmith tracing is turned off in code.
  - The voyage-code-3 tokenizer now lives at `MongoDB/voyage-code-3` on the Hugging Face Hub.
  - Token and image-size figures are labelled as guesses until measured.
- 2026-11-26, found while building group 1: `api/tests/ingest/test_sources.py` already exists, and the test
  directories have no `__init__.py`, so a second `test_sources.py` breaks mypy and pytest. The answering tests
  for source blocks are `api/tests/answering/test_source_blocks.py`, and the guardrails delta names that file.
- 2026-11-26, group 1 built. Checked with a fake or recorded model only: the stub transport served scripted
  streams through the real SDK, and no live call was made. Found while building:
  - The SDK (2.14.0) sends the key as `authorization: Bearer`, not `x-api-key`; the client test checks the header
    the SDK really sends.
  - A stream error after a 200 reaches the client as a plain `APIStatusError` whose `type` is `overloaded_error`
    or `api_error`; the retry rules match on that.
  - FastAPI's test client and the SDK both use `httpx2`, so the stub needs no new dependency. `llm.py` imports
    its transport and error types directly, so `httpx2` is declared as a dependency too.
- 2026-11-26, review of group 1 by the reviewer agent. Fixed, each with a failing test first:
  - A connection that drops mid-body arrived as a raw `httpx2` error and was not retried.
  - The deadline was not checked before the first attempt.
  - A tool timeout or an SQL error left the question's connection in an aborted transaction, so every later
    tool call failed. The dispatcher now rolls back.
  - `str.splitlines` split on form feeds and Unicode separators, so line numbers drifted from the index's.
    Lines now split on "\n" only, and U+2028 and U+2029 are shown escaped.
  - The quoted-code rule, forged references and malformed labels (design decision 6, found while building).
  - The pin test now replaces the index for real, and the caps are tested for every tool.
- 2026-11-26, group 2 built: the graph, `POST /ask`, the keyless answer, the health field, the host check and
  the tracing, checked with a fake or recorded model. Found while building:
  - A server need not report a client that left until the stream next sends, and the model can stream nothing
    for many seconds. `/ask` therefore watches for the disconnect itself and cancels the run. The test runs the
    app under uvicorn, where a real connection closes.
  - The host check refuses TestClient's default host, `testserver`, so the shared test clients use
    `http://localhost`.
  - The test suite now clears `ANTHROPIC_API_KEY` and the other key and tracing variables before every test, so a
    developer's own environment cannot turn a keyless test into a live call.
  - The recorder passes the key as `RECORD_ANTHROPIC_API_KEY`, because the suite clears the usual name.
- 2026-11-26, task 2.5 checked live: `make record-answers` recorded the four runs in 18 s, for $0.0611 in all at
  the list prices of 2026-11-26. The live API accepted every request shape: automatic caching, effort, thinking
  off for Claude Haiku 5.5, `tool_choice`, and thinking blocks sent back. Measured, per run:

  | Run | Outcome | Model calls | Cost | Time |
  |---|---|---|---|---|
  | agent | answered | 1 | $0.0172 | 3.6 s |
  | follow-up | answered | 3 (one rewrite) | $0.0152 | 7.0 s |
  | single-shot | answered | 1 | $0.0146 | 3.8 s |
  | unanswerable | not found | 3 | $0.0141 | 2.8 s |

  A weak spot to measure in the next change: a run that ends in one call writes its whole prompt to the cache,
  4,000 to 5,400 tokens here, and no later call reads it, so it pays the write premium for nothing.
- 2026-11-26, task 2.6 checked live, through the compose stack with the key. `/health` reported `answers` enabled.

  | Repository | Question | Mode | Outcome | Citations | Cost | Time |
  |---|---|---|---|---|---|---|
  | tiny-shop | How a customer places an order, and how the total is computed | agent | answered | 9 | $0.019 | 5.1 s |
  | tiny-shop | The same question | single-shot | answered | 11 | $0.016 | 4.1 s |
  | tiny-shop | A follow-up about the discount, rewritten first | agent | answered | 5 | $0.015 | 4.6 s |
  | tiny-shop | How emails are sent when an order ships (absent) | agent | see below | 1 | $0.013 | 2.6 s |
  | demo at `77e550a` | How the access token is created and verified | agent | answered, after one repair | 10 | $0.029 | 9.6 s |
  | demo | Where the first superuser is created | agent | answered, with a checked quote | 2 | $0.016 | 3.8 s |
  | demo | Which endpoint resets a password, and how the token is checked | single-shot | answered | 10 | $0.017 | 4.6 s |

  The question about emails came back "Not found in this codebase." with one citation showing that orders have no
  shipping status. That counted as `answered`, so an answer that opens with that sentence is now `not_found`
  (design decision 6, found while checking live). The recordings and these checks cost about $0.19 in all.
- 2026-11-26, review of group 2 by the reviewer agent: no blockers. Fixed, each with a failing test first: a
  repair cut off by the hard stop, the outcome on the `answer` span, tests for the final-pass note and for
  `reset`, the cap on concurrent questions, and logging an internal failure (design decisions 8 and 11).
- 2026-11-26, task 3.3 checked live, on `feat/web-chat` at `4a86a3a`: the compose stack, and the page at
  `http://localhost:3000` in a browser. The screenshots are in `docs/screenshots/`.
  - Without a key, `/health` reported `answers` "no_key" and the page showed the search-only banner. Indexing
    `evals/fixtures/tiny-shop` from the page showed the fetch phase, then "10 files, 14 chunks, 0 skipped". The
    question "How is the order total computed?" showed the step "Retrieved 8 passages" and a search answer with 8
    chips. The chip `app/orders.py:37-68` opened those lines, numbered from 37 and highlighted as Python. The
    footer read "$0.00 for 1 answer", and the home page's headers carried the Content-Security-Policy.
  - With the key, `/health` reported `answers` "enabled" and no banner showed. An agent question on how a customer
    places an order and how its total is computed streamed its steps, then provisional text with raw handles such
    as `[S6:40-43]`, until the answer replaced it. One citation repair ran, the answer had 16 chips, and the chip
    `app/main.py:40-43` opened. A follow-up on the discount codes was rewritten first, as its step showed, and was
    answered with 5 chips. The footer read "$0.044 for 2 answers".
  - In the first keyed answer, three attempts failed with `APIConnectionError`, each about 0.3 s after it started.
    The steps read "Retrying, attempt 1" before the citation repair, then "Retrying, attempt 1" and "Retrying,
    attempt 2" after it. Each call then succeeded, and the answer completed. The follow-up's calls had no failure,
    and six model-list calls made from the API container right after all succeeded. The cause was not found. A
    full retrieval eval was running on the same machine at the time.
- 2026-11-26, the Voyage choice in task 4.2, put to the maintainer before group 4 started: voyage-code-4
  instead of voyage-code-3. Voyage's pricing page lists voyage-code-3 among older models, with no free tokens,
  and gives every account its first 200 million voyage-code-4 tokens free. From Voyage's docs that day:
  - a 32,000-token context, and at most 1,000 inputs per request;
  - no per-request token limit stated for voyage-code-4, so RepoLens sends at most 100,000, a parameter, under
    the lowest limit stated for any model;
  - 1,024 dimensions by default in the model table, though the `output_dimension` list leaves the model out, so
    the request sends none and the embedder checks every vector's length;
  - 8 million tokens and 2,000 requests a minute at the basic tier, and $0.12 per million tokens.

  The tokenizer is `MongoDB/voyage-code-4` at `ac780b4`, where `voyageai/voyage-code-4` redirects. The proposal,
  design decision 19 and the ingest, evals and local-stack deltas now name voyage-code-4.
- 2026-11-26, tasks 4.1 and 4.2 built, checked against a stub server on 127.0.0.1. The key was made in Voyage's
  dashboard at the maintainer's request, and the maintainer copied it into `.env.local`, so it never passed
  through the session. Found while building:
  - The voyage-code-4 tokenizer has 151,665 tokens, and its `tokenizer.json` is 7.0 MB.
  - `urllib` follows a redirect of a POST as a GET with every header, the key included, to any host. The
    embedder refuses redirects, and a test shows the redirect's target receives nothing.
  - `tokenizers` was installed only through fastembed. The embedder imports it, so it is now declared.
  - `load_embedder` returns either kind of embedder, so the test fixture for bge-small builds its own.
  - A Voyage failure ends an ingest with its status as the reason, and makes a search return 503. During an
    answer's first search it ends the answer with an `internal` error, not `upstream`, which names the model's
    API; the next change can map it.
- 2026-11-26, task 4.3 tried live: `make eval-retrieval` measured the three local models, then stopped at
  voyage-code-4 with no results written. Voyage answered 429 to the queries, after tiny-shop's single document
  request had succeeded. Its error message gave the reason: an account without a payment method is limited to 3
  requests and 10,000 tokens a minute. The docs do not state this limit. A full run sends dozens of queries, and a
  single document request may carry up to 100,000 tokens, so neither fits that limit.
- 2026-11-26, the maintainer chose to ship voyage-code-4 unmeasured, over adding a payment method to the Voyage
  account or slowing the embedder to the reduced limit. Task 4.3 was reworded to match. ADR-0005 says why there
  is no voyage-code-4 row, and the committed results are unchanged. A full run now reports a hosted embedder
  that fails and leaves it out, instead of losing the local models' results (`test_full_run.py`).
- 2026-11-26, task 4.4 checked live with `make smoke`, after group 3 merged. The smoke now blanks both keys with
  an override file, because compose passes a developer's `.env.local` to the API, and a key there would turn
  `answers` to "enabled". The API image, measured with `docker image inspect`: 848.4 MB from a build before this
  change, 955.8 MB with the Claude SDK and LangGraph (group 2), and 964.8 MB with the voyage-code-4 tokenizer.
- 2026-11-26, review of group 4 by the reviewer agent: no blockers. Fixed, each with a failing test first:
  - A 200 from Voyage whose body was not JSON, or lacked a vector, failed as an internal error. It is now a
    Voyage failure.
  - A full run lost the local models' results when the hosted model's tokenizer could not be loaded. That model
    is now left out too.
  - Found while fixing: a run asked for voyage-code-4 alone, with no key, wrote an empty results file over the
    committed one. A run that measures no model now fails and writes nothing.
  - Kept, with a comment saying why: an `EvalError` from a hosted model's ingest leaves that model out, because the
    ingest records Voyage's refusal and the measurement raises it as an `EvalError`.
  - Notes: Voyage's own reason is kept in errors, cut to 200 characters, and the error class now says so. Error
    bodies are closed. The constants that are parameters are labelled.
- 2026-11-26, found at the archive: once merged into `openspec/specs/evals/spec.md`, the requirement "Retrieval
  runs write results" went over the 500-character limit that strict validation enforces. The hosted-embedder
  rule became a requirement of its own, "A failing hosted embedder costs no local results", with its two
  scenarios.
