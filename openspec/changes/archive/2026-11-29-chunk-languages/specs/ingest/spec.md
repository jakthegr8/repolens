# Spec Delta: ingest

## ADDED Requirements

### Requirement: Go, Java, Rust, C#, Ruby and PHP are chunked along syntax

The system SHALL chunk Go, Java, Rust, C#, Ruby and PHP files along their syntax tree by the rules for Python:
functions, methods and types become chunks, named in their headers with their parent, and leading comments and
attributes stay with their definition. Each file's imports SHALL be named in its headers. A file that does not
parse SHALL fall back to line windows.

#### Scenario: Each language's definitions are named

- **WHEN** each sample program under `api/tests/ingest/samples/` is chunked with a small budget
- **THEN** its functions, methods and types fall in chunks that name them, each method with its parent, its
  attributes in the same chunk as their definition, and its headers name the file's imports
- **AND** `api/tests/ingest/test_chunker.py::test_definitions_are_named_in_each_language` proves it

#### Scenario: The samples are covered exactly

- **WHEN** each sample is chunked at the default budget and at a small one
- **THEN** its chunks cover it exactly and fit the model's input
- **AND** `api/tests/ingest/test_chunk_invariant.py::test_chunks_cover_the_language_samples_exactly` proves it

#### Scenario: A file that does not parse (negative)

- **WHEN** a Go file has a syntax error
- **THEN** it is chunked into line windows, and a warning names the file
- **AND** `api/tests/ingest/test_chunker.py::test_unparsable_go_falls_back` proves it
