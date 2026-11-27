# Spec Delta: web-ui

## ADDED Requirements

### Requirement: A conversation belongs to one index

The chat SHALL hold one conversation for the index the ingest panel shows. When the panel shows another index,
by source or revision, or goes between no index and one, the chat SHALL start a new conversation: its earlier
turns leave the page, and the next question SHALL be sent with no history. A question being typed SHALL stay.

#### Scenario: Another repository is indexed

- **GIVEN** an answered question about the index the panel shows
- **WHEN** an ingest of another repository finishes on the same page
- **THEN** the earlier turn is gone, and the next question is sent with an empty history
- **AND** `web/src/components/Workspace.test.tsx` ("starts a new conversation when another repository is
  indexed") proves it

#### Scenario: The same index again (negative)

- **GIVEN** an answered question, asked before or after the panel's first report
- **WHEN** the panel reports the same source and revision, or reports for the first time
- **THEN** the turn stays, and the next question carries it as history
- **AND** `web/src/components/Chat.test.tsx` ("keeps the conversation while the index stays the same") proves it

#### Scenario: An index appears or goes away

- **GIVEN** a turn asked while the panel showed no index, or while it showed one
- **WHEN** the panel then shows its first index, or none
- **THEN** that turn is gone
- **AND** `web/src/components/Chat.test.tsx` ("starts over when an index appears or goes away") proves it

#### Scenario: A question being typed

- **GIVEN** a question typed and not yet asked
- **WHEN** the index changes
- **THEN** the typed text is still in the form
- **AND** `web/src/components/Chat.test.tsx` ("keeps a typed question when the index changes") proves it

#### Scenario: An answer still streaming (negative)

- **GIVEN** an answer that is still streaming
- **WHEN** the index changes
- **THEN** that answer and its later events never show, the form takes no question until that run has ended, and
  the question asked after it is sent with an empty history
- **AND** `web/src/components/Chat.test.tsx` ("drops an answer that was streaming when the index changed") and
  `web/src/lib/chat.test.ts` ("drops a draining run's events until it ends") prove it
