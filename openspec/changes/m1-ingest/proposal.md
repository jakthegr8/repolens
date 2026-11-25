# Proposal: m1-ingest

## Why

RepoLens cannot answer anything until a repository is indexed. This change turns a public GitHub URL or a local
folder into chunks that can be searched and cited. It works with no API key. Retrieval is proven against the
golden set before any model takes part, so later answer quality can be told apart from retrieval quality.

## What Changes

- **Ingest:**
  - Takes one public GitHub repository (shallow clone) or one folder under an allowed root.
  - Indexes one repository at a time. A re-ingest replaces the index in one step, and a failed ingest
    leaves the previous index searchable.
- **File selection:**
  - Skipped files are recorded with a reason: binary, lockfile, vendored or build folder, oversized, not
    UTF-8, environment file, or secret-scan hit.
  - Environment files are never opened. The only exceptions are `.env.example`, `.env.sample` and
    `.env.template`, and those are still secret-scanned.
- **AST chunking:**
  - Python and TypeScript/JavaScript/TSX are chunked along syntax. Functions, classes and methods become
    chunks, oversized ones split, and small siblings merge.
  - Each chunk carries a context header: path, symbol, parent and imports.
  - Markdown splits at headings. Other text falls back to line windows.
  - A coverage invariant holds for every file.
- **Embeddings:** local and keyless, through one embedder seam. The model is picked by a measured fixture
  eval between `BAAI/bge-small-en-v1.5` and `jinaai/jina-embeddings-v2-base-code`.
- **Storage:** Postgres tables for repositories, files, chunks and skipped files, created by ordered SQL
  migrations that run before the API serves.
- **API:** `POST /repos` starts a background ingest, and `GET /repos/current` reports its phase and counts.
  `GET /search` returns dense or full-text results. A `repolens` CLI does the same from a shell.
- **Eval smoke:** gains a keyless retrieval gate, hit@5 on tiny-shop for each retrieval mode, with
  thresholds just under the measured values.
- **Observability:** spans for each ingest phase. Telemetry and logs never carry file content.
- **Local stack:** compose mounts a sources folder read-only. The API image carries git, the grammars and
  the embedding model, so ingest needs no download at run time.

## Capabilities

### New Capabilities

- `ingest`: turning a repository into indexed files and chunks.
- `retrieval`: finding the chunks that answer a query.

### Modified Capabilities

- `evals`: adds the keyless retrieval gate to the eval smoke.
- `observability`: adds ingest spans and a rule that keeps file content out of telemetry.
- `local-stack`: adds the read-only sources mount and run-time independence from model downloads.

## Out of Scope

- Hybrid fusion and voyage-code-3 (next change).
- Answers, the chat UI and the ingest screen.
- Incremental re-indexing, private repositories, more than one indexed repository, and AST chunking for
  languages other than Python and TS/JS.

## Assumptions Taken as Defaults

- **Chunk size:** at most 1,500 non-whitespace characters, the size metric from the cAST paper.
- **File limits:** a file over 1 MB is skipped. An ingest stops above 20,000 kept files, or when the clone
  exceeds 500 MB or 120 s.
- **Full-text search:** Postgres's `english` configuration, over chunk text with identifiers split into words.
- **Local sources root:** `/sources` inside the container, mounted from `REPOLENS_SOURCES` (default: this
  repository) read-only.

## Impact

- **Dependencies:**
  - `tree-sitter` and `tree-sitter-language-pack`: parsing.
  - `fastembed`: ONNX embeddings, no PyTorch.
  - `git`, in the API image.
- **API image size:** grows by the chosen model, 67 MB (bge-small) or 640 MB (jina-code), plus about
  60 MB of runtime libraries.
- **CI:** the eval-smoke job now needs a Postgres container and the model. The model files are cached
  between runs.
- **API spend:** none. Nothing in this change calls a hosted model.
