# Proposal: dissolve-same-commit

## Why

CI on `main` failed twice on 2026-11-30, at `d3f9fe8` and `b6c311b`, on one web test: "brings the report back whole
when the ingest fails mid-dissolve" found 200 particles where it expects none. PR #93 had passed the same check with
the same tree (`73d89a8`), and the test passed 15 runs in a row on the maintainer's machine. The test is flaky; the
code it covers has a real gap.

`Dissolve` removes its particle layer, and undoes the card's fade, in a `useEffect` cleanup. React runs that cleanup
in a later task than the commit that brings the report back. The test checks in between when the runner is slow, and
in a browser a frame can paint the report back with the particles still over it.

## What Changes

- **The dissolve's cleanup runs in the commit that brings the children back.** `Dissolve` uses a layout effect, so
  the particle layer goes and the fade is undone before the browser paints the report again. Starting a dissolve
  moves into the commit too: the particles and the fade start in the frame where the report starts to go.
- **A test pins it on any machine.** `web/src/components/Dissolve.test.tsx` counts the particles from a layout
  effect, in the commit that brings the children back.

## Capabilities

### Modified Capabilities

- `web-ui`: a failed ingest brings the report back with no particle left over it, from the first frame it shows.

## Out of Scope

- Any change to how the dissolve looks or how long it runs.
- Retrying flaky tests in CI.

## Impact

- API spend: none. New dependencies: none. CI minutes: none to speak of: one test of a few milliseconds.
