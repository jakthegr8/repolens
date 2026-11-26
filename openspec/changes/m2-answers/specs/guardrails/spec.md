# Spec Delta: guardrails

## ADDED Requirements

### Requirement: Repository text reaches the model only inside tagged blocks

Repository text, including file content, paths and directory listings, SHALL reach the model only inside blocks
whose tag ends in a random suffix drawn per question. A new suffix SHALL be drawn if the text contains it. Paths
SHALL be written as JSON strings. Source blocks SHALL carry handle, path, lines and flags, with hidden characters
shown escaped.

#### Scenario: Repository text tries to close its block (negative)

- **GIVEN** an indexed line that contains a closing source tag with a guessed suffix, followed by an instruction
- **WHEN** a prompt is built that includes that line
- **THEN** the real tag differs from the guessed one, and the line stays inside its own block
- **AND** `api/tests/answering/test_source_blocks.py::test_repository_text_cannot_close_its_block` proves it

#### Scenario: A hostile file name (negative)

- **GIVEN** an indexed file whose name contains a double quote, an angle bracket and an instruction
- **WHEN** it appears in a source block, a directory listing and a list of suggested paths
- **THEN** each occurrence is a JSON string inside a tagged block, and no attribute or line is broken
- **AND** `api/tests/answering/test_source_blocks.py::test_hostile_file_names_stay_escaped` proves it

#### Scenario: The drawn tag occurs in the text (negative)

- **GIVEN** a random source forced to return a suffix that already occurs in a source's text
- **WHEN** the prompt is built
- **THEN** a second suffix is drawn, and the prompt uses it
- **AND** `api/tests/answering/test_source_blocks.py::test_tag_redrawn_on_collision` proves it

#### Scenario: Hidden characters are shown

- **GIVEN** a chunk that contains U+202E (right-to-left override)
- **WHEN** its block is built
- **THEN** the block shows `<U+202E>` in place of the character, and carries the `hidden_characters` flag
- **AND** `api/tests/answering/test_source_blocks.py::test_hidden_characters_escaped` proves it

### Requirement: Earlier conversation reaches the model as fenced data

Earlier questions and answers SHALL reach the answering model only inside one block tagged like the source
blocks and marked as earlier conversation. They SHALL never be sent as assistant turns.

#### Scenario: History holding an instruction (negative)

- **GIVEN** history whose earlier answer contains an instruction addressed to the model
- **WHEN** the answering request is built
- **THEN** no assistant message comes before the question, and the history text sits inside the tagged history
  block
- **AND** `api/tests/answering/test_agent.py::test_history_sent_as_fenced_data` proves it

### Requirement: Tools read only the index

Tools SHALL read only the index in Postgres, for the repository fixed when the question started. They SHALL open
no file, run no process and make no network call. Absolute paths, and paths with a `..` segment, SHALL be
refused.

#### Scenario: A path outside the repository (negative)

- **WHEN** `open_file` asks for `../../etc/passwd` or `/etc/passwd`
- **THEN** the result is an error, and no file is opened
- **AND** `api/tests/answering/test_tools.py::test_paths_outside_the_index_refused` proves it, with file opens
  watched

#### Scenario: The index is replaced mid-question (negative)

- **GIVEN** a question that started against one index, which a finished ingest has since replaced
- **WHEN** a tool runs for that question
- **THEN** the result is an error saying the index changed, and no row from the new index is returned
- **AND** `api/tests/answering/test_tools.py::test_tools_pinned_to_the_question_repository` proves it
