# Design: theme-switch

The page already has two themes (web-redesign, design decision 1). The dark one shows where the system asks for
it: every `dark:` class, and three blocks of `web/src/app/globals.css`, sit behind `prefers-color-scheme: dark`.
This change lets the reader's choice decide, and keeps the system's setting as the default.

## Decisions

### 1. The choice is one attribute, and one variant reads it

The choice is `data-theme="light"` or `data-theme="dark"` on `<html>`. With no such attribute, nothing is chosen.

`globals.css` defines Tailwind's `dark` variant itself, once, with `@custom-variant`. It applies in two cases:
- under `[data-theme="dark"]`;
- under `prefers-color-scheme: dark`, except under `[data-theme="light"]`.

So every `dark:` class the components already carry follows the choice, and no component changes for it. The
three hand-written dark blocks, for the ground, `marker` and `skeleton`, move from their media query to
`@variant dark`, which applies the same two cases. The stylesheet then names `prefers-color-scheme` once, in the
variant.

Following the system needs no script: with no attribute, the media query decides, as it did before.

Tried on 2026-11-27 with the installed Tailwind 4.3.3, before any of this was written into the app. Compiled with
this variant, `dark:bg-black` gave one rule under `[data-theme="dark"]` and one under the media query with
`:not([data-theme="light"], [data-theme="light"] *)`, and `@variant dark` gave the same two inside a base rule and
inside an `@utility`. The stylesheet test of decision 5 keeps that true.

### 2. The choice is kept in `localStorage`, and a script in `<head>` applies it

A stored choice has to be on `<html>` before the body paints, or a reload would show the system's theme first.
The layout renders one inline script in `<head>`. It reads `localStorage` and sets the attribute. It runs before
the body is parsed, and it is part of the prerendered shell.

The other way was a cookie that the layout reads, and it does not fit. The app runs with `cacheComponents`, and
`cookies()` in the root layout fails there. Tried on 2026-11-27 with Next.js 16.4.6, on the development server:
"Next.js encountered runtime data during prerendering. `cookies()`, `headers()`, `params`, or `searchParams`
accessed outside of `<Suspense>` prevents the route from being prerendered". The ways out it offers are a
`<Suspense>` above the whole document or a blocking route, and both give up the shell the page prerenders today.

The script sets an attribute that React did not render. `<html>` therefore carries `suppressHydrationWarning`,
which covers that one element's own attributes and nothing below it.

The Content-Security-Policy does not change. It already allows inline scripts, because Next.js hydrates with them.

### 3. Only a theme is taken from storage

The key is `repolens-theme`. `localStorage` belongs to an origin, and on `localhost` another app may have used
the same port, so the name is the app's own and the script takes only `light` or `dark`. Any other value leaves
`<html>` without the attribute, and the system's setting applies.

Storage can refuse access. The script and the switch each catch that one failure. The script then leaves the
page with the system's setting. The switch still sets the attribute, so the choice holds until the page loads
again.

### 4. Two buttons, and the theme itself marks the one in use

The switch is a group named "Theme" with two buttons, Light and Dark. Each says whether it is the one in use with
`aria-pressed`.

The look of the button in use comes from the theme, through `dark:` classes, and not from the component's state.
So it is right in the first paint, before React runs. The server sees neither the storage nor the system's
setting, so it renders no `aria-pressed`. In the browser the component reads the theme with
`useSyncExternalStore`, and follows later changes of the attribute and of the system's setting.

Without JavaScript the buttons do nothing, and the page follows the system's setting, as it did before.

The button in use is `sage-900` with white text in the light theme, and `sage-100` with `sage-950` text in the
dark one. The other is `sage-600` on the switch's `sage-50` ground, or `sage-400` on `sage-950`. The contrast
test's list gains the two pairs it lacks.

### 5. What the tests can and cannot show

- `web/src/app/globals.test.ts` compiles the real stylesheet with the installed Tailwind. It checks that a
  `dark:` class comes out as the two rules of decision 1, that each dark style of the ground, `marker` and
  `skeleton` stands once in the block of each case, and that the stylesheet names `prefers-color-scheme` once.
- `web/src/lib/theme.test.ts` runs the script's own text in jsdom: a stored theme, a value that is not one, and
  storage that refuses access.
- `web/src/components/ThemeSwitch.test.tsx` covers the switch: the system's setting, a choice, a change of the
  system's setting, refused storage, and the server's render.
- `web/src/app/layout.test.tsx` and `web/src/app/page.test.tsx` check that the script is in `<head>` and the
  switch in the header.

jsdom applies no stylesheet, so no test sees a colour change. Task 1.5 checks the page in a browser.
