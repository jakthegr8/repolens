# Proposal: sticky-header

## Why

The maintainer asked for the top banner to stay in view while the page scrolls. It carries the API's status, whether
answers are on, this month's spend against its limit, and the theme switch; today it scrolls away with the page, and
a long answer pushes it far out of sight.

## What Changes

- **The header sticks to the top of the window** while the page scrolls, on screens at least 1024 px wide, above
  the page's content. On a narrower screen it scrolls with the page, as today. It keeps its
  translucent, blurred background, so content passing under it stays faintly visible and its text stays readable.
- **The Sources panel's own sticky offset moves below the header** on wide screens, where that panel is sticky too.
- **The page leaves room under the header** when the browser scrolls to a focused control or an in-page link, so
  neither stops hidden behind it.

## Capabilities

### Modified Capabilities

- `web-ui`: the home page's header stays at the top while the page scrolls.

## Out of Scope

- A header that hides when scrolling down and returns when scrolling up, or that shrinks once the page scrolls.
- Any change to what the header shows.

## Assumptions

- The header sticks from 1024 px wide (Tailwind's `lg`), where it fits one row. Below that it wraps to two or three
  rows, up to 138 px tall, so pinning it would cost more than it gives (see the design's notes found while building).

## Impact

- API spend: none. New dependencies: none. CI minutes: none to speak of: CSS classes and two test assertions.
