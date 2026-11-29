# Spec Delta: web-ui

## ADDED Requirements

### Requirement: The composer offers the index's suggested questions

While a conversation is empty and no answer runs, the composer SHALL show the served index's suggested questions
as buttons, and a click SHALL ask that question. The question box's placeholder SHALL fit any index.

#### Scenario: Suggestions until the first question

- **GIVEN** a served index with suggestions
- **WHEN** the chat shows an empty conversation
- **THEN** each suggestion shows as a button, and after the first question none shows
- **AND** `web/src/components/Chat.test.tsx` ("offers the index's suggestions until the first question") proves it

#### Scenario: A click asks the question

- **WHEN** the reader clicks a suggestion
- **THEN** the chat asks exactly that question, and a draft typed in the box stays there
- **AND** `web/src/components/Chat.test.tsx` ("asks a suggestion when it is clicked" and "keeps a typed draft when
  a suggestion is asked") proves it

#### Scenario: No suggestions to offer (negative)

- **GIVEN** an index with no suggestions, such as one made before them
- **WHEN** the chat renders
- **THEN** it shows no suggested questions
- **AND** `web/src/components/Chat.test.tsx` ("offers no suggestions when there are none") proves it

#### Scenario: A placeholder for any index

- **WHEN** the home page renders
- **THEN** the question box's placeholder is "Ask about this repository"
- **AND** `web/src/app/page.test.tsx` ("shows the API's status, the ingest panel and the chat") proves it

### Requirement: The header shows this month's spend

When answers are on, the header SHALL show the API's spend this month beside "Claude answers on", with the limit
when one is set, and SHALL show it again after each answer. When the spend cannot be read, the header SHALL show
nothing for it.

#### Scenario: Spend and limit

- **GIVEN** answers on, a spend of $0.42 this month and a limit of $20
- **WHEN** the home page renders
- **THEN** the header reads "$0.42 of $20 this month" beside "Claude answers on"
- **AND** `web/src/app/page.test.tsx` ("shows this month's spend beside Claude answers on") proves it

#### Scenario: No spend to show (negative)

- **GIVEN** answers off, or a spend that cannot be read
- **WHEN** the home page renders
- **THEN** the header shows no spend
- **AND** `web/src/app/page.test.tsx` ("shows no spend when it cannot be read") proves it

#### Scenario: Refreshed after an answer

- **WHEN** an answer finishes
- **THEN** the chat asks the router to render the page again, so the header shows the new spend
- **AND** `web/src/components/Chat.test.tsx` ("refreshes the page after an answer") proves it

### Requirement: A replaced index's report dissolves

When an ingest of a different source starts while an index is served, the served index's report SHALL dissolve
into particles and go, and a note SHALL name the index that still answers. A failed ingest SHALL bring the report
back whole, even during the dissolve; an ingest of the same source SHALL keep it; and a reader who asks for reduced
motion SHALL see it go without particles. A page opened while such an ingest runs SHALL show no served report and no
particles.

#### Scenario: A different source

- **GIVEN** a served index
- **WHEN** an ingest of a different source starts
- **THEN** the served report dissolves and goes, and a note names the served index
- **AND** `web/src/components/IngestPanel.test.tsx` ("dissolves the served report when another source is indexed")
  proves it

#### Scenario: The same source (negative)

- **WHEN** an ingest of the served index's own source starts
- **THEN** the served report stays
- **AND** `web/src/components/IngestPanel.test.tsx` ("keeps the served report while its own source is indexed")
  proves it

#### Scenario: The new ingest fails

- **WHEN** the ingest of the different source fails
- **THEN** the served report comes back, not faded, even when the failure arrives during the dissolve
- **AND** `web/src/components/IngestPanel.test.tsx` ("brings the served report back when the new ingest fails" and
  "brings the report back whole when the ingest fails mid-dissolve") proves it

#### Scenario: Reduced motion

- **GIVEN** a reader who asks for reduced motion
- **WHEN** an ingest of a different source starts
- **THEN** the served report goes at once, with no particles
- **AND** `web/src/components/IngestPanel.test.tsx` ("removes the served report at once for reduced motion")
  proves it

#### Scenario: A page opened during the ingest (negative)

- **GIVEN** an ingest of a different source already running
- **WHEN** the page opens
- **THEN** the served report does not show, and no particles fly
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows no served report when the page opens during a
  replacement") proves it
