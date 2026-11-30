# Design: sticky-header

## Context

The home page (`web/src/app/page.tsx`) opens with a `<header>`: a rounded bar with a translucent background and a
backdrop blur, holding the logo and wordmark, the API's status, the month's spend and the theme switch. On wide
screens the chat's Sources panel (`web/src/components/Sources.tsx`) is already sticky, at `top-6`. The particle layer
of the dissolve is a fixed layer at `z-index: 40`, and the demo video opens in a modal `<dialog>`, in the browser's
top layer.

## Decisions

### 1. CSS sticky positioning on the header

The header gets `lg:sticky lg:top-3 lg:z-30`: sticky from 1024 px wide. It stays in the page's flow, so nothing
below it moves, and it needs no script.

- Rejected: `position: fixed`. It takes the header out of the flow, so the page would need a spacer of the header's
  height, which changes as the header wraps.
- Rejected: a scroll listener that toggles a class. It runs script on every scroll for what CSS does alone.

### 2. Above the content, below the particles and the dialog

`z-30` puts the header above the page's cards. The dissolve's particles, at 40, still fly over it, and the demo
video's modal dialog sits in the top layer, above everything.

- Rejected: a higher index. Nothing else needs to pass under the particles or over the header.

### 3. The Sources panel sticks below the header

The panel's sticky offset moves from `lg:top-6` to `lg:top-24`, so on wide screens it stops below the header instead
of sliding under it.

- Rejected: leaving it at `top-6`. Its top would sit under the header while the page scrolls.

### 4. Scroll padding on the root

`<html>` gets `lg:scroll-pt-24`: from 1024 px wide, where the header sticks, the browser stops 96 px below the
window's top when it scrolls to a focused control or an in-page link, clear of the header. Keyboard focus then never
lands hidden behind it (WCAG 2.2, 2.4.11).

- Rejected: no padding. A control reached with Tab could scroll into place under the header.

## Found while building

- 2026-11-30: the first build made the header sticky on every screen, with `scroll-pt-36` below 640 px. In a browser
  at 375 px wide, the header wrapped to three rows and stood 136 px tall with the API unavailable, and a control
  focused after scrolling stopped 4 px under it. The live page shows three status pills there, so it would be taller
  still. The header now sticks only from 640 px wide, where it is one row of 54 px, and scrolls with the page on a
  phone; the scroll padding applies from 640 px too.
  - Rejected: a larger padding on phones. The header would still cover a sixth of the screen or more.
- 2026-11-30, from the review: the 54 px above was measured with the API unavailable, which hides two of the header's
  pills. Measured again against a stand-in API with answers on and the spend near its limit, the longest text the
  header shows: 138 px tall at 640 and 768 px wide, 100 px at 900 px, and one row of 54 px from 1024 px up. At
  `sm` the header would have overrun the 96 px of room left under it. It now sticks from 1024 px (`lg`), as the
  Sources panel already did, and the scroll padding applies from there too.

