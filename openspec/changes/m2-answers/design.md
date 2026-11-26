# Design: m2-answers

## Context

`m1-ingest` gives RepoLens an index:
- every kept file of the repository, stored whole;
- chunks cut along syntax, each with a header, flags and exact lines;
- dense, full-text and hybrid search with no API key;
- permalinks to exact lines for GitHub sources;
- spans for each ingest phase.

This change puts answers on top of that index. See proposal.md (Why). Everything a citation needs already
exists: a path, a line range, the text of those lines, and a permalink.

## Goals / Non-Goals

**Goals:**

- No citation reaches the user unless the server has checked that it names lines the model was shown.
- Repository text stays data from retrieval to the browser: fenced and escaped for the model, escaped for the
  reader, and never loaded as remote content.
- Every run ends within budgets that bound its cost, with a typed outcome and stop reason.
- Request building and response parsing are tested through the real SDK, offline, and against responses the API
  really sent.

**Non-Goals:**

- Measuring answer quality. That is the next change; this one builds what it measures.
- Supporting more than one model provider.

## Settings

| Variable | Default | Used by |
|---|---|---|
| `ANTHROPIC_API_KEY` | unset | answers; unset means search-only answers |
| `REPOLENS_ANSWER_MODEL` | `claude-sonnet-5-5` | the agent and single-shot calls |
| `REPOLENS_REWRITE_MODEL` | `claude-haiku-5-5` | the follow-up rewrite |
| `REPOLENS_ALLOWED_HOSTS` | `localhost,127.0.0.1,api` | the API's host check (decision 18); `api` is the compose service name |
| `VOYAGE_API_KEY` | unset | voyage-code-4, when `REPOLENS_EMBEDDER` selects it |

The budgets and limits are design parameters (proposal.md, Assumptions), held in one frozen dataclass in the
code. They are not settings. Tests pass smaller ones, including budgets of a fraction of a second, and the graph
version (decision 14) changes when they do.

## The event contract

**The request:** `POST /ask` with a JSON body:
- `question`: 1 to 2,000 characters;
- `history`: up to 20 earlier turns, each `{"question": up to 2,000 characters, "answer": up to 20,000
  characters}`;
- `mode`: `agent` (the default) or `single_shot`.

**The response:** `text/event-stream`. Each event is `event: <name>`, then `data: <one JSON object>`, then a
blank line.

| Event | Data | When |
|---|---|---|
| `step` | `kind` plus fields: `rewrite` {`question`}, `rewrite_skipped` {`reason`}, `history_trimmed` {`kept`}, `retrieve` {`hits`}, `tool` {`name`, `input`, `ok`, `handles`}, `retry` {`attempt`, `reason`}, `repair` {`errors`}, `final_pass` {`reason`} | as the run progresses |
| `token` | `text` | provisional answer text, as it streams |
| `reset` | `{}` | the provisional text so far is void: a retry or a repair follows, or the turn ended in a tool call |
| `answer` | `mode` (`agent`, `single_shot`, `search`), `outcome`, `stop_reason`, `text`, `citations` [{`n`, `path`, `start_line`, `end_line`, `permalink` (string or null), `lines` (list of strings, one per line)}], `dropped` [{`citation`, `reason`}] | once, after validation, unless the run failed |
| `usage` | `models` {id: {`input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`}}, `cost_usd` (number or null), `prices_as_of`, `model_calls`, `attempts`, `latency_ms`, `ttft_ms` (number or null), `prompt_version`, `graph_version`, `trace_id` | once, after `answer`, or after `error` when any model call was made |
| `error` | `code` (`upstream`, `auth`, `spend_limit`, `internal`), `message` | when the run fails |
| `done` | `{}` | always, last |

- A run that succeeds sends `answer`, `usage`, `done`. A run that fails sends `error`, then `usage` when any
  model call was made, then `done`, and no `answer`.
- `outcome` is one of:
  - `answered`: at least one valid citation;
  - `not_found`: the run ended normally (`end_turn`) and no valid citation remains;
  - `incomplete`: a budget or `max_tokens` stopped the run and no valid citation remains;
  - `refused`: the model declined;
  - `search_only`: no API key.
- `stop_reason` is one of `end_turn`, `tool_budget`, `time_budget`, `token_budget`, `max_tokens`, `refusal` or
  `no_key`.
- The answer `text` is Markdown. Each citation appears in it as `[n](#cite-n)`, where `n` indexes `citations`.
  `lines` holds the cited lines escaped as in the source blocks (decision 5).
- Errors found before the stream starts get the JSON errors that `/search` returns: 422 for invalid input, 404
  with no ready index, 409 on an embedder mismatch, and 503 when the embedder cannot load.

The web change (task group 3) builds against this table, so a change to it needs a dated note in tasks.md.

## Decisions

### 1. LangGraph runs the loop, and the official SDK makes every call (ADR-0004)

The graph has the nodes `rewrite`, `retrieve`, `model`, `tools`, `validate`, `repair` and `finish`. Conditional
edges carry every stop condition (decision 8).
- The nodes are async functions over a typed state.
- There is no checkpointer: each question is one run.
- Nodes emit events with LangGraph's stream writer, and the endpoint reads them with
  `astream(stream_mode="custom")`. This works in async nodes on Python 3.11 and later.
- LangGraph's recursion limit, 30 steps, is a second fence behind the budgets.
- LangSmith tracing, which `langchain-core` can switch on from environment variables, is disabled in code
  around every run, so a stray variable cannot send content anywhere.

Inside the nodes, every model call goes through RepoLens's client module (decision 2), which uses the
`anthropic` SDK directly.

- Rejected: a hand-written loop. It is less code today. As graph edges, though, each stop condition is named,
  tested on its own and traced as its own span, and the next change's ledger can record the path a run took.
- Rejected: `langchain-anthropic` chat models. That wrapper would hide the request fields this change depends
  on: thinking blocks, cache markers, tool choice and stop reasons.
- Rejected: the SDK's tool runner (beta). It runs simple loops well, but the final pass without tools, the
  citation repair and three separate budgets fit an explicit graph better, and it is a beta dependency.
- Rejected: Claude Managed Agents. The tools must run in-process against the local index, and the budgets and
  the validation must be RepoLens's own tested code.
- Would change: a deployment standardised on Azure AI Foundry agents. Microsoft Agent Framework workflows can
  host the same node functions; the node functions and the event contract are the seam.

### 2. One client module, RepoLens's retry policy, typed outcomes

`repolens/llm.py` is the only module that imports `anthropic`. Ruff's banned-API rule (TID251) enforces this,
with a per-file exception. The module builds an `AsyncAnthropic` client:
- with the key from settings, passed explicitly;
- with `max_retries=0`;
- with a timeout of 5 s to connect and 60 s per read;
- with the SDK's OpenTelemetry option set (decision 15).

Every call streams (`messages.stream`), forwards text deltas, and returns a typed outcome: `Completed`,
`Refused`, `Truncated` (the `max_tokens` stop reason) or `Failed` with a kind. Each outcome carries the usage
that each attempt reported. A stream cancelled or failed part-way counts the usage it reported before it ended.

**Retried:** connection errors and timeouts, 408, 429, every status of 500 or above (529 included), and an
`overloaded_error` or `api_error` event in the middle of a stream.

**Not retried:**
- every other 4xx;
- a spend-limit 429, which has no `retry-after` and carries `error.details.error_code`
  `enforced_spend_limit_reached`;
- a `retry-after` longer than 10 s, which fails with `upstream` and says how long the API asked to wait;
- a refusal.

**Timing:**
- at most 3 attempts;
- 1 s and then 2 s apart, plus up to 0.5 s of jitter, or exactly the `retry-after` value;
- no attempt starts after the hard stop;
- a retry after text was forwarded emits `reset` first;
- the sleep function and the jitter are injected, so tests check the requested delays without waiting.

- Rejected: the SDK's built-in retries. They cannot see the question's time budget, they do not retry a stream
  that fails part-way, and their attempts never reach the usage count.
- Rejected: a provider-neutral interface. There is one provider, so an interface would be guesswork.

### 3. Models and thinking

**Answers:**
- `claude-sonnet-5-5`, with adaptive thinking (its default) at effort `medium`, and `max_tokens` 8,000.
- Thinking text is not displayed: `display` keeps its default, which omits it.
- Thinking blocks go back to the model unchanged within a run.

**History within a run is append-only.** Every request in a run sends the same system prompt and the same tool
definitions, and repeats the earlier messages unchanged, thinking blocks included. The model's history-editing
check then always passes, and the cache stays warm. A tool result is cut to size before it is appended, never
after.

**Rewrites:** `claude-haiku-5-5`, with `thinking: {"type": "disabled"}`, effort `low` and `max_tokens` 300.

Claude Sonnet 5.5 rejects forced tool choice (`any` or `tool`), so RepoLens sends only `auto` and `none`.

- Rejected: `between_tools`, the setting with no extended thinking. It is cheaper, but nothing yet measures what
  it costs in quality. The next change's evals can compare effort levels.
- Rejected: effort `high`, the model's default. It spends more thinking tokens, billed as output, on every
  step of a loop that already reasons through its tool calls.
- Rejected: Claude Opus 5.5 for answers. At list prices it costs twice as much ($4 and $20 per million input
  and output tokens, against $2 and $10). The evals can compare it later.

### 4. Prompt caching

There are two cache breakpoints:
- one explicit breakpoint on the system prompt, which never changes between questions (the tools render
  before it, sorted by name);
- the request-level automatic breakpoint, so each call in the tool loop reads the conversation that the
  previous call wrote.

Everything that varies per question comes after the system prompt: the fence tag, the sources, the history and
the question.

The final pass and the repair set `tool_choice: none`. That change makes the call miss the message cache, while
the tools and the system prompt stay cached. One uncached read of the conversation is accepted, for the
guarantee that those calls use no tool.

- Rejected: no caching. Every call in the loop would pay full price for the whole conversation again.
- Rejected: moving explicit breakpoints forward by hand. The automatic breakpoint does the same, with no
  bookkeeping.

### 5. Source blocks and other repository text

```text
<source-{tag} id="S3" path="app/auth.py" lines="10-42" flags="instruction_like">
10| def hash_password(password: str) -> str:
11|     ...
</source-{tag}>
```

- **The tag:** `{tag}` is 16 hexadecimal characters from `secrets.token_hex(8)`, drawn for each question and
  declared once at the top of the first user message. If any text bound for the prompt contains the tag, a new
  tag is drawn.
- **All repository text is fenced:** file content in `source` blocks, a directory listing in a `listing` block,
  and suggested paths in a `paths` block, each tagged the same way. A tool result holds only these blocks and
  RepoLens's own fixed sentences. The path the model asked for is never echoed back.
- **Paths are JSON strings:** attribute values and listing lines are written with JSON string escaping, so a
  file name with a quote, an angle bracket or a newline cannot break out of its attribute or its line.
- **Hidden characters:** the classes the guardrails flag are shown escaped, as `<U+202E>`, both to the model and
  in the UI. The model and the reader then see what a human reviewer would miss.
- **Long lines:** a line over 500 characters is cut, with a marker that gives its full length.
- **Handles:** numbered per question, in the order blocks are made. A chunk shown again keeps its handle, and a
  tool result that would repeat it says `S3 (already shown)` instead.

- Rejected: escaping repository text as XML. That changes the code the model reads and quotes; the random tag
  already stops text from closing its block.
- Rejected: a fixed tag. Repository text could contain the closing tag.

### 6. Citations and their validation

**The grammar:** `[S3:12-18]`, `[S3:12]`, or several citations separated by commas in one bracket, as in
`[S3:12-18, S7:4]`. An en dash counts as a hyphen.

**A citation is valid when** its handle was given out in this question, its start is not after its end, and its
range lies inside the block. A range outside its block, but inside another block of the same file in this
question, is accepted and re-pointed to that block, because the model was shown those lines.

**Quoted code:** a fenced code block, at any indent, quotes the citations on the nearest non-blank line above
it. Each non-blank line of the block, trimmed, must appear, trimmed, among the cited lines. Two allowances:
- a line-number prefix copied from a source block is ignored;
- a line that is only an ellipsis (`...` or `…`, optionally after `#` or `//`) is skipped.

**Repair:** when any citation is invalid, one extra call receives the validator's errors. Each error names the
citation and the reason, and the block that does cover the range, when one does. In agent mode the repair keeps
the same tool definitions and sets `tool_choice: none`, because the history holds tool calls and thinking blocks
that a request without tools would reject. Single-shot runs have no tools at all. The repair answer is validated
again, and any citation still invalid is removed from the text and listed in `dropped`. No repair runs after the
hard stop.

**Outcomes:** an answer with at least one valid citation is `answered`. With none left:
- after a normal end, the text becomes exactly "Not found in this codebase." and the outcome is `not_found`; an
  answer that already is exactly that sentence needs no repair;
- after a budget or `max_tokens` stop, the text says the run stopped at that limit before it could cite the code,
  and the outcome is `incomplete`. RepoLens does not claim the code lacks an answer it never finished looking
  for.

**Rendering:**
- Model-written links whose target starts with `#cite-` are first replaced by their link text, so the model
  cannot forge a reference.
- Each distinct valid (block, start, end) then gets a number, in order of first use, and the text carries
  `[n](#cite-n)`.
- The `citations` list holds the path, the lines, the permalink and the cited text, escaped as in the block.

Found while checking live (2026-11-26): asked about something the code does not have, the model replied
"Not found in this codebase." and then cited the lines that show the absence. That counted as `answered`. An
answer that opens with that sentence is now `not_found`, and keeps its citations as evidence.

- Rejected: citations as structured JSON output. The reader sees prose with references in it, and a separate
  list drifts away from the text.
- Rejected: letting the model cite `path:line`. It could cite a real file it never read; handles limit
  citations to what it was shown.
- Rejected: dropping invalid citations with no repair. A wrong line number is the most likely error, and one
  call without tools is cheap.

Found while building (2026-11-26): the first rule checked a quote only when the line right above its fence ended
in a citation. The group 1 review showed a made-up quote passing when that line ended in a colon, when a blank
line came before the fence, or when the fence was indented inside a list item. The rule now looks at the nearest
non-blank line above the fence, wherever its citations sit, and accepts any indent. It also neutralises
reference links with titles and reference definitions, and labels a malformed citation by its handle alone.

### 7. Tools and the dispatcher

**The tools:**

- `search_code` {`query`: 1 to 500 characters; `mode`: hybrid, dense or fts, default hybrid; `k`: 1 to 10,
  default 6}. Runs the same search as `/search`, for the question's repository, and returns blocks.
- `open_file` {`path`; `start_line` of 1 or more, default 1; `end_line` not before `start_line`}. Returns
  stored lines, clamped to the file, at most 200 per call, with a marker naming the next start line.
  - An unknown path returns an error, with up to 3 of the closest indexed paths in a `paths` block.
  - A file skipped at ingest returns its skip reason, never its content.
- `list_directory` {`path`, default the root}. Returns the direct children among indexed paths, in a `listing`
  block, with a line count for each file and a file count for each folder, at most 200 entries.

**Paths** are relative and normalised. An absolute path, or one with a `..` segment, is an error. The tools read
the repository whose id was fixed when the question started. If an ingest replaces the index mid-answer, the
tools then return an error instead of mixing two indexes. Both `/search` and the tools use one search function,
which takes that repository id, and one lookup that returns chunk rows (text, header, lines, flags, permalink)
by id.

**The dispatcher:**
- An unknown tool gets an error result.
- Input is validated by a strict pydantic model.
- Each call has a 5 s timeout.
- Any exception becomes "the tool failed", with only the exception type logged.
- A result over 12,000 characters is cut at a line, with a marker.
- Every `tool_use` gets a `tool_result`, including calls refused for a budget.
- Tools run one at a time, in the order the model asked for them. No tool call starts after 60 s; later calls
  get the time-budget error.

`eager_input_streaming` stays off. The inputs are a few dozen bytes, and buffered inputs keep the API's own
validation, which RepoLens repeats.

- Rejected: reading files from disk or from a checkout for `open_file`. The index already stores every kept
  file. Reading only from it means a tool cannot reach anything the index does not hold.
- Rejected: running tools in parallel. Each query takes milliseconds, and a fixed order keeps the handles
  deterministic.

### 8. The graph and its budgets

```text
[rewrite, with history] -> retrieve -> model <-> tools
                                         |
                                      validate -> [repair -> validate] -> finish
```

**Before each tool-enabled model call,** the loop checks three budgets:
- fewer than 6 tool calls used;
- under 60 s elapsed;
- a projected prompt under 60,000 tokens. The projection is the previous call's input, cache reads and writes
  included, plus an estimate of what was appended since.

When a check fails, the next call is the final pass. It keeps the same tools, sets `tool_choice: none`, and adds
a short note saying the tools are finished, so the model answers from what it has read. The note is a text block
after the tool results, in the same user message.

**When the model asks for more tools than remain,** the extra calls get an error result ("tool budget used
up").

**A turn that stops at `max_tokens` with a `tool_use` block** runs none of its tools, because their inputs may
be cut off. Each gets an error result, and then the final pass runs.

**At 90 s,** the call in flight is cancelled, and the text received so far is validated as the answer, with no
repair. The stop reason is `time_budget`.

- Rejected: a dollar budget per question. The budgets above already bound the worst case (about $1.84, see
  proposal.md). A dollar check must assume the full `max_tokens` for the next call, so it would end most loops
  after a few calls.
- Rejected: summarising or editing earlier tool results to stay under the prompt budget. An edit breaks the
  model's history check and the cache.

Found while building (2026-11-26), in the group 2 review:
- A repair cut off by the hard stop before any of its text arrived kept the stop reason `end_turn`, so a run that
  ran out of time reported `not_found`. The run now keeps its first answer and stops with `time_budget`.
- A tool call that arrives despite `tool_choice: none` ends the run without a repair, because the repair request
  would carry a `tool_use` with no result.

### 9. Follow-ups and history

The request carries up to 20 earlier turns. They are kept whole, newest first, while they fit 6,000 estimated
tokens: characters divided by 3, a deliberate over-estimate for code. The first turn that does not fit, and every
older one, is dropped. When even the newest turn does not fit, no history is sent, and the step reports 0 turns
kept.

**With history,** Claude Haiku 5.5 rewrites the latest question into a standalone one, which drives the
prefetch. The rewrite must be non-empty and at most 500 characters. Otherwise, and on any failure, the original
question is used, and a step says so.

The answering prompt carries the trimmed history inside one `history-{tag}` block, as data for resolving
references. Earlier answers are never replayed as assistant turns.

- Rejected: history as alternating assistant turns. Earlier answers quote repository text, which would then
  sit in the model's own voice, outside any fence.
- Rejected: storing conversations on the server. That is out of scope; the next change's ledger records
  answers, not sessions.

### 10. Single-shot mode

The same graph, with tools off: rewrite, retrieve, one call without tools, validate (with one repair), finish.

- Rejected: a separate code path. The comparison with the agent is fair only when the prompts, the sources and
  the validation are shared.

### 11. The `/ask` stream

- The endpoint returns a Starlette `StreamingResponse` with `text/event-stream` and
  `cache-control: no-cache, no-transform`. The contract is in the table above.
- A client disconnect cancels the run, including the model stream in flight, so no tokens are spent on a
  reader who has left. Its test runs the app under uvicorn on 127.0.0.1, because an in-process test client
  cannot drop a stream part-way.

Found while building (2026-11-26), in the group 2 review: each question holds a pooled connection for its whole
run, and the pool has five. At most 3 questions now run at once, a design parameter, and a fourth gets 429. The
other connections stay free for `/health`, search and ingest, so a busy chat cannot fail the health check.

- Rejected: `sse-starlette`. A dependency for a few lines of framing.
- Rejected: WebSockets. One-way streaming over plain HTTP is simpler to proxy.

### 12. Usage and cost

A `PRICES` table, dated 2026-11-26, is matched by the longest model-id prefix. Cost is the sum of four terms,
each at that model's own price:
- input tokens times the input price;
- cache writes times the cache-write price;
- cache reads times the cache-read price;
- output tokens times the output price.

Usage sums the reported usage of every attempt, for both models. A model missing from the table gives
`cost_usd: null` and a warning log line; it never fails a request. Time to first token is measured to the first
text delta of the answer.

- Rejected: the Usage and Cost API. It needs an admin key and is not per request.

### 13. Keyless answers and health

Settings read `ANTHROPIC_API_KEY` as a secret string. Without it, no client is built, and `/ask` returns the top
hybrid results as an answer with `mode: search`. The SDK's own credential discovery (`ANTHROPIC_AUTH_TOKEN`, CLI
profiles) is never used, because the key is always passed explicitly and no client is built without one.

`/health` gains `answers`: `enabled` when a key is set, `no_key` otherwise. A set key is not tested with a call.

- Rejected: checking the key at startup with a call. The API must start with no network, just as it starts with
  no database.

### 14. Prompt and graph versions

Every fixed instruction text lives in the prompt files:
- the system prompts for answers and rewrites;
- the preamble that declares the tag;
- the final-pass note;
- the repair message template.

**The versions:**
- `prompt_version`: the first 12 hexadecimal characters of a SHA-256 over the canonical JSON of those files and
  the tool definitions, exactly as sent.
- `graph_version`: the same hash over the compiled graph's nodes and edges and the budget parameters.

Both appear in the `usage` event, on the `answer` span and in each recording, next to the model ids.

- Rejected: version numbers bumped by hand. They drift from what they describe.

### 15. Telemetry

**Model calls** are traced by the SDK's own spans, with the SDK pinned because its tracing is in beta. The client
sets the SDK's `open_telemetry` option in code: the app's tracer provider, and `content_mode: metadata_only`.
Because the option is set in code, no environment variable can switch content on.

**RepoLens adds:**
- an `answer` span: outcome, stop reason, versions, cost and counts;
- one child span per graph node: `answer.rewrite`, `answer.retrieve`, `answer.model`, `answer.tools`,
  `answer.validate`, `answer.repair` and `answer.finish`;
- an `answer.tool` span per call, with the tool name, duration, result size and error flag.

No span or log line carries the question, the history, the answer, a prompt, a tool input or file text. The
SDK's logger is held at WARNING, and LangSmith tracing is off (decision 1).

- Rejected: hand-written GenAI spans for model calls. They would duplicate the SDK's, which already set the
  GenAI token attributes.
- Rejected: a community Anthropic instrumentation package. Another dependency, which lags the SDK.

### 16. Tests through the real SDK

A stub transport for the SDK's HTTP library (`httpx2`) is installed through `DefaultAsyncHttpxClient`. It serves
Messages API event streams of two kinds:
- **scripted streams,** built by a test helper: `message_start`, content blocks, deltas, and `message_delta`
  with usage and a stop reason;
- **recorded streams,** from live runs.

The stub lives in `api/tests/`. `create_app` takes an optional model-client factory, just as it takes an
embedder and a scanner, and production passes none.

**Recordings:** four live runs on tiny-shop. Each is stored as JSON:
- the prompt version and the models;
- each request body, with the fence tag replaced by a placeholder;
- each response stream;
- the chunk ids that each search returned.

The replay rebuilds the same run. Its searches return the recorded chunk ids, so differences in vector
arithmetic between CPU architectures cannot reorder results. It fails when a request differs from its recording,
naming the first difference and `make record-answers`. The four runs:
- an agent answer: how passwords are hashed and checked;
- a follow-up through the rewrite: where that function is called;
- a single-shot answer: where the auth token is verified;
- an unanswerable question, the golden case `payment-provider`: which payment provider checkout uses.

- Rejected: mocking the SDK at the Python level. Request building and stream parsing would go untested.
- Rejected: scripted streams alone. They encode what we believe the API sends; recordings show what it sent.

### 17. Web

**Routing:** the browser talks only to the web server. Route handlers proxy `POST /api/ask` (streamed through
unchanged), `POST /api/repos` and `GET /api/repos/current` to the API. Next.js's response compression is off,
because gzip would buffer the stream; the app is served locally.

**Streaming:** an SSE parser over `fetch` and `ReadableStream` (`EventSource` cannot POST), and a reducer from
events to chat state. Both are unit-tested on recorded event text. A JSON error returned before the stream starts
is shown as the run's error.

**Rendering answers:** `react-markdown`, with no raw HTML. An image renders as its alt text. A link renders as
plain text, except `#cite-n`, which renders as a chip.

**Chips:** a chip opens the cited lines, with their numbers and the permalink as text. Highlighting comes from
shiki: its core build, the JavaScript regex engine, a fixed set of languages and one theme, loaded the first
time a chip opens.

**Content-Security-Policy on every page, in the production build:**

```text
default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline';
img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'none'; frame-ancestors 'none';
object-src 'none'; base-uri 'self'; form-action 'self'
```

Inline scripts are allowed because Next.js hydrates with them, and inline styles because shiki colours with
them. Cross-site scripting is prevented at the source instead, since answers render with no raw HTML. The policy's
job here is to stop an answer from loading anything remote. The development server adds `'unsafe-eval'`, which
React's refresh needs.

**The rest of the page:**
- The session cost sums `usage.cost_usd`.
- A notice appears for a budget stop reason, or for dropped citations.
- The banner appears when health says `no_key`, or when an answer's mode is `search`.

- Rejected: `EventSource`. It sends GET only, which would put the question in a URL.
- Rejected: highlighting on the API. The browser already has the lines, and the API stays free of rendering.
- Rejected: Prism. It is smaller, but shiki uses the TextMate grammars that VS Code uses, so code looks as it
  does in the reader's editor.
- Rejected: a nonce-based policy. It forces every page to render dynamically, to guard against script injection
  that the Markdown rendering already rules out.

### 18. Keys in the stack, and requests from other sites

Compose already gives the API `.env.local` when the file exists (`env_file` with `required: false`), and the
stack starts without it. This change adds tests, not configuration: the smoke test runs keyless and checks that
`/health` reports `no_key`, that `/ask` returns a search-mode answer, and that the web page sends the policy.

A page on another site, open in the user's browser, must not be able to spend the key or swap the index:
- **The API** refuses any `Host` outside `REPOLENS_ALLOWED_HOSTS`, with Starlette's trusted-host middleware.
  That stops DNS rebinding.
- FastAPI refuses a JSON body sent without a JSON content type. Checked on 0.165.0, it answers 422 both to
  `text/plain` and to no content type at all, and a test keeps that true. The API sends no CORS headers, so a
  cross-site page cannot send it a JSON request either.
- **The web proxy routes** refuse a body that is not JSON (415), an `Origin` from another site (403) and a
  `Host` outside the local names (403).

- Rejected: `ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}` from the shell. It puts the key in shell history and
  process listings.
- Rejected: CSRF tokens. There are no sessions or forms; the origin, host and content-type checks close the
  same hole with less code.

### 19. voyage-code-4

`VoyageEmbedder` sits behind the existing `Embedder` protocol:
- model id `voyage-code-4`;
- `input_type` `document` or `query`, for which Voyage prepends its own prompt;
- `truncation: false`, so an input that is too long fails instead of being cut;
- no `output_dimension`. Voyage's model table gives voyage-code-4 1,024 dimensions by default, but the
  parameter's own list of models leaves it out. So the request sends none, and every returned vector must have
  1,024 values, or the batch fails.

It speaks HTTP through `urllib.request`, with a 30 s timeout and the model client's transient-failure retries: 3
attempts, on 429, 5xx and network errors. Any other status fails at once. It follows no redirect, so the key
goes to Voyage's endpoint only.

**Token counts** come from the model's tokenizer on the Hugging Face Hub: `MongoDB/voyage-code-4`, where
`voyageai/voyage-code-4` redirects, pinned to revision `ac780b405e54ff8b3aff681270e0e03840fed2f3`. It is
fetched like the local models' files, without an ONNX file. The image carries it, so switching embedders needs
no download. The chunk cap stays at 1,024 tokens, so chunks match the local models' chunks as closely as the
tokenizers allow. A count includes Voyage's document prompt.

**Batches** hold at most 1,000 inputs, Voyage's stated limit, and at most 100,000 tokens. Voyage's docs state
no per-request token limit for voyage-code-4. The 100,000 is a parameter, under the lowest limit they state for
any model, 120,000.

**Rate limits and price,** from Voyage's docs on 2026-11-26: 8 million tokens and 2,000 requests a minute at
the basic tier, and $0.12 per million tokens after the first 200 million, which are free for every account.

**Without `VOYAGE_API_KEY`,** selecting `voyage-code-4` fails the ingest before the source is fetched, and fails
search with 503. Each error names the variable. A failure from Voyage ends the ingest with its status as the
reason.

`make eval-retrieval` includes voyage-code-4 when the key is set, and otherwise says that it was skipped. ADR-0005
records the measured comparison. The default embedder stays local and keyless.

No migration is needed: `chunks.embedding` is an untyped `vector` column, and the index is one repository at a
time.

- Rejected: the `voyageai` package. It pulls in an async HTTP stack and more, for one POST.
- Rejected: `httpx2` directly. It reaches RepoLens only as a dependency of the Claude SDK, and the embedder
  should not lean on it.
- Rejected: voyage-code-3, which the draft named. Found while building, 2026-11-26: Voyage's pricing page now
  lists it among older models, with no free tokens, while voyage-code-4 gets 200 million. The maintainer chose
  voyage-code-4.

## Risks / Trade-offs

- [Answers send repository text to Anthropic, and voyage-code-4 sends every chunk and every search query to
  Voyage] → Both are opt-in by key, the README says so, and keyless use sends nothing anywhere.
- [The SDK's tracing is in beta, so span names and attributes can change] → The SDK version is pinned, and a test
  asserts the attributes RepoLens relies on, so an upgrade that changes them fails CI.
- [The model ignores the citation format, or cites lines it was not shown] → The validator, the single repair
  and the outcome rules bound the damage. The next change measures how often it happens.
- [Prompt injection in repository text] → The fences, the escaping, the flags and the system prompt reduce the
  risk; they do not remove it. The tools cannot reach anything outside the index, and the UI loads nothing
  remote, which limits what a successful injection can do. The next change's injection suite measures the rest.
- [Retries can multiply the worst case] → The $1.84 bound excludes retried failures; three attempts per call
  could triple it in the worst case. The hard stop at 90 s caps how many attempts fit.
- [Recordings tie CI to a paid re-recording whenever a prompt changes] → That is intended: a prompt change must
  be re-measured. A re-recording costs under $0.50, and the make target prints its estimate first.
- [Cost figures come from list prices on one date] → The table is dated, every answer reports the date, and the
  UI labels the cost as an estimate.
- [Voyage's limits for an account without a payment method are not stated] → The batching respects the stated
  limits, a 429 is retried, and a failure ends the ingest with its status. The first run measures the rest.
- [The character-based token estimate is coarse] → It is used only to trim history and to project the next
  prompt. The bound that matters, `max_tokens`, is enforced by the API.
