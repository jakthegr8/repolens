# Spec Delta: ingest

## ADDED Requirements

### Requirement: A chunking variant is named in its index

Ingest SHALL take the chunk budget, and whether code follows its syntax tree, as options that default to what
every index uses. An index built with other options SHALL record a chunker version that names them, so that it
never passes for a default index.

#### Scenario: A variant is recorded

- **GIVEN** chunking options with syntax off and a budget of 750
- **WHEN** tiny-shop is ingested with them
- **THEN** the index records the chunker version `2+lines-750`, and every chunk of `app/orders.py` is a window
- **AND** `api/tests/ingest/test_pipeline.py::test_a_chunking_variant_is_named_in_its_index` proves it

#### Scenario: Only the defaults keep the plain version (negative)

- **GIVEN** options equal to the defaults, and options one character of budget away from them
- **WHEN** each names its version
- **THEN** the defaults give the plain chunker version, and the other gives a named one
- **AND** `api/tests/ingest/test_chunker.py::test_only_the_default_chunking_keeps_the_plain_version` proves it

### Requirement: Code in line windows, as a baseline

With syntax off, a file that has a grammar SHALL be cut as text without one is: whole when it fits, otherwise
into line windows within the same budget and the model's input, covering the file exactly.

#### Scenario: A Python file in windows

- **WHEN** `app/orders.py` is chunked with syntax off
- **THEN** every chunk is a window, and the chunks cover the file exactly, in order
- **AND** `api/tests/ingest/test_chunker.py::test_code_in_line_windows_when_syntax_is_off` proves it

#### Scenario: The defaults are unchanged (negative)

- **WHEN** the same file is chunked with the default options
- **THEN** its chunks follow its classes and functions, as before
- **AND** `api/tests/ingest/test_chunker.py::test_code_in_line_windows_when_syntax_is_off` proves it
