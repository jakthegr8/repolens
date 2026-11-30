# Tasks: sticky-header

The failing tests are committed before the code that makes them pass.

## 1. The sticky header (PR `feat/sticky-header`)

- [ ] 1.1 Write the failing tests first: in `web/src/app/page.test.tsx`, "keeps the header at the top while the page
  scrolls"; in `web/src/app/layout.test.tsx`, "leaves room under the sticky header"; in
  `web/src/components/Sources.test.tsx`, "sticks below the page's header on wide screens". verify: they fail, and
  the Notes quote the failures.
- [ ] 1.2 Make the header sticky, move the Sources panel's offset below it, and set the root's scroll padding (design
  decisions 1 to 4). verify: `make check` passes, and in a browser the header stays in view while the page scrolls,
  in light and dark on a wide screen, with the Sources panel below it and a focused control clear of it, and on a
  phone-width screen it scrolls with the page.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `sticky-header`, and
  `make spec` passes.

## Notes

- 2026-11-30, drafted at the maintainer's request to keep the top banner in view while the page scrolls.
