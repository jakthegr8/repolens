# Design: web-redesign

The design was drawn first as three screens on a design canvas: start and index, an answer with citations, and
"Why this answer". This change builds those screens into the one page the app has, with the data the API already
reports.

## Decisions

### 1. The colour tokens are Tailwind theme scales in `globals.css`

`web/src/app/globals.css` adds four scales to Tailwind's theme with `@theme`, named so that a class reads like a
Tailwind colour (`text-sage-600`, `bg-lens-50`):

| Scale | Role | Steps |
|---|---|---|
| `sage` | neutrals with a green cast: ground, cards, lines, text | 50 `#F5F6F3` to 950 `#0B0F0D` |
| `lens` | teal: the primary colour, links, chips, the logo | 50 `#E6F4F3` to 950 `#0A2826`; the logo's 500 `#08BDB8` and 600 `#008C85` |
| `ember` | orange: the logo's handle, one tile, loader accents | 50 `#FFF2E9` to 950 `#2B1608`; the logo's 500 `#FF7F1F` |
| `sun` | yellow: the logo's glint, the hero marker, cited-chunk tags | 50 `#FFF6D6` to 950 `#2A2205`; the logo's 400 `#FFCF36` |

The four logo colours are the ones the maintainer chose: yellow `#FFCF36`, orange `#FF7F1F`, teal `#08BDB8` and
deep teal `#008C85`. They are for the logo and decoration only. Body text on light grounds uses `lens-700`
(`#00706B`) and `lens-800`, which pass AA, where the logo teals do not.

The light theme puts `sage-900` text on a `sage-50` ground and white cards. The dark theme puts `sage-100` text on a
`sage-950` ground and `sage-900` cards, with `lens-400` for links and filled buttons. Status colours stay Tailwind's
own: emerald for ok, amber for warnings, rose for errors. Every text pair is in the contrast test (decision 8).

- Rejected: CSS custom properties outside Tailwind's theme. The contrast test could not resolve the classes, and
  the components would mix two ways of styling.
- Rejected: arbitrary values such as `text-[#00706B]`. The contrast test refuses arbitrary values on purpose.

### 2. The fonts are self-hosted from npm packages

`layout.tsx` imports `@fontsource-variable/instrument-sans` and `@fontsource-variable/jetbrains-mono`, and the theme
sets `--font-sans` and `--font-mono` to their families, each with a system fallback. The build copies the font
files into the app, so pages load them from their own origin, and the CSP keeps `font-src 'self'`. Mono text turns
ligatures off, so code shows the characters it holds: JetBrains Mono would otherwise draw `->` as an arrow.

- Rejected: `next/font/google`. It downloads the fonts from Google during `next build`, so the image build and CI
  would depend on that host, and the font version would follow whatever Google serves that day.
- Rejected: a stylesheet link to a font host. The CSP forbids it, and every page load would reach a third party.

### 3. The logo is inline SVG

`components/Logo.tsx` draws the mark: a lens ring in deep teal over a teal tint, code brackets in teal, a yellow
glint and an orange handle. It is decorative, `aria-hidden`, beside the wordmark, which is the page's `h1`.
`app/icon.svg` is the same mark, so the browser tab shows it.

- Rejected: an image file in `public/`. It costs a request and cannot follow the theme.

### 4. The background is CSS on the page itself

`globals.css` draws the ground on `body`: a dot grid, concentric rings fading out from the top right, and soft
teal, yellow and orange glows, on `body::before`, fixed and behind the content, with dark-theme variants. The
pattern never sits over text: content is above it, on its own cards or on the plain ground.

- Rejected: decorative elements in `layout.tsx`. They would add markup to every render and every test.

### 5. Motion is opt-in per element, and checked

The theme defines the animations: an entrance rise, a slide, a marker sweep, bar growth, a shimmer, an
indeterminate sweep, a cursor blink, typing dots and a status pulse. A component uses one only behind
`motion-safe:`, so a reader who asks for reduced motion sees every element in its final state. `lib/motion.ts`
scans the components for an `animate-` class without `motion-safe:` and fails the test on one, the way the contrast
test fails on an unlisted colour.

Numbers count up through `lib/useCountUp.ts`: from zero to the value over 1.2 s, easing out, once per new value.
It returns the value at once when the reader asks for reduced motion, or when `matchMedia` or
`requestAnimationFrame` is missing, as in the test environment, so the existing tests still see final numbers. It
starts at zero only on the client, so a server render never shows a zero.

- Rejected: a motion library. It would be a dependency for a handful of keyframes.
- Rejected: counting with CSS `@property` counters. The number would live in generated content, which copy and
  paste and some screen readers miss.

### 6. One page, laid out in three bands

The page keeps its one route. The header holds the logo, the wordmark, the API status and the answers state. The
first band puts the hero line beside the ingest card. The second is the index report. The third puts the thread
beside its sources, with the composer under the thread and the session cost under that. Below 1024 px, the bands
stack. The "Why this answer" drawer stays inside its turn, as a panel under the answer.

- Rejected: a side sheet for the drawer. It would need focus management, and at laptop widths it covers the
  thread it explains.
- Rejected: separate routes for indexing and asking. The app serves one user and one index, and a second route adds
  navigation without adding anything to do.

### 7. Loaders use only the state the page already has

- Ingest: the attempt's `phase` places the six phases. The ones before it are done, it is running, and the ones
  after it wait. A phase outside the six marks none as running, and the status line names it as sent. The Index
  button is disabled while an attempt runs, and says "Indexing" beside a spinner.
- Answers: a turn that is not done shows its steps, then a running line. Its text so far ends with a cursor. Before
  any text, it shows two placeholder lines and says that citations are checked when the answer finishes. The Ask
  button is disabled while a turn runs, and says "Answering" beside a spinner.
- Drawer: while the row loads, three placeholder rows sit beside the "Loading…" text.

Every loader that carries meaning has text, so a reader without motion, or with a screen reader, loses nothing.

### 8. The contrast test reads the app's tokens too

`palette()` reads Tailwind's `theme.css`, then the `@theme` block of `globals.css`, so the app's scales resolve
like Tailwind's. The pairs list is rewritten for the new classes.

- Rejected: copying the token values into the test. They would drift from the stylesheet.

### 9. The sources list is computed in the page

`components/Sources.tsx` takes the answered turns, groups their citations by path, sorts each file's ranges by line
and drops repeats. It shows nothing while no answer cites anything.

- Rejected: an API field for it. The answers on the page already hold every citation.

### 10. The screenshots are taken again

The six files in `docs/screenshots/` keep their names and subjects, taken from the running stack after the
redesign, so the README's links and alt text stay right.
