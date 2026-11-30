# Design: dissolve-same-commit

## Context

`web/src/components/Dissolve.tsx` shows its children until `gone` turns true. Then an effect scatters 200 particles
in a fixed layer over the card, fades the card, and after 800 ms removes the layer and drops the children. When
`gone` turns false again, the effect's cleanup removes the layer, clears the timer and cancels the fade.
`IngestPanel` sets `gone` while an ingest of another source runs, so a failed ingest turns it false.

The effect is a `useEffect`. React commits the render that brings the report back, then runs passive effects'
cleanups in a later task. Between the two, the page holds the report and the failure note, and still the particles.

## Decisions

### 1. A layout effect

`Dissolve`'s effect becomes `useLayoutEffect`. React runs a layout effect's cleanup during the commit, before it runs
any layout effect and before the browser paints. The layer is gone and the fade undone in the commit that brings the
children back. The effect's body runs in the commit too: it reads the card's box and starts the particles and the
fade before that frame paints.

- Rejected: waiting in the test, with `vi.waitFor` around the count. CI would pass, but a frame could still show
  particles over the returned report.
- Rejected: removing the layer during render. Render stays free of side effects, and React may render more than once
  before it commits.

`Dissolve` is a client component. React 19 runs no effect on the server and no longer warns about layout effects
there.

### 2. A test that does not depend on timing

A `Frame` component placed after the `Dissolve` counts the particles in its own layout effect, which runs in every
commit. React runs the cleanups of changed layout effects before it runs any layout effect. With the fix, the count
in the commit that brings the children back is 0. With a passive cleanup it is 200, however fast the machine is.

- Rejected: repeating the IngestPanel test until it fails. It passed every run on a fast machine.
