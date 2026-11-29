# Tasks: chunk-closeness

One group, one pull request.

## 1. A zoomed strip, and a chunk's lines with their closeness (PR `feat/chunk-closeness`)

- [ ] 1.1 Write the failing tests first:
  - in `api/tests/answering/test_closeness.py`: `test_chunk_lines_with_their_closeness`,
    `test_replaced_index_is_410` and `test_unknown_chunk_is_404`;
  - in `web/src/components/WhyThisAnswer.test.tsx`: "shows how close each chunk is to the question" and "says when
    a chunk's similarity was not recorded" for the strip, "gives every chunk its own row" in place of "keeps close
    dots apart", "opens a chunk's lines with their closeness" and "says when a chunk's lines are gone";
  - in `web/src/app/api/answers/[id]/chunks/[position]/route.test.ts`: the route refuses a foreign host and a
    position that is not digits, and passes the API's answer through.

  verify: they fail before 1.2 and 1.3.
- [ ] 1.2 The endpoint: `closeness.py`, and its route in `main.py`. verify: `make api-lint api-types`, and the new
  API tests pass.
- [ ] 1.3 The drawer: the zoomed strip, its rows as buttons, the lines panel, and the web route. verify: `make
  web-lint web-types web-test`, with the coverage floors met, and `npx next build` in `web/`.
- [ ] 1.4 See it in a browser, against the API and the test database, with a chunk opened, in both themes.
  verify: what the browser showed, in the notes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `chunk-closeness`, and `make
  spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request, after they chose, from mockups, a zoomed strip whose rows open
  a chunk's lines, with each line shaded by its own similarity. No Claude model is called. The embedding model
  embeds a chunk's lines when the drawer asks for them.
