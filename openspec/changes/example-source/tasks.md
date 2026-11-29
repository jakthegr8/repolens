# Tasks: example-source

The failing test is committed before the code that makes it pass.

## 1. The example button (PR `feat/example-source`)

- [ ] 1.1 Write the failing tests first: `web/src/app/api/example/route.test.ts` (the setting, blank, a foreign
  host), and in `web/src/components/IngestPanel.test.tsx` (the button fills the box and starts nothing, and no
  button without an example). verify: they fail, and the Notes quote the failures.
- [ ] 1.2 Add the route, the button, the compose setting and the runbook's line (design decisions 1 to 3). verify:
  `make check` passes, and a production build shows the button fill the box.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `example-source`, and
  `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request for an example link in the Repository form.
