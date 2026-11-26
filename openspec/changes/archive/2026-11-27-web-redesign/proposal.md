# Proposal: web-redesign

## Why

The web app works, but it looks like a scaffold: zinc text on white in one column, and plain text while work
runs. Indexing a real repository takes minutes and an answer takes seconds, and while they run the page says only
"Indexing <source>: embed" or "Working…". The maintainer drew a redesign on a design canvas and asked for it to
be built: the app's own logo and colours, a patterned background, a clearer layout, motion, loaders, and numbers
that count up. This change builds that design into `web/`, and keeps every behaviour the web-ui spec requires.

## What changes

- **Colour tokens.** The app's own colour scales join Tailwind's theme in `web/src/app/globals.css`: `sage`
  neutrals, `lens` teal, `ember` orange and `sun` yellow, for a light and a dark theme. The contrast test reads
  them, so every pair is still checked.
- **Fonts.** Instrument Sans and JetBrains Mono, self-hosted from two npm packages. The CSP keeps
  `font-src 'self'`, and a build needs no font host.
- **Logo and header.** A lens-and-brackets mark in the four logo colours the maintainer chose, the wordmark, the
  API status, and whether answers are on.
- **Background.** A dot grid, concentric rings fading out from the top right, and soft glows in the logo colours.
- **Layout.** A hero line beside the ingest card, the index report below them, the thread beside a list of its
  sources, and the composer under the thread. The "Why this answer" drawer stays under its answer.
- **Loaders.** The six ingest phases shown as done, running or waiting, with a moving bar on the running one; a
  spinner on a busy button; streamed text with a cursor, or placeholder lines before the first text; placeholder
  rows while the drawer loads.
- **Motion.** One entrance per block, a marker under the hero line, bars that grow, and numbers that count up, all
  only where the reader allows motion.
- **Screenshots.** The six in `docs/screenshots/` are taken again from the running stack.

## Out of scope

- Any API change. The redesign shows only what `/health`, `/repos/current`, the answer stream and the ledger row
  already report.
- Further pages or routes, and a side sheet for the drawer (design decision 6).
- A theme switch. The theme follows the reader's system setting, as it does today.

Assumptions taken as defaults:
- A count-up runs once per new value, for 1.2 s. That is a parameter, not a measurement.
- Long mono text wraps inside its line, except in code panels and tables, which scroll inside their own box.

## Impact

- Dependencies: `@fontsource-variable/instrument-sans` and `@fontsource-variable/jetbrains-mono`, 5.3.0, both
  OFL-1.1. They hold the font files the app serves. Nothing else is added.
- API spend: none. CI minutes: the same jobs; the web tests grow.
- Files: `web/` only, plus the six screenshots and this change. The coverage floors stay where they are.
