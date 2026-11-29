# Proposal: chunking-models

## Why

The chunking eval measures one embedding model, bge-small. It reads at most 512 tokens, which ends chunks
before a budget of 1,500 or 3,000 characters does, so those two variants gave the same chunks and the same
scores. nomic and jina read up to 1,024 tokens here (`MAX_INPUT_TOKENS`, a parameter), so the budget may
change their chunks, and line windows may compare differently with syntax chunks for them. The retrieval eval
compares the three models, but only at the default chunking.

## What Changes

- **The chunking eval measures several models in one run.** `--embedder` can be repeated, and without it the
  eval measures every local model: bge-small, nomic and jina. Each model ingests every target once per
  variant. Hosted models stay excluded, so no chunk leaves the machine.
- **Each run names its model.** Every row in `chunking.json` records its embedder, and `models` records each
  model's revision, as `retrieval.json` does.
- **One table per target and model** in `chunking.md`.
- **`make eval-chunking` fetches a model it lacks**, as `make eval-retrieval` does, instead of failing offline.
- **One measured run, committed.** The three local models, on both targets, with the four default variants.
- **Dated notes** in ADR-0002 and ADR-0005, stating only what the committed results show.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `evals`: "The chunking eval compares chunk budgets and methods" measures each local model it is given, every
  one unless told otherwise, and renders one table per target and model. "A run writes every variant" now
  covers every model too, and two scenarios are added: every local model by default, and a hosted model
  refused.

## Out of Scope

- Changing the default model, budget or method. The results go to the maintainer, who decides; a golden set of
  24 answerable questions can show only large differences.
- voyage-code-4. It would send every chunk to Voyage, and it was never measured for want of a paid account
  (ADR-0005).
- Recording each model's input limit in the results. The limits are in the code: bge-small's own 512 tokens,
  and `MAX_INPUT_TOKENS` for the others.
- Other variants, chunking libraries or golden cases.

## Assumptions Taken as Defaults

- The four default variants answer the question: `syntax:1500` against `syntax:3000` shows whether the budget
  matters once the input allows 1,024 tokens, and `lines:1500` against `syntax:1500` compares the methods.
- The three models fit in memory together, so the eval loads them all before it fetches a target or ingests
  anything.

## Impact

- Code: `api/src/repolens/evals/chunking.py`, `__main__.py` and `report.py`, the Makefile's `eval-chunking`,
  and their tests in `api/tests/evals/`.
- Results: `evals/results/chunking.json` and `chunking.md`, measured again for all three models. The
  bge-small rows are measured again too, at chunker version 3.
- Docs: ADR-0002 and ADR-0005, and AGENTS.md's row for `make eval-chunking`.
- Dependencies: none new.
- Downloads: nomic, about 0.13 GB, and jina, about 0.64 GB, at their pinned revisions, once, approved by the
  maintainer. The demo repository at its pinned commit, as before.
- API spend: none. The run is local.
- CI minutes: no new job. The eval is run by hand, as `make eval-retrieval` is.
