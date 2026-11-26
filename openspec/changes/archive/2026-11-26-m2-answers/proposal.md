# Proposal: m2-answers

## Why

RepoLens can index a repository and search it, but it cannot answer a question yet. This change adds answers
that a reader can check:
- Claude reads the index through tools.
- Every citation names lines the model was shown, and the server checks each one before the answer reaches
  the user.
- When the code does not answer the question, the answer says so, and when a limit stopped the run, it says
  that instead.

Without an API key, RepoLens still returns cited search results, so a fresh clone stays useful.

## What Changes

- **Model client:**
  - One module talks to Claude, through the official `anthropic` SDK, and a lint rule bans the import
    everywhere else.
  - The SDK's own retries are off. RepoLens retries network failures, 408, 429 and every 5xx (529 included)
    itself, inside the question's time budget. It never retries a spend-limit 429.
  - Refusals, truncation and failures come back as typed outcomes.
  - Cost comes from a dated price table. It counts cache reads and writes, and sums every attempt.
- **Prompts:** versioned files in the package. The version is a hash of every fixed instruction text and the
  tool definitions, exactly as sent. Every answer reports it.
- **Sources and citations:**
  - Repository text reaches the model only inside tagged blocks: file content with a handle such as `S3`, its
    path, its line range, its flags and a number on every line; and directory listings and paths, written as
    JSON strings. The tag ends in a random suffix drawn for each question, so repository text cannot close a
    block.
  - The model cites `[S3:12-18]`. The server accepts only handles it gave out for this question, with lines
    inside the block, and it checks quoted code against the cited lines.
  - Invalid citations get one repair call with the validator's errors, then they are dropped. An answer left
    with no valid citation becomes "Not found in this codebase." after a normal end, or says which limit
    stopped the run.
- **Tools:**
  - `search_code`, `open_file` and `list_directory` read only the index in Postgres.
  - A dispatcher validates each input, applies a timeout and caps the result size. It turns every failure
    into an error the model can act on.
- **Agent:** a LangGraph graph.
  - A follow-up is rewritten into a standalone question (Claude Haiku 5.5).
  - Hybrid results are prefetched, then Claude Sonnet 5.5 runs a tool loop, then the citations are validated.
  - Budgets cap tool calls, wall time, prompt tokens per call, output tokens and tool-result size.
  - A final pass with tools disabled makes every run end in prose, with a typed outcome and stop reason.
- **Single-shot mode:** retrieve, make one call, validate the same way. It is the baseline that the next
  change's evals compare the agent against.
- **API:**
  - `POST /ask` streams server-sent events: steps, provisional text, the validated answer with its
    citations, usage and cost, and errors. `done` comes last.
  - Without `ANTHROPIC_API_KEY`, the same stream carries the top search results, and says that answers need
    a key.
  - `GET /health` reports whether answers are enabled.
  - The API refuses host names outside an allowed list, so a page on another site cannot reach it through
    DNS rebinding.
- **Web:**
  - An ingest screen with live status.
  - A chat that streams answers.
  - Citation chips that open the cited lines with syntax highlighting.
  - A banner in search-only mode, a running session cost, and a notice when a limit cut a run short or
    citations were dropped.
  - Answers load no remote content: Markdown is rendered without images, raw HTML or live links, and a
    Content-Security-Policy backs that up.
  - The proxy routes refuse requests from other sites.
- **Observability:**
  - Spans for every graph node, tool call and model call. The model-call spans come from the SDK, in its
    metadata-only mode, which is set in code.
  - Telemetry never carries question, answer, prompt or file text, and LangSmith tracing stays off.
- **Recorded answers:**
  - Four live answers about the tiny-shop fixture are recorded once, then replayed in CI through the real SDK.
  - A replay fails when the request RepoLens builds no longer matches the recording, so a prompt or
    formatting change needs a re-recording.
- **voyage-code-4:** a hosted embedder behind the existing seam. It is used when chosen and keyed, and
  measured on the demo repository in the same results table. The draft named voyage-code-3; see the dated
  note in tasks.md.
- **ADR-0004:** the agent framework, with the condition that would switch it.

## Capabilities

### New Capabilities

- `answering`: turning a question into an answer whose every citation the server has checked.

### Modified Capabilities

- `guardrails`: adds tagged blocks for all repository text, fenced history, and tools that read only the
  index.
- `observability`: adds spans for answers, and extends the content rule to questions, answers and prompts.
- `service-health`: `/health` reports whether answers are enabled.
- `web-ui`: adds the ingest screen, the streamed chat, citation chips, the search-only banner, the session cost
  and the rule against remote content.
- `local-stack`: the keyless stack answers in search mode, other sites cannot drive it, and the image carries the
  voyage-code-4 tokenizer. Compose already passes `.env.local` to the API when the file exists.
- `quality-gates`: one module imports the Claude SDK, and replayed recordings fail when the request drifts.
- `ingest`: adds voyage-code-4 as an opt-in hosted embedder.
- `evals`: retrieval runs include voyage-code-4 when its key is set.

## Out of Scope

- Answer evals, which the next change builds on this one:
  - faithfulness judging;
  - refusal accuracy on unanswerable cases;
  - agent against single-shot;
  - the injection suite.
- The answer ledger and the "why this answer" drawer (next change).
- Full-text and hybrid ranking changes. The weak full-text result from `m1-ingest` stands until the next
  change's larger golden set allows a held-out check.
- Stored conversations. The browser holds the history and sends it with each question.
- Authentication, more than one user, rate limits, and spend caps beyond the per-question budgets.
- Reranking, and exposing the tools as an MCP server.

## Assumptions Taken as Defaults

Every number below is a design parameter, not a measurement.

- **Models:** `claude-sonnet-5-5` answers and `claude-haiku-5-5` rewrites follow-ups. Both are settings.
- **Thinking:** adaptive thinking at effort `medium` for answers; thinking off and effort `low` for rewrites.
- **Budgets per question:**
  - 6 tool calls;
  - no tool call after 60 s, and a hard stop at 90 s;
  - 60,000 prompt tokens per model call;
  - 8,000 output tokens per model call, thinking included;
  - 12,000 characters per tool result.
- **Retrieval for answers:**
  - 8 chunks prefetched with hybrid search;
  - `search_code` returns 6 chunks by default and 10 at most;
  - `open_file` returns at most 200 lines, each cut at 500 characters.
- **Requests:** a question of up to 2,000 characters, and up to 20 earlier turns, each with a question of up to
  2,000 characters and an answer of up to 20,000.
- **History:** kept in whole turns, newest first, within about 6,000 tokens, estimated as characters divided
  by 3.
- **Retries:** at most 3 attempts per model call, 1 s and then 2 s apart, or the server's `retry-after` when it
  is 10 s or less. No retry may run past the hard stop.
- **Allowed hosts for the API:** `localhost`, `127.0.0.1` and `api`, the compose service name.
- **Prices:** list prices on 2026-11-26, per million tokens:
  - Claude Sonnet 5.5: $2 input, $10 output, $0.10 cache read, $2.50 cache write (5-minute TTL, 1.25 times
    input);
  - Claude Haiku 5.5: $0.10 input and $0.50 output, for prompts up to 100,000 tokens. Its cache prices are
    checked against the pricing page when the table is written.
- **voyage-code-4:** 1,024 dimensions, with inputs never truncated. At most 1,000 inputs and 100,000 tokens
  per request; the token cap is a parameter, because Voyage's docs state none for this model.

## Impact

- **Data leaving the machine:** answers send the question, the history and the repository text they read to
  Anthropic, and voyage-code-4 sends every chunk and every search query to Voyage. Both happen only with their key set. Keyless use
  sends nothing.
- **API spend.** These are estimates from the parameters above, not measurements:
  - A typical agent answer costs about $0.05 to $0.15, and a single-shot answer about $0.03. The Notes in
    tasks.md replace these with measured costs once the first recording exists.
  - The worst case per question follows from the budgets: 8 model calls, each with 60,000 prompt tokens at the
    cache-write price plus 8,000 output tokens, is about $1.84. Retried failures could multiply that by up to
    3, within the 90 s stop.
  - Recording the four replay answers costs under $0.50. Live checks while building stay under $2 in total.
    I stop and ask before any single run estimated above $2.
  - voyage-code-4: a demo ingest sends a few hundred thousand tokens, a guess that the first run will measure.
    Voyage's pricing page gives every account its first 200 million voyage-code-4 tokens free, and lists
    $0.12 per million after that.
- **Dependencies:**
  - `anthropic`: the official Claude SDK, the only client for Claude. It brings `httpx2`, its HTTP client, and
    `opentelemetry-api`, for its built-in tracing.
  - `langgraph`: the agent graph. It brings `langchain-core` and LangGraph's own checkpoint, prebuilt and SDK
    packages.
  - Web: `react-markdown`, to render Markdown without raw HTML, and `shiki`, to highlight cited lines.
  - voyage-code-4 adds no package. It uses the standard library's HTTP client, and its tokenizer comes from
    the Hugging Face Hub at a pinned revision.
- **API image:** grows by the two Python packages and the voyage-code-4 tokenizer. The growth is measured when
  the image is built, and reported in the pull request.
- **CI:**
  - No new job.
  - The replayed recordings run in the `api` job, with no network and no key.
  - The web job gains tests.
- **Keys:** `ANTHROPIC_API_KEY` for answers and `VOYAGE_API_KEY` for voyage-code-4, kept in `.env.local`.
  I ask for each when the first live step needs it.
