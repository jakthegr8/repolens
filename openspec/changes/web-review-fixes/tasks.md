# Tasks: web-review-fixes

One group, one pull request.

## 1. The fixes (PR `fix/why-this-answer-review`)

- [x] 1.1 Write the failing tests first:
  - in `web/src/components/WhyThisAnswer.test.tsx`: "names the drawer it controls only while the drawer is open",
    and "says when the row takes too long, and tries again when opened again";
  - in `web/src/lib/contrast.test.ts`: "refuses a pair that puts a dark-theme text class on a light-theme
    background", "reads class strings past apostrophes and comments", and "finds the components whichever way
    their paths are separated".

  verify: they fail before 1.2.
- [x] 1.2 Make the fixes:
  - give the drawer's load its limit, and tell a load past the limit by the signal;
  - set `aria-controls` only while the drawer is open;
  - fail a pair that mixes the themes;
  - read string literals with TypeScript's parser;
  - accept either path separator in the file filter.

  verify: `make web-lint web-types web-test`.

## Workflow follow-up

- Before the archive: pull request #45 (`web-redesign`) also modified "Text meets WCAG AA contrast", and it merged
  and was archived first. An archive replaces the whole requirement, so rewrite this change's MODIFIED block for
  it as the union of both: this change's two sentences and its scenarios on a pair that mixes the themes and on
  quotes beside a class string, and #45's words on the app's own colour tokens with its scenario "The app's own
  tokens resolve". verify: after the archive, that requirement in `openspec/specs/web-ui/spec.md` still names the
  colour tokens and has all six scenarios, and `make spec` passes. Done on 2026-11-27 in the rebase onto `main`, so
  the archive only applies it (see the Notes).
- Archive this change once it is merged. verify: `openspec list` no longer shows `web-review-fixes`, and
  `make spec` passes.

## Notes

- 2026-11-27, written after the code. The five faults came from a review of the merged drawer and contrast test,
  and the fixes were built test first. The reviewer agent then asked for this change, because the time limit and
  the rule on mixed themes are behaviour the web-ui spec did not state.
- 2026-11-27, review by the reviewer agent: no blockers. Fixed, with a failing test first: the drawer told a load
  past the limit by the error's name, so an engine that reports `AbortError` would have shown an unreachable
  server. It now looks at the signal.
- 2026-11-27, the limit was checked with a test double, not live. The tests hand the drawer a signal that has
  already expired and a `fetch` that rejects. No test waits 10 s, and no browser was driven against a server that
  stalls.
- 2026-11-27, checked by hand, with a throwaway test that is not committed: on today's ten component files,
  against an empty list of pairs, the old scan and the new one report the same 58 classes in the same order.
  After `npm run build`, `createSourceFile` appears nowhere under `web/.next/static` or `web/.next/server`.
- 2026-11-27, the first follow-up was added after pull request #45 merged and its change was archived. This
  branch's delta for "Text meets WCAG AA contrast" was written against the requirement as it stood before that,
  so it lacks #45's words on the colour tokens and its scenario. Checked once by hand: `make spec` passed on a
  trial merge of this branch with #45 before that archive. That showed only that the check says nothing while
  both changes are open. Once #45 was archived it refused this delta, as the next note says.
- 2026-11-27, rebased onto `main` after web-redesign (#45) and its archive (#47) merged. The rebase applied without
  a conflict, but `make spec` then refused the MODIFIED "Text meets WCAG AA contrast" block: written against the old
  base, it dropped web-redesign's tokens sentence and its scenario "The app's own tokens resolve". The block is now
  the union of both, as web-redesign's tasks.md asks of whichever change archives second: that sentence, this
  change's two rules (mixed-theme pairs, class strings read as literals), and all six scenarios. The text was
  tightened to stay under the 500 characters strict validation allows.
- 2026-11-27, after the merge: the delta still modified "Why this answer", and that block's text ran past the
  same 500 characters. Checked by hand, in a checkout that was then thrown away: on `main` at `cb2706b`, the
  command `npx @fission-ai/openspec@2.0.0 archive web-review-fixes --yes` and then `make spec` fail on
  `spec/web-ui`, with "Requirement text is very long (>500 characters)". The delta now adds "The drawer's load
  has a time limit", which holds the two sentences and the scenario it had put into "Why this answer", and it
  leaves that requirement as `main` has it. The scenario is unchanged, and the sentences changed only to name
  the row and the drawer. Checked the same way: with this delta, `make spec` passes before that archive command
  and after it. That run covers the contrast block too, which is 498 characters by `wc -m`, two under the limit.
- 2026-11-27, review by the reviewer agent, of that rewrite: no blockers. It asked that the contrast block's
  margin be stated, which the note above now does, and found nothing lost: all seven scenarios the delta had
  under "Why this answer" are either in `main`'s requirement or in the new one. It could not run `make spec` or
  an archive.
