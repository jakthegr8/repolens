# Spec Delta: evals

## MODIFIED Requirements

### Requirement: The chunking eval compares chunk budgets and methods

`python -m repolens.evals chunking` SHALL ingest every target once per chunking variant with each local
embedding model it is given, every local model unless told otherwise, score every answerable case in each
search mode, and write each run's model, variant, hit@5, MRR@10, chunk count and ingest time to
`chunking.json`, with each model's revision. It SHALL refuse a hosted model. The report SHALL render
`chunking.md` from it, with one table per target and model, and `--check` SHALL fail when that table is stale
or was measured against another golden set.

#### Scenario: A run writes every variant

- **GIVEN** two models with different input limits, two variants and one fixture target
- **WHEN** the chunking eval runs
- **THEN** the results hold one row per model, variant and mode, each with its chunk count, and each model's
  revision
- **AND** the model with the smaller input cuts more chunks
- **AND** `api/tests/evals/test_chunking_run.py::test_chunking_run_writes_every_model_and_variant` proves it

#### Scenario: Every local model by default

- **WHEN** the chunking command names no model
- **THEN** it measures every local model: bge-small, nomic and jina
- **AND** `api/tests/evals/test_chunking_run.py::test_chunking_measures_every_local_model_by_default` proves it

#### Scenario: A hosted model (negative)

- **WHEN** the chunking command names voyage-code-4
- **THEN** it exits before it loads a model, so no chunk is sent to Voyage
- **AND** `api/tests/evals/test_chunking_run.py::test_chunking_refuses_a_hosted_model` proves it

#### Scenario: An unknown variant (negative)

- **WHEN** a variant is not `syntax` or `lines` followed by a whole budget, such as `words:1500` or `syntax:big`
- **THEN** the eval stops before it ingests anything, naming the variant
- **AND** `api/tests/evals/test_chunking_run.py::test_unknown_variant_refused` proves it

#### Scenario: The table is generated

- **WHEN** the report runs on chunking results for two models
- **THEN** `chunking.md` gives, under each target, one table per model, naming its revision, with each variant's
  chunk count and scores per mode
- **AND** `api/tests/evals/test_report.py::test_chunking_table_rendered` proves it

#### Scenario: A stale table (negative)

- **GIVEN** a `chunking.md` that no longer matches its results
- **WHEN** the report runs with `--check`
- **THEN** it exits non-zero, naming the table
- **AND** `api/tests/evals/test_report.py::test_stale_chunking_table_fails` proves it
