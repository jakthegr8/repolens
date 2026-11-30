# Design: sticky-header

## Context

The home page (`web/src/app/page.tsx`) opens with a `<header>`: a rounded bar with a translucent background and a
backdrop blur, holding the logo and wordmark, the API's status, the month's spend and the theme switch. On wide
screens the chat's Sources panel (`web/src/components/Sources.tsx`) is already sticky, at `top-6`. The particle layer
of the dissolve is a fixed layer at `z-index: 40`, and the demo video opens in a modal `<dialog>`, in the browser's
top layer.

## Decisions

### 1. CSS sticky positioning on the header

The header gets `sticky top-3 z-30`. It stays in the page's flow, so nothing below it moves, and it needs no script.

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

`<html>` gets `scroll-pt-36 sm:scroll-pt-24`: when the browser scrolls to a focused control or an in-page link, it
stops that far below the window's top, clear of the header. The narrow-screen value is larger because the header
wraps to more rows there. Keyboard focus then never lands hidden behind the header (WCAG 2.2, 2.4.11).

- Rejected: no padding. A control reached with Tab could scroll into place under the header.
