# Tasks: home-polish

Three groups, one pull request each.

## 1. Suggested questions (PR `feat/suggested-questions`)

- [x] 1.1 Write the failing tests first:
  - `api/tests/ingest/test_suggestions.py`: the rules, the order and the limit, and segment matching;
  - `api/tests/ingest/test_pipeline.py`: the report returns the index's suggestions;
  - `web/src/components/Chat.test.tsx`: "offers the index's suggestions until the first question" and "asks a
    suggestion when it is clicked";
  - `web/src/app/page.test.tsx`: the neutral placeholder;
  - `web/src/components/IngestPanel.test.tsx`: the panel passes the index's suggestions on, and none for an index
    made before them.

  verify: they fail, and the Notes quote the failures.
- [x] 1.2 Compute and store the suggestions, return them in the report, and offer them in the composer (design
  decisions 1 to 3). verify: `make check` passes.

## 2. This month's spend (PR `feat/spend-this-month`)

- [x] 2.1 Write the failing tests first: `api/tests/test_spend.py` (this month's sum, last month left out, the limit
  and a blank one), and `web/src/app/page.test.tsx` and `web/src/components/Chat.test.tsx` (the header's spend, and
  the refresh after an answer). verify: they fail, and the Notes quote the failures.
- [x] 2.2 Add `GET /spend`, the `REPOLENS_SPEND_LIMIT_USD` setting and its compose wiring, and the header's spend
  (design decisions 4 and 5). verify: `make check` passes.

## 3. A replaced index's report dissolves (PR `feat/dissolve-replaced-index`)

- [x] 3.1 Write the failing tests first, in `web/src/components/IngestPanel.test.tsx`: a different source dissolves
  the served report, the same source keeps it, a failed ingest brings it back, and reduced motion removes it at
  once. verify: they fail, and the Notes quote the failures.
- [x] 3.2 Add the dissolve (design decision 6). verify: `make check` passes, and a production build shows the
  particles in a browser.

## Workflow follow-up

- Archive this change once all three groups are merged. verify: `openspec list` no longer shows `home-polish`, and
  `make spec` passes.

## Notes

- 2026-11-28, drafted at the maintainer's request for suggested questions, the spend beside "Claude answers on",
  and a dissolve when a different repository is indexed.
- 2026-11-28, task 1.1, checked on the maintainer's machine at `2f17d0d`. Every new test failed as it should:
  - `test_suggestions.py`: "No module named 'repolens.ingest.suggestions'";
  - the two page tests: the placeholder was still "How are passwords hashed?";
  - the two chat tests and the two panel tests: no suggestion buttons, and no `onSuggestions` call.
- 2026-11-28, task 1.2, checked on the same machine: the ingest tests pass, 15 of 15, and the chat, page, panel,
  workspace and contrast tests pass, 55 of 55. The suggestion buttons use contrast pairs already listed.
- 2026-11-28, review of group 1 by the reviewer agent: no blocker. Fixed:
  - **Should-fix.** The composer's requirement had no negative scenario; it now has "No suggestions to offer",
    with its test.
  - **Should-fix.** `docs/api-reference.md` matched the API rule. Documentation now takes no part in the rules.
  - **Should-fix.** No test covered the workspace passing the suggestions to the chat; one does now.
  - **Note.** A clicked suggestion wiped a typed draft; it keeps it now.
  - **Note.** No API test covered an older index; one does now.

  The two new tests that should fail did, at `084aecf`: the docs case, and the draft. The other three passed on
  arrival, since they pin what already worked.
- 2026-11-28, task 2.1, checked on the maintainer's machine at `4ed3657`. "shows no spend when it cannot be read"
  passed on arrival, since it pins an absence. The others failed as they should:
  - the three `test_spend.py` tests: `/spend` answered 404;
  - the page's first test: the page asked `/health` only;
  - "shows this month's spend beside Claude answers on": no spend in the header;
  - "refreshes the page after an answer": the router was never called.
- 2026-11-28, task 2.2, checked on the same machine: the spend and health tests pass, 7 of 7, mypy passes over 91
  files, and the web tests pass, 175 of 175. The pill uses contrast pairs already listed. The demo's limit reaches
  the API from `deploy/demo.conf` through `compose.demo.yml`; locally it comes from `.env.local`.
- 2026-11-28, review of group 2 by the reviewer agent: no blocker.
  - **Should-fix, fixed.** `REPOLENS_SPEND_LIMIT_USD=inf` passed validation, and `/spend` then failed to encode
    it. The setting now refuses infinity. A test covers `inf`, `nan`, `-1` and `twenty`, which all stop start-up,
    as other bad settings do. Only `inf` failed before the fix, at the test commit.
  - **Notes, no change.** The month boundary does not depend on the session's time zone. A string `cost_usd`
    would fail the sum, but the ledger writes only numbers or null. The ledger has no index on `created_at`, which
    is fine at this scale. `router.refresh()` also runs after a failed run, which is harmless.
- 2026-11-28, task 3.1, checked on the maintainer's machine at `4e5d86d`. "keeps the served report while its own
  source is indexed" passed on arrival, since it pins what already happened. The others failed as they should:
  - "dissolves the served report when another source is indexed": no particles ("expected 0 to be greater than
    50");
  - "brings the served report back when the new ingest fails" and "removes the served report at once for reduced
    motion": the report never went ("expected <dt …(1)></dt> to be null").
- 2026-11-28, task 3.2, found while building (design decision 6): the particles are elements animated with the Web
  Animations API, not a canvas. Two cases the first build missed got their tests first, at `6534c2a`, and both
  failed as they should:
  - "brings the report back whole when the ingest fails mid-dissolve": the report's fade was never undone
    ("expected "vi.fn()" to be called at least once");
  - "shows no served report when the page opens during a replacement": the report showed, then dissolved on load
    ("expected <dt …(1)></dt> to be null").
- 2026-11-28, review of group 3 by the reviewer agent, at `135fcd7`: one blocker, fixed.
  - **Blocker.** The particles had no `fill`, so one whose animation ended before its layer went snapped back to
    full opacity over the report. The stand-in for `animate` hid it. A test came first, at `4f9f6fd`, and failed as
    it should ("expected false to be true"): each particle must hold its faded end, and end within the layer's
    0.8 s. They do now.
  - **Should-fix.** Tasks 3.1 and 3.2 were unticked and had no Notes. These are the Notes.
  - **Notes, no change.** Tailwind emits the four colour variables because other code uses them. The layer is fixed
    in place, so a scroll during the 0.8 s leaves the particles behind. The report holds nothing that takes focus.
    The content security policy does not govern `element.animate` or styles set from script.

  A second pass, on the component at `80a874c`: no finding.
- 2026-11-28, task 3.2, checked on the maintainer's machine at `80a874c`: `make check` passes, with 478 API tests and
  181 web tests. A production build ran in Chromium against a stand-in API:
  - 200 particles in the four theme colours: none visible at 0 ms, all by 280 ms, none from 700 ms;
  - the layer and the report gone by 950 ms, under a note naming `/sources/tiny-shop`;
  - a failed ingest brings the report back at full opacity, also when it fails about 0.4 s into the dissolve;
  - a page opened during a replacement shows no report and no particles;
  - a finished ingest shows the new index's report.

  The first production build showed the particles too faint to see, since each faded from its first frame. They now
  fade in, stay solid for the first part of their flight, then fade. The mid-dissolve failure and the page opened
  during a replacement were checked on the build before that last change, which does not touch their code. Not
  checked: Firefox and Safari, and reduced motion in a browser, which has its test.
