# Proposal: m1-ingest

## Why

RepoLens cannot answer anything until a repository is indexed, and answers can only be as good as the chunks
retrieval hands the model. This change turns a public GitHub URL or a local folder into syntax-aware,
citable chunks, and retrieves them with hybrid search. It works with no API key.

Retrieval is measured on a fixture and on a real repository before any model takes part. This keeps answer
quality and retrieval quality separable, and every later number traceable.

## What Changes

- **Ingest:**
  - Takes one public GitHub repository (shallow clone at a recorded commit, with permalinks to exact lines),
    or one folder under an allowed root.
  - One repository at a time. A re-ingest replaces the index in one step, and a failed ingest leaves the
    previous index searchable.
- **File selection:**
  - Skipped files are recorded with a reason. Environment files are never opened.
  - Secrets are found by gitleaks, the scanner that already guards this repository. Without it, ingest
    refuses to run.
- **Suspicious-content flags:**
  - Invisible and bidirectional control characters (the Trojan Source class) and text that addresses an AI
    assistant are flagged per chunk at ingest.
  - Flagged chunks stay searchable, because the text may be legitimate. They carry the flag forward, so
    answers and the UI can treat them as hostile data.
- **AST chunking:**
  - Python and TypeScript/JavaScript/TSX are chunked along syntax. Chunks never span two parents. Oversized
    definitions split, and small siblings merge.
  - Every chunk, header included, fits the embedding model's input, so nothing is silently truncated.
  - Markdown chunks carry their heading path.
  - The coverage invariant is property-tested on generated sources as well as real files.
- **Embeddings:** local and keyless behind one seam. Three candidates are measured on the fixture and on the
  demo repository, and the best becomes the default: `bge-small-en-v1.5`, `nomic-embed-text-v1.5-Q` and
  `jina-embeddings-v2-base-code`.
- **Retrieval:**
  - Dense search with exact cosine distance.
  - Full-text search over identifier-split text, matching any of a question's words, ranked by coverage.
  - Hybrid reciprocal rank fusion of the two.
  - All three modes stay selectable for the ablation.
- **Evals:**
  - A retrieval golden set over the demo repository, pinned to a commit and written by an agent that never
    sees the retrieval code.
  - `make eval-retrieval` writes results JSON. An ablation table (mode × embedder) is generated from it and
    checked for staleness in CI.
  - The CI smoke gates hit@5 and MRR@10 on the fixture for every mode. Its thresholds are tied to a hash of
    the golden set and fixtures.
- **API and CLI:** `POST /repos`, `GET /repos/current` and `GET /search`, plus a `repolens` CLI.
- **Observability:** a span per ingest phase. No file content in telemetry.
- **Local stack:** a read-only sources mount. The API image carries git, gitleaks, the model and the grammars.

## Capabilities

### New Capabilities

- `ingest`: turning a repository into indexed files and chunks.
- `retrieval`: finding the chunks that answer a query.
- `guardrails`: treating repository content as untrusted data. This change adds the ingest-time flags.

### Modified Capabilities

- `evals`: adds the demo retrieval set, results JSON, the generated ablation table, and the CI retrieval gate
  tied to the golden-set hash.
- `observability`: adds ingest spans, and the rule that keeps file content out of telemetry.
- `local-stack`: adds the read-only sources mount, and an image that needs no download at run time.

## Out of Scope

- voyage-code-3 (next change, when a key is available; it joins the same table).
- Reranking.
- Answers and the chat UI.
- Incremental re-indexing, private repositories, more than one indexed repository, and AST chunking for
  other languages.

## Assumptions Taken as Defaults

- **Chunk size:** at most 1,500 non-whitespace characters (the cAST metric), further limited by the chosen
  model's input length.
- **Limits:** a file over 1 MB is skipped. An ingest stops above 20,000 kept files, or when the clone exceeds
  500 MB or 120 s.
- **Fusion:** RRF with k = 60, top 50 from each list.
- **Full-text search:** Postgres `english` configuration.
- **Demo repository:** `fastapi/full-stack-fastapi-template`, pinned to the commit recorded in the golden set.
- **Sources root:** `/sources` in the container, mounted read-only from `REPOLENS_SOURCES` (default: this
  repository).

## Impact

- **Dependencies:**
  - `tree-sitter`, with the official Python, TypeScript and JavaScript grammar packages: parsing.
  - `fastembed`: ONNX embeddings, no PyTorch.
  - `huggingface-hub`, already a fastembed dependency: fetches each model at a pinned revision.
  - `hypothesis` (dev): property tests.
  - The gitleaks binary: pinned in the image and in CI, and fetched into `.tools/` for local runs.
- **API image:** grows by git, gitleaks (about 25 MB) and the chosen model (67 MB to 640 MB).
- **CI:**
  - The eval smoke needs a database and the model.
  - Model files are cached between runs.
  - The full demo-repository run stays local, because it clones over the network.
- **API spend:** none. Nothing here calls a hosted model.
