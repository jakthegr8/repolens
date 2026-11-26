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

- [ ] 1.6 The ingest card and the index report: the six phases, the Indexing button, the revision, embedder, four
  counts that count up, skips by reason and flags in words (design decisions 6 and 7).
  verify: `web/src/components/IngestPanel.test.tsx` ("shows the phases of a running ingest", "shows an unknown
  phase as text only", "shows the served index", "names an unknown flag kind as sent", and the existing cases).
- [ ] 1.7 The thread: each turn as a card, its steps, the running line, the streamed text with its cursor or the
  placeholder lines, and the Ask button's "Answering" state (design decision 7).
  verify: `web/src/components/Chat.test.tsx` ("shows placeholders before the first text", "shows a cursor while text
  streams", "shows no loader once a turn ends", and the existing cases).
- [ ] 1.8 The sources list beside the thread (design decision 9).
  verify: `web/src/components/Sources.test.tsx` ("groups citations by file", "shows nothing without citations").
- [ ] 1.9 Answers and citation chips in the new style: tinted chips, the dark code panel with its "Checked against
  the index" label, and a warm tint on a not-found answer.
  verify: `web/src/components/Answer.test.tsx` and `web/src/components/CitationChip.test.tsx`.
- [ ] 1.10 The drawer as a panel: section labels, the chunk table with score bars, the usage table, the cost and
  timing tiles with count-ups, and placeholder rows while it loads.
  verify: `web/src/components/WhyThisAnswer.test.tsx` ("shows placeholder rows while loading", and the existing
  cases).
- [ ] 1.11 Check the page in the running stack: light and dark themes, 1440 px and 390 px wide, and reduced motion.
  verify: the Notes record what was checked live, and how.
- [ ] 1.12 Take the six screenshots again (design decision 10).
  verify: the README's two images and the four others show the redesign, checked by eye in the Notes.

## Workflow follow-up

- Archive this change once it is merged. verify: `openspec list` no longer shows `web-redesign`, and
  `make spec` passes.

## Notes

- 2026-11-27, drafted at the maintainer's request to build the redesign drawn on the design canvas. No model is
  called by this change, so nothing is "checked live" against a model; "checked live" below means in a browser
  against the running stack.
- 2026-11-27, found while building: the frame (task 1.5) moved the page ground from white to `sage-50`, and the old
  zinc text that the screens still used fell below AA on it, such as the steps' `zinc-500` at about 4.4:1. A page
  half in the old style would fail the contrast requirement, so the two planned groups became one, landing as one
  pull request.
