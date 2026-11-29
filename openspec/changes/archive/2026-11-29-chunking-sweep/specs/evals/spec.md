# Spec Delta: evals

## ADDED Requirements

### Requirement: The chunking eval compares chunk budgets and methods

`python -m repolens.evals chunking` SHALL ingest every target once per chunking variant with one embedding
model, score every answerable case in each search mode, and write each variant's hit@5, MRR@10, chunk count and
ingest time to `chunking.json`. The report SHALL render `chunking.md` from it, and `--check` SHALL fail when that
table is stale or was measured against another golden set.

#### Scenario: A run writes every variant

- **GIVEN** two variants and one fixture target
- **WHEN** the chunking eval runs
- **THEN** the results hold one row per variant and mode, each with its chunk count
- **AND** `api/tests/evals/test_chunking_run.py::test_chunking_run_writes_every_variant` proves it

#### Scenario: An unknown variant (negative)

- **WHEN** a variant is not `syntax` or `lines` followed by a whole budget, such as `words:1500` or `syntax:big`
- **THEN** the eval stops before it ingests anything, naming the variant
- **AND** `api/tests/evals/test_chunking_run.py::test_unknown_variant_refused` proves it

#### Scenario: The table is generated

- **WHEN** the report runs on chunking results
- **THEN** `chunking.md` gives each target's variants with their chunk counts and scores per mode
- **AND** `api/tests/evals/test_report.py::test_chunking_table_rendered` proves it

#### Scenario: A stale table (negative)

- **GIVEN** a `chunking.md` that no longer matches its results
- **WHEN** the report runs with `--check`
- **THEN** it exits non-zero, naming the table
- **AND** `api/tests/evals/test_report.py::test_stale_chunking_table_fails` proves it
