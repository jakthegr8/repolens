# observability Specification

## Purpose
Lets anyone follow a single request through RepoLens's responses, logs and traces using one id, and keeps trace
export under the operator's control.

## Requirements

### Requirement: Every response carries the request id

The API SHALL return an `X-Request-ID` header on every response. Its value SHALL be the request's
OpenTelemetry trace id as 32 lowercase hex characters. When the request carries a valid W3C `traceparent`
header, the id SHALL be that trace's id.

#### Scenario: Request without trace headers

- **WHEN** a client calls any endpoint without trace headers
- **THEN** the response carries an `X-Request-ID` of 32 lowercase hex characters that are not all zeros
- **AND** the test `api/tests/test_request_id.py::test_response_has_request_id` proves it

#### Scenario: Request joins an existing trace

- **GIVEN** a request whose `traceparent` names trace id `4bf92f3577b34da6a3ce929d0e0e4736`
- **WHEN** the API answers it
- **THEN** `X-Request-ID` equals `4bf92f3577b34da6a3ce929d0e0e4736`
- **AND** the test `api/tests/test_request_id.py::test_request_id_follows_traceparent` proves it

#### Scenario: Malformed trace header (negative)

- **GIVEN** a request whose `traceparent` header is malformed
- **WHEN** the API answers it
- **THEN** the header is ignored and the response carries a fresh, valid request id
- **AND** the test `api/tests/test_request_id.py::test_malformed_traceparent_gets_fresh_id` proves it

### Requirement: Log lines are JSON and carry the request id

The API SHALL write each log record as one JSON object per line, with `ts`, `level`, `logger` and `msg` fields.
A record written while handling a request SHALL also carry `trace_id`, equal to that request's
`X-Request-ID`.

#### Scenario: Log written during a request

- **WHEN** the API writes a log record while handling a request
- **THEN** the line parses as JSON and its `trace_id` equals the response's `X-Request-ID`
- **AND** the test `api/tests/test_request_id.py::test_log_line_carries_request_id` proves it

#### Scenario: Log written outside a request (negative)

- **WHEN** the API writes a log record outside any request, for example at startup
- **THEN** the line parses as JSON and carries no `trace_id` field
- **AND** the test `api/tests/test_request_id.py::test_log_outside_request_has_no_trace_id` proves it

### Requirement: Trace export is opt-in

The API SHALL export spans only when `OTEL_TRACES_EXPORTER` is `console` or `otlp`. When the variable is unset
or `none`, no exporter SHALL be installed. Any other value SHALL stop startup with an error that names the
variable.

#### Scenario: Export off by default

- **GIVEN** `OTEL_TRACES_EXPORTER` is unset
- **WHEN** the API starts
- **THEN** no span exporter is installed, and request ids are still produced
- **AND** the test `api/tests/test_telemetry.py::test_no_exporter_by_default` proves it

#### Scenario: Unknown exporter value (negative)

- **GIVEN** `OTEL_TRACES_EXPORTER` is `bogus`
- **WHEN** settings load
- **THEN** startup fails with a validation error that names `OTEL_TRACES_EXPORTER`
- **AND** the test `api/tests/test_telemetry.py::test_unknown_exporter_rejected` proves it

### Requirement: Ingest phases are traced

Each ingest SHALL produce one span per phase, named `ingest.fetch`, `ingest.scan`, `ingest.walk`,
`ingest.chunk`, `ingest.embed` and `ingest.store`, under one parent span. Each span SHALL carry counts as
attributes.

#### Scenario: Phases visible in a trace

- **WHEN** tiny-shop is ingested with an in-memory span exporter
- **THEN** the six phase spans appear under one parent, with file and chunk counts
- **AND** `api/tests/ingest/test_tracing.py::test_ingest_phases_traced` proves it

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
