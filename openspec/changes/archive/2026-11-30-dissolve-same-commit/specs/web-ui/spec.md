## MODIFIED Requirements

### Requirement: A replaced index's report dissolves

When an ingest of a different source starts while an index is served, the served index's report SHALL dissolve
into particles and go, and a note SHALL name the index that still answers. A failed ingest SHALL bring the report
back whole, even during the dissolve, with no particle left over it from the first frame it shows; an ingest of the
same source SHALL keep it; and a reader who asks for reduced motion SHALL see it go without particles. A page opened
while such an ingest runs SHALL show no served report and no particles.

#### Scenario: A different source

- **GIVEN** a served index
- **WHEN** an ingest of a different source starts
- **THEN** the served report dissolves and goes, and a note names the served index
- **AND** `web/src/components/IngestPanel.test.tsx` ("dissolves the served report when another source is indexed")
  proves it

#### Scenario: The same source (negative)

- **WHEN** an ingest of the served index's own source starts
- **THEN** the served report stays
- **AND** `web/src/components/IngestPanel.test.tsx` ("keeps the served report while its own source is indexed")
  proves it

#### Scenario: The new ingest fails

- **WHEN** the ingest of the different source fails
- **THEN** the served report comes back, not faded, even when the failure arrives during the dissolve, and the
  particles go in the same commit that brings it back
- **AND** `web/src/components/IngestPanel.test.tsx` ("brings the served report back when the new ingest fails" and
  "brings the report back whole when the ingest fails mid-dissolve") proves the report comes back, and
  `web/src/components/Dissolve.test.tsx` ("drops its particles in the same commit that brings its children back")
  proves the particles go in that commit

#### Scenario: Reduced motion

- **GIVEN** a reader who asks for reduced motion
- **WHEN** an ingest of a different source starts
- **THEN** the served report goes at once, with no particles
- **AND** `web/src/components/IngestPanel.test.tsx` ("removes the served report at once for reduced motion")
  proves it

#### Scenario: A page opened during the ingest (negative)

- **GIVEN** an ingest of a different source already running
- **WHEN** the page opens
- **THEN** the served report does not show, and no particles fly
- **AND** `web/src/components/IngestPanel.test.tsx` ("shows no served report when the page opens during a
  replacement") proves it
