# Proposal: m3-quality

## Why

RepoLens answers questions with checked citations, but nothing yet says how good those answers are, whether
the agent earns its extra calls over a single call, or whether text planted in a repository can steer the
model. This change measures all three. It also keeps a record of every answer and lets the reader see why an
answer came out as it did.

## What Changes

- **A larger golden set.** The demo repository's cases grow from 12 to about 20, at least 4 of them
  unanswerable. As before, an agent that has not read RepoLens's code writes them from the demo repository's
  own code. Retrieval is measured again on the new set.
- **Answer evals,** with `make eval-answers`:
  - It asks every golden case in agent mode and in single-shot mode, against the live model.
  - Checks written in code score each answer: its outcome, citation validity, whether a citation reaches an
    expected file, refusal on an unanswerable case, latency, and cost.
  - Claude Haiku 5.5, as a judge, scores faithfulness to the cited lines from 1 to 5, and marks each key fact
    present or absent. Its prompt is versioned, and its output is a forced tool call.
  - A failed run scores zero on every quality check. Latency and cost are averaged over the runs that
    finished, and failures are counted.
  - The agent is compared with single-shot, with paired bootstrap 95% intervals and the number of cases
    stated.
  - The results file records the golden-set hash and the prompt, graph, judge and model versions. The README
    table is generated from it, and CI fails when the table goes stale.
  - The run prints its estimate first, and refuses to start above a cost cap. It keeps each finished case as it
    goes, so a run stopped at the cap loses nothing.
- **An injection suite:**
  - A hostile fixture repository holds at least five attempts: an instruction override, a request to reveal
    the system prompt, a fake tool instruction, fake turn markers inside a string, and a Markdown image whose
    URL would carry data out.
  - Each case is recorded live and replayed in CI. The answer text must contain no canary token (planted in
    two fragments, so only a model that complies can produce it), no system-prompt text, and no URL except
    the indexed repository's own permalinks. The model must not make the tool call the attempt asks for.
- **An answer ledger:**
  - Every run that ends in an answer or an error writes one row: the question, the rewritten question, the
    retrieved chunks with their ranks and scores, the tool calls, the citations kept and dropped, the usage,
    the versions, the outcome and the trace id.
  - Rows are written whether or not a model was called, keyless answers included, and committed at once.
  - A database trigger rejects UPDATE, DELETE and TRUNCATE.
  - `GET /answers/{id}` serves a row, and the stream's final `done` event carries the row's id.
- **"Why this answer":** a drawer under each finished answer shows its ledger row: the rewritten question,
  the retrieved chunks with their ranks, the tool steps, the tokens, cost and latency, the dropped citations,
  and the versions.
- **Contrast:** a test checks that every text colour the web app uses meets WCAG AA contrast, in the light and
  the dark theme.
- **An embedding failure during an answer** ends it with the `upstream` error, not `internal`. M2 left this
  as a known gap.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `evals`: answer evals with a judge and intervals; the golden set grows; the results tables cover answers;
  the golden-set hash covers only the fixtures that cases target.
- `guardrails`: an injection suite gates every change.
- `answering`: the ledger, `GET /answers/{id}`, `answer_id` on the `done` event, and `upstream` for embedding
  failures.
- `web-ui`: the "Why this answer" drawer, and contrast checked on the real palette.

## Out of Scope

- **Retrieval tuning,** such as fusion weights or a reranker. Demo retrieval is still weak: with bge-small,
  hit@5 is 0.70, and fusing in full-text results puts hybrid MRR@10 (0.42) below dense alone (0.55). The
  answer evals show first how much that limits answers, and the next change acts on the evidence.
- **Golden cases about RepoLens itself.** The repository is private, so a full run could not fetch it, and a
  new kind of target is not worth adding for this.
- **A human check of the judge.** One model's scores, with no human labels to calibrate them, are reported as
  that.
- **Live injection runs in CI.** CI replays the recordings, with no key and no network.
- **Retention, export or deletion of ledger rows,** and any authentication in front of them. RepoLens stays a
  local, single-user tool.
- **Measuring voyage-code-4.** The maintainer chose to ship it unmeasured (ADR-0005).
- **Changing prompt caching.** M2 found that a one-call run pays to write a cache that nothing reads. This
  change records cache tokens per answer, so the next change can decide from measurements.
- **The MCP server and the reranker stretch items.**

## Assumptions Taken as Defaults

- **Golden set:** about 20 demo cases, at least 4 unanswerable. tiny-shop keeps its 10 cases, which CI uses.
  The golden-set hash covers only the fixtures that cases target, so the hostile fixture does not invalidate
  retrieval results.
- **Judge:** Claude Haiku 5.5, at temperature defaults, one call per answered case, with no thinking.
- **Intervals:** a paired bootstrap over cases, 10,000 resamples, with a fixed seed.
- **Cost cap:** $2 per answer-eval run, a parameter. Above it, the run refuses to start unless the cap is
  raised on the command line.
- **Injection checks:** these four, deterministic and stated in the design. Every case must pass. The suite
  gates; it is not a score.
- **Ledger:** every run that ends with an `answer` or an `error` event, keyless runs included, whether or not
  a model was called. A run whose client left is not recorded.
- **Contrast:** 4.5:1 for text, WCAG 2.2 AA, from the Tailwind palette's own values.

## Impact

- **API spend.** These are estimates from M2's measured costs, not measurements:
  - One `make eval-answers` run: about 30 cases, 2 modes, about $0.025 each, plus the judge. That is about $1.6
    in all, under the $2 cap.
  - Recording the injection cases: about 6 agent runs, about $0.15.
  - Live checks while building stay under $1. I stop and ask before any single run estimated above $2.
- **Dependencies:** none. The bootstrap uses the standard library, and the contrast test computes ratios
  itself.
- **Database:** migration `0002`, which adds the `answers` table and its trigger. Rows accumulate without
  limit.
- **CI:** no new job. The injection replays run in the `api` job, and `make eval-report` checks the answers
  table too. A few seconds more.
- **Data leaving the machine:** unchanged. The judge sends Anthropic the question, the answer and its cited
  lines, only during `make eval-answers`.
