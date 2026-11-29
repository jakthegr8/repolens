# Tasks: example-source

The failing test is committed before the code that makes it pass.

## 1. The example button (PR `feat/example-source`)

- [x] 1.1 Write the failing tests first: `web/src/app/api/example/route.test.ts` (the setting, blank, a foreign
  host), and in `web/src/components/IngestPanel.test.tsx` (the button fills the box and starts nothing, and no
  button without an example). verify: they fail, and the Notes quote the failures.
- [x] 1.2 Add the route, the button, the compose setting and the runbook's line (design decisions 1 to 3). verify:
  `make check` passes, and a production build shows the button fill the box.

## Workflow follow-up

- Archive this change once the group is merged. verify: `openspec list` no longer shows `example-source`, and
  `make spec` passes.

## Notes

- 2026-11-29, drafted at the maintainer's request for an example link in the Repository form.
- 2026-11-29, task 1.1, checked on the maintainer's machine at `2a4e830`. "shows no example when none is set or it
  cannot be read" passed on arrival, since it pins an absence. The others failed as they should:
  - the route's two tests: "Cannot find module './route'";
  - "fills the box with the operator's example, and indexes only on Index": no such button ("Unable to find
    role="button" and name "https://github.com/acme/tiny-shop"").

  The panel now makes one more request when it loads, so the older tests that count report requests leave that one
  out; their counts are unchanged.
- 2026-11-29, task 1.2, found while building: the route first carried `export const dynamic = "force-dynamic"`, and
  `next build` refused it ("Route segment config "dynamic" is not compatible with `nextConfig.cacheComponents`").
  `make check` builds nothing, so it had passed; the compose smoke in CI would have failed. The line is gone. The
  guard reads the request, so the route runs on each request.
- 2026-11-29, task 1.2, checked on the same machine at `5a74d72`: `make check` passes, with 478 API tests and 185 web
  tests. A production build, made without the setting and served with it, ran in Chromium:
  - `GET /api/example` answered the served value, trimmed, with `cache-control: no-store`, and 403 for a foreign
    `Host`;
  - the form showed "Example:" and the link under the box;
  - one press put the link in the box and removed the button, and no request went to `/api/repos`.
- 2026-11-29, review by the reviewer agent, at `d184b90`: one blocker, the `dynamic` line above, already fixed.
  - **Should-fix, fixed.** The tasks were unticked and the Notes quoted no failures. These are the Notes.
  - **Notes, fixed.** The no-example test now proves the route was asked. The contrast list names the example
    button beside the pairs it uses.
  - **Notes, no change.** The example is rendered as text and set as an input's value, never as a link. The guard
    fits a GET. The route reads one setting. The demo's overlay keeps the new variable, since Compose merges
    `environment` by key.
