# Tasks: author-footer

The failing test is committed before the code that makes it pass.

## 1. The author footer (PR `feat/author-footer`)

- [ ] 1.1 Write the failing test first: in `web/src/app/page.test.tsx`, "names its author, with contact, source and
  licence links". verify: it fails, and the Notes quote the failure.
- [ ] 1.2 Add `SiteFooter` after `<main>` on the home page, and an Author section in the README with the way to ask
  for the demo's password (design decisions 1 to 4). verify: `make check` passes, and the footer shows on a
  production build in light and dark.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `author-footer`, and
  `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request for his details, contact and rights on the site. His own site,
  akj.is-a.dev, gets a RepoLens entry in its own repository.
