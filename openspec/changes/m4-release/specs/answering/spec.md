# Spec Delta: answering

## MODIFIED Requirements

### Requirement: An answer with no valid citation says why

An answer left with no valid citation after a normal end SHALL become exactly "Not found in this codebase.", with
the outcome `not_found`. An answer that opens with that sentence SHALL be `not_found`, keeping its citations. The
prompt SHALL ask for the sentence whenever the code does not do what the question asks.
After a budget or `max_tokens` stop, the outcome SHALL be `incomplete`, and the text SHALL say which limit stopped
the run.

#### Scenario: The model says the code does not answer

- **GIVEN** a scripted model that answers "Not found in this codebase."
- **WHEN** a question is asked
- **THEN** the outcome is `not_found`, and no repair call is made
- **AND** `api/tests/answering/test_agent.py::test_not_found_needs_no_repair` proves it

#### Scenario: Claims with no citation (negative)

- **GIVEN** a scripted model that answers in prose with no citation, in its first answer and in its repair
- **WHEN** a question is asked
- **THEN** the text becomes "Not found in this codebase.", and the outcome is `not_found`
- **AND** `api/tests/answering/test_agent.py::test_uncited_answer_becomes_not_found` proves it

#### Scenario: Not found, with evidence of the absence

- **GIVEN** a scripted model that answers "Not found in this codebase." and then cites the lines that show why
- **WHEN** a question is asked
- **THEN** the outcome is `not_found`, the text keeps the sentence, and the citations are kept
- **AND** `api/tests/answering/test_agent.py::test_not_found_with_evidence_keeps_it` proves it

#### Scenario: A repair cut off by the hard stop (negative)

- **GIVEN** an answer with no citation, and a repair that the hard stop cuts off before any text arrives
- **WHEN** the run ends
- **THEN** the stop reason is `time_budget` and the outcome is `incomplete`
- **AND** `api/tests/answering/test_agent.py::test_hard_stop_during_repair_is_incomplete` proves it

#### Scenario: A budget stop with nothing cited (negative)

- **GIVEN** a run stopped at its time budget before any valid citation
- **WHEN** the answer is built
- **THEN** the outcome is `incomplete`, the text names the time budget, and it does not say the code lacks an
  answer
- **AND** `api/tests/answering/test_agent.py::test_budget_stop_is_incomplete_not_not_found` proves it

#### Scenario: The prompt covers an absent feature

- **WHEN** the answer prompt is read
- **THEN** its not-found rule quotes `NOT_FOUND` exactly, covers code that does not do what the question asks,
  and asks for any evidence after the sentence
- **AND** `api/tests/answering/test_prompts.py::test_not_found_rule_covers_absent_features` proves it

#### Scenario: A recorded unanswerable question (negative)

- **GIVEN** the live recording of a question the code does not answer
- **WHEN** it is replayed
- **THEN** the outcome is `not_found`
- **AND** `api/tests/answering/test_recordings.py::test_recordings_replay` proves it, for the `unanswerable` run

