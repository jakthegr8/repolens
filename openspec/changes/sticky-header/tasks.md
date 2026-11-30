# Tasks: sticky-header

The failing tests are committed before the code that makes them pass.

## 1. The sticky header (PR `feat/sticky-header`)

- [x] 1.1 Write the failing tests first: in `web/src/app/page.test.tsx`, "keeps the header at the top while the page
  scrolls"; in `web/src/app/layout.test.tsx`, "leaves room under the sticky header"; in
  `web/src/components/Sources.test.tsx`, "sticks below the page's header on wide screens". verify: they fail, and
  the Notes quote the failures.
- [x] 1.2 Make the header sticky, move the Sources panel's offset below it, and set the root's scroll padding (design
  decisions 1 to 4). verify: `make check` passes, and in a browser the header stays in view while the page scrolls,
  in light and dark on a wide screen, with the Sources panel below it and a focused control clear of it, and on a
  phone-width screen it scrolls with the page.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `sticky-header`, and
  `make spec` passes.

## Notes

- 2026-11-30, drafted at the maintainer's request to keep the top banner in view while the page scrolls.
- 2026-11-30, task 1.1, checked on the maintainer's machine: the three tests failed as they should, finding none of
  the classes they look for:
  - "keeps the header at the top while the page scrolls": "expected [ 'flex', 'flex-wrap', …(15) ] to deeply equal
    ArrayContaining{…}";
  - "leaves room under the sticky header": "expected [ '' ] to deeply equal ArrayContaining{…}";
  - "sticks below the page's header on wide screens": "expected [ 'flex', 'flex-col', 'gap-4', …(11) ] to deeply
    equal ArrayContaining{…}".
- 2026-11-30, task 1.2, found while building: the design's two notes. The header now sticks from 1024 px wide.
- 2026-11-30, task 1.2, checked on the same machine:
  - `make check` passes: 13 spec items in strict mode, 531 API tests with 2 skipped (95.22%), 207 web tests, and no
    leaks.
  - In a browser, on the dev server, against a stand-in API that reports answers on and the spend near its limit: at
    1024 and 1280 px wide the header holds at 12 to 66 px through a long scroll, in light and dark, and a control
    scrolled into view stops at 96 px, below it; at 1000 and 375 px the header scrolls with the page.
  - Not seen in a browser: the Sources panel's new offset, which shows only beside an answer. Its test checks the
    offset; the deployed demo is the place to see it.
- 2026-11-30, review by the reviewer agent:
  - **Should-fix, fixed.** The header's height was measured without its pills; with them it wraps below 1024 px and
    would have overrun the room left under it at `sm`. Measured again, and the breakpoint moved to `lg`.
  - **Note.** The layout test checks the class, not that 96 px clears the header; the browser check above measured
    that.

