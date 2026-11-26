# ADR-0006: Agent mode stays the default, on the first answer evals

Status: accepted, 2026-11-26. Measured again on 2026-11-26, after the not-found wording change of `m4-release`.

## Context

RepoLens answers in agent mode by default: Claude Sonnet 5.5 reads the first search's results and can call
three tools over the index. Single-shot mode makes one answering call over the same results, with no tools and at
most one repair, and exists as the baseline.
The answer evals of `m3-quality` compare the two on every golden case (design decisions 2 to 5).

## Measurements: the first run

From `evals/results/answers.json` as committed in
[48cdd63](https://github.com/jakthegr8/repolens/blob/48cdd63e5a47ef1832d822387f1a0cb1abc8d71a/evals/results/answers.json):
golden set `f51dcd1`, prompt `92d895c`, graph `78b3d99`, judge `1690bee`; in any clone,
`git show 48cdd63:evals/results/answers.json`. One run on 2026-11-26, which cost $1.07. Differences are agent minus single-shot, with paired bootstrap 95% intervals.

| Measure | Agent | Single-shot | Difference [95% interval] | Pairs |
|---|---|---|---|---|
| Key facts stated (judge) | 0.90 | 0.67 | +0.23 [+0.08, +0.39] | 24 |
| Cites an expected file | 0.96 | 0.83 | +0.12 [+0.00, +0.25] | 24 |
| Faithfulness, 1 to 5 (judge) | 4.67 | 4.62 | +0.04 [-0.21, +0.29] | 24 |
| Refused when unanswerable | 0.50 | 0.83 | -0.33 [-0.67, +0.00] | 6 |
| Cost per answer ($) | 0.019 | 0.016 | +0.003 [+0.001, +0.004] | 30 |
| Latency (ms) | 5,325 | 5,240 | +85 [-516, +676] | 30 |

Agent mode made a citation repair in 4 of its 30 runs, and single-shot in 10.

## Measurements: after the not-found wording

`m4-release` changed the answer prompt to ask for "Not found in this codebase." whenever the code does not do what
the question asks, even when the model can say what the code does instead. From `evals/results/answers.json`:
golden set `f51dcd1`, prompt `61f6a4f`, graph `78b3d99`, judge `1690bee`. One run on 2026-11-26, which cost
$1.09.

| Measure | Agent | Single-shot | Difference [95% interval] | Pairs |
|---|---|---|---|---|
| Answered, of the answerable | 1.00 | 0.92 | +0.08 [+0.00, +0.21] | 24 |
| Refused when unanswerable | 1.00 | 1.00 | +0.00 [+0.00, +0.00] | 6 |
| Key facts stated (judge) | 0.92 | 0.73 | +0.19 [+0.07, +0.33] | 24 |
| Cites an expected file | 0.96 | 0.83 | +0.12 [+0.00, +0.25] | 24 |
| Faithfulness, 1 to 5 (judge) | 4.68 | 4.73 | -0.05 [-0.27, +0.18] | 22 |
| Cost per answer ($) | 0.019 | 0.017 | +0.003 [+0.001, +0.005] | 30 |
| Latency (ms) | 5,275 | 6,140 | -865 [-3,025, +797] | 30 |

Agent mode made a citation repair in 1 of its 30 runs, and single-shot in 9. Only an answer is judged, so a
refusal of an answerable question scores no key facts, and has no faithfulness score. That is why faithfulness
has 22 pairs.

The change had a bar, set before the run in design decision 1 of `m4-release`:
- agent mode gives the not-found outcome on more than the first run's 3 of 6 unanswerable questions;
- both modes still answer all 24 answerable ones.

Agent mode met both halves, with 6 of 6 and 24 of 24. Single-shot missed the second: it answered 22 of the 24,
where the first run answered all 24. By that bar the change did not work. The maintainer kept it as measured,
without a second attempt.

## Decision

Agent mode stays the default. Its one clear gain, in both runs, is the share of key facts an answer states,
where the interval excludes zero. It costs about $0.003 more per answer, with no difference in latency. After the
wording change, it also gave the not-found outcome on all 6 unanswerable questions, and answered all 24
answerable ones.

## Weak spots

- **The wording change cost single-shot two answers.** On two answerable questions, about the login flow and
  the frontend's route guards, single-shot now opens with "Not found in this codebase." An observation, not a
  committed result: read in the run's local ledger, both answers say that the code that implements the feature
  was not among their sources, then cite the related lines they did see. Single-shot has no tools to search
  further. On the same questions, agent mode answered.
- **Refusals are measured by wording.** In the first run, agent mode gave the not-found outcome on 3 of the 6
  unanswerable questions, and single-shot on 5. Read in that run's local ledger, each miss said the feature was
  absent, without the sentence that sets the outcome. The wording change asks for the sentence, and in the
  second run both modes gave it on all 6. The results file still holds no answer text, so the outcome still
  rests on that sentence.
- **One judge, no human labels.** Claude Haiku 5.5 scored faithfulness and key facts, and no person checked it.
- **Small n:** 24 answerable cases and 6 unanswerable ones. One case moves a share by about 0.04 or 0.17.
- **Caching:** in the first run, agent mode wrote 155,885 cache tokens and read 164,763 back. Single-shot wrote
  130,837 and read 68,934 back. M2 noted that a one-call run writes a cache that nothing reads. The second run is
  alike: 162,034 and 163,862 for agent mode, 132,100 and 66,260 for single-shot.

## Would change if

- More cases, or a second judge, removed the key-facts gain.
- Cost per answer came to matter more than coverage. In the second run, single-shot cost 14% less ($0.0165
  against $0.0192, from the results file).
