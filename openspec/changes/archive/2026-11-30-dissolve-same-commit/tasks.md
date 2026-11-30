# Tasks: dissolve-same-commit

The failing test is committed before the code that makes it pass.

## 1. The dissolve's cleanup in the same commit (PR `fix/dissolve-same-commit`)

- [x] 1.1 Write the failing test first: in `web/src/components/Dissolve.test.tsx`, "drops its particles in the same
  commit that brings its children back". verify: it fails, and the Notes quote the failure.
- [x] 1.2 Make the dissolve's effect a layout effect (design decision 1). verify: `make check` passes, the
  IngestPanel tests pass 20 runs in a row, and in a browser, against a stand-in API, the report dissolves and a
  failed ingest brings it back whole, also mid-dissolve.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `dissolve-same-commit`, and
  `make spec` passes.

## Notes

- 2026-11-30, drafted after CI on `main` failed twice on "brings the report back whole when the ingest fails
  mid-dissolve", in runs 46356138665 and 46356970798: "expected 200 to be +0". PR #93 passed the same check with the
  same tree.
- 2026-11-30, task 1.1, checked on the maintainer's machine: the test failed as it should, in 5 runs of 5, at
  `Dissolve.test.tsx:44`: "expected 200 to be +0 // Object.is equality".
- 2026-11-30, task 1.2, checked on the same machine:
  - `make check` passes: 13 spec items in strict mode, 608 commits scanned with no leaks, 531 API tests with 2
    skipped (95.22%), and 208 web tests.
  - The new test passes 5 runs of 5, and `IngestPanel.test.tsx` passes 20 runs of 20.
  - In Chromium, on the dev server, against a stand-in API that fails the ingest on its next poll. For this check
    only, the panel polled every 300 ms, not committed. The failure came 309 ms into the dissolve. In the commit that
    showed the failure note, the page held the report and 0 particles, and two frames later the report was at full
    opacity. The same check on the code before the fix found 200 particles in that commit, gone two frames later.
  - React 19.3's `renderToString` renders a component with a layout effect and logs no warning.
- 2026-11-30, review by the reviewer agent, no blocker:
  - **Should-fix, kept.** The test deletes `Element.prototype.animate` after it runs, which would strip a real one if
    jsdom ever ships Web Animations. `IngestPanel.test.tsx` does the same. Vitest gives each test file its own jsdom,
    and this file has one test, so no other test sees the delete. Both files would change together.
  - **Note, fixed.** The spec's scenario credited both test files with the same-commit timing. It now says the
    IngestPanel tests prove the report comes back, and the Dissolve test proves the particles go in that commit.
  - **Note.** The red output belongs in these Notes: it is quoted under task 1.1.
  - **Note, no change.** The layout effect reads the card's box and creates 200 particles before paint. The design
    says why.
  - Not verified by the reviewer: the red run, `make check`, the repeat runs, the browser check and the React 19
    claim. The notes above cover each.
