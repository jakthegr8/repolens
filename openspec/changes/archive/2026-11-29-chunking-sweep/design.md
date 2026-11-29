# Design: chunking-sweep

## Context

`chunk_file` already takes a `budget`, and has a line-window path for text without a grammar, for code that does
not parse, and for code nested too deeply. Ingest calls it with the defaults, and records `CHUNKER_VERSION` on
the index. The retrieval eval loads targets, ingests each once per model and scores every answerable golden case
in three search modes.

## Goals / Non-Goals

**Goals:**
- Measure, with what exists, whether syntax chunks beat line windows, and how the budget moves the scores.
- Keep every default index exactly as it is.

**Non-Goals:**
- Picking a new default.
- A sweep in CI.

## Decisions

### 1. One options object, threaded through ingest

`Chunking(budget, syntax)` lives beside the chunker. `ingest`, `begin`, `run` and the chunking step take it,
defaulting to `Chunking()`. The API passes nothing, so it keeps the defaults.

- Rejected: settings read from the environment. A variant could then reach a running API by accident.
- Rejected: a module-level budget that the eval patches. It would leak between runs in one process.

### 2. A variant names itself in the index

`Chunking.version` is `CHUNKER_VERSION` for the defaults, and otherwise names the method and the budget, as in
`2+lines-1500`. `begin` records it, so an index built for the eval never passes for a default one.

- Rejected: bumping `CHUNKER_VERSION` per variant. That number marks a change to the chunker's code.

### 3. The baseline is the chunker's own line windows

With `syntax` off, a file with a grammar is cut the way text without one already is: whole if it fits, else line
windows within the same budget and the model's input. Markdown keeps its heading cuts.

- Rejected: a second, plain splitter. It would differ in more than the one thing measured.
- Rejected: windows with overlap. They break the invariant that a file's chunks cover it exactly.

### 4. A separate eval and results file

`chunking` reuses the retrieval eval's target loading and measurement, for one model and several variants, and
writes `chunking.json`. The report renders `chunking.md` from it and checks it as it checks the others.

- Rejected: extra columns in `retrieval.json`. Its table and the README section repeat it, and the sweep is an
  experiment, not the default's record.

## Risks / Trade-offs

- [24 answerable questions] → Differences of one or two questions are noise. The table gives the counts, and
  the per-question ranks are in the results file for a paired comparison.
- [A large budget can exceed the model's input] → The token check still applies, so the input limit, 512 tokens
  for bge-small, caps every chunk whatever the budget.
- [Each variant ingests the demo repository again] → About half a minute each with bge-small, by the last
  retrieval results.
