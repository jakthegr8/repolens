# Design: conversation-per-index

## Context

The home page renders two client components side by side: the ingest panel, which starts an ingest and shows
the index being served, and the chat, which holds the turns of this page's session in a reducer and sends the
answered ones as history. Neither knows of the other. The API answers from whichever index is ready, so after
the panel replaces the index, the chat's history describes code the API no longer serves.

## Goals / Non-Goals

**Goals:**
- A question asked after the index changed carries no history from before the change.
- The page shows no turn about an index that is gone.

**Non-Goals:**
- Telling this page about an index that another tab or client replaced.
- Any change to `POST /ask` or to the event contract.

## Decisions

### 1. The panel reports the index it shows, by source and revision

The ingest panel already loads `GET /api/repos/current`. It now also tells its parent which index that report
shows, as one string made of the source and the revision, or as nothing when no index is ready. A small client
component, `Workspace`, holds that value and hands it to the chat.

- Rejected: the index's own id. Each ingest makes a new one, so indexing the same code again would throw away a
  thread whose answers are still right.
- Rejected: a second poll from the chat. Two loaders of one report can disagree for a moment, and the panel
  already knows.
- Rejected: a check in the API, with the index named in each answer and sent back with the history. It would
  catch a change made from another tab too, but it changes the event contract.

### 2. The chat restarts inside its reducer

The chat compares the index it was given with the one it last saw, while rendering. When they differ, and the
earlier one was known, it sends a `restart` to its reducer, which empties the turns. The first value the panel
reports is not a change: a question asked before the first report was already about that index.

- Rejected: giving the chat a `key` and letting React mount a new one. That also discards the question being
  typed, and an ingest takes long enough for someone to be typing when it ends.
- Rejected: an effect in the chat that restarts after the render. The old turns would paint a second time under
  the new index, on top of the one frame the Risks name.

### 3. A run in flight is drained, not cut

If an answer is still streaming when the index changes, the reducer notes that a run is draining. It drops that
run's events, and the form stays busy until the run's `done`, or the client's own failure, arrives. Only then
can the next question go out.

- Rejected: clearing the turns and nothing else. The form would open at once, and the old run's later events
  would land on the next question's turn.
- Rejected: aborting the request. Its failure is reported a moment later, and without an id on every action
  the reducer could not tell that late failure from one of the next run.
- Rejected: a run id on every action. It solves the same problem with more surface: the reducer, `ask()` and
  every test that builds an action would carry it.

Draining costs the rest of one answer, which the API finishes as it would any run.

## Risks / Trade-offs

- [The form shows "Answering" over an empty thread while a dropped run drains] → It lasts for the rest of one
  answer, and only when an ingest ends during a run.
- [The panel tells the page from an effect, so the new index and the old turns can paint together once] → One
  frame. The chat restarts while rendering as soon as it is told, so there is no second.
- [Up to one poll passes between the API serving a new index and the panel seeing it] → A question asked in
  that time, at most `pollMs`, one second by default, still carries the old history. The panel's report is this
  page's only signal.
- [A question that started while a run drains would end the drain with its own `done`] → The form sends none
  while the chat is busy, and a reducer test shows that a question then starts no turn.
- [Two indexes could share a name] → The name is the source and the revision as a JSON pair, so no two pairs
  read alike.
- [Another tab replaces the index] → Out of scope, and named in the proposal. This page then keeps its thread
  until it is reloaded.
- [A source re-indexed at the same revision keeps its thread] → Intended. For a local folder the revision is a
  hash of its content, so changed files change it.
