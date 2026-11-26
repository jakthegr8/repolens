# Spec Delta: evals

## MODIFIED Requirements

### Requirement: Retrieval runs write results

`make eval-retrieval` SHALL compute hit@5 and MRR@10 for every answerable case, per retrieval mode and per
embedder: local models always, voyage-code-4 when `VOYAGE_API_KEY` is set. A hosted embedder that fails SHALL
be reported and left out, and the local models' results kept; a run that measures no model SHALL fail and
write nothing. It SHALL write them to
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
