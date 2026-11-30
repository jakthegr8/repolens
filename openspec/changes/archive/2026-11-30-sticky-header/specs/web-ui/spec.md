## ADDED Requirements

### Requirement: The header stays at the top while the page scrolls

On screens at least 1024 px wide, the home page's header SHALL stick to the top of the window while the page scrolls,
above the page's content and below the browser's top layer. On a narrower screen it SHALL scroll with the page. On
wide screens the Sources panel SHALL stick below the header. Where the header sticks, the page SHALL leave room under
it when the browser scrolls to a focused control or an in-page link.

#### Scenario: The header sticks

- **WHEN** the home page is rendered
- **THEN** its header is positioned sticky at the top from 1024 px wide, with a stacking order above the page's
  content, and is not sticky below that width
- **AND** `web/src/app/page.test.tsx` ("keeps the header at the top while the page scrolls") proves it

#### Scenario: Focus is not hidden under the header (negative)

- **WHEN** the browser scrolls to a focused control or an in-page link, on a screen where the header sticks
- **THEN** it stops clear of the header, because the root element sets a top scroll padding larger than the header
- **AND** `web/src/app/layout.test.tsx` ("leaves room under the sticky header") proves it

#### Scenario: The Sources panel sticks below the header

- **WHEN** the Sources panel shows on a wide screen
- **THEN** its sticky offset places it below the header, not under it
- **AND** `web/src/components/Sources.test.tsx` ("sticks below the page's header on wide screens") proves it
