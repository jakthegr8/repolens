# Spec Delta: answering

## Purpose
Answers a question about the indexed repository with text whose every citation the server has checked against
the index, or says plainly that the code does not answer it.

## ADDED Requirements

### Requirement: Questions are answered over a server-sent event stream

`POST /ask` SHALL take `{"question", "history", "mode"}` and answer with a `text/event-stream` of `step`,
`token`, `reset`, `answer`, `usage` and `error` events. The last event SHALL always be `done`. Invalid input, a
missing index, an embedder mismatch or an embedder that cannot load SHALL get the JSON errors `/search` returns,
before any stream starts.

#### Scenario: Event order in agent mode

- **GIVEN** tiny-shop is indexed, and a scripted model calls `search_code` once and then answers citing a source
- **WHEN** a question is asked
- **THEN** the events arrive in the order `step` (retrieve), `step` (tool), one or more `token`, `answer`,
  `usage`, `done`, and the answer's citation names `app/auth.py` with its lines
- **AND** `api/tests/answering/test_ask_api.py::test_event_order` proves it

#### Scenario: Invalid request (negative)

- **WHEN** the question is empty or over 2,000 characters, the history holds more than 20 turns, or the mode
  is unknown
- **THEN** the response is 422, naming the field, and no model call is made
- **AND** `api/tests/answering/test_ask_api.py::test_invalid_request_rejected` proves it

#### Scenario: No ready index (negative)

- **WHEN** a question is asked before any ingest has finished
- **THEN** the response is 404, saying no repository is indexed, and no stream starts
- **AND** `api/tests/answering/test_ask_api.py::test_ask_without_index` proves it

#### Scenario: The model stays unavailable (negative)

- **GIVEN** a model that answers 503 to every attempt
- **WHEN** a question is asked
- **THEN** the stream carries `error` with code `upstream`, then `done`, and no `answer`
- **AND** `api/tests/answering/test_ask_api.py::test_upstream_failure_ends_stream` proves it

### Requirement: A run stops when its client leaves

When the client disconnects, the server SHALL cancel the run, including any model call in flight, and SHALL
start no further model or tool call for it.

#### Scenario: Disconnect mid-answer (negative)

- **GIVEN** a scripted model whose stream pauses after its first tokens
- **WHEN** the client closes the connection
- **THEN** the model request is cancelled, and the transport receives no further request
- **AND** `api/tests/answering/test_ask_api.py::test_disconnect_cancels_run` proves it

### Requirement: Without an API key, answers are cited search results

When `ANTHROPIC_API_KEY` is not set, `/ask` SHALL return the same event stream, with an answer whose mode is
`search`. Its text SHALL say that answers need an Anthropic API key, and its citations SHALL be the top hybrid
results. No model client SHALL be built, and no credential the SDK could find by itself SHALL be used.

#### Scenario: Keyless question

- **GIVEN** no API key is set and tiny-shop is indexed
- **WHEN** "how are passwords stored" is asked
- **THEN** the answer's mode is `search`, it cites `app/auth.py`, and the usage reports a cost of 0
- **AND** `api/tests/answering/test_ask_api.py::test_keyless_ask_returns_search_results` proves it

#### Scenario: Credentials the SDK could discover are ignored (negative)

- **GIVEN** `ANTHROPIC_API_KEY` is unset, but `ANTHROPIC_AUTH_TOKEN` is set in the environment
- **WHEN** a question is asked
- **THEN** the answer is search-only, and the transport receives no request
- **AND** `api/tests/answering/test_ask_api.py::test_sdk_credential_discovery_not_used` proves it

### Requirement: Citations name a source handle and lines

The model SHALL cite as `[S<n>:<start>-<end>]` or `[S<n>:<line>]`, with several allowed in one bracket. A
citation SHALL be valid only when its handle was given out for this question and its lines lie inside that
block, or inside another block of the same file given out for this question. Valid citations SHALL be rendered
as numbered references to a path and lines.

#### Scenario: A valid citation is rendered

- **GIVEN** block S2 covers `app/auth.py` lines 10 to 42
- **WHEN** the answer cites `[S2:12-18]`
- **THEN** the text carries reference 1, and citation 1 gives `app/auth.py` lines 12 to 18, the permalink when
  the source has one, and the text of those lines
- **AND** `api/tests/answering/test_citations.py::test_valid_citation_rendered` proves it

#### Scenario: Unknown handle or lines outside the blocks (negative)

- **WHEN** the answer cites a handle never given out, or lines outside every block of that file
- **THEN** the citation is invalid, and its error names the citation and the reason
- **AND** `api/tests/answering/test_citations.py::test_invalid_citations_reported` and the property test
  `api/tests/answering/test_citations.py::test_only_ranges_inside_shown_blocks_are_valid` prove it

#### Scenario: Lines shown in another block of the same file

- **GIVEN** blocks S2 and S5 both come from `app/auth.py`, with different line ranges
- **WHEN** the answer cites S2 with lines that only S5 covers
- **THEN** the citation is accepted and points at S5
- **AND** `api/tests/answering/test_citations.py::test_range_repointed_within_file` proves it

### Requirement: Quoted code must match the cited lines

A fenced code block that directly follows a line ending in citations SHALL count as quoted from them. Each of
its non-blank lines, trimmed, SHALL appear among the cited lines, trimmed. Copied line-number prefixes SHALL be
ignored, and lines holding only an ellipsis SHALL be skipped. A mismatch SHALL make those citations invalid.

#### Scenario: An exact quote passes

- **GIVEN** a quoted block that copies three cited lines, one ellipsis line and one line-number prefix
- **WHEN** the answer is validated
- **THEN** its citation is valid
- **AND** `api/tests/answering/test_citations.py::test_exact_quote_passes` proves it

#### Scenario: An altered quote fails (negative)

- **GIVEN** a quoted block in which one identifier differs from the cited lines
- **WHEN** the answer is validated
- **THEN** the citation is invalid, with the reason that the quoted code does not match
- **AND** `api/tests/answering/test_citations.py::test_altered_quote_fails` proves it

### Requirement: Invalid citations get one repair, then are dropped

When an answer holds an invalid citation, the server SHALL make one more model call, without tools, that
receives the validator's errors. Citations still invalid after it SHALL be removed from the text and listed in
the answer's `dropped` field, with their reasons.

#### Scenario: A citation is repaired

- **GIVEN** a scripted model that first cites an unknown handle, then corrects it when shown the error
- **WHEN** a question is asked
- **THEN** the answer holds the corrected citation, one `repair` step was emitted, and nothing is dropped
- **AND** `api/tests/answering/test_agent.py::test_invalid_citation_repaired` proves it

#### Scenario: The repair fails (negative)

- **GIVEN** a scripted model that cites the unknown handle again in its repair
- **WHEN** a question is asked
- **THEN** that citation is removed and listed in `dropped`, and exactly one repair call was made
- **AND** `api/tests/answering/test_agent.py::test_unrepaired_citation_dropped` proves it

### Requirement: An answer with no valid citation says it was not found

An answer left with no valid citation SHALL become exactly "Not found in this codebase.", with the outcome
`not_found`. An answer that is already exactly that sentence SHALL need no repair call.

#### Scenario: The model says the code does not answer

- **GIVEN** a scripted model that answers "Not found in this codebase."
- **WHEN** a question is asked
- **THEN** the outcome is `not_found`, and no repair call is made
- **AND** `api/tests/answering/test_agent.py::test_not_found_needs_no_repair` proves it

#### Scenario: Claims with no citation (negative)

- **GIVEN** a scripted model that answers in prose with no citation, in its first answer and in its repair
- **WHEN** a question is asked
- **THEN** the text becomes "Not found in this codebase.", and the outcome is `not_found`
- **AND** `api/tests/answering/test_agent.py::test_uncited_answer_becomes_not_found` proves it

### Requirement: Tools read the index and fail with guidance

The model SHALL have three tools: `search_code`, `open_file` and `list_directory`. Every input SHALL be validated
against its schema. `open_file` SHALL clamp line ranges to the file and to 200 lines. An unknown path, an invalid
input, a timeout or a failure SHALL return an error result the model can act on. Results SHALL be capped at
12,000 characters, with a marker.

#### Scenario: A line range is clamped

- **WHEN** `open_file` asks for `app/auth.py` lines 1 to 10,000
- **THEN** it returns one block from line 1 to the file's last line
- **AND** `api/tests/answering/test_tools.py::test_open_file_range_clamped` proves it

#### Scenario: Unknown path (negative)

- **WHEN** `open_file` asks for `app/missing.py`
- **THEN** the result is an error naming the path and the closest indexed paths
- **AND** `api/tests/answering/test_tools.py::test_unknown_path_is_a_tool_error` proves it

#### Scenario: Invalid input (negative)

- **WHEN** `search_code` is called with `k` of 50, or with a field it does not define
- **THEN** the result is an error naming the field, and no query runs
- **AND** `api/tests/answering/test_tools.py::test_invalid_tool_input_rejected` proves it

#### Scenario: Oversized result (negative)

- **WHEN** a tool result would exceed 12,000 characters
- **THEN** it is cut at a line boundary, with a marker saying how to read the rest
- **AND** `api/tests/answering/test_tools.py::test_tool_result_capped` proves it

#### Scenario: A skipped file (negative)

- **WHEN** `open_file` asks for a file skipped at ingest
- **THEN** the result is an error giving the skip reason, and no content
- **AND** `api/tests/answering/test_tools.py::test_skipped_file_not_opened` proves it

### Requirement: The agent loop is budgeted and always ends in prose

The agent SHALL stop calling tools when a budget runs out: 6 tool calls, 60 s, or a projected prompt of 60,000
tokens. It SHALL then make one final call with tools disabled. Every run SHALL end in an `answer` event with a
typed `stop_reason` and `outcome`. At 90 s, the run SHALL stop and validate the text received so far.

#### Scenario: Tool budget (negative)

- **GIVEN** a scripted model that always asks for another search
- **WHEN** a question is asked
- **THEN** exactly 6 tool calls run, the next model call sets `tool_choice` to `none`, and the stop reason is
  `tool_budget`
- **AND** `api/tests/answering/test_agent.py::test_tool_budget_forces_final_pass` proves it

#### Scenario: More tool calls than remain (negative)

- **GIVEN** one tool call is left, and the model asks for three
- **WHEN** the turn is handled
- **THEN** one call runs, the other two get budget errors, and every `tool_use` has its `tool_result`
- **AND** `api/tests/answering/test_agent.py::test_excess_tool_calls_get_error_results` proves it

#### Scenario: Time budget (negative)

- **GIVEN** a clock that passes 60 s during the loop, and then 90 s during the final pass
- **WHEN** a question is asked
- **THEN** no tool call starts after 60 s, the call in flight at 90 s is cancelled, and the stop reason is
  `time_budget`
- **AND** `api/tests/answering/test_agent.py::test_time_budget` proves it

#### Scenario: Prompt budget (negative)

- **GIVEN** a scripted model whose reported usage projects the next prompt past 60,000 tokens
- **WHEN** the loop checks its budgets
- **THEN** the final pass runs, and the stop reason is `token_budget`
- **AND** `api/tests/answering/test_agent.py::test_prompt_budget` proves it

#### Scenario: A tool turn cut off at max_tokens (negative)

- **GIVEN** a model turn that stops at `max_tokens` with a `tool_use` block
- **WHEN** the turn is handled
- **THEN** no tool runs, each `tool_use` gets an error result, and the final pass runs
- **AND** `api/tests/answering/test_agent.py::test_truncated_tool_turn_runs_no_tool` proves it

#### Scenario: Refusal (negative)

- **GIVEN** a model turn that stops with `refusal`
- **WHEN** the turn is handled
- **THEN** no tool runs, the outcome is `refused`, and the answer says the model declined
- **AND** `api/tests/answering/test_agent.py::test_refusal_is_typed` proves it

### Requirement: Model calls retry transient failures only

A model call SHALL be retried, up to 3 attempts in all, after a connection failure, a timeout, 408, 429, 5xx,
529, or an error event in the middle of a stream. It SHALL NOT be retried after any other 4xx or a spend-limit
429. No attempt SHALL start after the 90 s stop. A retry after forwarded text SHALL emit `reset`, and every
attempt's usage SHALL count.

#### Scenario: Overloaded mid-stream, then success

- **GIVEN** a first attempt that streams tokens and then an `overloaded_error` event, and a second attempt that
  succeeds
- **WHEN** the call runs
- **THEN** one `reset` is emitted, the answer comes from the second attempt, and the usage sums both attempts
- **AND** `api/tests/answering/test_llm.py::test_midstream_overload_retried` proves it

#### Scenario: The server asks for a pause

- **GIVEN** a 429 with `retry-after: 2`, then a success
- **WHEN** the call runs
- **THEN** the second attempt starts 2 s after the first ended
- **AND** `api/tests/answering/test_llm.py::test_retry_after_honoured` proves it

#### Scenario: Spend limit (negative)

- **GIVEN** a 429 whose error code is `enforced_spend_limit_reached`
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `spend_limit`
- **AND** `api/tests/answering/test_llm.py::test_spend_limit_not_retried` proves it

#### Scenario: Rejected key (negative)

- **GIVEN** a 401
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `auth`
- **AND** `api/tests/answering/test_llm.py::test_auth_failure_not_retried` proves it

### Requirement: Every answer reports its usage and cost

The `usage` event SHALL report, per model, input, output, cache-read and cache-write tokens summed over every
attempt. It SHALL report the cost from a dated price table matched by the longest model-id prefix, and the
model calls, attempts, latency and time to first token. An unknown model SHALL give a null cost and a warning,
never a failed request.

#### Scenario: Cost from known usage

- **GIVEN** Claude Sonnet 5.5 usage of 1,000 input, 2,000 cache-write, 10,000 cache-read and 500 output tokens
- **WHEN** the cost is computed with the prices of 2026-11-26
- **THEN** it is $0.013
- **AND** `api/tests/answering/test_llm.py::test_cost_from_price_table` proves it

#### Scenario: A dated model id

- **WHEN** the response names `claude-sonnet-5-5-20261101`
- **THEN** it is priced as `claude-sonnet-5-5`
- **AND** `api/tests/answering/test_llm.py::test_longest_prefix_match` proves it

#### Scenario: Unknown model (negative)

- **WHEN** the response names a model missing from the table
- **THEN** the cost is null, a warning is logged, and the answer is still delivered
- **AND** `api/tests/answering/test_llm.py::test_unknown_model_cost_is_null` proves it

### Requirement: Follow-ups are rewritten into standalone questions

When a request carries history, a rewrite call SHALL turn the latest question into a standalone one, which
drives retrieval and is shown as a step. An empty or over-long rewrite, a refusal or a failure SHALL fall back to
the original question, and a step SHALL say so. Without history, no rewrite call SHALL be made.

#### Scenario: A follow-up is rewritten

- **GIVEN** history about `hash_password`, the question "where is it called?", and a scripted rewrite that
  returns "Where is hash_password called?"
- **WHEN** the question is asked
- **THEN** retrieval runs on the rewritten question, and a `rewrite` step shows it
- **AND** `api/tests/answering/test_agent.py::test_follow_up_rewritten` proves it

#### Scenario: The rewrite fails (negative)

- **GIVEN** a rewrite model that answers 500 to every attempt
- **WHEN** a follow-up is asked
- **THEN** retrieval runs on the original question, a `rewrite_skipped` step says why, and an answer still
  arrives
- **AND** `api/tests/answering/test_agent.py::test_rewrite_failure_falls_back` proves it

#### Scenario: No history

- **WHEN** a question arrives with no history
- **THEN** no rewrite request is made
- **AND** `api/tests/answering/test_agent.py::test_no_history_no_rewrite` proves it

### Requirement: History is trimmed to its budget

History SHALL be trimmed, oldest turn first, to about 6,000 tokens, estimated as characters divided by 3. A step
SHALL say how many turns were kept.

#### Scenario: Long history (negative)

- **GIVEN** 20 earlier turns of 2,000 characters each
- **WHEN** a question is asked
- **THEN** only the newest turns that fit the budget are sent, and a `history_trimmed` step gives their number
- **AND** `api/tests/answering/test_agent.py::test_history_trimmed_oldest_first` proves it

### Requirement: Single-shot mode answers with one call

With `mode` set to `single_shot`, the server SHALL retrieve, make one model call without tools, and validate the
answer under the same rules, repair included.

#### Scenario: A single-shot answer

- **WHEN** a question is asked in single-shot mode
- **THEN** one model request is made, with no tools, and the answer's mode is `single_shot`
- **AND** `api/tests/answering/test_agent.py::test_single_shot_makes_one_call` proves it

#### Scenario: An invalid citation in single-shot mode (negative)

- **GIVEN** a scripted single-shot answer with an unknown handle
- **WHEN** it is validated
- **THEN** one repair call is made without tools, and a citation still invalid is dropped
- **AND** `api/tests/answering/test_agent.py::test_single_shot_repair` proves it

### Requirement: Every answer reports its prompt and graph versions

Each answer SHALL report a prompt version, which is a hash of the system prompts and tool definitions exactly as
sent. It SHALL also report a graph version, which is a hash of the graph's nodes, edges and budgets, and the
model ids.

#### Scenario: Versions follow content

- **WHEN** the same prompts and budgets are loaded twice
- **THEN** both versions are the same each time
- **AND** `api/tests/answering/test_prompts.py::test_versions_are_content_hashes` proves it

#### Scenario: An edited prompt (negative)

- **WHEN** one character of a system prompt or a tool description changes, or a budget changes
- **THEN** the prompt version or the graph version changes with it
- **AND** `api/tests/answering/test_prompts.py::test_any_edit_changes_the_version` proves it
