# Spec Delta: evals

## ADDED Requirements

### Requirement: Eval smoke gates keyless retrieval

The eval smoke SHALL do four things, with no API key:
- ingest each fixture the golden set targets, using the local embedder;
- compute hit@5 for each answerable case and retrieval mode, where hit@5 means an expected file appears in
  the top 5 chunks;
- print the result for each mode;
- fail when a mode falls below its threshold in `evals/thresholds.yaml`.

Thresholds SHALL be set just under the values measured when this change landed.

#### Scenario: Retrieval meets the thresholds

- **WHEN** `python -m repolens.evals smoke` runs against the test database
- **THEN** it prints hit@5 per mode, and exits 0 when every mode meets its threshold
- **AND** `api/tests/evals/test_smoke_retrieval.py::test_smoke_reports_hit_at_5` proves it

#### Scenario: Retrieval regresses (negative)

- **GIVEN** a threshold above the measured value
- **WHEN** the smoke runs
- **THEN** it exits non-zero, naming the mode, the measured value and the threshold
- **AND** `api/tests/evals/test_smoke_retrieval.py::test_smoke_fails_below_threshold` proves it
