# Spec Delta: local-stack

## ADDED Requirements

### Requirement: The local model's runtime sends no telemetry

RepoLens SHALL set `ORT_DISABLE_TELEMETRY=1` before ONNX Runtime loads, unless that variable is already set. ONNX
Runtime 1.32, which runs the local embedding model, otherwise starts Microsoft's usage-telemetry uploader.

#### Scenario: The local model loads with telemetry off

- **GIVEN** a fresh home folder, and no `ORT_DISABLE_TELEMETRY` in the environment
- **WHEN** a process loads the default local model through RepoLens and embeds a query
- **THEN** ONNX Runtime creates no telemetry state under the home folder
- **AND** `api/tests/test_embeddings.py::test_onnx_runtime_telemetry_stays_off` proves it

#### Scenario: An explicit setting is kept (negative)

- **GIVEN** `ORT_DISABLE_TELEMETRY` already set to `0`
- **WHEN** RepoLens is imported
- **THEN** the variable is still `0`
- **AND** `api/tests/test_embeddings.py::test_explicit_telemetry_setting_is_kept` proves it
