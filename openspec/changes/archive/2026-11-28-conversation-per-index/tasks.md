# Tasks: conversation-per-index

One group, one pull request.

## 1. A new conversation for a new index (PR `fix/conversation-per-index`)

- [x] 1.1 Write the failing tests first:
  - in `web/src/lib/chat.test.ts`: "starts over on restart", and "drops a draining run's events until it ends";
  - in `web/src/components/Chat.test.tsx`: "starts a new conversation when the index changes", "keeps the
    conversation while the index stays the same", "keeps a typed question when the index changes", "drops an
    answer that was streaming when the index changed", and, from the review, "starts over when an index appears
    or goes away";
  - in `web/src/components/IngestPanel.test.tsx`: "tells the page which index it shows", "names an index
    without a revision by its source", and, from the review, "keeps apart two indexes whose source and revision
    join to the same text";
  - in `web/src/components/Workspace.test.tsx`: "starts a new conversation when another repository is indexed",
    and "keeps the conversation when the same code is indexed again".

  verify: they fail before 1.2, apart from the two that say what must stay as it is (see the Notes).
- [x] 1.2 Make the change:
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
- 2026-11-28, built. At the test commit, six tests failed and `Workspace.test.tsx` could not load, since its
  component did not exist. Two passed on arrival, because they describe what must not change: "keeps the
  conversation while the index stays the same" and "keeps a typed question when the index changes". With the
  change, `make web-lint web-types web-test` passes, coverage floors included.
- 2026-11-28, seen once in a browser, against a stand-in for the API and not against the API. The stand-in is
  not committed, so this cannot be repeated from the repository. The web app's dev server ran on port 3100,
  pointed at a small local server that holds one index in memory, takes about two seconds to "index" another
  folder, and answers every question with one canned answer. In the page:
  - a question was asked and answered, then another folder was indexed from the same page. The turn and its
    sources left the page, a question typed meanwhile stayed in the form, and that question, once asked, reached
    the stand-in with no history;
  - a further question on the same index reached it with one earlier turn;
  - an answer was still streaming when the index changed again. The thread emptied, the button read
    "Answering" and stayed off until that run ended, and its answer never showed.
- 2026-11-28, review by the reviewer agent: no blockers, three should-fix and four notes. Taken, with tests
  first where a test could fail:
  - the test of the same code indexed again now gives the second index its own id and another embedder, and
    waits for that embedder's name before it looks;
  - an index that appears or goes away has a scenario and a test;
  - a question while a run drains has a reducer assertion;
  - the index's name is a JSON pair, where source and revision joined with "@" could read alike;
  - the design's Risks name the one frame, the poll's delay and the question during a drain.

  Not taken: moving the report's state up into `Workspace` to remove that frame. The three tests about the
  index's name failed before the code changed. The review's other tests passed on arrival, as the two above do,
  since they pin what the change already did.
- 2026-11-28, not checked: the real API with a real ingest, and a change of index made from another tab, which
  the proposal leaves out of scope. No model was called for this change, live or recorded.
