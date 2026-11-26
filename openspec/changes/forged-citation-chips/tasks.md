# Tasks: forged-citation-chips

One group, one pull request.

## 1. The fix (PR `worktree-forged-citations`)

- [x] 1.1 Write the failing tests first:
  - in `web/src/components/Answer.test.tsx`: "renders a forged reference as text", and "keeps the server's
    references after wide characters and line breaks";
  - in `api/tests/answering/test_citations.py`: `test_encoded_references_neutralised`, the property test
    `test_no_spelling_of_a_reference_survives`, and, from the review,
    `test_each_link_is_judged_by_its_own_destination`.

  verify: they fail before 1.2.
- [x] 1.2 Make the fix:
  - in the page, show a chip only for a link whose source is exactly `[n](#cite-n)`;
  - in `render()`, break a link wherever its destination decodes to a `#cite-` anchor.

  verify: `make web-lint web-types web-test`, `make api-lint api-types`, and
  `pytest tests/answering/test_citations.py`; `make check` in CI.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `forged-citation-chips`, and
  `make spec` passes.

## Notes

- 2026-11-27, drafted. A security survey of the merged code found the fault, and it was confirmed by hand before
  this change was written: four spellings, rendered in the answer component with one citation, each gave a chip.
- 2026-11-27, built. The "wide characters" test passed before the fix: it guards the fix, since the page now
  cuts each link's source out of the answer by the parser's offsets.
- 2026-11-27, review by the reviewer agent: 2 blockers, both in the server's new pass, and no way found to get a
  chip from the page other than the server's exact form. Fixed, with failing tests first (design decision 2,
  found while building): a second forged link right after the first, or inside its destination, was not looked
  at; and a CR or a CRLF before a destination was not taken for a line ending.
- 2026-11-27, no model was called for this change, live or recorded. Checked without the database: the web
  gates, the API lint and types, the citation tests, and the other API tests that need neither the database nor
  gitleaks. The agent, replay and injection tests ingest a fixture with the gitleaks binary, which this checkout
  does not have, so CI is their first run. Checked by hand in their place: the new pass changes none of the
  2,371 strings in the nine recordings under `api/tests/answering/recordings/`.
