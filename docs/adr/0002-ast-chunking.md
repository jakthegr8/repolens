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
  limit as measured by that model's own tokenizer. The 1,500 is a starting parameter, to be tuned by the
  retrieval evals.
- **Splitting:** functions, classes and methods become chunks. An oversized class recurses into its methods,
  and an oversized function splits at statement boundaries.
- **Merging:** small adjacent siblings with the same parent merge.
- **Boundaries:** a chunk never spans two parents.
- **Context header:** each chunk carries its path, symbol, kind, parent and imports. Markdown splits at
  headings, and carries the heading path.
- **Invariant:** a file's chunks cover it exactly, contiguous and without overlap. It is tested on real files,
  and with Hypothesis on generated sources.
- **No truncation:** a line too long for the model's input, even alone with its header, becomes a chunk of
  its own. It is kept whole, citable and searchable by full text, and the model reads a short marker in its
  place. Only a model too small for a header and that marker skips the file, with reason "line too long".
- **Grammars:** the official `tree-sitter-python`, `tree-sitter-typescript` and `tree-sitter-javascript`
  packages, pinned by hash in `uv.lock`. Imports are read from the same syntax tree.

## Options considered

- **tree-sitter-language-pack's built-in chunker.** Rejected. Observed on 2026-11-26 with version 1.25.2, on
  the fixture's `app/orders.py`: one chunk held `Order.summary` together with `OrderRepository.__init__` and
  `get`, under the parent `Order`. Citations would name the wrong class. To reproduce, start
  `uv run --no-project --with tree-sitter-language-pack==1.25.2 python` at the repository root, which fetches
  the pack and its Python grammar, then run:

  ```python
  import tree_sitter_language_pack as tslp
  source = open("evals/fixtures/tiny-shop/app/orders.py").read()
  result = tslp.process(source, tslp.ProcessConfig(language="python", chunk_max_size=600))
  for chunk in result.chunks:
      print(chunk.start_line, chunk.end_line, chunk.metadata.context_path, chunk.metadata.symbols_defined)
  ```
- **Character or token windows with language-aware separators.** Rejected: they still cut definitions, and
  they carry no symbol metadata.
- **tree-sitter-language-pack for grammars only.** Rejected while building, on 2026-11-26: it downloads each
  grammar from its GitHub release on first use. Tests run without network and the image runs offline, while
  the official grammar packages install with everything else, locked by hash.
- **The astchunk library.** Rejected: a dependency for one small module that should be explainable line by line.
- **LLM-written chunk summaries** (contextual retrieval). Deferred: it costs money and needs a key, which
  breaks keyless mode. The header is the cheap version, and a later eval can measure the expensive one.

## Consequences

- Chunk boundaries are stable and explainable, and citations name the right symbol.
- The chunker must be maintained per language. Only Python and TypeScript/JavaScript get syntax chunking;
  other text falls back to line windows.

## Would change if

- More languages are needed. Each one costs a tree-sitter grammar plus its definition node types.
- Evals show that a different size budget, or summaries, beats this one on the demo repository.

## Since

- 2026-11-29, `chunking-sweep`: the budget was measured, as "Would change if" asked. With bge-small on both
  targets, `make eval-chunking` compared line windows at 1,500 with syntax chunks at 750, 1,500 and 3,000
  ([chunking.md](../../evals/results/chunking.md)). 3,000 gave the same chunks and scores as 1,500. On the demo,
  line windows ranked the expected file higher in hybrid mode, MRR@10 0.58 against 0.44, with the same hit@5:
  one run on 16 questions, so a lead rather than a finding. The default stays syntax chunks at 1,500.
- 2026-11-29, `chunk-languages`: more languages were needed, as above. Go, Java, Rust, C#, Ruby and PHP
  follow their syntax trees too, each with its official grammar (`tree-sitter-go`, `tree-sitter-java`,
  `tree-sitter-rust`, `tree-sitter-c-sharp`, `tree-sitter-ruby` and `tree-sitter-php`, pinned by hash in
  `uv.lock`) and its node types in the chunker's tables. The chunker version became 3. Other text still
  falls back to line windows.
- 2026-11-29, `chunking-models`: the sweep was measured again with nomic and jina too, which read up to 1,024
  tokens here (`MAX_INPUT_TOKENS`, a parameter) where bge-small reads 512
  ([chunking.md](../../evals/results/chunking.md)). For them, unlike bge-small, 3,000 gave other chunks than
  1,500: on the demo, 506 against 637 with nomic, and 470 against 637 with jina. In hybrid mode on the demo,
  nomic's MRR@10 was 0.51 at both budgets, with hit@5 0.69 against 0.62; jina's fell from 0.61 to 0.52, lower
  on 5 questions and higher on 1, with the same hit@5. bge-small's lead for line windows did not carry over: in
  hybrid mode on the demo, line windows against syntax chunks at 1,500 gave MRR@10 0.58 against 0.44 with
  bge-small, 0.52 against 0.51 with nomic and 0.55 against 0.61 with jina, each with the same hit@5. In dense
  mode, line windows lost nomic four questions from the top 5, hit@5 0.44 against 0.69, and gained jina two,
  0.62 against 0.50. One run per model on 8 and 16 questions, so these are leads, not findings. The default
  stays syntax chunks at 1,500.
