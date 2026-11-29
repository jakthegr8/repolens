# Proposal: chunking-sweep

## Why

Chunks follow the syntax tree, up to 1,500 non-whitespace characters and the embedding model's input. ADR-0002
calls the 1,500 "a starting parameter, to be tuned by the retrieval evals", and no eval has varied it. Nor has
any eval compared syntax-tree chunks with plain line windows, which the design rests on. The retrieval eval can
change the embedding model, but not how files are cut.

## What Changes

- **Ingest takes chunking options.** The budget, and whether code follows its syntax tree or is cut into line
  windows. The defaults are what every index uses today. An index built with other options records a chunker
  version that names them, so it never passes for a default index.
- **A chunking eval.** `python -m repolens.evals chunking` ingests every target once per variant with one
  embedding model, measures hit@5 and MRR@10 in each search mode, and writes the results with each variant's
  chunk count and ingest time to `evals/results/chunking.json`. `make eval-chunking` runs it.
- **A generated table.** The report renders `evals/results/chunking.md` from those results, and `make
  eval-report` fails when it is stale or was measured against another golden set.
- **One measured run, committed.** bge-small, the default model, on both targets, for line windows at 1,500 and
  syntax chunks at 750, 1,500 and 3,000.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingest` gains two requirements: "A chunking variant is named in its index" and "Code in line windows, as a
  baseline".
- `evals` gains one requirement: "The chunking eval compares chunk budgets and methods".
- None of their own requirements is rewritten.

## Out of Scope

- Changing the default budget or method. The results go to the maintainer, who decides; this change only
  measures. A golden set of 24 answerable questions can show only large differences.
- Other chunking libraries, header variants, chunk summaries written by a model, and other embedding models.
- Showing the results in the README. That is the maintainer's to write.

## Assumptions Taken as Defaults

- One model is enough to compare chunkings: bge-small, the default.
- Markdown keeps its heading cuts in every variant. Only files with a grammar change method.

## Impact

- Code: `api/src/repolens/ingest/chunker.py`, `api/src/repolens/ingest/pipeline.py`, a new
  `api/src/repolens/evals/chunking.py`, `api/src/repolens/evals/retrieval.py`, whose checkouts and `measure` it
  shares, `api/src/repolens/evals/report.py` and `__main__.py`, the Makefile, and their tests. AGENTS.md and
  RUNBOOK.md name the new target.
- Results: `evals/results/chunking.json` and `chunking.md`.
- Dependencies: none new.
- API spend: none. The run is local: the model, the secret scanner and the demo repository at its pinned commit
  are fetched once.
- CI minutes: no new job. The eval is run by hand, as `make eval-retrieval` is.
