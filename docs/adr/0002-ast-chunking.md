# ADR-0002: Chunk code along its syntax tree, fitted to the embedder

Status: accepted, 2026-11-26

## Context

An answer can only cite what retrieval returns, and retrieval returns chunks. Fixed-size text windows cut
through functions, mix two classes in one chunk, and attach a citation to the wrong symbol. Embedding models
also have an input limit. Text past it is dropped without any error, so a chunk can be partly invisible to
dense search.

## Decision

RepoLens has its own chunker over tree-sitter, following the split-then-merge approach of
[cAST](https://arxiv.org/abs/2506.15655).
- **Size budget:** at most 1,500 non-whitespace characters, and never more than the embedding model's input
  limit as measured by that model's own tokenizer.
- **Splitting:** functions, classes and methods become chunks. An oversized class recurses into its methods,
  and an oversized function splits at statement boundaries.
- **Merging:** small adjacent siblings with the same parent merge.
- **Boundaries:** a chunk never spans two parents.
- **Context header:** each chunk carries its path, symbol, kind, parent and imports. Markdown splits at
  headings, and carries the heading path.
- **Invariant:** a file's chunks cover it exactly, contiguous and without overlap. It is tested on real files,
  and with Hypothesis on generated sources.

## Options considered

- **tree-sitter-language-pack's built-in chunker.** Rejected: on the fixture's `app/orders.py` it put
  `Order.summary` and `OrderRepository.__init__` in one chunk under the parent `Order`, a wrong citation. The
  pack stays for grammars and import extraction.
- **Character or token windows with language-aware separators.** Rejected: they still cut definitions, and
  they carry no symbol metadata.
- **The astchunk library.** Rejected: a dependency for about 150 lines that should be explainable line by line.
- **LLM-written chunk summaries** (contextual retrieval). Deferred: it costs money and needs a key, which
  breaks keyless mode. The header is the cheap version, and a later eval can measure the expensive one.

## Consequences

- Chunk boundaries are stable and explainable, and citations name the right symbol.
- The chunker must be maintained per language. Only Python and TypeScript/JavaScript get syntax chunking;
  other text falls back to line windows.

## Would change if

- More languages are needed. Each one costs a tree-sitter grammar plus its definition node types.
- Evals show that a different size budget, or summaries, beats this one on the demo repository.
