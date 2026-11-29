# Spec Delta: web-ui

## MODIFIED Requirements

### Requirement: The header shows this month's spend

When answers are on, the header SHALL show the API's spend this month beside "Claude answers on", with the limit
when one is set, and SHALL show it again after each answer. At 80% of the limit or more it SHALL also say "near
the limit", and at 100% or more "limit reached", in words and colour. When the spend cannot be read, the header
SHALL show nothing for it.

#### Scenario: Spend and limit

- **GIVEN** answers on, a spend of $0.42 this month and a limit of $20
- **WHEN** the home page renders
- **THEN** the header reads "$0.42 of $20 this month" beside "Claude answers on"
- **AND** `web/src/app/page.test.tsx` ("shows this month's spend beside Claude answers on") proves it

#### Scenario: Near and over the limit

- **GIVEN** answers on and a limit of $5, with a spend of $4.10 or of $5.20; and spends exactly on each line ($4
  and $5 of $5, $2.40 of $3), and a limit of $0
- **WHEN** the home page renders
- **THEN** the header reads "$4.10 of $5 this month · near the limit", or "$5.20 of $5 this month · limit
  reached", each in its warning colour; a spend on a line counts as past it, a limit of $0 is reached at any
  spend, and a spend under 80% of the limit reads as before
- **AND** `web/src/app/page.test.tsx` ("marks the spend near and over the limit") proves it

#### Scenario: No spend to show (negative)

- **GIVEN** answers off, or a spend that cannot be read
- **WHEN** the home page renders
- **THEN** the header shows no spend
- **AND** `web/src/app/page.test.tsx` ("shows no spend when it cannot be read") proves it

#### Scenario: Refreshed after an answer

- **WHEN** an answer finishes
- **THEN** the chat asks the router to render the page again, so the header shows the new spend
- **AND** `web/src/components/Chat.test.tsx` ("refreshes the page after an answer") proves it

## ADDED Requirements

### Requirement: Answers paused by the account are announced

While the latest finished answer ended with the error code `spend_limit` or `billing`, the chat SHALL show a
banner above the conversation that says answers are paused, and why, and SHALL keep it while the next question
runs. Any other ending SHALL show no such banner.

#### Scenario: The spend limit or a billing problem

- **GIVEN** an answer whose stream ends with `error` coded `spend_limit`, or one coded `billing`
- **WHEN** it ends, and the reader asks again
- **THEN** a banner says answers are paused by the account's spend limit, or by its billing; it stays while the
  next answer runs, and a later answer that succeeds removes it
- **AND** `web/src/components/Chat.test.tsx` ("announces answers paused by the account" and "keeps the account
  banner up while the next answer runs") proves it

#### Scenario: Other failures (negative)

- **GIVEN** an answer that ends with `error` coded `upstream`
- **WHEN** it ends
- **THEN** no banner about the account shows
- **AND** `web/src/components/Chat.test.tsx` ("announces nothing about the account for other failures") proves
  it
