# Tasks: m1-ingest

Each numbered group lands as one pull request.

## 1. Decisions and schema (PR `feat/ingest-schema`)

- [x] 1.1 Write ADR-0002 (AST chunking, fitted to the embedder) and ADR-0003 (pgvector with exact search, OR-mode full-text search, RRF), with their source links. verify: each ADR lists the options, the choice, the reasons and what would change it.
- [x] 1.2 Write the failing tests first: migrations apply to an empty database, a re-run changes nothing, and two concurrent runs do not collide. verify: `api/tests/db/test_migrations.py` fails before 1.3.
- [x] 1.3 Add the migration runner and migration `0001_index.sql`: repos with permalink fields and `counts`, files, skipped_files, and chunks with flags and a GIN index on `search`. Add the one-ingest-at-a-time index, and the one-shot compose `migrate` service the API waits for. Each new setting arrives with the code that reads it. verify: `make api-test` and `make smoke` pass, and the built wheel contains the `.sql` files.

## 2. Sources (PR `feat/ingest-sources`)

- [x] 2.1 Write the failing tests first in `api/tests/ingest/test_sources.py`:
  - URL tables of accepted and rejected sources;
  - the local root, including symlink escapes;
  - clone timeout, and a clone stopped at its size cap, both through an injected runner;
  - permalinks for GitHub sources and none for local ones.

  verify: they fail before 2.2.
- [x] 2.2 Implement URL validation, the bounded shallow clone with its size watcher (records owner, repository and commit SHA), local-root resolution, and permalink building. verify: the source tests pass, with no network.

## 3. Walker and secret scan (PR `feat/ingest-walker`)

- [x] 3.1 Add the `mixed` test tree, one file per skip reason. Write the failing tests first:
  - skip reasons, and the file-count cap;
  - environment files never opened (open watched);
  - a scanner finding skips the file and its content never appears;
  - a missing or failing scanner fails the ingest;
  - the scanner is called with RepoLens's config, inline allows ignored, and its own ignore path.

  verify: they fail before 3.2.
- [x] 3.2 Implement the walker, the binary, UTF-8 and empty checks, and the gitleaks scanner behind an interface. Ship the config and the empty ignore file in the package. verify: the walker and secret tests pass.
- [x] 3.3 Add `make tools` (gitleaks at the Makefile's single `GITLEAKS_VERSION`, checksum-verified, into `.tools/bin`), and the same pinned install in CI. verify: `make tools` is idempotent, and CI runs the binary.

## 4. Guardrail flags (PR `feat/ingest-flags`)

- [x] 4.1 Write the failing tests first: bidirectional override, tag characters, joiners not flagged, the override phrase, ordinary code unflagged (`api/src` and tiny-shop), and flags reaching search and the report. verify: `api/tests/guardrails/test_flags.py` fails before 4.2.
- [x] 4.2 Implement the character-class and expression scanners. The module documents each expression's purpose, with no literal example phrases. verify: the flag tests pass, with no flags on ordinary code.

## 5. Chunker (PR `feat/ingest-chunker`)

- [x] 5.1 Write the failing tests first:
  - methods keep their class, and chunks never span two parents;
  - oversized functions split, and the unparsable-file fallback works;
  - code and Markdown headers are right;
  - chunks fit the embedder;
  - coverage holds on real files and on Hypothesis-generated Python and TypeScript.

  verify: they fail before 5.2.
- [x] 5.2 Implement the chunker for Python, TS, TSX and JS, the Markdown heading split with paths, line windows, trailing-gap handling, and token fitting. verify: the chunker and invariant tests pass.

## 6. Embeddings (PR `feat/ingest-embeddings`)

- [x] 6.1 Write the failing tests first: the seam contract, the fake's determinism, its configurable `max_tokens` and batching, and queries embedded by the same model with its query prefix. verify: they fail before 6.2.
- [x] 6.2 Implement the fastembed embedder, with token counting by the model's own tokenizer. Load all three candidates, and record each one's effective input limit. verify: the embedding tests pass, and each limit is written in the PR.

## 7. Pipeline, search, API and CLI (PR `feat/ingest-pipeline`)

- [x] 7.1 Write the failing tests first:
  - progress, the report with `last_attempt` after a failed re-ingest, 409 on a concurrent ingest, and interrupted recovery;
  - re-ingest replaces the index, a failed ingest keeps the previous one, and ingesting RepoLens's own tree works;
  - dense, OR-mode full-text, RRF fusion and tie order;
  - `POST /search` results, embedder mismatch, missing index, invalid fields, HTTP and CLI agreement;
  - phase spans, and no content or query text in telemetry (distinctive query);
  - flags reaching search and the report, and a file with a line too long skipped, both moved here from
    groups 4 and 5 because they need the pipeline.

  verify: they fail before 7.2.
- [x] 7.2 Implement the pipeline, the three search modes, `POST /repos`, `GET /repos/current`, `POST /search`, the `repolens ingest` and `repolens search` commands, and the ingest spans. verify: all API tests pass.

## 8. Evals (PR `test/retrieval-evals`)

- [x] 8.1 An agent that has never read RepoLens's retrieval code writes about 12 retrieval cases over the demo repository, pinned to a full commit SHA, from that repository's own code. verify: every expected file exists at the pinned SHA, and the cases are listed for review in the PR.
- [x] 8.2 Write the failing tests first:
  - pinned GitHub targets accepted, and unpinned ones rejected;
  - a missing file at the pinned commit stops a full run (local bare repository, no network);
  - metrics on known ranks and on missed cases;
  - the table generated from results, and a stale table detected;
  - smoke metrics per mode, a threshold breach, and stale thresholds.

  verify: they fail before 8.3.
- [x] 8.3 Implement the following:
  - the metrics;
  - `make eval-retrieval`, writing results JSON for 3 modes and 3 embedders;
  - `python -m repolens.evals report` and its `--check`;
  - the smoke gate, with thresholds tied to the golden-set hash.

  Make `make eval-smoke` depend on `make test-db`. Give the CI eval-smoke job the model cache, and add a `report --check` step. verify: the eval tests pass, the generated table is committed, and CI runs both steps.
- [x] 8.4 Choose the default embedder from the measured table, and record it in ADR-0005. Set the thresholds just under the measured fixture values. verify: ADR-0005 cites `evals/results/retrieval.json`, and `make eval-smoke` passes locally and in CI.

## 9. Local stack (PR `build/ingest-stack`)

- [x] 9.1 Make these changes to the stack:
  - bake git, gitleaks and the chosen model into the API image, with offline loader settings;
  - mount `/sources` read-only from `REPOLENS_SOURCES`.

  Extend the compose smoke:
  - point `REPOLENS_SOURCES` at a temporary tiny-shop copy with a run-time token, a hostile `.gitleaks.toml` and an inline allow comment;
  - ingest `/sources` and check the token's file was skipped;
  - prove that writes to `/sources` fail;
  - run the `--network none` offline check.

  verify: `make smoke` passes locally and in CI.

## Workflow follow-up

- Archive this change once every group is merged and the milestone review is done.

## Notes

- 2026-11-26, revised before implementation at the maintainer's request: "the best approach". What changed:
  - Hybrid RRF and OR-mode full-text search moved here from the next change.
  - gitleaks replaced hand-written secret rules.
  - Ingest-time flags were added for hidden characters and text addressed to AI.
  - Chunks must fit the embedder's tokenizer.
  - The coverage invariant gained property tests.
  - The embedder is chosen on the demo repository, using a golden set from an independent agent.
  - Results JSON and a generated table were added, and thresholds are tied to the golden-set hash.
- 2026-11-26, review of that revision by the reviewer agent. What changed:
  - Golden-set validation is now a MODIFIED requirement, so the GitHub-target exception does not contradict
    the foundation spec.
  - Search is `POST`, so queries stay out of URLs and spans.
  - gitleaks runs with pinned rules and ignores in-repository suppression. Measured: a hostile
    `.gitleaks.toml` hid every finding from a default scan.
  - The clone size cap is enforced while downloading.
  - A file-count cap scenario was added.
  - The report is defined as `GET /repos/current`, and gains `last_attempt`.
  - Zero-width joiners are no longer flagged.
  - The flag expressions hold no example phrases.
  - The telemetry test uses a distinctive query, and only substantial fixture lines.
  - The settings now have names.
  - The CI eval-smoke wiring is back in task 8.3.
- 2026-11-26, group 1 built:
  - Migrations run as a one-shot `migrate` service (design 11). The entrypoint would have broken
    service-health.
  - Each setting now arrives with the code that reads it.
  - The review led to these changes:
    - a failed migration rolls back and is not recorded (tested);
    - the database allows one ready index as well as one ingest in progress;
    - `chunks(file_id)` gets an index;
    - `repos.dim` and `files.language` were dropped, since no spec needs them;
    - the ADRs mark their parameters, and show re-runnable snippets for their two observations.
- 2026-11-26, group 2 review. What changed:
  - The size cap is measured again after git exits, because a fast clone could finish between polls.
  - git runs in its own process group, and a stop kills the whole group, including remote-https and
    index-pack.
  - A watcher failure can no longer leave git running.
  - The clone and `rev-parse` run in a bare environment: empty `HOME`, `GIT_CONFIG_GLOBAL=/dev/null`, no
    system config.
  - A NUL byte in a local path is a clean rejection.
  - Rejections name the accepted form rather than the specific rule, which the spec now says.
  - Declined: disabling redirects. GitHub redirects renamed repositories, and git already limits redirects
    to https.
- 2026-11-26, group 3 built:
  - The mixed test tree is built inside the test, not committed, so no environment file or credential
    enters the repository.
  - The file-count cap counts files after the name and size checks, before any file is read, so it also
    protects memory. The spec wording now says so.
  - `.git`, `.hg` and `.svn` are skipped without a record, since they are repository metadata, not source.
  - Checked with the real binary: gitleaks finds both planted tokens despite a hostile in-repo config and an
    inline allow comment.
- 2026-11-26, group 3 review. What changed:
  - Environment files match in any letter case (`.ENV`, `.Env.local`).
  - Unreadable folders and files are recorded as skipped. They no longer vanish or crash the walk.
  - The scanner fails closed in four more cases: an empty report, a finding outside the scanned tree, a
    relative root (now resolved before scanning), and a hung binary.
  - CRLF line counts are tested. Bare-CR files count as one line, as in git, and the code says so.
  - Accepted: a planted binary that prints the pinned version would skip the download check. It is a
    local tool on a trusted machine.
- 2026-11-26, group 4 built:
  - `flags_for` covers both flag kinds. The test `test_flags_reach_search_and_report` needs the pipeline, so
    it lands with group 7.
  - Found while building: escaped invisible characters were written into a test file as raw characters, a
    small Trojan Source of our own. Tests and module now build those characters with `chr()`. A new hygiene
    test (`tests/tooling/test_repository_hygiene.py`) runs RepoLens's own detector over every tracked file.
- 2026-11-26, group 4 review:
  - No catastrophic backtracking, measured on a 100k-word input.
  - The override expression now allows filler words, commas and a bare "the above". Turn markers may be
    indented.
  - The whole-repository tests list files with `git ls-files` and decode them as UTF-8.
  - Accepted false positives: an LLM tool's own code can trip `instruction_like`, for example "LLMs must
    output JSON". It is a signal, not a block.
- 2026-11-26, group 5 built:
  - The official grammar packages replace tree-sitter-language-pack, which downloads grammars at run time
    (design 5). Task 9.1 no longer bakes grammars into the image.
  - New scenario: a line too long for the model makes the file a skip, "line too long". The skip itself is
    recorded by the pipeline, so its test lands with group 7.
  - Found by chunking the demo repository: `bun.lock`, Bun's text lockfile, was not on the walker's lockfile
    list. It is now, with a test.
  - The flags of a chunk cover its header too, since a file path can carry hidden characters.
- 2026-11-26, group 5 review. What changed:
  - Syntax nested past the recursion limit is chunked by lines instead of failing the ingest (tested on a
    1,500-level sum and a 600-branch else-if chain).
  - A backtick run with another backtick after it no longer opens a fence.
  - The property test checks the token fit as well as coverage, on Markdown, plain text with bare carriage
    returns, TSX, JavaScript that does not parse, and definitions sharing a row.
  - The imports line is cut to size by binary search.
  - The design no longer cites a line count for the chunker, or demo-repository results that are not committed.
  - Accepted: a section that holds only its heading joins the next one under that section's heading path.
- 2026-11-26, group 6 built:
  - fastembed adds no prefixes and fetches the newest revision of a model, so RepoLens adds each model card's
    prefixes and pins every model to a commit (design 7).
  - `make models` fetches the test model (bge-small) into `.tools/models`. The API tests load it offline, and
    CI caches the folder, keyed on the file holding the pins.
  - The fake embedder replaces the chunker tests' word counter, with the same counting, so one double serves
    the chunker, the seam tests and the pipeline tests to come.
- 2026-11-26, group 6 review. What changed:
  - A test now exercises a document prefix, by passing bge-small a card that has one. Before, dropping the
    prefix from counting or embedding passed every test.
  - A partly fetched model is reported missing, with the command that fetches it, instead of failing later in
    ONNX Runtime.
  - `make models` tries the cache first, so `make check` with a warm cache needs no network.
  - fastembed is capped below 0.10, because the tokenizer loader RepoLens reuses is internal to it.
  - The local-stack spec no longer mentions a grammar cache, since the grammars ship in their packages.
  - Checked by hand: `python -m repolens.embeddings` loads nomic and jina offline at their pinned revisions.
- 2026-11-26, group 7 built:
  - A line too long to embed is kept as its own chunk, searchable but left out of its embedding, instead of
    skipping its file (design 5, ingest spec). Found by ingesting the demo repository through the running API.
    Chunker version 2.
  - Checked by hand against a running API and a scratch database: tiny-shop from a folder, then the demo
    repository from its GitHub URL at `77e550a`, searched in all three modes. Re-run with
    `repolens ingest <source>` and `repolens search <query>`.
  - The fake embedder serves the pipeline and API tests. The search tests index tiny-shop once per module with
    the real test model, so the dense results mean something.
- 2026-11-26, group 7 review. What changed:
  - Blocker, fixed: a model that failed to load in any way but the two expected ones left its attempt in
    `indexing`, so every later ingest got 409 until a restart. The ingest thread now records any failure.
  - Errors RepoLens did not write are logged by type and frames only. Before, the traceback could carry a
    library message quoting repository content. A test now fails an ingest with a fixture line in the message.
  - New tests: a store that fails halfway leaves the served index intact, and an attempt ended by another
    process is never marked ready (now guarded).
  - A NUL in a query is a 422, not a 500. Each ranking query returns its own details, so an index swap
    between two queries cannot fail a search.
  - The CLI reports database and input errors without a traceback. The progress test now sees `indexing`.
  - Accepted: startup recovery assumes one API process, and a stopped CLI ingest stays `indexing` until the
    API next starts.
- 2026-11-26, group 8 built:
  - Twelve demo-repository cases, by an agent that had not read the retrieval code: ten answerable, two
    not. Every expected file exists at the pinned commit, as the full run checks and prints.
  - Found by the first full run, which was killed while nomic embedded the demo repository: fastembed pads a
    batch to its longest document. Documents are now capped at 1,024 tokens and batched by a token budget
    (design 7).
  - Measured (`evals/results/retrieval.md`): on the demo repository the three models tie on hit@5, 0.70 in
    hybrid mode, and their MRR@10 differences come from a few cases moving either way. bge-small stays the
    default, on ingest time and size (ADR-0005).
  - Weak, and reported as measured: full-text search reaches hit@5 0.40 on the demo repository with
    bge-small's chunks, and hybrid ranks below dense there (MRR@10 0.42 against 0.55).
  - The smoke measures the fixtures with bge-small, and its floors sit just under the measured values.
- 2026-11-26, group 8 review. What changed:
  - The golden-set hash leaves out tooling litter that git ignores (`.DS_Store`, `__pycache__`), so a
    developer's machine and CI agree.
  - The smoke fails when it measures no fixture case, and the thresholds must floor every mode.
  - A pinned fetch rejects a repository named `..`, checks that HEAD is the pinned commit, and turns a
    timeout into an eval error. A test now runs a full run end to end against a local bare repository.
  - Results record each model's pinned revision, from the next full run on.
  - Kept, and watched in CI: the floors sit just under values measured on an ARM Mac. CI runs on x86, where
    ONNX float differences could flip a close rank; this PR's run shows whether they do.
  - Kept: the chunker version stays 2. The 1,024-token cap changes chunks only for nomic and jina, and no
    index or result made with them predates it.
- 2026-11-26, group 9 built:
  - The API image fetches the default model at its pinned revision, reads the model id from the settings'
    default, and runs offline. git and gitleaks come from Debian and the pinned gitleaks image.
  - Found by the compose smoke: the app user could not read the model cache's tree listing, so loading went
    to the network and offline mode refused it. Fixed twice over, and tested (design 14).
  - `make smoke` passes locally with every new check.
- 2026-11-26, group 9 review. What changed:
  - The smoke's read-only check now requires a read-only file system error. Before, any failure passed, a
    stopped container included.
  - The temporary sources folder is made enterable by the API's user: `mktemp -d` is owner-only, and a Linux
    bind mount keeps that.
  - The planted token is looked for in chunk text and headers and in skip details, not only in file contents.
  - A missing model's error says when `HF_HUB_OFFLINE` is what blocks the download.
  - Noted, unchanged: gitleaks scans every file of a source before the walker skips any, vendored folders
    included, so a large local folder can reach the scan's 300-second limit. The default `REPOLENS_SOURCES`
    mounts the repository itself, whose environment file the API already receives through `env_file`; the
    walker never opens it. The base images and apt packages are not pinned to digests.
- 2026-11-26, after group 9: a CI run of the archive PR failed `test_report_shows_failed_last_attempt` once.
  Cause: `GET /repos/current` read the ready index and the latest attempt in two statements, so a swap committed
  between them gave a torn report, an attempt shown as ready with no index. The report now reads both in one
  statement, and a test commits a swap between the reads deterministically.
