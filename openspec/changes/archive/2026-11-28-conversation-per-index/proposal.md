# Proposal: conversation-per-index

## Why

The chat keeps its turns for as long as the page stays open, and sends the answered ones as history with each
new question. The ingest panel beside it can replace the index in that time. A follow-up asked after that still
carries questions and answers about the old repository. The rewrite step can then turn it into a question about
code that is no longer indexed, and the thread keeps showing citations to lines the new index may not hold.

## What Changes

- **A conversation belongs to one index.** When the ingest panel shows another index, by source or revision, the
  chat starts a new conversation: the earlier turns leave the page, and the next question is sent with no
  history.
- **A question being typed stays.** Only the turns go.
- **An answer still streaming is dropped.** Its remaining events are ignored, and the form takes the next
  question once that run has ended.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui` gains one requirement, "A conversation belongs to one index". None of its own is rewritten.

## Out of Scope

- A second browser tab, or another client, that replaces the index. This page learns of a new index only from
  its own ingest panel, which loads the report when the page opens and while an ingest it knows of runs.
- A check in the API. `POST /ask` takes the history as the client sends it, and the event contract does not
  change.
- One kept thread for each repository, to come back to.
- Stopping the model run of a dropped answer early. It ends as any run does.

## Assumptions Taken as Defaults

- Source and revision identify the code an index holds. A new index of the same source at the same revision
  keeps the conversation, since its answers are still about that code.
- Dropping an answer that was still streaming is acceptable: it was read from the index that has just been
  replaced.

## Impact

- Code: `web/src/components/Chat.tsx`, `IngestPanel.tsx`, a new `Workspace.tsx`, `web/src/app/page.tsx`,
  `web/src/lib/chat.ts`, and their tests.
- Dependencies: none new.
- API spend: none. CI minutes: no new job; the web job gains a few tests.
- No change to the API or to the event contract.
