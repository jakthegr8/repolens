# Tasks: theme-switch

One group, one pull request.

## 1. The theme switch (PR `feat/theme-switch`)

- [x] 1.1 Write the failing tests first (design decision 5):
  - `web/src/app/globals.test.ts`;
  - `web/src/lib/theme.test.ts`;
  - `web/src/components/ThemeSwitch.test.tsx`;
  - the script in `web/src/app/layout.test.tsx`, and the switch in `web/src/app/page.test.tsx`.

  verify: `make web-test` fails on them, and the Notes quote the failures.
- [x] 1.2 Define the `dark` variant in `web/src/app/globals.css`, and move the three dark blocks to
  `@variant dark` (design decision 1). verify: `web/src/app/globals.test.ts` passes.
- [x] 1.3 Add `web/src/lib/theme.ts` with the key and the script, and render the script in the layout's `<head>`
  (design decisions 2 and 3). verify: `web/src/lib/theme.test.ts` and `web/src/app/layout.test.tsx` pass.
- [x] 1.4 Add `web/src/components/ThemeSwitch.tsx` to the header, and its two pairs to the contrast test's list
  (design decision 4). verify: `make web-lint web-types web-test` passes, with the coverage floors.
- [x] 1.5 Check the page in a browser, on the development server: each theme chosen under each system setting,
  a reload after a choice, and the page with nothing stored. verify: the Notes say what was seen.

## Workflow follow-up

- Archive this change once the pull request is merged. verify: `openspec list` no longer shows `theme-switch`,
  and `make spec` passes.

## Notes

- 2026-11-27, drafted at the maintainer's request for a choice of the dark or the light theme. The proposal and
  the work are in one pull request, for the maintainer to review together.
- 2026-11-27, task 1.1 checked live, before any other file of the change was written. The five test files were
  run on their own, and all five failed:
  - `globals.test.ts`: `expected '/*! tailwindcss v4.3.3 | MIT License …' to contain
    '.dark\:bg-sage-950:where([data-theme=…'`;
  - `page.test.tsx`, "shows the theme switch in the header": `Target cannot be null or undefined.`;
  - `layout.test.tsx`: `Cannot find package '@/lib/theme'`;
  - `ThemeSwitch.test.tsx`: `Failed to resolve import "./ThemeSwitch"`;
  - `theme.test.ts`: `Failed to resolve import "./theme"`.
- 2026-11-27, tasks 1.2 to 1.4. `make web-lint web-types web-test` passes with 30 files and 145 tests, at 99.52%
  of statements, 97% of branches, 100% of functions and 100% of lines. `ThemeSwitch.test.tsx` gained one step
  after its first commit: it unmounts the switch before it clears its stubs. A switch still mounted read the
  system's setting again when the test cleared the choice, and vitest reported `window.matchMedia is not a
  function` as an unhandled error.
- 2026-11-27, task 1.5, on the development server at port 3100, in one browser, with its emulation of the
  system's colour scheme. Seen:
  - With nothing stored, the page was dark under a dark system and light under a light one, and the switch
    marked the matching button.
  - Dark chosen under a light system: `<html>` carried `data-theme="dark"` and storage held `dark`. The ground,
    the cards, the hero's marker and the Index button's hover colour were the dark theme's. After a reload the
    page was dark again. The `<html>` tag the server sent had no `data-theme`, and the script stood before
    `<body>`, so the script had set it.
  - Light chosen under a dark system: the same, the other way round.
  - With `blue` stored, `<html>` carried no `data-theme` and the page followed the system.
  - When the system's setting changed with nothing chosen, the colours followed at once. The switch's marking
    followed at the browser's next frame: the media query's change event waits for one, and the browser was not
    drawing frames while its window was hidden.
  - Tab reaches both buttons, each shows the browser's focus ring, and Enter chooses.
  - At 375 px wide the switch wraps to a row of its own in the header.
  - The console showed "Encountered a script tag while rendering React component" once, during a hot reload
    while the files were half written. Two reloads after that added no second one.
- 2026-11-27, also checked on a production build, `next build` then `next start` at port 3101. The build still
  lists `/` as partially prerendered. Light chosen under a dark system held across a reload, under the
  production Content-Security-Policy, and the console stayed empty.
- Not checked: any other browser, and the first paint frame by frame. That no other theme shows first rests on
  where the script stands, inline in `<head>`.
- 2026-11-27, reviewed by the reviewer agent before the pull request opened: no blockers, and one should-fix,
  which is taken. `globals.test.ts` only counted the ground's, the marker's and the placeholder lines' dark
  styles in the compiled CSS, twice each. It now finds the block each one stands in, and requires one in the
  chosen case and one in the system's. With the placeholder lines' dark style put back under a plain media
  query, the test fails.
