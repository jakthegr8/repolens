# Tasks: forged-citation-chips

One group, one pull request.

## 1. The fix (PR `worktree-forged-citations`)

- [ ] 1.1 Write the failing tests first:
  - in `web/src/components/Answer.test.tsx`: "renders a forged reference as text", and "keeps the server's
    references after wide characters and line breaks";
  - in `api/tests/answering/test_citations.py`: `test_encoded_references_neutralised` and the property test
    `test_no_spelling_of_a_reference_survives`.

  verify: they fail before 1.2.
- [ ] 1.2 Make the fix:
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
