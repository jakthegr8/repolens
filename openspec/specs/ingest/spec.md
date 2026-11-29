# ingest Specification

## Purpose
Turns one repository, from a public GitHub URL or an allowed local folder, into indexed files and syntax-aware
chunks that retrieval and citations rely on, and suggests questions from the files it indexed.

## Requirements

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
- **THEN** it is rejected with a 400 that names the accepted form, `https://github.com/<owner>/<repo>`, and no network call is made
- **AND** `api/tests/ingest/test_sources.py::test_unsafe_urls_rejected` proves it

### Requirement: Cloning is bounded

The clone SHALL be shallow, without tags or submodules. Its time SHALL be capped. Its size on disk SHALL be
watched while it downloads, and the clone SHALL be stopped as soon as it passes the cap. Exceeding either cap
SHALL fail the ingest with the reason recorded.

#### Scenario: Clone exceeds its time limit (negative)

- **GIVEN** a clone that does not finish within the limit
- **WHEN** the ingest runs
- **THEN** the ingest fails with reason "clone timed out", and the previous index stays searchable
- **AND** `api/tests/ingest/test_sources.py::test_clone_timeout_fails_ingest` proves it, using an injected
  runner and no network

#### Scenario: Clone grows past its size cap (negative)

- **GIVEN** a clone whose folder grows past the size cap while it downloads
- **WHEN** the ingest runs
- **THEN** the clone process is stopped before it finishes, and the ingest fails with reason "repository too
  large"
- **AND** `api/tests/ingest/test_sources.py::test_clone_stopped_at_size_cap` proves it, with an injected runner
  that keeps writing files

### Requirement: The number of indexed files is capped

An ingest SHALL fail with reason "too many files" when the files left after the name and size checks exceed the configured
cap (default 20,000). It SHALL NOT index a truncated subset silently.

#### Scenario: Too many files (negative)

- **GIVEN** a cap of 5 and a tree with 8 indexable files
- **WHEN** it is ingested
- **THEN** the ingest fails with reason "too many files", naming the count and the cap, and nothing is stored
- **AND** `api/tests/ingest/test_walker.py::test_file_cap_fails_ingest` proves it

### Requirement: GitHub sources link to exact lines

For a GitHub source, the index SHALL record the owner, the repository and the commit SHA. Any file and line
range SHALL then map to a permalink of the form `https://github.com/<owner>/<repo>/blob/<sha>/<path>#L<a>-L<b>`.

#### Scenario: Permalink for a chunk

- **WHEN** a chunk of `backend/app/core/security.py` at lines 10 to 24 comes from a GitHub source
- **THEN** its permalink names the recorded commit SHA and `#L10-L24`
- **AND** `api/tests/ingest/test_sources.py::test_permalink_pins_commit` proves it

#### Scenario: Local sources have no permalink (negative)

- **WHEN** the source is a local folder
- **THEN** chunks carry no permalink, and nothing guesses a remote
- **AND** `api/tests/ingest/test_sources.py::test_local_source_has_no_permalink` proves it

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
- an environment file, in any letter case;
- a symlink;
- unreadable;
- empty.

#### Scenario: Every skip reason recorded

- **WHEN** a test tree holding one file per skip reason, built by the test so that no environment file or credential is ever committed, is ingested
- **THEN** each planted file is skipped with its expected reason, and every other file is indexed
- **AND** `api/tests/ingest/test_walker.py::test_skip_reasons` proves it

#### Scenario: Environment files are never opened (negative)

- **WHEN** a tree contains `.env`, `.env.local` and `.env.production`
- **THEN** they are skipped without being opened. `.env.example`, `.env.sample` and `.env.template` are
  indexed after the secret scan.
- **AND** `api/tests/ingest/test_walker.py::test_env_files_never_opened` proves it, by watching every file
  open

### Requirement: Secrets are found by gitleaks before anything is stored

Before any file is stored or embedded, gitleaks SHALL scan the whole source tree. Every file with a finding
SHALL be skipped with reason "secret" and the rule id, and no part of it SHALL be stored, embedded or logged.

The scan SHALL use RepoLens's own pinned rules. A config file, an ignore file or an inline allow comment inside
the scanned repository SHALL NOT suppress a finding. When the scanner is missing or fails, the ingest SHALL
fail. It SHALL NOT continue unscanned.

#### Scenario: Secret found (negative)

- **WHEN** the scanner reports a finding in a file
- **THEN** that file is skipped with reason "secret" and the rule id, and its content appears nowhere in the
  index, the logs or the spans
- **AND** `api/tests/ingest/test_secrets.py::test_finding_skips_file` proves it, using an injected scanner
- **AND** `scripts/compose-smoke.sh` proves it end to end with the real binary, using a credential-shaped
  token generated at run time

#### Scenario: Scanner missing (negative)

- **WHEN** the gitleaks binary is not installed, or exits with an error
- **THEN** the ingest fails with reason "secret scan unavailable", and the previous index stays searchable
- **AND** `api/tests/ingest/test_secrets.py::test_scanner_failure_fails_ingest` proves it

#### Scenario: A repository allow-lists its own secret (negative)

- **GIVEN** a repository that ships a `.gitleaks.toml` allow-listing every path, a `.gitleaksignore`, and a
  token with a `gitleaks:allow` comment
- **WHEN** it is ingested
- **THEN** the token's file is still skipped with reason "secret"
- **AND** `api/tests/ingest/test_secrets.py::test_scan_ignores_in_repo_suppression` proves that the scanner is
  called with RepoLens's own config, inline allows ignored, and RepoLens's own ignore path
- **AND** `scripts/compose-smoke.sh` proves it end to end with the real binary. Without these settings, a
  default scan on 2026-11-26 found nothing.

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
- **AND** `api/tests/ingest/test_chunk_invariant.py::test_chunks_cover_real_files_exactly` proves it

#### Scenario: Coverage holds on generated code

- **WHEN** Hypothesis generates Python and TypeScript sources, assembled from definitions, nested classes,
  decorators, comments, blank runs and module statements
- **THEN** the invariant holds for every generated file
- **AND** `api/tests/ingest/test_chunk_invariant.py::test_chunks_cover_generated_files_exactly` proves it

### Requirement: Every chunk fits the embedding model

Each chunk's header plus text SHALL fit the configured embedding model's maximum input length, measured with
that model's own tokenizer. A chunk that would not fit SHALL be split further. A chunk SHALL never be
truncated. A single line too long to embed, even alone with its header, SHALL be kept whole as its own chunk,
citable and searchable by full text, and the model SHALL read a marker naming the line in its place.

#### Scenario: Long chunk split to fit (negative)

- **GIVEN** an embedder whose maximum input is 64 tokens
- **WHEN** a 40-line function is chunked for it
- **THEN** every resulting chunk fits within 64 tokens, header included, and the coverage invariant still holds
- **AND** `api/tests/ingest/test_chunker.py::test_chunks_fit_the_embedder` proves it

#### Scenario: A line too long to embed (negative)

- **GIVEN** a file with one line whose tokens, with the chunk header, exceed the model's maximum input
- **WHEN** it is chunked
- **THEN** that line becomes its own chunk, kept whole and searchable by full text, the model reads a marker in
  its place, and the rest of the file is chunked as usual
- **AND** `api/tests/ingest/test_chunker.py::test_long_line_is_kept_but_not_embedded` and
  `api/tests/ingest/test_pipeline.py::test_long_line_kept_but_not_embedded` prove it

#### Scenario: A model too small for any chunk (negative)

- **GIVEN** a model whose input cannot hold even a chunk header and the marker
- **WHEN** a file is chunked for it
- **THEN** chunking stops with an error naming the line, and the ingest skips the file with reason "line too
  long". No chunk is truncated.
- **AND** `api/tests/ingest/test_chunker.py::test_line_too_long_is_refused` proves the error, and
  `api/tests/ingest/test_pipeline.py::test_line_too_long_file_skipped` proves the skip

### Requirement: Chunks carry a context header

Each chunk SHALL carry a header that is embedded and searched together with the chunk text:
- a code chunk's header states its file path, symbol, kind, parent (if any) and the file's imports;
- a Markdown chunk's header states its file path and heading path.

#### Scenario: Header for a function

- **WHEN** `app/auth.py` is chunked
- **THEN** the chunk holding `verify_token` has a header naming `app/auth.py`, `verify_token`, kind
  `function`, and imports including `hmac`
- **AND** `api/tests/ingest/test_chunker.py::test_header_names_path_symbol_and_imports` proves it

#### Scenario: Header for a Markdown section

- **WHEN** a README with the sections `# Tiny Shop` and `## Run` is chunked
- **THEN** the chunk holding the run instructions has the heading path `Tiny Shop › Run`
- **AND** `api/tests/ingest/test_chunker.py::test_markdown_header_has_heading_path` proves it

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

### Requirement: Ingest runs in the background

`POST /repos` SHALL start an ingest and return 202. Only one ingest SHALL run at a time. An ingest still marked
running when the API starts SHALL be marked failed, with reason "interrupted". `repolens ingest <source>` SHALL
run the same pipeline in the foreground and print the ingest report.

#### Scenario: Second ingest while one runs (negative)

- **GIVEN** an ingest in progress
- **WHEN** another `POST /repos` arrives
- **THEN** it returns 409, and the running ingest is unaffected
- **AND** `api/tests/ingest/test_api.py::test_concurrent_ingest_refused` proves it

#### Scenario: Interrupted ingest (negative)

- **GIVEN** a repository row left in `indexing` by a stopped process
- **WHEN** the API starts
- **THEN** that row is marked failed with reason "interrupted", and a new ingest can start
- **AND** `api/tests/ingest/test_api.py::test_interrupted_ingest_marked_failed` proves it

#### Scenario: Ingest from the command line

- **WHEN** `repolens ingest` runs on the tiny-shop fixture
- **THEN** it exits 0 and prints the same report that `GET /repos/current` returns
- **AND** `api/tests/ingest/test_api.py::test_cli_ingest_prints_report` proves it

### Requirement: The ingest report shows the active index and the latest attempt

`GET /repos/current` SHALL return:
- the active index: source, commit, status, counts of files kept, files skipped, chunks and lines too long to
  embed, skips grouped by reason, flagged chunks counted by kind, and the flagged files;
- `last_attempt`, when the latest attempt differs from the active index (running, or failed with its reason).

#### Scenario: Progress reported

- **WHEN** an ingest of tiny-shop is started and polled to completion
- **THEN** the status moves from indexing to ready, and the counts match the fixture
- **AND** `api/tests/ingest/test_api.py::test_ingest_progress_reported` proves it

#### Scenario: Report after a failed re-ingest (negative)

- **GIVEN** a ready index and a later attempt that failed
- **WHEN** `GET /repos/current` is called
- **THEN** it returns the ready index, plus `last_attempt` with status failed and the reason
- **AND** `api/tests/ingest/test_api.py::test_report_shows_failed_last_attempt` proves it

### Requirement: voyage-code-4 is an opt-in hosted embedder

With `REPOLENS_EMBEDDER` set to `voyage-code-4`, the system SHALL embed through Voyage's API with
`VOYAGE_API_KEY`, which sends every chunk's text and every search query to Voyage. It SHALL count tokens with
the model's pinned tokenizer, SHALL never let the API truncate an input, and SHALL send the key nowhere else.
Without the key, ingest SHALL fail before fetching the source, and search SHALL return 503, each naming the
variable.

#### Scenario: Request shape

- **GIVEN** a stub Voyage server on localhost
- **WHEN** a document batch and a query are embedded
- **THEN** each request names `voyage-code-4`, the right `input_type` and `truncation` false, and carries the
  key as a bearer token, and every batch stays within 1,000 inputs and 100,000 tokens
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_request_shape` proves it

#### Scenario: No key (negative)

- **GIVEN** `voyage-code-4` is selected, and `VOYAGE_API_KEY` is unset
- **WHEN** an ingest is requested, or a search runs
- **THEN** the ingest fails before any fetch, and the search returns 503, both naming `VOYAGE_API_KEY`
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_without_key_fails_early` proves it

#### Scenario: Transient failures (negative)

- **GIVEN** a stub server that answers 429 and then 200, and another that answers 503 every time
- **WHEN** a batch is embedded against each
- **THEN** the first succeeds on its second attempt, and the second fails after its third attempt with an
  error naming the status
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_retries_transient_failures` proves it

#### Scenario: Permanent failures (negative)

- **GIVEN** a stub server that answers 400, another that redirects to a second server, and another that
  returns vectors without 1,024 values
- **WHEN** a batch is embedded against each
- **THEN** each fails after one request, with an error naming the status or the length, and the redirect's
  target receives nothing
- **AND** `api/tests/test_embeddings_voyage.py::test_voyage_permanent_failures_stop_at_once` proves it

### Requirement: An index suggests questions from its own files

An ingest SHALL choose up to four questions for the index it builds, from rules over the indexed paths, without
calling a model, and the ingest report SHALL return them with the index. The first question SHALL be an overview,
and the others SHALL follow the rules' order, each chosen only when a path matches its rule as a whole segment.

#### Scenario: Questions that fit the code

- **WHEN** the paths include authentication code, API routes and data models
- **THEN** the questions are the overview, then authentication, API endpoints and data, and no more than four
- **AND** `api/tests/ingest/test_suggestions.py::test_questions_follow_the_paths` proves it

#### Scenario: A word inside a name is not a match (negative)

- **GIVEN** paths such as `author.py` and `apiary/hive.py`
- **WHEN** the rules read them
- **THEN** only the overview question is chosen
- **AND** `api/tests/ingest/test_suggestions.py::test_a_word_inside_a_name_does_not_match` proves it

#### Scenario: The report returns them

- **WHEN** an ingest of the tiny-shop fixture finishes
- **THEN** the ingest report's index lists its suggestions, the overview first
- **AND** `api/tests/ingest/test_pipeline.py::test_report_lists_the_suggestions` proves it

### Requirement: A chunking variant is named in its index

Ingest SHALL take the chunk budget, and whether code follows its syntax tree, as options that default to what
every index uses. An index built with other options SHALL record a chunker version that names them, so that it
never passes for a default index.

#### Scenario: A variant is recorded

- **GIVEN** chunking options with syntax off and a budget of 750
- **WHEN** tiny-shop is ingested with them
- **THEN** the index records the chunker version followed by `+lines-750`, as in `3+lines-750`, and every chunk of `app/orders.py` is a window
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
