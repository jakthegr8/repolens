# Tasks: conversation-per-index

One group, one pull request.

## 1. A new conversation for a new index (PR `fix/conversation-per-index`)

- [ ] 1.1 Write the failing tests first:
  - in `web/src/lib/chat.test.ts`: "starts over on restart", and "drops a draining run's events until it ends";
  - in `web/src/components/Chat.test.tsx`: "starts a new conversation when the index changes", "keeps the
    conversation while the index stays the same", "keeps a typed question when the index changes", and "drops an
    answer that was streaming when the index changed";
  - in `web/src/components/IngestPanel.test.tsx`: "tells the page which index it shows";
  - in `web/src/components/Workspace.test.tsx`: "starts a new conversation when another repository is indexed".

  verify: they fail before 1.2.
- [ ] 1.2 Make the change:
  - the reducer takes `restart`, and drains a run that was in flight;
  - the chat restarts when the index it is given changes;
  - the ingest panel reports the index it shows;
  - `Workspace` holds that value between the two, and the page renders it.

  verify: `make web-lint web-types web-test`, with the coverage floors met.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `conversation-per-index`, and
  `make spec` passes.

## Notes

- 2026-11-28, drafted. The fault came from a review of the page: after another repository was indexed, a
  follow-up still carried the earlier repository's history. It was read in the code, not reproduced in a browser:
  `ask()` sends `history(state)`, and nothing empties the chat's state when the panel's report changes.
