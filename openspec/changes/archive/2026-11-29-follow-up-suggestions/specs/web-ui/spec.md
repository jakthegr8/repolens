# Spec Delta: web-ui

## MODIFIED Requirements

### Requirement: The composer offers the index's suggested questions

While no answer runs, the composer SHALL show suggested questions as buttons: in an empty conversation, the served
index's; after an answer, that answer's suggestions, or, when it has none, the index's suggestions that no turn
has asked. A click SHALL ask that question. The question box's placeholder SHALL fit any index.

#### Scenario: Suggestions until the first question

- **GIVEN** a served index with suggestions
- **WHEN** the chat shows an empty conversation, then the reader asks a question whose answer suggests questions
- **THEN** each of the index's suggestions shows as a button until the first question, and after the answer its
  own suggestions show in their place
- **AND** `web/src/components/Chat.test.tsx` ("offers the index's suggestions until the first question") proves it

#### Scenario: An answer's suggestion asks with the conversation

- **GIVEN** an answer whose stream carried suggestions
- **WHEN** the reader clicks one
- **THEN** the chat asks that question, with the earlier question and answer as its history
- **AND** `web/src/components/Chat.test.tsx` ("asks an answer's suggestion with the conversation so far") proves
  it

#### Scenario: The index's unasked suggestions when an answer has none

- **GIVEN** an answer whose stream carries no suggestions, or only questions already asked
- **WHEN** it ends
- **THEN** the index's suggestions that no turn has asked show, and no question already asked does
- **AND** `web/src/components/Chat.test.tsx` ("offers the index's unasked suggestions after an answer without its
  own" and "offers the index's unasked suggestions when an answer's own were all asked") proves it

#### Scenario: A click asks the question

- **WHEN** the reader clicks a suggestion
- **THEN** the chat asks exactly that question, and a draft typed in the box stays there
- **AND** `web/src/components/Chat.test.tsx` ("asks a suggestion when it is clicked" and "keeps a typed draft when
  a suggestion is asked") proves it

#### Scenario: No suggestions to offer (negative)

- **GIVEN** an index with no suggestions, such as one made before them
- **WHEN** the chat renders, and while an answer runs
- **THEN** it shows no suggested questions
- **AND** `web/src/components/Chat.test.tsx` ("offers no suggestions when there are none" and "offers no
  suggestions while an answer runs") proves it

#### Scenario: Suggestions that break the contract (negative)

- **GIVEN** a `suggestions` event whose questions are not a list of strings
- **WHEN** the chat applies it
- **THEN** the turn keeps no suggestions
- **AND** `web/src/lib/chat.test.ts` ("keeps an answer's suggestions, and none that break the contract") proves it

#### Scenario: A placeholder for any index

- **WHEN** the home page renders
- **THEN** the question box's placeholder is "Ask about this repository"
- **AND** `web/src/app/page.test.tsx` ("shows the API's status, the ingest panel and the chat") proves it
