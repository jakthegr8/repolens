# Spec Delta: answering

## MODIFIED Requirements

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

## ADDED Requirements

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
