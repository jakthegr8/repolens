# Spec Delta: ingest

## ADDED Requirements

### Requirement: An index suggests questions from its own files

An ingest SHALL choose up to four questions for the index it builds, from rules over the indexed paths, without
calling a model, and the ingest report SHALL return them with the index. The first question SHALL be an overview,
and the others SHALL follow the rules' order, each chosen only when a path matches its rule as a whole segment.

#### Scenario: Questions that fit the code

- **WHEN** the paths include authentication code, API routes and data models
- **THEN** the questions are the overview, then authentication, API endpoints and data, and no more than four
- **AND** `api/tests/ingest/test_suggestions.py::test_questions_follow_the_paths` proves it

#### Scenario: A word inside a name is not a match (negative)

- **GIVEN** paths such as `author.py` and `apiary/hive.py`
- **WHEN** the rules read them
- **THEN** only the overview question is chosen
- **AND** `api/tests/ingest/test_suggestions.py::test_a_word_inside_a_name_does_not_match` proves it

#### Scenario: The report returns them

- **WHEN** an ingest of the tiny-shop fixture finishes
- **THEN** the ingest report's index lists its suggestions, the overview first
- **AND** `api/tests/ingest/test_pipeline.py::test_report_lists_the_suggestions` proves it
