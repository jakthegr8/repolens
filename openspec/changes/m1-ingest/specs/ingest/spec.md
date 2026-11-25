# Spec Delta: ingest

## Purpose

Turns one repository, from a public GitHub URL or an allowed local folder, into indexed files and syntax-aware
chunks that retrieval and citations rely on.

## ADDED Requirements

### Requirement: Only public GitHub URLs are cloned

The system SHALL accept a remote source only when it matches `https://github.com/<owner>/<repo>` (optionally
ending in `.git` or `/`), and SHALL reject anything else before any network call.

#### Scenario: GitHub URL accepted

- **WHEN** the source is `https://github.com/fastapi/full-stack-fastapi-template`
- **THEN** it is accepted and cloned at the default branch head, and the commit SHA is recorded
- **AND** `api/tests/ingest/test_sources.py::test_github_urls_accepted` proves the validation

#### Scenario: Other URLs rejected (negative)

- **WHEN** the source uses another scheme, host, port, embedded credentials, an IP literal, or a path with
  more than owner and repository
- **THEN** it is rejected with a 400 naming the rule, and no network call is made
- **AND** `api/tests/ingest/test_sources.py::test_unsafe_urls_rejected` proves it

### Requirement: Cloning is bounded

The clone SHALL be shallow, without tags or submodules. Its time and its size on disk SHALL be capped, and
exceeding either cap SHALL fail the ingest with the reason recorded.

#### Scenario: Clone exceeds its time limit (negative)

- **GIVEN** a clone that does not finish within the limit
- **WHEN** the ingest runs
- **THEN** the ingest fails with reason "clone timed out", and the previous index stays searchable
- **AND** `api/tests/ingest/test_sources.py::test_clone_timeout_fails_ingest` proves it, using an injected
  runner and no network

### Requirement: Local folders only under the sources root

The system SHALL accept a local source only when its resolved path lies under the configured sources root. It
SHALL never follow a symlink out of that root.

#### Scenario: Folder inside the root accepted

- **WHEN** the source is a folder under the sources root
- **THEN** it is indexed
- **AND** `api/tests/ingest/test_sources.py::test_local_folder_inside_root_accepted` proves it

#### Scenario: Escape attempts rejected (negative)

- **WHEN** the source is outside the root, uses `..` to leave it, or contains a symlink that points out of it
- **THEN** the source is rejected, or the symlinked entry is skipped, and no file outside the root is read
- **AND** `api/tests/ingest/test_sources.py::test_local_escapes_rejected` proves it

### Requirement: Skipped files are recorded with a reason

The system SHALL skip, and record with a reason, every file that is:
- binary;
- a lockfile;
- under a vendored or build folder;
- larger than the size cap;
- not valid UTF-8;
- an environment file;
- flagged by the secret scan.

#### Scenario: Every skip reason recorded

- **WHEN** the fixture tree `api/tests/ingest/fixtures/mixed/` is ingested
- **THEN** each planted file is skipped with its expected reason, and every other file is indexed
- **AND** `api/tests/ingest/test_walker.py::test_skip_reasons` proves it

#### Scenario: Environment files are never opened (negative)

- **WHEN** a tree contains `.env`, `.env.local` and `.env.production`
- **THEN** they are skipped without being opened. `.env.example` is indexed after its secret scan.
- **AND** `api/tests/ingest/test_walker.py::test_env_files_never_opened` proves it, by watching every file
  open

#### Scenario: Secret-scan hit (negative)

- **WHEN** a file contains a credential-shaped string generated at test time
- **THEN** the file is skipped with reason "secret", the log names only the path and the rule, and no part of
  the file is stored or embedded
- **AND** `api/tests/ingest/test_secrets.py::test_secret_hit_skips_file` proves it

### Requirement: Python and TS/JS are chunked along syntax

The system SHALL chunk Python, TypeScript, TSX and JavaScript files along their syntax tree:
- functions, classes and methods become chunks;
- leading comments and decorators stay with their definition;
- a chunk over the size budget splits into contiguous parts;
- adjacent small siblings with the same parent merge while they fit the budget.

A chunk SHALL never span two parents.

#### Scenario: Methods keep their class

- **WHEN** the fixture file `app/orders.py` is chunked
- **THEN** `Order.total_cents` and `OrderRepository.get` fall in different chunks, each carrying its own
  parent
- **AND** `api/tests/ingest/test_chunker.py::test_chunks_never_span_two_parents` proves it

#### Scenario: Oversized function split (negative)

- **WHEN** a function exceeds the size budget
- **THEN** it becomes several contiguous chunks, each within the budget, sharing its symbol with a part number
- **AND** `api/tests/ingest/test_chunker.py::test_oversized_function_split` proves it

#### Scenario: Syntax error falls back to line windows (negative)

- **WHEN** a Python file does not parse
- **THEN** it is chunked into line windows, and a warning names the file
- **AND** `api/tests/ingest/test_chunker.py::test_unparsable_file_falls_back` proves it

### Requirement: Chunks cover each file exactly

For every indexed file, the chunks SHALL be contiguous and SHALL NOT overlap. They SHALL cover every line, and
each chunk's text SHALL equal the file's lines from its start line to its end line, inclusive.

#### Scenario: Coverage holds on real code

- **WHEN** every fixture file and every file under `api/src` is chunked
- **THEN** the invariant holds for each file
- **AND** `api/tests/ingest/test_chunk_invariant.py::test_chunks_cover_each_file_exactly` proves it

#### Scenario: Empty and whitespace-only files (negative)

- **WHEN** a file is empty or holds only blank lines
- **THEN** it produces no chunk and is recorded as skipped with reason "empty"
- **AND** `api/tests/ingest/test_chunk_invariant.py::test_empty_files_produce_no_chunks` proves it

### Requirement: Chunks carry a context header

Each chunk SHALL carry a header stating its file path, symbol, kind, parent (if any) and the file's imports.
The header is embedded and searched with the chunk text.

#### Scenario: Header for a function

- **WHEN** `app/auth.py` is chunked
- **THEN** the chunk holding `verify_token` has a header naming `app/auth.py`, `verify_token`, kind
  `function`, and imports including `hmac`
- **AND** `api/tests/ingest/test_chunker.py::test_header_names_path_symbol_and_imports` proves it

### Requirement: The index records how it was built

Each index SHALL record:
- the commit SHA, or for a local source, a hash of the file list and contents;
- the chunker version;
- the embedding model id.

Search SHALL refuse to run when the configured embedding model differs from the one the index was built with.

#### Scenario: Embedder mismatch (negative)

- **GIVEN** an index built with one embedding model
- **WHEN** search runs with another model configured
- **THEN** it returns 409, naming both models and saying a re-ingest is needed
- **AND** `api/tests/retrieval/test_search.py::test_embedder_mismatch_refused` proves it

### Requirement: Re-ingest replaces the index in one step

A successful ingest SHALL replace the previous index in one transaction. A failed ingest SHALL leave the
previous index ready and searchable.

#### Scenario: Successful re-ingest

- **WHEN** a second ingest succeeds
- **THEN** only the new index is visible, and the old rows are gone
- **AND** `api/tests/ingest/test_pipeline.py::test_reingest_replaces_index` proves it

#### Scenario: Failed re-ingest (negative)

- **GIVEN** a ready index
- **WHEN** a new ingest fails during chunking
- **THEN** the previous index stays ready and searchable, and the failed attempt is recorded with its reason
- **AND** `api/tests/ingest/test_pipeline.py::test_failed_ingest_keeps_previous_index` proves it

### Requirement: Ingest runs in the background with visible progress

`POST /repos` SHALL start an ingest and return 202. `GET /repos/current` SHALL report:
- the status and current phase;
- counts of files kept, files skipped and chunks;
- skips grouped by reason;
- any error.

#### Scenario: Progress reported

- **WHEN** an ingest of tiny-shop is started and polled to completion
- **THEN** the status moves from indexing to ready, and the counts match the fixture
- **AND** `api/tests/ingest/test_api.py::test_ingest_progress_reported` proves it

#### Scenario: Second ingest while one runs (negative)

- **GIVEN** an ingest in progress
- **WHEN** another `POST /repos` arrives
- **THEN** it returns 409, and the running ingest is unaffected
- **AND** `api/tests/ingest/test_api.py::test_concurrent_ingest_refused` proves it
