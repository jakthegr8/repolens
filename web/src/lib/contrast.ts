// The contrast test's list of text colour pairs, and the code that checks them against the installed Tailwind
// palette (m3-quality's design.md, decision 10). Only the test imports this module.
// The pairs compare flat colours. Text over the page's background pattern was measured in the browser instead
// (web-redesign's tasks.md, the Notes of task 1.11).

import ts from "typescript";

/**
 * A text colour class as a component writes it, and the background it sits on. A background with `dark:` is in
 * the dark theme. A text class without `dark:` and with no `dark:` twin on its element shows in both themes, so it
 * needs a pair on each.
 */
export type Pair = { text: string; on: string; where: string };

export const PAIRS: Pair[] = [
  // The redesign's frame (web-redesign). The light ground is bg-sage-50, the dark one dark:bg-sage-950.
  { text: "text-sage-900", on: "bg-sage-50", where: "page text on the ground" },
  { text: "text-sage-700", on: "bg-sage-50", where: "the hero's eyebrow, over the patterned ground" },
  { text: "text-sage-900", on: "bg-white", where: "the answers-on pill" },
  { text: "text-sage-600", on: "bg-sage-50", where: "the hero's eyebrow and lead, the cost footer, checking the API" },
  { text: "text-emerald-800", on: "bg-emerald-50", where: "the health badge, ok" },
  { text: "text-amber-900", on: "bg-amber-50", where: "the health badge, degraded; answer notices; the spend near its limit" },
  { text: "text-rose-800", on: "bg-rose-50", where: "the health badge, unavailable; the spend over its limit; the account banner" },
  { text: "text-lens-800", on: "bg-lens-50", where: "the search-only banner, the example button" },
  { text: "dark:text-sage-100", on: "dark:bg-sage-950", where: "page text on the ground" },
  { text: "dark:text-sage-100", on: "dark:bg-sage-900", where: "the answers-on pill" },
  { text: "dark:text-sage-400", on: "dark:bg-sage-950", where: "the hero's eyebrow and lead, the cost footer, checking the API" },
  { text: "dark:text-emerald-300", on: "dark:bg-emerald-950", where: "the health badge, ok" },
  { text: "dark:text-amber-200", on: "dark:bg-amber-950", where: "the health badge, degraded; answer notices; the spend near its limit" },
  { text: "dark:text-rose-200", on: "dark:bg-rose-950", where: "the health badge, unavailable; the spend over its limit; the account banner" },
  { text: "dark:text-lens-300", on: "dark:bg-lens-950", where: "the search-only banner, the example button" },
  // The theme switch (theme-switch): its option in use is filled, and the other sits on the switch's own ground,
  // sage-50 or dark:sage-950, which the pairs above already cover.
  { text: "text-white", on: "bg-sage-900", where: "the theme switch's option in use" },
  { text: "dark:text-sage-950", on: "dark:bg-sage-100", where: "the theme switch's option in use" },
  // The ingest card and the index report: white cards, sage-900 cards in the dark theme.
  { text: "text-sage-600", on: "bg-white", where: "labels, notes and phase notes on cards" },
  { text: "text-sage-700", on: "bg-white", where: "the ingest's status line" },
  { text: "text-sage-900", on: "bg-sage-100", where: "the revision chip" },
  { text: "placeholder:text-sage-600", on: "bg-sage-50", where: "input placeholders" },
  { text: "text-white", on: "bg-lens-700", where: "filled buttons" },
  { text: "text-white", on: "hover:bg-lens-800", where: "filled buttons, hovered" },
  { text: "text-lens-700", on: "bg-white", where: "the Index button's arrow chip" },
  { text: "text-rose-700", on: "bg-white", where: "errors on cards" },
  { text: "text-amber-800", on: "bg-white", where: "an ingest already running" },
  { text: "dark:text-sage-400", on: "dark:bg-sage-900", where: "labels, notes and phase notes on cards" },
  { text: "dark:text-sage-400", on: "dark:bg-sage-850", where: "tile labels" },
  { text: "dark:text-sage-300", on: "dark:bg-sage-900", where: "the ingest's status line" },
  { text: "dark:text-sage-100", on: "dark:bg-sage-900", where: "card text" },
  { text: "dark:text-sage-100", on: "dark:bg-sage-850", where: "the revision chip, tile numbers" },
  { text: "dark:placeholder:text-sage-400", on: "dark:bg-sage-950", where: "input placeholders" },
  { text: "dark:text-sage-950", on: "dark:bg-lens-400", where: "filled buttons" },
  { text: "dark:text-sage-950", on: "dark:hover:bg-lens-300", where: "filled buttons, hovered" },
  { text: "dark:text-lens-400", on: "dark:bg-sage-950", where: "the Index button's arrow chip" },
  { text: "dark:text-rose-300", on: "dark:bg-sage-900", where: "errors on cards" },
  { text: "dark:text-amber-300", on: "dark:bg-sage-900", where: "an ingest already running" },
  // The thread: white turn cards and composer, sage-900 in the dark theme.
  { text: "text-lens-800", on: "bg-white", where: "a turn's running line" },
  { text: "dark:text-lens-300", on: "dark:bg-sage-900", where: "a turn's running line" },
  // Answers and citation chips. The cited lines sit on a dark panel in both themes.
  { text: "text-sage-900", on: "bg-sage-100", where: "code blocks in answers" },
  { text: "text-lens-800", on: "hover:bg-lens-100", where: "citation chips and the example button, hovered" },
  { text: "dark:text-lens-300", on: "dark:hover:bg-lens-900", where: "citation chips and the example button, hovered" },
  { text: "text-sage-100", on: "bg-sage-950", where: "cited lines" },
  { text: "text-sage-400", on: "bg-sage-950", where: "cited line numbers" },
  { text: "text-sage-300", on: "bg-sage-950", where: "the cited lines' permalink and notes" },
  { text: "text-emerald-300", on: "bg-sage-950", where: "the cited lines' check label" },
  { text: "text-sage-100", on: "dark:bg-sage-950", where: "cited lines" },
  { text: "text-sage-400", on: "dark:bg-sage-950", where: "cited line numbers" },
  { text: "text-sage-300", on: "dark:bg-sage-950", where: "the cited lines' permalink and notes" },
  { text: "text-emerald-300", on: "dark:bg-sage-950", where: "the cited lines' check label" },
  // A chunk's lines in the "Why this answer" drawer sit on the same dark panel, with marked words.
  { text: "text-sage-100", on: "bg-sun-800", where: "words a chunk's lines share with the question" },
  // The "Why this answer" button: white, or sage-900 in the dark theme, with teal text on hover.
  { text: "hover:text-lens-800", on: "bg-white", where: "the Why this answer button, hovered" },
  { text: "dark:hover:text-lens-300", on: "dark:bg-sage-900", where: "the Why this answer button, hovered" },
  // The demo dialog's close button, hovered: its grey glyph on a tinted circle.
  { text: "text-sage-600", on: "hover:bg-sage-100", where: "the demo dialog's close button, hovered" },
  { text: "dark:text-sage-400", on: "dark:hover:bg-sage-800", where: "the demo dialog's close button, hovered" },
];

// WCAG 2 AA for normal text.
const AA = 4.5;

/** The `--color-*` values of Tailwind's theme.css, by name, such as `zinc-500` or `white`. */
export function palette(css: string): Map<string, string> {
  const colours = new Map<string, string>();
  for (const [, name, value] of css.matchAll(/--color-([a-z]+(?:-\d+)?):\s*([^;]+);/g)) colours.set(name, value.trim());
  return colours;
}

const decode = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const encode = (c: number) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);
const clip = (c: number) => Math.min(1, Math.max(0, c));

/**
 * The linear-light sRGB channels of a hex or `oklch()` value, or null for any other form. Channels outside the
 * sRGB gamut are clipped, as browsers show them on sRGB screens.
 */
function linear(value: string): [number, number, number] | null {
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(value);
  if (hex) {
    const digits = hex[1].length === 3 ? [...hex[1]].map((digit) => digit + digit).join("") : hex[1];
    const [r, g, b] = [0, 2, 4].map((at) => decode(parseInt(digits.slice(at, at + 2), 16) / 255));
    return [r, g, b];
  }
  const oklch = /^oklch\(([\d.]+)%\s+([\d.]+)\s+([\d.]+|none)\)$/.exec(value);
  if (!oklch) return null;
  // OKLCH to OKLab to linear sRGB, with the matrices of Björn Ottosson's OKLab definition.
  const lightness = Number(oklch[1]) / 100;
  const chroma = Number(oklch[2]);
  const hue = oklch[3] === "none" ? 0 : (Number(oklch[3]) * Math.PI) / 180;
  const a = chroma * Math.cos(hue);
  const b = chroma * Math.sin(hue);
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    clip(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
    clip(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
    clip(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s),
  ];
}

/** The sRGB hex a value shows as, such as `#71717b` for zinc-500. */
export function hex(value: string): string {
  const channels = linear(value);
  if (!channels) throw new Error(`not a colour this test reads: ${value}`);
  return `#${channels.map((c) => Math.round(255 * encode(c)).toString(16).padStart(2, "0")).join("")}`;
}

const variants = (token: string) => token.split(":").slice(0, -1);
const utility = (token: string) => token.split(":").at(-1) ?? token;
const theme = (token: string) => (variants(token).includes("dark") ? "dark" : "light");

// The variants a colour may carry here. Anything else, such as a breakpoint, changes which colour shows where.
const TEXT_VARIANTS = new Set(["dark", "hover", "placeholder"]);
const BACKGROUND_VARIANTS = new Set(["dark", "hover"]);

/** The palette value a class names, or null when it cannot be resolved: an opacity suffix, an unknown variant. */
function resolve(token: string, kind: "text" | "bg", colours: Map<string, string>): string | null {
  const allowed = kind === "text" ? TEXT_VARIANTS : BACKGROUND_VARIANTS;
  if (!variants(token).every((variant) => allowed.has(variant))) return null;
  const name = utility(token).slice(kind.length + 1);
  return utility(token).startsWith(`${kind}-`) ? (colours.get(name) ?? null) : null;
}

function luminance(value: string): number | null {
  const channels = linear(value);
  return channels && 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

/**
 * Each pair that mixes the themes, cannot be resolved or falls below 4.5:1, named with its ratio. A `dark:` text
 * class never shows on a light-theme background, so such a pair would vouch for nothing.
 */
export function check(pairs: Pair[], colours: Map<string, string>): string[] {
  const problems: string[] = [];
  for (const { text, on, where } of pairs) {
    if (theme(text) === "dark" && theme(on) === "light") {
      problems.push(`${text} on ${on} (${where}): a dark-theme text class on a light-theme background`);
      continue;
    }
    const fore = resolve(text, "text", colours);
    const back = resolve(on, "bg", colours);
    const y1 = fore === null ? null : luminance(fore);
    const y2 = back === null ? null : luminance(back);
    if (y1 === null || y2 === null) {
      problems.push(`${text} on ${on} (${where}): cannot be resolved`);
      continue;
    }
    const ratio = (Math.max(y1, y2) + 0.05) / (Math.min(y1, y2) + 0.05);
    if (ratio < AA) problems.push(`${text} on ${on} (${where}): ${ratio.toFixed(2)}:1, below ${AA}:1`);
  }
  return problems;
}

// A text colour class, named or not: text-zinc-500, text-white, text-zinc-500/50, text-current, text-[#123].
const TEXT_COLOUR = /^text-(white|black|transparent|current|inherit|[a-z]+-\d{2,3}|\[.*\])(\/\S*)?$/;
const NAMED_TEXT_COLOUR = /^text-(white|black|[a-z]+-\d{2,3})$/;

/** The component files among paths under src/, tests left out, with "/" whichever separator the platform used. */
export function componentPaths(paths: string[]): string[] {
  return paths
    .map((path) => path.replaceAll("\\", "/"))
    .filter((path) => /^(components|app)\//.test(path) && path.endsWith(".tsx") && !path.endsWith(".test.tsx"));
}

/**
 * The text of each string literal in a TSX source, in order, with the pieces of a template joined into one. It
 * reads them with TypeScript's parser: a quote in a comment or in an element's text is not a string, and matching
 * quotes by pattern would let one hide the class string beside it.
 */
function literals(source: string): string[] {
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isStringLiteralLike(node)) found.push(node.text);
    if (ts.isTemplateExpression(node)) {
      found.push([node.head.text, ...node.templateSpans.map((span) => span.literal.text)].join(" "));
    }
    ts.forEachChild(node, visit);
  };
  visit(ts.createSourceFile("component.tsx", source, ts.ScriptTarget.Latest, false, ts.ScriptKind.TSX));
  return found;
}

/**
 * Each text colour class in the components that the pairs do not cover, and each class that cannot be resolved:
 * an opacity suffix or utility, an arbitrary value, or an unknown variant. The classes of one string literal are
 * taken as one element's. `disabled:opacity-*` is allowed, since WCAG exempts inactive controls from contrast.
 * It cannot see a class name assembled from pieces, and it does not look at background classes: a background is
 * checked only where a pair names it.
 */
export function scan(files: Record<string, string>, pairs: Pair[]): string[] {
  const listed = new Set(pairs.map((pair) => `${pair.text} ${theme(pair.on)}`));
  const role = (token: string) => variants(token).filter((variant) => variant !== "dark").join(":");
  const problems: string[] = [];
  for (const [file, source] of Object.entries(files)) {
    for (const literal of literals(source)) {
      const tokens = literal.split(/\s+/);
      const texts = tokens.filter((token) => TEXT_COLOUR.test(utility(token)));
      for (const token of tokens) {
        if (utility(token).startsWith("opacity-") && token !== `disabled:${utility(token)}`) {
          problems.push(`${file}: ${token} cannot be resolved`);
        }
        if (!texts.includes(token)) continue;
        if (!NAMED_TEXT_COLOUR.test(utility(token)) || !variants(token).every((v) => TEXT_VARIANTS.has(v))) {
          problems.push(`${file}: ${token} cannot be resolved`);
          continue;
        }
        const twin = texts.some((other) => theme(other) === "dark" && role(other) === role(token));
        const needed = theme(token) === "dark" ? ["dark"] : twin ? ["light"] : ["light", "dark"];
        for (const wanted of needed) {
          if (!listed.has(`${token} ${wanted}`)) problems.push(`${file}: ${token} has no pair on a ${wanted} background`);
        }
      }
    }
  }
  return problems;
}
