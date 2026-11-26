# Tasks: web-redesign

One group, one pull request, from the branch `feat/web-redesign`. Each task writes its failing test first and
commits it, then the code that makes it pass.

## 1. The redesign

- [x] 1.1 The contrast test reads the app's tokens: `palette()` takes `globals.css` after Tailwind's `theme.css`,
  and `globals.css` defines the `sage`, `lens`, `ember` and `sun` scales (design decision 1).
  verify: `web/src/lib/contrast.test.ts` ("reads the app's own tokens").
- [x] 1.2 The motion check: `lib/motion.ts` finds an `animate-` class without `motion-safe:` in the components, and
  the theme defines the animations (design decision 5).
  verify: `web/src/lib/motion.test.ts` ("every animation is motion-safe", "flags an unguarded animation").
- [x] 1.3 The count-up hook `lib/useCountUp.ts` (design decision 5).
  verify: `web/src/lib/useCountUp.test.tsx` ("counts up to the value", "shows the value at once without motion").
- [x] 1.4 Self-hosted fonts: add the two font packages, import them in `layout.tsx`, name the families in the
  theme, and turn mono ligatures off (design decision 2). `lib/fonts.ts` finds a remote font in a stylesheet.
  verify: `web/src/lib/fonts.test.ts` ("loads the fonts from the app itself", "flags a remote font").
- [x] 1.5 The frame: the ground and background pattern in `globals.css`, the body colours, the logo and favicon,
  the header with the status and "Claude answers on", the hero line, and the health badge, search-only banner and
  cost footer in the new colours (design decisions 3, 4 and 6). The contrast pairs follow every class.
  verify: `web/src/app/layout.test.tsx`, `web/src/app/page.test.tsx` ("shows the header with the logo"),
  `web/src/lib/contrast.test.ts` ("every text pair meets AA"), and `make web-lint web-types web-test`.

- [x] 1.6 The ingest card and the index report: the six phases, the Indexing button, the revision, embedder, four
  counts that count up, skips by reason and flags in words (design decisions 6 and 7).
  verify: `web/src/components/IngestPanel.test.tsx` ("shows the phases of a running ingest", "shows an unknown
  phase as text only", "shows the served index", "names an unknown flag kind as sent", and the existing cases).
- [x] 1.7 The thread: each turn as a card, its steps, the running line, the streamed text with its cursor or the
  placeholder lines, and the Ask button's "Answering" state (design decision 7).
  verify: `web/src/components/Chat.test.tsx` ("shows placeholders before the first text", "shows a cursor while text
  streams", "shows no loader once a turn ends", and the existing cases).
- [x] 1.8 The sources list beside the thread (design decision 9).
  verify: `web/src/components/Sources.test.tsx` ("groups citations by file", "shows nothing without citations").
- [x] 1.9 Answers and citation chips in the new style: tinted chips, the dark code panel with its "Checked against
  the index" label, and a warm tint on a not-found answer.
  verify: `web/src/components/Answer.test.tsx` and `web/src/components/CitationChip.test.tsx`.
- [x] 1.10 The drawer as a panel: section labels, the chunk table with score bars, the usage table, the cost and
  timing tiles with count-ups, and placeholder rows while it loads.
  verify: `web/src/components/WhyThisAnswer.test.tsx` ("shows placeholder rows while loading", and the existing
  cases).
- [x] 1.11 Check the page in the running stack: light and dark themes, 1440 px and 390 px wide, and reduced motion.
  verify: the Notes record what was checked live, and how: the hero's contrast over the pattern, measured per pixel
  at 390 px and 1440 px in both themes; the font files loading from the app's own origin with no CSP error; no
  horizontal overflow at 390 px; and no running animation under reduced motion.
- [x] 1.12 Take the six screenshots again (design decision 10).
  verify: the README's two images and the four others show the redesign, checked by eye in the Notes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `web-redesign`, and
  `make spec` passes.
- Pull request #40 (`web-review-fixes`) also modifies "Text meets WCAG AA contrast". Whichever change archives
  second rewrites its MODIFIED block as the union of both: #40's two sentences and its scenarios on mixed themes and
  quotes beside a class string, and this change's tokens sentence and "The app's own tokens resolve". verify:
  `make spec` passes after both archives.
- Once #40 is merged, export its `literals()` and `componentPaths()` from `contrast.ts` and use them in `motion.ts`
  and the motion and font tests, which repeat them today. verify: `make web-test` passes.

## Notes

- 2026-11-27, drafted at the maintainer's request to build the redesign drawn on the design canvas. No model is
  called by this change, so nothing is "checked live" against a model; "checked live" below means in a browser
  against the running stack.
- 2026-11-27, found while building: the frame (task 1.5) moved the page ground from white to `sage-50`, and the old
  zinc text that the screens still used fell below AA on it, such as the steps' `zinc-500` at about 4.4:1. A page
  half in the old style would fail the contrast requirement, so the two planned groups became one, landing as one
  pull request.
- 2026-11-27, existing test cases whose assertions changed, and why. In `IngestPanel.test.tsx`, "shows progress
  until ready", "shows a running ingest" and "shows a failed ingest" read the counts from the new tiles, the skips
  from their list and the flags in words, because the one-line summaries "9 files, 24 chunks, 2 skipped",
  "Skipped: ..." and "Flags: ..." are gone. In `Chat.test.tsx`, "takes one question at a time" expects the busy
  button to say "Answering", and "asks a question and shows the streamed answer" also checks the sources list. In
  `page.test.tsx`, "shows the search-only banner when the API has no key" and "still renders when the API is
  degraded or cannot be reached" also check that the header does not say "Claude answers on". In
  `contrast.test.ts`, "fails on a colour it cannot resolve" pairs its fake text class with `dark:text-sage-400`,
  since the zinc pairs it borrowed are gone.
- 2026-11-27, review. The reviewer agent found no blocker. A two-lens critique of the change, run after the code was
  written, found one blocker, now fixed: the spec said a count-up always starts from zero, and the hook counts on
  from the number shown. Its other findings are folded into the spec, the design notes, the tests and this file.
- 2026-11-27, task 1.11 checked live, in Playwright's Chromium, against the compose stack built from this branch,
  serving `tiny-shop`:
  - Contrast of the hero over the pattern, the lowest of every pixel under each line, with the text hidden:

    | Theme, width | Eyebrow | Headline | Lead |
    |---|---|---|---|
    | Light, 1440 px | 7.62:1 | 13.43:1 | 4.61:1 |
    | Dark, 1440 px | 5.93:1 | 12.94:1 | 6.00:1 |
    | Light, 390 px | 6.93:1 | 13.10:1 | 4.84:1 |
    | Dark, 390 px | 4.93:1 | 12.38:1 | 6.46:1 |

  - Both font files loaded with status 200 from `localhost:3000/_next/static/media/`, and the console showed no
    error and no CSP report.
  - `scrollWidth` equalled the viewport at 1440 px and at 390 px.
  - With reduced motion, `document.getAnimations()` was empty after load; without it, it held `rise`, `mark` and
    `pulse-ring`.
  - Found and fixed on the way: the eyebrow at 4.49:1 (design decision 4), a divider above the drawer's first part,
    a long path breaking inside a name on a phone, and one count tile per row at 390 px.
- 2026-11-27, task 1.12 done: the six screenshots taken again at 1280 by 800, as JPEG at quality 82, from the same
  stack. Four keyed questions were asked for them, about $0.07 at list prices, and one keyless one, with the API
  restarted without a key through a compose override and then restored.
