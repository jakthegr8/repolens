# Proposal: theme-switch

## Why

The page has a light theme and a dark one, and shows whichever the system asks for. A reader cannot choose: on a
system set to light, the page cannot be read dark, or the other way round. The maintainer asked for a choice of
the dark or the light theme on the page.

## What Changes

- **A theme switch in the header,** with two options, Light and Dark. Choosing one changes the page at once.
- **The choice is kept in the browser,** and applied before the first paint when the page loads again, so a
  reload never shows the other theme first.
- **Until the reader chooses, the page follows the system's setting,** as it does today.
- **Every dark style follows the choice:** the `dark:` classes of every component, and the three dark blocks the
  global stylesheet writes by hand, for the ground, the hero's marker and the placeholder lines.

## Capabilities

### Modified Capabilities

- `web-ui`: the reader chooses the theme.

## Out of Scope

- **A third option that goes back to the system's setting.** The request was for dark or light. After a first
  choice the page keeps it until the reader chooses the other theme, or clears the site's data.
- **Keeping two open tabs in step.** A choice made in one tab reaches another when that one loads again.
- **New colours.** Both themes are the redesign's, unchanged.
- **The colours of the browser's own controls,** such as scrollbars. No `color-scheme` is set today, and none is
  set here.
- **The README's screenshots.** They were taken before the switch, so their header lacks it.

## Assumptions Taken as Defaults

- **The switch sits in the header,** after the status pills.
- **The choice is kept in `localStorage`,** under `repolens-theme`: in this browser, for this origin.
- **A stored value that is neither `light` nor `dark` is ignored.**

## Impact

- **Dependencies:** none.
- **Content-Security-Policy:** unchanged. The script that applies the choice is inline, and the policy already
  allows inline scripts, for Next.js's own.
- **Rendering:** the page's prerendered shell stays. Design decision 2 says why the choice is not a cookie.
- **Spend:** none. Nothing here calls a model.
