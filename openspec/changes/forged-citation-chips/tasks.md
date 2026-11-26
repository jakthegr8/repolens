# Tasks: forged-citation-chips

One group, one pull request.

## 1. The fix (PR `worktree-forged-citations`)

- [x] 1.1 Write the failing tests first:
  - in `web/src/components/Answer.test.tsx`: "renders a forged reference as text", "keeps the server's
    references after wide characters and line breaks", and, from the review, "reads the links the server escaped
    as text";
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
- 2026-11-27, second review by the reviewer agent: 1 blocker, and the first two confirmed closed. Fixed, with a
  failing test first: a destination on the next line of a block quote got past the server (design decision 2,
  found while building). A check against the page's parser, made by hand, then found one more spelling, a tab
  inside a percent-escape, fixed the same way.
- 2026-11-27, third review by the reviewer agent, of the last fix: no blockers, and four notes with nothing to
  fix. It ran the new tests against the code before that fix, where three of them fail, and made its own check
  with the parser, which it reports as 5,040 inputs, 1,032 of them links to a reference before the pass and
  none after.
- 2026-11-27, rebased onto `main` after `web-coverage` merged there, so `make web-test` now also fails below
  its coverage floors. `git range-diff` shows each of the ten commits as unchanged. The page's fix has
  branches for a link with no node, no position or no offset, and no test reached them.
  `web/src/components/Answer.position.test.tsx` now does. It was added after the third review as a guard on
  that fail-safe, not as a failing-first test: it passes against the fix as it was. Checked once by hand that
  it can fail: with the fallback changed to the whole answer text, it reports five chips where it expects one.
  With it, `make web-test` passes 106 tests in 22 files and covers 99.36% of statements, 96% of branches and
  every function and line, `Answer.tsx` in full.
- 2026-11-27, fourth review by the reviewer agent, of that test and of the rebase: no blockers, one should-fix
  and five notes. Fixed: the design and the test's comment said the parser gives every link a position, which
  the tests show only for the links they render. Both now say what the parser's types allow.
- 2026-11-27, the answering delta was rewritten after the pull request opened, once the branch had been rebased
  onto `main` at `58b387f`, which `git range-diff` shows left its commits unchanged. The delta had modified
  "Citations name a source handle and lines", adding two sentences and two scenarios. Checked by hand, in a
  checkout that was then thrown away: at `2b1961c`, the command
  `npx @fission-ai/openspec@2.0.0 archive forged-citation-chips --yes` and then `make spec` fail on
  `spec/answering`, with "Requirement text is very long (>500 characters)". So archiving the delta as it was
  would have left `make spec` failing on `main`. The delta now adds one requirement, "A link to a reference is
  neutralised however it is spelled". It holds those sentences and both scenarios, the scenarios unchanged, and
  it leaves the older requirement as `main` has it. Checked the same way on this branch: `make spec` passes, and
  it passes again after that archive command. The web-ui delta still modifies "Citation chips open the cited
  lines", which stays within the limit.
- 2026-11-27, fifth review by the reviewer agent, of that rewrite: no blockers, and two notes on the wording of
  the note above, both taken. By its count the new requirement's text is 340 characters, the web-ui block's is
  384, and the requirement that is no longer modified has 415 on `main`. It could not run `make spec` or an
  archive.
- 2026-11-27, no model was called for this change, live or recorded. Checked without the database: the web
  gates, the API lint and types, the citation tests, and the other API tests that need neither the database nor
  gitleaks. The agent, replay and injection tests ingest a fixture with the gitleaks binary, which this checkout
  does not have, so CI is their first run. In their place,
  `test_recorded_text_passes_the_reference_check_unchanged` shows that the new pass escapes nothing in any
  string of the recordings under `api/tests/answering/recordings/`.
