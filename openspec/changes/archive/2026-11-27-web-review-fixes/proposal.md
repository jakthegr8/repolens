# Proposal: web-review-fixes

## Why

A review of the merged "Why this answer" drawer and contrast test (m3-quality, group 5) found five small faults.
None stops a reader today. Two of them change what the page and the test promise, so the web-ui spec has to say
so:
- a ledger row that never arrived left the drawer saying "Loading…" for good, and opening it again did not retry;
- the contrast check passed a listed pair that no element can show, so an entry in the list could vouch for
  nothing.

## What Changes

- **The drawer's load has a limit.** The drawer waits 10 s for the row, a design parameter. After that it says
  the record took too long to load, and opening the drawer again tries again.
- **A listed pair must be one a page can show.** The contrast check fails a pair that puts a `dark:` text class on
  a background with no `dark:`.
- **The scan reads string literals.** It finds them with TypeScript's parser instead of matching quotes, so an
  apostrophe in a comment or in an element's text cannot hide the class string beside it.
- **Two fixes that change no requirement:**
  - the "Why this answer" button names the drawer in `aria-controls` only while the drawer is in the page;
  - the contrast test's file filter accepts either path separator.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: a new requirement, "The drawer's load has a time limit", gives the time limit and the retry, and
  "Why this answer" stays as it is. "Text meets WCAG AA contrast" gains the rule on mixed themes and the rule on
  how class strings are read.

## Out of Scope

- Cancelling a load when the drawer closes or the page goes away. A load that finishes while the drawer is closed
  keeps its row or its error.
- Class names assembled from pieces, which the scan still cannot see. Its comment already says so.
- Background classes that no pair names.
- A time limit on the page's other requests.

## Assumptions Taken as Defaults

- 10 s is long enough for a ledger row, which is one read by id. It is a parameter, not a measurement.
- The reader's browser has `AbortSignal.timeout()`. The app targets the browsers Next.js 16 supports: Chrome 111,
  Edge 111, Firefox 111 and Safari 16.4.
- The components stay in `.tsx` files that TypeScript's parser reads.

## Impact

- Code: `web/src/components/WhyThisAnswer.tsx`, `web/src/lib/contrast.ts`, and their tests.
- Dependencies: none new. `contrast.ts` imports `typescript`, already a development dependency for the type check.
  Only the test imports that module.
- API spend: none. CI minutes: no new job; the web job gains five tests.
- No change to the API or to the event contract.
