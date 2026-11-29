# Tasks: author-footer

The failing test is committed before the code that makes it pass.

## 1. The author footer (PR `feat/author-footer`)

- [x] 1.1 Write the failing test first: in `web/src/app/page.test.tsx`, "names its author, with contact, source and
  licence links". verify: it fails, and the Notes quote the failure.
- [x] 1.2 Add `SiteFooter` after `<main>` on the home page, and an Author section in the README with the way to ask
  for the demo's password (design decisions 1 to 4). verify: `make check` passes, and the footer shows on a
  production build in light and dark.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `author-footer`, and
  `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request for his details, contact and rights on the site. His own site,
  akj.is-a.dev, gets a RepoLens entry in its own repository.
- 2026-11-29, task 1.1, checked on the maintainer's machine: "names its author, with contact, source and licence
  links" failed as it should, with no footer and so no links: "AssertionError: expected [] to deeply equal
  [ { …(3) }, { …(3) }, { …(3) }, …(2) ]".
- 2026-11-29, task 1.2, found while building: React writes "© 2026 " and the name as two text nodes with a comment
  between them, so the copyright line is one string.
- 2026-11-29, task 1.2, checked on the same machine:
  - `make check` passes: 13 spec items in strict mode, 531 API tests with 2 skipped (95.22%), 204 web tests, and no
    leaks.
  - On the dev server, in a browser, the footer shows in light and dark, and at 375 px wide with no sideways scroll.
  - A production build (`next build`, then `next start`) serves it once after `<main>`, with the five links and the
    copyright line, and no `mailto:`. Each link answers 200, and akj.is-a.dev has its `contact` section.
- 2026-11-29, review by the reviewer agent:
  - **Blocker, fixed.** The hover colours had no pair in the theme's contrast test, so `make check` failed. The links
    now keep the footer's colours, which the test already checks, and underline on hover.
  - **Should-fix, fixed.** The test checks for exactly one footer after `<main>`, and looks for a mail address
    outside the page's scripts only, whose payloads may hold text such as `package@1.2.3`.
  - **Note, done.** The copyright line left the nav.
  - **Could not verify:** whether the links respond; checked since, above.
