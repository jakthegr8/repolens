# Spec Delta: observability

## ADDED Requirements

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
chunk text or query text.

#### Scenario: Content never logged (negative)

- **WHEN** tiny-shop is ingested and then searched with the distinctive query
  "zebra-quartz-7411 password hashing", with every log line and span attribute captured
- **THEN** no captured value contains that query, or any non-blank fixture line of 20 characters or more
- **AND** `api/tests/ingest/test_tracing.py::test_no_content_in_telemetry` proves it
