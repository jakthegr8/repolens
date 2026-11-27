# Spec Delta: web-ui

## ADDED Requirements

### Requirement: The reader chooses the theme

The header SHALL offer a choice of the light or the dark theme. Until the reader chooses, the page SHALL follow
the system's colour scheme. A choice SHALL change every themed style at once, SHALL be kept in the browser, and
SHALL apply before the first paint on a later load. A stored value that is not a theme, or storage that cannot
be used, SHALL leave the system's setting in charge on load.

#### Scenario: Before any choice

- **GIVEN** nothing is chosen, and the system asks for the dark scheme
- **WHEN** the switch runs in the browser
- **THEN** it marks Dark as the theme in use, and marks Light when the system's setting changes to light
- **AND** `web/src/components/ThemeSwitch.test.tsx` ("shows the system's theme until the reader chooses") proves
  it

#### Scenario: The reader chooses

- **GIVEN** a page showing the light theme
- **WHEN** the reader chooses Dark
- **THEN** `<html>` carries `data-theme="dark"`, `repolens-theme` holds `dark`, and the switch marks Dark
- **AND** `web/src/components/ThemeSwitch.test.tsx` ("switches the page and keeps the choice") proves it

#### Scenario: Every dark style follows the choice

- **WHEN** the global stylesheet is compiled with the installed Tailwind
- **THEN** a `dark:` class, the ground, the hero's marker and the placeholder lines each apply under
  `data-theme="dark"`, and under the system's dark scheme only where `data-theme="light"` is absent
- **AND** `web/src/app/globals.test.ts` ("every dark style follows the reader's choice") proves it

#### Scenario: The page loads again

- **GIVEN** `repolens-theme` holds `dark`
- **WHEN** the script in the page's `<head>` runs
- **THEN** `<html>` carries `data-theme="dark"` before the body is parsed
- **AND** `web/src/lib/theme.test.ts` ("applies the stored choice") and `web/src/app/layout.test.tsx` ("runs the
  theme script before the body") prove it

#### Scenario: A stored value that is not a theme (negative)

- **GIVEN** `repolens-theme` holds `blue`
- **WHEN** the script runs
- **THEN** `<html>` carries no `data-theme`, so the system's setting applies
- **AND** `web/src/lib/theme.test.ts` ("ignores a value that is not a theme") proves it

#### Scenario: Storage refuses access (negative)

- **GIVEN** a browser that refuses access to its storage
- **WHEN** the script runs, and when the reader then chooses Dark
- **THEN** neither throws, and the choice still sets `data-theme="dark"` for this load
- **AND** `web/src/lib/theme.test.ts` ("leaves the page alone when storage refuses access") and
  `web/src/components/ThemeSwitch.test.tsx` ("still switches when storage refuses access") prove it

#### Scenario: The server's render

- **WHEN** the server renders the page
- **THEN** the header holds the group "Theme" with the buttons Light and Dark, and neither says it is in use,
  because the server sees neither the storage nor the system's setting
- **AND** `web/src/app/page.test.tsx` ("shows the theme switch in the header") and
  `web/src/components/ThemeSwitch.test.tsx` ("marks neither theme on the server") prove it
