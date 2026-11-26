# Spec Delta: evals

## ADDED Requirements

### Requirement: Answer evals score both modes

`make eval-answers` SHALL ask every golden case in agent and single-shot mode against the live model, and score
each answer in code: outcome, citation validity, expected-file hit, refusal, latency and cost. A failed run
SHALL score zero on every quality check, with latency and cost averaged over finished runs. The run SHALL
print its estimate, refuse to start above its cost cap, and stop at the cap keeping finished cases.

#### Scenario: Checks on scripted answers

- **GIVEN** scripted answers for an answerable case and an unanswerable case
- **WHEN** they are scored
- **THEN** answered, citation validity, expected-file hit and refusal match values computed by hand
- **AND** `api/tests/evals/test_answer_checks.py::test_checks_on_scripted_answers` proves it

#### Scenario: A run that ends in an error (negative)

- **GIVEN** a scripted run that ends with an `error` event
- **WHEN** it is scored
- **THEN** every quality check is zero and its key facts count as absent, it is not judged, and its latency
  and cost are left out of the means and counted as a failure
- **AND** `api/tests/evals/test_answer_checks.py::test_failed_run_scores_zero` proves it

#### Scenario: An estimate over the cap (negative)

- **GIVEN** a golden set whose estimate passes the cap
- **WHEN** the run starts
- **THEN** it prints the estimate, makes no model call and exits non-zero
- **AND** `api/tests/evals/test_answer_run.py::test_run_refuses_above_cap` proves it

#### Scenario: Spend passes the cap mid-run (negative)

- **GIVEN** scripted answers whose reported costs pass the cap after the second question
- **WHEN** the run goes on
- **THEN** it stops before the third question and exits non-zero, `answers.partial.json` holds the two finished
  cases, and `answers.json` is untouched
- **AND** `api/tests/evals/test_answer_run.py::test_run_stops_at_cap` proves it

#### Scenario: An answer with no cost (negative)

- **GIVEN** a scripted answer whose `usage` reports a null cost
- **WHEN** the run reaches it
- **THEN** it stops and exits non-zero, saying the cap cannot be enforced
- **AND** `api/tests/evals/test_answer_run.py::test_run_stops_on_unknown_cost` proves it

### Requirement: A judge scores faithfulness and key facts

Claude Haiku 5.5 SHALL judge each answered case through a forced tool call: faithfulness to the cited lines from
1 to 5, and each key fact present or absent. It SHALL see the question, the key facts, the answer and the cited
lines, fenced as data, under a prompt with its own version. A judgment that is not a valid tool call, or fails
the schema, SHALL be missing: left out of the means, and counted.

#### Scenario: A judgment is parsed

- **GIVEN** a scripted `record_judgment` call with faithfulness 4 and two facts, one present
- **WHEN** it is parsed
- **THEN** the case gets faithfulness 4 and fact coverage 0.5
- **AND** `api/tests/evals/test_judge.py::test_judgment_parsed` proves it

#### Scenario: What the judge is shown

- **WHEN** a judge request is built for an answer with two citations
- **THEN** it forces the `record_judgment` tool, and carries both cited ranges and the key facts inside fenced
  blocks
- **AND** `api/tests/evals/test_judge.py::test_judge_request_shape` proves it

#### Scenario: An unusable judgment (negative)

- **GIVEN** a judge reply that is text instead of a tool call, or one with faithfulness 7
- **WHEN** it is parsed
- **THEN** the judgment is missing: the case is left out of faithfulness and fact coverage, and the mode's
  missing count goes up by one
- **AND** `api/tests/evals/test_judge.py::test_unusable_judgment_is_missing` proves it

#### Scenario: The judge leaves the answer prompts' version alone

- **WHEN** the judge prompt changes
- **THEN** the judge's version changes, and the answer prompts' version does not
- **AND** `api/tests/evals/test_judge.py::test_judge_version_is_separate` proves it

### Requirement: The modes are compared with intervals

The answer results SHALL give each mode's mean for every check and judge score, and the mean per-case
difference, agent minus single-shot, with a 95% interval from a paired bootstrap of 10,000 resamples with seed
0, and the number of cases.

#### Scenario: A constant difference

- **GIVEN** per-case scores where agent beats single-shot by exactly 1 on every case
- **WHEN** the modes are compared
- **THEN** the mean difference is 1 and the interval is 1 to 1
- **AND** `api/tests/evals/test_answer_stats.py::test_constant_difference` proves it

#### Scenario: The same seed, the same interval

- **WHEN** the comparison runs twice on the same scores
- **THEN** both intervals are identical
- **AND** `api/tests/evals/test_answer_stats.py::test_bootstrap_is_seeded` proves it

#### Scenario: No paired cases (negative)

- **GIVEN** scores for one mode only
- **WHEN** the modes are compared
- **THEN** no difference or interval is given, and the number of pairs is 0
- **AND** `api/tests/evals/test_answer_stats.py::test_no_pairs_no_interval` proves it

### Requirement: Answer results are written with their versions

A complete `make eval-answers` run SHALL write `evals/results/answers.json` with the golden-set hash, the prompt,
graph and judge versions, the model ids, the date, one row per case and mode with every check, and the
aggregates.

#### Scenario: A scripted run's results

- **WHEN** a run over two scripted cases finishes
- **THEN** the file holds the versions, both cases in both modes, and the aggregates
- **AND** `api/tests/evals/test_answer_run.py::test_results_written` proves it

#### Scenario: A run with no key (negative)

- **GIVEN** `ANTHROPIC_API_KEY` is unset
- **WHEN** `make eval-answers` starts
- **THEN** it exits non-zero, naming the variable, before fetching anything
- **AND** `api/tests/evals/test_answer_run.py::test_run_needs_key` proves it

## MODIFIED Requirements

### Requirement: A retrieval golden set over a real repository

`evals/golden.yaml` SHALL hold at least 18 cases over the demo repository, at least 4 of them unanswerable,
pinned to one commit. They SHALL be written from that repository's own code by an agent that has not read
RepoLens's code. Before measuring, a full run SHALL confirm that every expected file exists at the pinned
commit.

#### Scenario: Demo cases checked at the pinned commit

- **WHEN** `make eval-retrieval` clones the demo repository at the pinned SHA
- **THEN** it confirms every expected file of every demo case exists, before any measurement
- **AND** the run's output proves it, and the PR that adds the cases lists them for review

#### Scenario: A demo expected file disappears (negative)

- **GIVEN** a demo case naming a file that does not exist at the pinned commit
- **WHEN** a full run starts
- **THEN** it stops before measuring, naming the case and the path
- **AND** `api/tests/evals/test_full_run.py::test_missing_file_at_pinned_commit_stops_run` proves it, with a
  local bare repository and no network

#### Scenario: The demo set's size (negative)

- **GIVEN** the committed golden set
- **WHEN** its demo cases are counted
- **THEN** there are at least 18, and at least 4 are unanswerable; fewer fails the test
- **AND** `api/tests/evals/test_golden.py::test_demo_set_size` proves it

### Requirement: The results table is generated, never typed

`python -m repolens.evals report` SHALL regenerate `evals/results/retrieval.md` and `evals/results/answers.md`
from their results files. With `--check`, as run in CI, it SHALL fail when either table no longer matches its
results, or when a results file's golden-set hash is not the current one. When neither `answers.json` nor
`answers.md` exists, it SHALL pass and say so; when only one exists, it SHALL fail.

#### Scenario: Table generated from results

- **WHEN** the report runs on a sample results file
- **THEN** the Markdown table shows hit@5 and MRR@10 per mode and embedder, with the case count and the
  golden-set hash
- **AND** `api/tests/evals/test_report.py::test_table_rendered_from_results` proves it

#### Scenario: Answers table generated from results

- **WHEN** the report runs on a sample answers file
- **THEN** the table shows each check's mean per mode, the differences with their intervals, and n
- **AND** `api/tests/evals/test_report.py::test_answers_table_rendered` proves it

#### Scenario: Hand-edited table caught (negative)

- **GIVEN** a Markdown table that differs from what the JSON produces
- **WHEN** `report --check` runs
- **THEN** it exits non-zero, naming the file
- **AND** `api/tests/evals/test_report.py::test_stale_table_fails_check` proves it

#### Scenario: Results from another golden set (negative)

- **GIVEN** a results file whose golden-set hash differs from the current golden set's
- **WHEN** `report --check` runs
- **THEN** it exits non-zero, naming the file and both hashes
- **AND** `api/tests/evals/test_report.py::test_results_from_another_golden_set_rejected` proves it

#### Scenario: No answer results yet

- **GIVEN** neither `answers.json` nor `answers.md` exists
- **WHEN** `report --check` runs
- **THEN** it checks the retrieval table, says there are no answer results yet, and exits 0
- **AND** `api/tests/evals/test_report.py::test_no_answer_results_yet` proves it

#### Scenario: One answers file without the other (negative)

- **GIVEN** `answers.md` exists without `answers.json`
- **WHEN** `report --check` runs
- **THEN** it exits non-zero, naming the missing file
- **AND** `api/tests/evals/test_report.py::test_answers_table_without_results_fails` proves it

### Requirement: The CI smoke gates keyless retrieval

The eval smoke SHALL do the following, with no API key:
- ingest the fixture targets with the local embedder;
- compute hit@5 and MRR@10 for each mode;
- fail when any value falls below its threshold in `evals/thresholds.yaml`.

Thresholds SHALL be set just under the values measured when they were last set. They SHALL record the
golden-set hash: a SHA-256 over `golden.yaml` and the fixtures its cases target. A changed golden set or
targeted fixture SHALL fail the smoke until the thresholds are re-measured.

#### Scenario: Retrieval meets the thresholds

- **WHEN** `python -m repolens.evals smoke` runs against the test database
- **THEN** it prints hit@5 and MRR@10 per mode, and exits 0
- **AND** `api/tests/evals/test_smoke_retrieval.py::test_smoke_reports_metrics_per_mode` proves it

#### Scenario: Retrieval regresses (negative)

- **GIVEN** a threshold above the measured value
- **WHEN** the smoke runs
- **THEN** it exits non-zero, naming the metric, the mode, the measured value and the threshold
- **AND** `api/tests/evals/test_smoke_retrieval.py::test_smoke_fails_below_threshold` proves it

#### Scenario: Golden set changed without re-measuring (negative)

- **GIVEN** thresholds recorded against an older golden-set hash
- **WHEN** the smoke runs
- **THEN** it exits non-zero, saying the golden set or fixtures changed and the thresholds must be re-measured
- **AND** `api/tests/evals/test_smoke_retrieval.py::test_stale_thresholds_fail` proves it

#### Scenario: A fixture that no case targets

- **GIVEN** a fixture folder that no golden case targets
- **WHEN** a file in it changes
- **THEN** the golden-set hash is unchanged
- **AND** `api/tests/evals/test_golden.py::test_golden_hash_ignores_untargeted_fixtures` proves it
