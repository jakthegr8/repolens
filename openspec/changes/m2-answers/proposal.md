# Proposal: m2-answers

## Why

RepoLens can index a repository and search it, but it cannot answer a question yet. This change adds answers
that a reader can check:
- Claude reads the index through tools.
- Every citation names lines the model was shown, and the server checks each one before the answer reaches
  the user.
- When the code does not answer the question, the answer says so.

Without an API key, RepoLens still returns cited search results, so a fresh clone stays useful.

## What Changes

- **Model client:**
  - One module talks to Claude, through the official `anthropic` SDK, and a lint rule bans the import
    everywhere else.
  - The SDK's own retries are off. RepoLens retries 429, 5xx, 529 and network failures itself, inside the
    question's time budget, and never retries a spend-limit 429.
  - Refusals, truncation and failures come back as typed outcomes.
  - Cost comes from a dated price table. It counts cache reads and writes, and sums every attempt.
- **Prompts:** versioned files in the package. The version is a hash of everything sent as instructions:
  the prompts and the tool definitions. Every answer reports it.
- **Sources and citations:**
  - Repository text reaches the model only inside fenced source blocks. Each block has a handle such as `S3`,
    its path, its line range, its flags, and a line number on every line. The fence tag ends in a random
    suffix drawn for each question, so repository text cannot close a block.
  - The model cites `[S3:12-18]`. The server accepts only handles it gave out for this question, with lines
    inside the block, and it checks quoted code against the cited lines.
  - Invalid citations get one retry with the validator's errors, then they are dropped. An answer left with
    no valid citation becomes "Not found in this codebase."
- **Tools:**
  - `search_code`, `open_file` and `list_directory` read only the index in Postgres.
  - A dispatcher validates each input, applies a timeout and caps the result size. It turns every failure
    into an error the model can act on.
- **Agent:** a LangGraph graph.
  - A follow-up is rewritten into a standalone question (Claude Haiku 5.5).
  - Hybrid results are prefetched, then Claude Sonnet 5.5 runs a tool loop, then the citations are validated.
  - Budgets cap tool calls, wall time, prompt tokens per call, output tokens and tool-result size.
  - A final pass without tools makes every run end in prose, with a typed stop reason.
- **Single-shot mode:** retrieve, make one call, validate the same way. It is the baseline that the next
  change's evals compare the agent against.
- **API:**
  - `POST /ask` streams server-sent events: steps, provisional text, the validated answer with its
    citations, usage and cost, and errors. `done` comes last.
  - Without `ANTHROPIC_API_KEY`, the same stream carries the top search results, and says that answers need
    a key.
  - `GET /health` reports whether answers are enabled.
- **Web:**
  - An ingest screen with live status.
  - A chat that streams answers.
  - Citation chips that open the cited lines with syntax highlighting.
  - A banner in search-only mode, a running session cost, and a notice when a budget cut a run short or
    citations were dropped.
  - Answers load no remote content: Markdown is rendered without images, raw HTML or live links, and a
    Content-Security-Policy backs that up.
- **Observability:**
  - Spans for every graph node, tool call and model call. The model-call spans come from the SDK, in its
    metadata-only mode, which is set in code.
  - Telemetry never carries question, answer, prompt or file text.
- **Recorded answers:**
  - Four live answers about the tiny-shop fixture are recorded once, then replayed in CI through the real SDK.
  - A replay fails when the request RepoLens builds no longer matches the recording, so a prompt or
    formatting change needs a re-recording.
- **voyage-code-3:** a hosted embedder behind the existing seam. It is used when chosen and keyed, and
  measured on the demo repository in the same results table.
- **ADR-0004:** the agent framework, with the condition that would switch it.

## Capabilities

### New Capabilities

- `answering`: turning a question into an answer whose every citation the server has checked.

### Modified Capabilities

- `guardrails`: adds fenced source blocks with per-question tags, fenced history, and tools that read only the
  index.
- `observability`: adds spans for answers, and extends the content rule to questions, answers and prompts.
- `service-health`: `/health` reports whether answers are enabled.
- `web-ui`: adds the ingest screen, the streamed chat, citation chips, the search-only banner, the session cost
  and the rule against remote content.
- `local-stack`: keys come from `.env.local` when it exists, the keyless stack answers in search mode, and the
  web app sends a Content-Security-Policy.
- `quality-gates`: one module imports the Claude SDK, and replayed recordings fail when the request drifts.
- `ingest`: adds voyage-code-3 as an opt-in hosted embedder.
- `evals`: retrieval runs include voyage-code-3 when its key is set.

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
  - no new tool call after 60 s, and a hard stop at 90 s;
  - 60,000 prompt tokens per model call;
  - 8,000 output tokens per model call, thinking included;
  - 12,000 characters per tool result.
- **Retrieval for answers:**
  - 8 chunks prefetched with hybrid search;
  - `search_code` returns 6 chunks by default and 10 at most;
  - `open_file` returns at most 200 lines, each cut at 500 characters.
- **History:** at most 20 earlier turns per request. It is trimmed, oldest turn first, to about 6,000 tokens,
  estimated as characters divided by 3.
- **Retries:** at most 3 attempts per model call, 1 s and then 2 s apart, or the server's `retry-after` up to
  10 s. No retry may run past the hard stop.
- **Prices:** list prices on 2026-11-26, per million tokens:
  - Claude Sonnet 5.5: $2 input, $10 output, $0.10 cache read, $2.50 cache write (5-minute TTL, 1.25 times
    input);
  - Claude Haiku 5.5: $0.10 input and $0.50 output, for prompts up to 100,000 tokens. Its cache prices are
    checked against the pricing page when the table is written.
- **voyage-code-3:** 1,024 dimensions, with inputs never truncated.

## Impact

- **API spend.** These are estimates from the parameters above, not measurements:
  - A typical agent answer costs about $0.05 to $0.15, and a single-shot answer about $0.03. The Notes in
    tasks.md replace these with measured costs once the first recording exists.
  - The worst case per question follows from the budgets: 8 model calls, each with 60,000 prompt tokens at the
    cache-write price plus 8,000 output tokens, is about $1.84, not counting retried failures.
  - Recording the four replay answers costs under $0.50. Live checks while building stay under $2 in total.
    I stop and ask before any single run estimated above $2.
  - voyage-code-3 reads about 320,000 tokens per demo ingest. Voyage's free allowance should cover it; the
    allowance and the rate limit of the account are checked when the key is created.
- **Dependencies:**
  - `anthropic`: the official Claude SDK, the only client for Claude.
  - `langgraph`: the agent graph. It brings `langchain-core`.
  - Web: `react-markdown`, to render Markdown without raw HTML, and `shiki`, to highlight cited lines.
  - voyage-code-3 adds no package. It uses the standard library's HTTP client, and its tokenizer comes from
    the Hugging Face Hub at a pinned revision.
- **API image:** grows by the two Python packages and the voyage-code-3 tokenizer, a few megabytes.
- **CI:**
  - No new job.
  - The replayed recordings run in the `api` job, with no network and no key.
  - The web job gains tests.
- **Keys:** `ANTHROPIC_API_KEY` for answers and `VOYAGE_API_KEY` for voyage-code-3, kept in `.env.local`.
  I ask for each when the first live step needs it.
