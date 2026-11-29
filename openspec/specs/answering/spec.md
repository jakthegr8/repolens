# answering Specification

## Purpose
Answers a question about the indexed repository with text whose every citation the server has checked against
the index, or says plainly why it has no cited answer.

## Requirements

### Requirement: Questions are answered over a server-sent event stream

`POST /ask` SHALL take `{"question", "history", "mode"}` and answer with a `text/event-stream` of `step`,
`token`, `reset`, `answer`, `suggestions`, `usage` and `error` events. The last event SHALL always be `done`.
Invalid input, a missing index, an embedder mismatch or an embedder that cannot load SHALL get the JSON errors
`/search` returns, before any stream starts.

#### Scenario: Event order in agent mode

- **GIVEN** tiny-shop is indexed, and a scripted model calls `search_code` once, answers citing a source, then
  suggests follow-up questions
- **WHEN** a question is asked
- **THEN** the events arrive in the order `step` (retrieve), `step` (tool), one or more `token`, `answer`,
  `suggestions`, `usage`, `done`, and the answer's citation names `app/auth.py` with its lines
- **AND** `api/tests/answering/test_ask_api.py::test_event_order` proves it

#### Scenario: Invalid request (negative)

- **WHEN** the question is empty or over 2,000 characters, the history holds more than 20 turns or a turn over
  its limits (2,000 characters for a question, 20,000 for an answer), or the mode is unknown
- **THEN** the response is 422, naming the field, and no model call is made
- **AND** `api/tests/answering/test_ask_api.py::test_invalid_request_rejected` proves it

#### Scenario: No ready index (negative)

- **WHEN** a question is asked before any ingest has finished
- **THEN** the response is 404, saying no repository is indexed, and no stream starts
- **AND** `api/tests/answering/test_ask_api.py::test_ask_without_index` proves it

#### Scenario: Embedder mismatch or unavailable (negative)

- **GIVEN** an index built with another embedder, or an embedder whose files cannot load
- **WHEN** a question is asked
- **THEN** the response is 409 naming both embedders, or 503, and no stream starts
- **AND** `api/tests/answering/test_ask_api.py::test_ask_embedder_errors` proves it

#### Scenario: Too many questions at once (negative)

- **GIVEN** every answer slot is taken (3 by default, a design parameter)
- **WHEN** another question arrives
- **THEN** the response is 429, saying questions are already being answered, and no stream starts
- **AND** `api/tests/answering/test_ask_api.py::test_concurrent_asks_are_capped` proves it

#### Scenario: The model stays unavailable (negative)

- **GIVEN** a model that answers 503 to every attempt
- **WHEN** a question is asked
- **THEN** the stream carries `error` with code `upstream`, then `usage`, then `done`, and no `answer`
- **AND** `api/tests/answering/test_ask_api.py::test_upstream_failure_ends_stream` proves it

### Requirement: A run stops when its client leaves

When the client disconnects, the server SHALL cancel the run, including any model call in flight, and SHALL
start no further model or tool call for it.

#### Scenario: Disconnect mid-answer (negative)

- **GIVEN** the app under uvicorn on 127.0.0.1, and a scripted model whose stream pauses after its first tokens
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
as numbered references, and links the model wrote to those references SHALL be neutralised.

#### Scenario: A valid citation is rendered

- **GIVEN** block S2 covers `app/auth.py` lines 10 to 42
- **WHEN** the answer cites `[S2:12-18]`
- **THEN** the text carries `[1](#cite-1)`, and citation 1 gives `app/auth.py` lines 12 to 18, the permalink when
  the source has one, and the text of those lines as a list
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

#### Scenario: A reference written by the model (negative)

- **GIVEN** an answer whose text already contains `[1](#cite-1)` next to a claim with no citation
- **WHEN** it is rendered
- **THEN** that link becomes the plain text "1", and only the server's own references point at citations
- **AND** `api/tests/answering/test_citations.py::test_model_written_references_neutralised` proves it

### Requirement: Quoted code must match the cited lines

A fenced code block SHALL count as quoted from the citations on the nearest non-blank line above it. Each of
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

When an answer holds an invalid citation, the server SHALL make one more model call that receives the
validator's errors and cannot use tools: in agent mode it keeps the same tool definitions and sets `tool_choice`
to `none`. Citations still invalid after it SHALL be removed and listed in `dropped`, with their reasons.

#### Scenario: A citation is repaired

- **GIVEN** a scripted model that first cites an unknown handle, then corrects it when shown the error
- **WHEN** a question is asked in agent mode
- **THEN** the answer holds the corrected citation, one `repair` step was emitted, nothing is dropped, and the
  repair request kept the tool definitions with `tool_choice` set to `none`
- **AND** `api/tests/answering/test_agent.py::test_invalid_citation_repaired` proves it

#### Scenario: The repair fails (negative)

- **GIVEN** a scripted model that cites the unknown handle again in its repair
- **WHEN** a question is asked
- **THEN** that citation is removed and listed in `dropped`, and exactly one repair call was made
- **AND** `api/tests/answering/test_agent.py::test_unrepaired_citation_dropped` proves it

### Requirement: An answer with no valid citation says why

An answer left with no valid citation after a normal end SHALL become exactly "Not found in this codebase.", with
the outcome `not_found`. An answer that opens with that sentence SHALL be `not_found`, keeping its citations. The
prompt SHALL ask for the sentence whenever the code does not do what the question asks.
After a budget or `max_tokens` stop, the outcome SHALL be `incomplete`, and the text SHALL say which limit stopped
the run.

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

#### Scenario: Not found, with evidence of the absence

- **GIVEN** a scripted model that answers "Not found in this codebase." and then cites the lines that show why
- **WHEN** a question is asked
- **THEN** the outcome is `not_found`, the text keeps the sentence, and the citations are kept
- **AND** `api/tests/answering/test_agent.py::test_not_found_with_evidence_keeps_it` proves it

#### Scenario: A repair cut off by the hard stop (negative)

- **GIVEN** an answer with no citation, and a repair that the hard stop cuts off before any text arrives
- **WHEN** the run ends
- **THEN** the stop reason is `time_budget` and the outcome is `incomplete`
- **AND** `api/tests/answering/test_agent.py::test_hard_stop_during_repair_is_incomplete` proves it

#### Scenario: A budget stop with nothing cited (negative)

- **GIVEN** a run stopped at its time budget before any valid citation
- **WHEN** the answer is built
- **THEN** the outcome is `incomplete`, the text names the time budget, and it does not say the code lacks an
  answer
- **AND** `api/tests/answering/test_agent.py::test_budget_stop_is_incomplete_not_not_found` proves it

#### Scenario: The prompt covers an absent feature

- **WHEN** the answer prompt is read
- **THEN** its not-found rule quotes `NOT_FOUND` exactly, covers code that does not do what the question asks,
  and asks for any evidence after the sentence
- **AND** `api/tests/answering/test_prompts.py::test_not_found_rule_covers_absent_features` proves it

#### Scenario: A recorded unanswerable question

- **GIVEN** the live recording of a question the code does not answer
- **WHEN** it is replayed
- **THEN** the outcome is `not_found`
- **AND** `api/tests/answering/test_recordings.py::test_recordings_replay` proves it, for the `unanswerable` run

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
- **THEN** the result is an error, with the closest indexed paths in a tagged block
- **AND** `api/tests/answering/test_tools.py::test_unknown_path_is_a_tool_error` proves it

#### Scenario: Invalid input (negative)

- **WHEN** `search_code` is called with `k` of 50, or with a field it does not define
- **THEN** the result is an error naming the field, and no query runs
- **AND** `api/tests/answering/test_tools.py::test_invalid_tool_input_rejected` proves it

#### Scenario: A tool hangs or raises (negative)

- **GIVEN** a tool that sleeps past its 5 s timeout, and another that raises
- **WHEN** each is dispatched
- **THEN** each result is an error saying the tool failed, with no exception text, and the type is logged
- **AND** `api/tests/answering/test_tools.py::test_tool_timeout_and_exception_become_errors` proves it

#### Scenario: Oversized result (negative)

- **WHEN** a tool result would exceed 12,000 characters
- **THEN** it is cut at a line boundary, with a marker saying how to read the rest
- **AND** `api/tests/answering/test_tools.py::test_tool_result_capped` proves it

#### Scenario: A skipped file (negative)

- **WHEN** `open_file` asks for a file skipped at ingest
- **THEN** the result is an error giving the skip reason, and no content
- **AND** `api/tests/answering/test_tools.py::test_skipped_file_not_opened` proves it

### Requirement: The agent loop is budgeted and always ends

The agent SHALL stop calling tools when a budget runs out: 6 tool calls, 60 s, or a projected prompt of 60,000
tokens. It SHALL then make one final call with tools disabled. No tool call SHALL start after 60 s. At 90 s, the
run SHALL stop and validate the text received so far, with no repair. A run SHALL end in `answer`, or in `error`
when it fails.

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

- **GIVEN** budgets scaled down to fractions of a second, a tool turn that crosses the tool cutoff, and a final
  pass that crosses the hard stop
- **WHEN** a question is asked
- **THEN** no tool call starts after the cutoff, the call in flight at the hard stop is cancelled, no repair
  runs, and the stop reason is `time_budget`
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

### Requirement: Requests within a run are append-only

Within a run, every model request SHALL send the same system prompt and tool definitions, and SHALL repeat the
earlier messages unchanged, thinking blocks included. The system prompt SHALL carry a cache breakpoint, and every
request SHALL ask for automatic caching.

#### Scenario: The second request repeats the first exchange

- **GIVEN** a scripted first turn holding a thinking block and a tool call
- **WHEN** the second request is sent
- **THEN** it repeats the first request's messages, then the thinking block and the tool call unchanged, then the
  tool result, and both requests carry the same system blocks with the breakpoint
- **AND** `api/tests/answering/test_agent.py::test_requests_are_append_only` proves it

#### Scenario: A cut tool result stays cut (negative)

- **GIVEN** a tool result over the cap
- **WHEN** the next two requests are sent
- **THEN** both carry the same cut result, byte for byte
- **AND** `api/tests/answering/test_agent.py::test_cut_results_never_change` proves it

### Requirement: Model calls retry transient failures only

A model call SHALL be retried, up to 3 attempts in all, after a connection failure, a timeout, 408, 429, a status
of 500 or above, or an error event in the middle of a stream. It SHALL NOT be retried after any other 4xx, a
spend-limit 429, or a `retry-after` over 10 s. No attempt SHALL start after the 90 s stop. A retry after forwarded
text SHALL emit `reset`.

#### Scenario: Overloaded mid-stream, then success

- **GIVEN** a first attempt that streams tokens and then an `overloaded_error` event, and a second attempt that
  succeeds
- **WHEN** the call runs
- **THEN** one `reset` is emitted, the answer comes from the second attempt, and the usage sums what both
  attempts reported
- **AND** `api/tests/answering/test_llm.py::test_midstream_overload_retried` proves it

#### Scenario: The server asks for a pause

- **GIVEN** a 429 with `retry-after: 2`, then a success
- **WHEN** the call runs with an injected sleep
- **THEN** the call asks to sleep exactly 2 s before its second attempt
- **AND** `api/tests/answering/test_llm.py::test_retry_after_honoured` proves it

#### Scenario: A pause too long to wait for (negative)

- **GIVEN** a 429 with `retry-after: 30`
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `upstream`, naming the wait the API asked for
- **AND** `api/tests/answering/test_llm.py::test_long_retry_after_not_waited` proves it

#### Scenario: Spend limit (negative)

- **GIVEN** a 429 whose error code is `enforced_spend_limit_reached`
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `spend_limit`
- **AND** `api/tests/answering/test_llm.py::test_spend_limit_not_retried` proves it

#### Scenario: Billing problem (negative)

- **GIVEN** a 402 `billing_error`, such as an account with no credit left
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `billing`
- **AND** `api/tests/answering/test_llm.py::test_billing_failure_not_retried` proves it

#### Scenario: Rejected key (negative)

- **GIVEN** a 401
- **WHEN** the call runs
- **THEN** exactly one attempt is made, and the error code is `auth`
- **AND** `api/tests/answering/test_llm.py::test_auth_failure_not_retried` proves it

### Requirement: Every answer reports its usage and cost

The `usage` event SHALL report, per model, the input, output, cache-read and cache-write tokens that every
attempt reported. It SHALL report the cost from a dated price table matched by the longest model-id prefix, and
the model calls, attempts, latency and time to first token. An unknown model SHALL give a null cost and a
warning, never a failed request.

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

History SHALL be kept in whole turns, newest first, while it fits about 6,000 tokens, estimated as characters
divided by 3. The first turn that does not fit, and every older one, SHALL be dropped. A step SHALL say how many
turns were kept.

#### Scenario: Long history (negative)

- **GIVEN** 20 earlier turns of 2,000 characters each
- **WHEN** a question is asked
- **THEN** only the newest turns that fit the budget are sent, and a `history_trimmed` step gives their number
- **AND** `api/tests/answering/test_agent.py::test_history_trimmed_oldest_first` proves it

#### Scenario: The newest turn alone is too long (negative)

- **GIVEN** one earlier turn whose answer is 20,000 characters
- **WHEN** a question is asked
- **THEN** no history is sent, and the step reports 0 turns kept
- **AND** `api/tests/answering/test_agent.py::test_oversized_turn_dropped` proves it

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

Each answer SHALL report a prompt version: a hash of every fixed instruction text and the tool definitions,
exactly as sent. It SHALL report a graph version: a hash of the graph's nodes, edges and budgets. It SHALL also
report the model ids.

#### Scenario: Versions follow content

- **WHEN** the same prompts and budgets are loaded twice
- **THEN** both versions are the same each time
- **AND** `api/tests/answering/test_prompts.py::test_versions_are_content_hashes` proves it

#### Scenario: An edited instruction (negative)

- **WHEN** one character changes in a system prompt, the preamble, the final-pass note, the repair template or
  a tool description, or a budget changes
- **THEN** the prompt version or the graph version changes with it
- **AND** `api/tests/answering/test_prompts.py::test_any_edit_changes_the_version` proves it

### Requirement: Every finished answer is recorded in an append-only ledger

Every run that ends with an `answer` or `error` event, keyless or not, SHALL write and commit one row in
`answers`, and the final `done` event SHALL carry its id as `answer_id`, or null when no row was written. A
database trigger SHALL reject UPDATE, DELETE and TRUNCATE on `answers`. `GET /answers/{id}` SHALL return the
row, 404 for no such row, 422 for an id that is not an integer, and 503 without the database.

#### Scenario: One row per answer

- **WHEN** an agent run and a keyless run each finish
- **THEN** each wrote one committed row with every field of the ledger-row contract, and `done.answer_id` names
  it
- **AND** `api/tests/answering/test_ledger.py::test_one_row_per_answer` proves it

#### Scenario: A run that fails before any model call (negative)

- **GIVEN** a run that ends with an `error` event before any model call, so no `usage` event is sent
- **WHEN** it finishes
- **THEN** it wrote one row with outcome `error`, its code and a null `usage`, and `done.answer_id` names it
- **AND** `api/tests/answering/test_ledger.py::test_failed_run_is_recorded` proves it

#### Scenario: The ledger refuses changes (negative)

- **WHEN** UPDATE, DELETE or TRUNCATE runs on `answers`
- **THEN** the database rejects it and the row is unchanged
- **AND** `api/tests/db/test_ledger_append_only.py::test_rows_cannot_change` proves it

#### Scenario: A failed write (negative)

- **GIVEN** the insert fails
- **WHEN** the run finishes
- **THEN** the answer still arrives, `done.answer_id` is null, and the log names the error type
- **AND** `api/tests/answering/test_ledger.py::test_failed_write_keeps_answer` proves it

#### Scenario: A client that left (negative)

- **WHEN** the client disconnects before the run ends
- **THEN** no row is written
- **AND** `api/tests/answering/test_ledger.py::test_cancelled_run_writes_no_row` proves it

#### Scenario: An unknown id (negative)

- **WHEN** `GET /answers/{id}` names no row
- **THEN** the API answers 404
- **AND** `api/tests/answering/test_ledger.py::test_unknown_answer_is_404` proves it

#### Scenario: An id that is not an integer (negative)

- **WHEN** `GET /answers/abc` arrives
- **THEN** the API answers 422 and runs no query
- **AND** `api/tests/answering/test_ledger.py::test_non_integer_id_is_422` proves it

#### Scenario: No database (negative)

- **GIVEN** the database is unreachable
- **WHEN** `GET /answers/1` arrives
- **THEN** the API answers 503
- **AND** `api/tests/answering/test_ledger.py::test_answer_without_database_is_503` proves it

### Requirement: An embedding failure ends an answer as upstream

When the embedding model's API fails during an answer's first search, or during a keyless answer, the stream
SHALL end with an `error` event whose code is `upstream`, then `done`. A failure during a tool's search SHALL
reach the model as a tool error.

#### Scenario: Voyage fails during the first search (negative)

- **GIVEN** an embedder whose query embedding raises `EmbeddingFailed`
- **WHEN** a question is asked, with a key and without one
- **THEN** each stream ends with `error` code `upstream`, then `done`
- **AND** `api/tests/answering/test_ask_api.py::test_embedding_failure_is_upstream` proves it

#### Scenario: Voyage fails during a tool's search (negative)

- **GIVEN** an embedder that fails only after the first search
- **WHEN** the model calls `search_code`
- **THEN** the model gets a tool error, and the run goes on
- **AND** `api/tests/answering/test_tools.py::test_embedding_failure_is_a_tool_error` proves it

### Requirement: A link to a reference is neutralised however it is spelled

A link the model wrote to a numbered reference SHALL be neutralised however its destination is spelled:
literally, or with backslash escapes, character references or percent-escapes that decode to it. Each link SHALL
be judged by its own destination, and a link whose destination is too long to read to its end SHALL be
neutralised as well.

#### Scenario: A reference the model spelled another way (negative)

- **GIVEN** an answer whose text holds a link or a link definition whose destination decodes to `#cite-1`, such
  as `[1](#cite&#45;1)`, `[1](#cite\-1)`, `[1](&#35;cite%2D1)` or `[1](#%6&#9;3ite-1)`, next to a claim with no
  citation
- **WHEN** it is rendered
- **THEN** that text is no longer a link, the server's own references are untouched, and a link to anywhere else
  is left as it was
- **AND** `api/tests/answering/test_citations.py::test_encoded_references_neutralised` and the property test
  `api/tests/answering/test_citations.py::test_no_spelling_of_a_reference_survives` prove it

#### Scenario: Forged links run together (negative)

- **GIVEN** two such links with nothing between them, one inside another's destination, one whose destination
  follows a CR, a CRLF or a block quote's `>` markers on the next line, or a link whose destination runs past 512
  characters
- **WHEN** the answer is rendered
- **THEN** each of them is no longer a link, and an ordinary link that an encoded mention follows is left as it
  was
- **AND** `api/tests/answering/test_citations.py::test_each_link_is_judged_by_its_own_destination` proves it

### Requirement: The ledger keeps each retrieved chunk's similarity

Each retrieved chunk in an answer's ledger row SHALL carry the similarity its search gave it, beside its ranks
and score, or null when the search gave none.

#### Scenario: An answer's record

- **WHEN** an answer is recorded
- **THEN** each retrieved chunk carries its similarity, beside its handle, lines, ranks and score
- **AND** `api/tests/answering/test_ledger.py::test_one_row_per_answer` and
  `api/tests/answering/test_ledger.py::test_retrieved_keeps_the_similarity` prove it

#### Scenario: A hit with no similarity (negative)

- **GIVEN** a hit whose search gave it no similarity
- **WHEN** it is recorded
- **THEN** its similarity is null
- **AND** `api/tests/answering/test_ledger.py::test_retrieved_keeps_a_missing_similarity_as_null` proves it

### Requirement: The API serves a retrieved chunk's lines with their closeness

`GET /answers/{id}/chunks/{position}` SHALL return the lines of the chunk at that position of the row's retrieved
list, read from the index the row used, each with its cosine similarity to the text the row's first search
embedded. A blank line, or one longer than the model's input, SHALL have no similarity. When that index is no
longer the ready one, it SHALL answer 410.

#### Scenario: A chunk's lines

- **GIVEN** an answer about tiny-shop whose first retrieved chunk is in `app/orders.py`
- **WHEN** its first chunk is asked for
- **THEN** the response gives the chunk's lines with their numbers, each line that is not blank with a
  similarity, and the text they were compared with
- **AND** `api/tests/answering/test_closeness.py::test_chunk_lines_with_their_closeness` proves it

#### Scenario: A replaced index (negative)

- **GIVEN** an answer whose index is no longer the ready one
- **WHEN** one of its chunks is asked for
- **THEN** the API answers 410, and embeds nothing
- **AND** `api/tests/answering/test_closeness.py::test_replaced_index_is_410` proves it

#### Scenario: An unknown chunk (negative)

- **WHEN** the position is past the row's retrieved chunks, or no answer has the id
- **THEN** the API answers 404
- **AND** `api/tests/answering/test_closeness.py::test_unknown_chunk_is_404` proves it

### Requirement: An answered question suggests follow-up questions

When asked to, after an answer with outcome `answered`, the run SHALL make one call to the rewrite model with the
question, the answer and its cited lines in a fenced context block, and send its usable lines as `suggestions`,
`{"questions": [...]}`, before `usage`. A line is usable when it ends with "?", fits the length limit, holds no
link and repeats neither the question nor an earlier line; at most three are sent. The call's tokens SHALL count
in the usage. `/ask` SHALL ask for them.

#### Scenario: Suggestions follow a cited answer

- **GIVEN** a scripted model that answers citing a source, then replies with three questions
- **WHEN** a question is asked with suggestions on
- **THEN** a `suggestions` event with the three questions follows `answer` and comes before `usage`, and the usage
  counts both calls and the rewrite model's tokens
- **AND** `api/tests/answering/test_agent.py::test_suggestions_follow_a_cited_answer` proves it

#### Scenario: The context is fenced as data

- **GIVEN** a cited answer, and a question and cited lines that hold the token's first tag
- **WHEN** the suggestions are requested
- **THEN** the request goes to the rewrite model with the suggestion prompt, and the question, the answer and the
  cited lines sit inside one `<context-TAG>` block whose tag no text holds, with hidden characters shown escaped
- **AND** `api/tests/answering/test_agent.py::test_suggestion_context_is_fenced` proves it

#### Scenario: Unusable lines are dropped (negative)

- **GIVEN** a reply with list markers, quotes and Markdown backticks, lines with a URL, a `www.` host or a
  Markdown link, one too long, one that is not a question, a repeat of the question asked, a repeat of an earlier
  line, and more than three good questions
- **WHEN** the suggestions are kept
- **THEN** the markers, quotes and backticks are stripped, the unusable lines are dropped, and the first three
  good questions are sent as plain text
- **AND** `api/tests/answering/test_agent.py::test_unusable_suggestions_are_dropped` proves it

#### Scenario: No suggestions without a cited answer (negative)

- **GIVEN** a run whose outcome is `not_found`, or a run with suggestions off
- **WHEN** it ends
- **THEN** no suggestion call is made and no `suggestions` event is sent
- **AND** `api/tests/answering/test_agent.py::test_no_suggestions_without_a_cited_answer` proves it

#### Scenario: A failed call leaves the answer (negative)

- **GIVEN** a cited answer, then a suggestion call that fails, times out or has no usable line, a context that
  holds every tag the token function draws, or a suggestion step that raises
- **WHEN** the run ends
- **THEN** no `suggestions` event and no `step` or `reset` event follows the answer, and the answer, `usage` and
  the ledger row are written as without suggestions
- **AND** `api/tests/answering/test_agent.py::test_failed_suggestions_leave_the_answer` proves it

### Requirement: An account that stops answering says why

When a run fails because the account reached its spend limit or has a billing problem, its `error` event SHALL
carry the code `spend_limit` or `billing` and a plain message that says answers are paused, and why, never the
API's raw error code.

#### Scenario: Spend limit and billing, in plain words

- **GIVEN** a model that answers 429 `enforced_spend_limit_reached`, or 402 `billing_error`
- **WHEN** a question is asked
- **THEN** the stream carries `error` with the code `spend_limit` or `billing`, and a message that says answers
  are paused, names the spend limit or the billing problem, and does not hold the raw code
- **AND** `api/tests/answering/test_agent.py::test_account_failures_say_why` proves it
