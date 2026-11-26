# evals Specification

## Purpose
Keeps the data that RepoLens is measured against trustworthy: the golden questions, the facts their answers
must contain, and the fixture repositories they are asked about.

## Requirements

### Requirement: Golden set is validated on every run

The eval smoke command SHALL load `evals/golden.yaml`. It SHALL exit non-zero, with a message naming the
offending case, when two cases share an id, a required field is missing, an answerable case lists no expected
files, or an expected file is missing from its fixture.

#### Scenario: Committed set is valid

- **WHEN** `python -m repolens.evals smoke` runs against the committed golden set
- **THEN** it exits 0 and prints the number of cases checked
- **AND** the test `api/tests/evals/test_golden.py::test_committed_golden_set_is_valid` proves it

#### Scenario: Duplicate case ids (negative)

- **GIVEN** a golden file in which two cases share the id `auth-where`
- **WHEN** it is loaded
- **THEN** loading fails with an error naming `auth-where`
- **AND** the test `api/tests/evals/test_golden.py::test_duplicate_ids_rejected` proves it

#### Scenario: Expected file missing from the fixture (negative)

- **GIVEN** a case whose expected file does not exist in its target fixture
- **WHEN** it is loaded
- **THEN** loading fails with an error naming the case and the missing path
- **AND** the test `api/tests/evals/test_golden.py::test_missing_expected_file_rejected` proves it

#### Scenario: Unanswerable case

- **GIVEN** a case marked `answerable: false` with no expected files
- **WHEN** it is loaded
- **THEN** it is accepted
- **AND** the test `api/tests/evals/test_golden.py::test_unanswerable_case_needs_no_files` proves it

### Requirement: Golden-set targets are fixtures or pinned commits

A case SHALL target either a fixture under `evals/fixtures/` or a GitHub repository pinned to a full
40-character commit SHA, `github:<owner>/<repo>@<sha>`. The smoke SHALL reject an unknown fixture and an
unpinned GitHub target. It SHALL check only the form of a GitHub target; full runs check its files at the
pinned commit.

#### Scenario: Unknown target fixture (negative)

- **GIVEN** a case whose target names no fixture under `evals/fixtures/` and is not a GitHub target
- **WHEN** it is loaded
- **THEN** loading fails with an error naming the case and the target
- **AND** the test `api/tests/evals/test_golden.py::test_unknown_target_rejected` proves it

#### Scenario: Pinned GitHub target accepted

- **GIVEN** a case targeting `github:fastapi/full-stack-fastapi-template@<40-character sha>`
- **WHEN** the smoke loads it
- **THEN** it is accepted without any network call, and its files are left for the full run to check
- **AND** the test `api/tests/evals/test_golden.py::test_pinned_github_target_accepted` proves it

#### Scenario: Unpinned GitHub target rejected (negative)

- **GIVEN** a case targeting `github:owner/repo` without `@<sha>`, or with a short or branch-name ref
- **WHEN** it is loaded
- **THEN** loading fails, naming the case, because results must not drift with the default branch
- **AND** the test `api/tests/evals/test_golden.py::test_unpinned_github_target_rejected` proves it

### Requirement: A retrieval golden set over a real repository

`evals/golden.yaml` SHALL hold about 12 retrieval cases over the demo repository, pinned to one commit. They
SHALL be written from that repository's own code by an agent that has not read RepoLens's retrieval code.
Before measuring, a full run SHALL confirm that every expected file exists at the pinned commit.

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

### Requirement: Retrieval runs write results

`make eval-retrieval` SHALL compute hit@5 and MRR@10 for every answerable case, per retrieval mode and per
embedder: local models always, voyage-code-4 when `VOYAGE_API_KEY` is set. It SHALL write them to
`evals/results/retrieval.json` with the golden-set hash, the embedder ids, the chunker version and the commit
SHAs.

The definitions: hit@5 holds when an expected file appears among the top 5 chunks; MRR@10 is the reciprocal
rank of the first chunk from an expected file within the top 10.

#### Scenario: Metrics on a hand-computed example

- **GIVEN** ranked results where an expected file first appears at rank 3
- **WHEN** the metrics are computed
- **THEN** hit@5 is 1 and MRR@10 is 1/3
- **AND** `api/tests/evals/test_metrics.py::test_hit_and_mrr_on_known_ranks` proves it

#### Scenario: Expected file outside the top 10 (negative)

- **GIVEN** ranked results where no expected file appears in the top 10
- **WHEN** the metrics are computed
- **THEN** hit@5 is 0 and MRR@10 is 0, and the case still counts in the denominator
- **AND** `api/tests/evals/test_metrics.py::test_missed_case_scores_zero` proves it

#### Scenario: No Voyage key (negative)

- **GIVEN** `VOYAGE_API_KEY` is unset
- **WHEN** a full run starts
- **THEN** it measures the local models, says that voyage-code-4 was skipped for lack of a key, and writes no
  voyage-code-4 rows
- **AND** `api/tests/evals/test_full_run.py::test_hosted_embedder_skipped_without_key` proves it

### Requirement: A failing hosted embedder costs no local results

A hosted embedder that fails during a full run SHALL be reported and left out, and the local models' results
SHALL be kept. A run that measures no model SHALL fail and write nothing.

#### Scenario: A hosted embedder fails (negative)

- **GIVEN** `VOYAGE_API_KEY` is set, and Voyage refuses every request, as it does past an account's rate limit,
  or the model's tokenizer cannot be loaded
- **WHEN** a full run measures a local model and voyage-code-4
- **THEN** it says that voyage-code-4 failed and why, writes no voyage-code-4 rows, and writes the local model's
  results
- **AND** `api/tests/evals/test_full_run.py::test_hosted_embedder_failure_keeps_local_results` proves it

#### Scenario: A run that measures nothing (negative)

- **GIVEN** a full run asked for voyage-code-4 alone, and `VOYAGE_API_KEY` is unset
- **WHEN** it skips that model
- **THEN** it fails, saying that no model was measured, and writes no results file, so the committed one stays
- **AND** `api/tests/evals/test_full_run.py::test_run_that_measures_nothing_writes_nothing` proves it

### Requirement: The results table is generated, never typed

`python -m repolens.evals report` SHALL regenerate `evals/results/retrieval.md` from the results JSON. With
`--check`, as run in CI, it SHALL fail when the Markdown no longer matches the JSON.

#### Scenario: Table generated from results

- **WHEN** the report runs on a sample results file
- **THEN** the Markdown table shows hit@5 and MRR@10 per mode and embedder, with the case count and the
  golden-set hash
- **AND** `api/tests/evals/test_report.py::test_table_rendered_from_results` proves it

#### Scenario: Hand-edited table caught (negative)

- **GIVEN** a Markdown table that differs from what the JSON produces
- **WHEN** `report --check` runs
- **THEN** it exits non-zero, naming the file
- **AND** `api/tests/evals/test_report.py::test_stale_table_fails_check` proves it

### Requirement: The CI smoke gates keyless retrieval

The eval smoke SHALL do the following, with no API key:
- ingest the fixture targets with the local embedder;
- compute hit@5 and MRR@10 for each mode;
- fail when any value falls below its threshold in `evals/thresholds.yaml`.

Thresholds SHALL be set just under the values measured when they were last set. They SHALL record the
golden-set hash: a SHA-256 over `golden.yaml` and the fixture files. A changed golden set or fixture SHALL fail
the smoke until the thresholds are re-measured.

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
