# Tasks: chunk-closeness

One group, one pull request.

## 1. A zoomed strip, and a chunk's lines with their closeness (PR `feat/chunk-closeness`)

- [x] 1.1 Write the failing tests first:
  - in `api/tests/answering/test_closeness.py`: `test_chunk_lines_with_their_closeness`,
    `test_replaced_index_is_410` and `test_unknown_chunk_is_404`;
  - in `web/src/components/WhyThisAnswer.test.tsx`: "shows how close each chunk is to the question" and "says when
    a chunk's similarity was not recorded" for the strip, "gives every chunk its own row" in place of "keeps close
    dots apart", "opens a chunk's lines with their closeness" and "says when a chunk's lines are gone";
  - in `web/src/app/api/answers/[id]/chunks/[position]/route.test.ts`: the route refuses a foreign host and a
    position that is not digits, and passes the API's answer through.

  verify: they fail before 1.2 and 1.3.
- [x] 1.2 The endpoint: `closeness.py`, and its route in `main.py`. verify: `make api-lint api-types`, and the new
  API tests pass.
- [x] 1.3 The drawer: the zoomed strip, its rows as buttons, the lines panel, and the web route. verify: `make
  web-lint web-types web-test`, with the coverage floors met, and `npx next build` in `web/`.
- [x] 1.4 See it in a browser, against the API and the test database, with a chunk opened, in both themes.
  verify: what the browser showed, in the notes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunk-closeness`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, after they chose, from mockups, a zoomed strip whose rows open
  a chunk's lines, with each line shaded by its own similarity. No Claude model is called. The embedding model
  embeds a chunk's lines when the drawer asks for them.
- 2026-11-29, built. The merged answer-similarity change was archived first, in this branch, so that its drawer
  requirement could be rewritten. At the test commit every new test failed: the three API tests on the missing
  route, which answered 404 where 200, 410 and 422 were expected, the web route's test on its missing module,
  and four drawer tests on the missing ticks and row buttons.
- 2026-11-29, checked here: `make api-lint api-types`, and the closeness and ledger tests, 17 passed; `make
  web-lint web-types web-test`, 193 tests, at 99.03% statements, 96.82% branches, 99.57% functions and 99.85%
  lines against floors of 97, 93, 98 and 98; and `npx next build`, which lists the new route. The contrast check
  first failed on the panel's colours, so the lines sit on the cited lines' dark panel, and marked words have a
  pair of their own, sage-100 on sun-800.
- 2026-11-29, seen in a browser, against the API on port 8100 with bge-small and no Anthropic key, on a
  throwaway database on the test server. tiny-shop was indexed, and "How is an order's total computed?" gave 8
  chunks between 0.539 and 0.734, on a strip from 0.50 to 0.75 in steps of 0.05. Pressing app/orders.py:37-68
  opened its 32 lines, with similarities from 0.42 to 0.66, blank lines unshaded and `order` marked, in the
  light theme and the dark one. After a second ingest, pressing another chunk of that answer said its lines
  were no longer in the index, as the API answered 410.
- 2026-11-29, review by the reviewer agent: no blockers, three should-fix and notes. Fixed: a test that presses
  one chunk, then another, and lets the first one's lines arrive last, which also closes a chunk when it is
  pressed again; and a status line that announces the lines once, with the pressed row pointing at its panel.
  Not changed: a ledger entry always has a path and lines, which `test_one_row_per_answer` asserts; a file's
  chunks never share lines, which the chunk invariant tests; a chunk fits the model's input, so its lines are a
  bounded batch, which the embedder splits by tokens; and the lines are embedded while a database connection is
  held, as `/search` and `/ask` embed their queries.
- 2026-11-29, `make check` first failed on the runbook check, since the new 410 and 404 needed rows; RUNBOOK.md
  has them. Then it passed: 486 API tests passed and 2 skipped, at 94.97% coverage against a floor of 93%, and
  the web's 194 tests, at 99.15% statements, 97.14% branches, 99.57% functions and 99.85% lines.
