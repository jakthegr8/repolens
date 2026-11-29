# Design: chunking-models

## Context

`chunking_run` takes one embedder and a list of variants, ingests every target once per variant, and scores
every answerable case in each search mode. The chunker sizes each chunk with the embedder's own tokenizer and
input limit, so the same variant can cut a file differently for each model. The `chunking` command loads one
local model, bge-small by default, and `make eval-chunking` runs it with `HF_HUB_OFFLINE=1`, so it can only use
a model already in `.tools/models`. `retrieval.json` already records several models: each run names its
`embedder`, and `models` maps each model to its revision.

## Goals / Non-Goals

**Goals:**
- Measure every chunking variant with each local model in one run, and keep each model's results apart.
- Keep the default index, and every other eval, exactly as they are.

**Non-Goals:**
- Picking a new default model, budget or method.
- Measuring a hosted model.

## Decisions

### 1. A list of embedders, loaded before anything is fetched

`chunking_run` takes `embedders`, a list, and measures each model, variant and target in turn. The command
fetches every model it names if the cache lacks it, and loads them all before calling it, so a model that
cannot be fetched or loaded stops the run before the demo repository is fetched or anything is ingested. A
model named twice is loaded and measured once.

- Rejected: loading each model in its turn, as the retrieval eval does. It would keep one model in memory
  instead of three, but a third model that failed to load would stop the run after the first two had
  measured, and the run writes nothing until the end. Loaded together, the three took the process to a peak of about 1 GB
  here, on a 16 GB machine: `uv run --locked python -c` with `resource.getrusage` after `load_embedder` for
  each, from `api/` with `HF_HUB_CACHE=../.tools/models`.
- Rejected: a loader passed into `chunking_run`. The tests pass fake embedders directly, as they do today.

### 2. The results take `retrieval.json`'s shape for models

Each run records its `embedder`, and the top level records `models`, each model's revision, in place of
`embedder` and `model_revision`. A fake model in the tests has no revision, and records `null`.

- Rejected: a results file per model. Each would need its own table and its own check in the report.

### 3. One table per target and model

Under each target's heading, each model gets a heading of its own, naming its revision, and the variants'
table that `chunking.md` has today. Comparing variants within a model, the experiment's question, reads down
one short table.

- Rejected: one table per target with an embedder column, as `retrieval.md` has. With three models and four
  variants it is twelve rows, and the rows to compare are not next to each other.

### 4. Every local model by default, fetched when missing

`--embedder` takes any local model, can be repeated, and defaults to all of them, in the model table's order.
`make eval-chunking` no longer sets `HF_HUB_OFFLINE=1`, so a fresh clone fetches nomic and jina at their pinned
revisions on its first run, as `make eval-retrieval` already does. The target needs the network anyway, for
the demo repository.

- Rejected: adding nomic and jina to `make models`. The tests, the smoke and `record-answers` depend on it, and
  none of them needs another 0.8 GB.
- Rejected: keeping the run offline and asking for a manual fetch first. `ModelMissing` says how, but the
  target would fail on every fresh clone.

## Risks / Trade-offs

- [24 answerable questions] → Differences of one or two questions are noise. The tables give the counts, and
  the per-question ranks are in the results file for a paired comparison.
- [Ingest times depend on the machine's load] → The run's load averages go in the tasks' notes, next to the
  times.
- [The run takes longer] → Each variant ingests the demo once per model. By the retrieval results, that is
  about 35 s for bge-small, 60 s for nomic and 131 s for jina, so about a quarter of an hour for four variants.
- [Old results no longer render] → The results file is regenerated in the same pull request. Between the code
  commit and the results commit, `make eval-report` fails on the old file, which has no `models`.
