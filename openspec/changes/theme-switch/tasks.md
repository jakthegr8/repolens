# Tasks: theme-switch

One group, one pull request.

## 1. The theme switch (PR `feat/theme-switch`)

- [ ] 1.1 Write the failing tests first (design decision 5):
  - `web/src/app/globals.test.ts`;
  - `web/src/lib/theme.test.ts`;
  - `web/src/components/ThemeSwitch.test.tsx`;
  - the script in `web/src/app/layout.test.tsx`, and the switch in `web/src/app/page.test.tsx`.

  verify: `make web-test` fails on them, and the Notes quote the failures.
- [ ] 1.2 Define the `dark` variant in `web/src/app/globals.css`, and move the three dark blocks to
  `@variant dark` (design decision 1). verify: `web/src/app/globals.test.ts` passes.
- [ ] 1.3 Add `web/src/lib/theme.ts` with the key and the script, and render the script in the layout's `<head>`
  (design decisions 2 and 3). verify: `web/src/lib/theme.test.ts` and `web/src/app/layout.test.tsx` pass.
- [ ] 1.4 Add `web/src/components/ThemeSwitch.tsx` to the header, and its two pairs to the contrast test's list
  (design decision 4). verify: `make web-lint web-types web-test` passes, with the coverage floors.
- [ ] 1.5 Check the page in a browser, on the development server: each theme chosen under each system setting,
  a reload after a choice, and the page with nothing stored. verify: the Notes say what was seen.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows `theme-switch`,
  and `make spec` passes.

## Notes

- 2026-11-27, drafted at the maintainer's request for a choice of the dark or the light theme. The proposal and
  the work are in one pull request, for the maintainer to review together.
