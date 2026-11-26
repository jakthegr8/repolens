# Spec Delta: observability

## ADDED Requirements

### Requirement: Answers are traced

Each question SHALL produce an `answer` span carrying the outcome, stop reason, versions, cost and counts. Under
it there SHALL be one span per graph node, one span per tool call, and the Claude SDK's span for each model
call, with token counts. The SDK's metadata-only mode SHALL be set in code.

#### Scenario: Spans of an agent answer

- **GIVEN** a scripted model that calls one tool and then answers, with an in-memory span exporter
- **WHEN** a question is asked
- **THEN** the trace holds `answer`, with `answer.retrieve`, `answer.model` twice, `answer.tools`, one
  `answer.tool`, `answer.validate` and `answer.finish` under it, plus an SDK span per model call carrying
  `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`
- **AND** `api/tests/answering/test_answer_tracing.py::test_answer_spans` proves it

#### Scenario: An environment variable cannot switch content on (negative)

- **GIVEN** `ANTHROPIC_OPEN_TELEMETRY_TRACES_CONTENT_MODE` is set to `content`
- **WHEN** a question is asked
- **THEN** the SDK's spans still carry no prompt or response attributes
- **AND** `api/tests/answering/test_answer_tracing.py::test_sdk_content_mode_pinned` proves it

#### Scenario: LangSmith variables are set (negative)

- **GIVEN** `LANGSMITH_TRACING` is `true` and `LANGSMITH_API_KEY` is set
- **WHEN** a question is asked
- **THEN** no LangSmith tracer runs, and no request leaves for LangSmith
- **AND** `api/tests/answering/test_answer_tracing.py::test_langsmith_tracing_stays_off` proves it

## MODIFIED Requirements

### Requirement: File content and queries stay out of telemetry

Logs and span attributes SHALL carry ids, paths, counts and durations only. They SHALL NOT carry file content,
chunk text, query text, questions, history, answers, prompts or tool inputs. This SHALL hold for the spans the
Claude SDK writes too.

#### Scenario: Content never logged (negative)

- **WHEN** tiny-shop is ingested and then searched with the distinctive query
  "zebra-quartz-7411 password hashing", with every log line and span attribute captured
- **THEN** no captured value contains that query, or any non-blank fixture line of 20 characters or more
- **AND** `api/tests/ingest/test_tracing.py::test_no_content_in_telemetry` proves it

#### Scenario: Answer content never logged (negative)

- **GIVEN** the question "zebra-quartz-7411 where are passwords hashed", history containing
  "amber-falcon-2093", and a scripted model whose answer contains "lynx-ochre-5530"
- **WHEN** the question is answered with every log line and span attribute captured, SDK spans included
- **THEN** no captured value contains any of the three strings, or any non-blank fixture line of 20 characters
  or more
- **AND** `api/tests/answering/test_answer_tracing.py::test_no_answer_content_in_telemetry` proves it
