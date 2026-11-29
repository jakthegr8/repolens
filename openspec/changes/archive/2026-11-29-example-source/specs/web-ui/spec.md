## ADDED Requirements

### Requirement: The ingest form offers the operator's example

When the operator has set an example source, the Repository form SHALL show it as a button under the box. Pressing
the button SHALL put the example in the box and SHALL NOT start an ingest. The form SHALL show no such button when
no example is set, when the example cannot be read, or while the box already holds it. The web app SHALL serve the
example from `GET /api/example`, read from `WEB_EXAMPLE_SOURCE` on each request, behind the guard its other routes
use.

#### Scenario: The example fills the box

- **GIVEN** a deployment whose operator set an example source
- **WHEN** a visitor presses the example button
- **THEN** the box holds the example, the button goes, and no ingest starts until Index is pressed
- **AND** `web/src/components/IngestPanel.test.tsx` ("fills the box with the operator's example, and indexes only
  on Index") proves it

#### Scenario: No example (negative)

- **WHEN** no example is set, or the example cannot be read
- **THEN** the form shows no example button, and works as before
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows no example when none is set or it cannot be read")
  proves it

#### Scenario: The route reads the setting on each request

- **WHEN** `GET /api/example` is asked
- **THEN** it answers the trimmed `WEB_EXAMPLE_SOURCE`, or null when the setting is unset or blank, marked `no-store`
- **AND** `web/src/app/api/example/route.test.ts` ("answers the setting, trimmed, or null") proves it

#### Scenario: A foreign host (negative)

- **WHEN** `GET /api/example` arrives with a `Host` the web app does not serve
- **THEN** it is refused with 403, as the other routes refuse it
- **AND** `web/src/app/api/example/route.test.ts` ("refuses a host it does not serve") proves it
