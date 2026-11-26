# ADR-0006: Agent mode stays the default, on the first answer evals

Status: accepted, 2026-11-26

## Context

RepoLens answers in agent mode by default: Claude Sonnet 5.5 reads the first search's results and can call
three tools over the index. Single-shot mode makes one call over the same results, and exists as the baseline.
The answer evals of `m3-quality` compare the two on every golden case (design decisions 2 to 5).

## Measurements

From `evals/results/answers.json`: golden set `f51dcd1`, prompt `92d895c`, graph `78b3d99`, judge `1690bee`.
One run on 2026-11-26, which cost $1.07. Differences are agent minus single-shot, with paired bootstrap 95%
intervals.

| Measure | Agent | Single-shot | Difference [95% interval] | Pairs |
|---|---|---|---|---|
| Key facts stated (judge) | 0.90 | 0.67 | +0.23 [+0.08, +0.39] | 24 |
| Cites an expected file | 0.96 | 0.83 | +0.12 [+0.00, +0.25] | 24 |
| Faithfulness, 1 to 5 (judge) | 4.67 | 4.62 | +0.04 [-0.21, +0.29] | 24 |
| Refused when unanswerable | 0.50 | 0.83 | -0.33 [-0.67, +0.00] | 6 |
| Cost per answer ($) | 0.019 | 0.016 | +0.003 [+0.001, +0.004] | 30 |
| Latency (ms) | 5,325 | 5,240 | +85 [-516, +676] | 30 |

## Decision

Agent mode stays the default. Its one clear gain is the share of key facts an answer states, where the interval
excludes zero. It costs about $0.003 more per answer, with no difference in latency.

## Weak spots

- **Refusals are measured by wording.** Agent mode gave the not-found outcome on 3 of the 6 unanswerable
  questions, and single-shot on 5. The ledger shows that the agent's other three answers each opened by saying
  the feature is absent ("It doesn't. The code I can see has no refresh or rotation mechanism"), with citations.
  None of them opened with "Not found in this codebase.", the sentence that sets the outcome. Single-shot's one
  miss, on email confirmation, reads the same way. So the row above measures that phrasing, not whether the
  answer was right. The next change can make the prompt insist on the sentence, which means recording again, or
  can classify absence another way.
- **One judge, no human labels.** Claude Haiku 5.5 scored faithfulness and key facts, and no person checked it.
- **Small n:** 24 answerable cases and 6 unanswerable ones. One case moves a share by about 0.04 or 0.17.
- **Caching:** agent mode wrote 155,885 cache tokens and read 164,763 back. Single-shot wrote 130,837 and read
  68,934 back, mostly the one-call write premium that M2 noted.

## Would change if

- More cases, or a second judge, removed the key-facts gain.
- Cost per answer came to matter more than coverage. Single-shot costs about 13% less ($0.0163 against
  $0.0188, from the results file).
