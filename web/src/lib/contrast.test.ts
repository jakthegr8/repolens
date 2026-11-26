// @vitest-environment node
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { check, componentPaths, hex, PAIRS, palette, scan } from "./contrast";

// The palette Tailwind actually installed, as OKLCH and hex values, then the app's own tokens from the global
// stylesheet's theme, which add to it and win on a shared name.
const colours = palette(
  readFileSync(createRequire(import.meta.url).resolve("tailwindcss/theme.css"), "utf8") +
    readFileSync(fileURLToPath(new URL("../app/globals.css", import.meta.url)), "utf8"),
);

/** Every .tsx file under src/components and src/app, tests left out, keyed by its path under src/. */
function components(): Record<string, string> {
  const src = fileURLToPath(new URL("../", import.meta.url));
  const paths = readdirSync(src, { recursive: true, encoding: "utf8" }).filter(
    (path) => /^(components|app)\//.test(path) && path.endsWith(".tsx") && !path.endsWith(".test.tsx"),
  );
  return Object.fromEntries(paths.map((path) => [path, readFileSync(src + path, "utf8")]));
}

describe("contrast", () => {
  it("converts the palette to sRGB", () => {
    expect(hex(colours.get("zinc-500")!)).toBe("#71717b");
    expect(hex(colours.get("white")!)).toBe("#ffffff");
    // Outside the sRGB gamut, so clipped, as browsers on sRGB screens show it.
    expect(hex(colours.get("rose-600")!)).toBe("#ec003f");
  });

  it("reads the app's own tokens", () => {
    expect(hex(colours.get("sage-50")!)).toBe("#f5f6f3");
    expect(hex(colours.get("sage-900")!)).toBe("#121614");
    expect(hex(colours.get("lens-700")!)).toBe("#00706b");
    expect(hex(colours.get("ember-500")!)).toBe("#ff7f1f");
    expect(hex(colours.get("sun-400")!)).toBe("#ffcf36");
  });

  it("every text pair meets AA", () => {
    const sources = components();
    expect(Object.keys(sources)).toEqual(
      expect.arrayContaining(["app/layout.tsx", "app/page.tsx", "components/Chat.tsx", "components/WhyThisAnswer.tsx"]),
    );

    expect([...scan(sources, PAIRS), ...check(PAIRS, colours)]).toEqual([]);
  });

  it("flags a low-contrast pair", () => {
    expect(check([{ text: "text-zinc-400", on: "bg-white", where: "a caption" }], colours)).toEqual([
      "text-zinc-400 on bg-white (a caption): 2.63:1, below 4.5:1",
    ]);
  });

  it("fails on a colour it cannot resolve", () => {
    const fake = [
      '<p className="text-teal-600 dark:text-teal-300">a</p>',
      '<p className="text-zinc-500/50 dark:text-sage-400">b</p>',
      '<i className="opacity-50">c</i>',
      '<b className="md:text-zinc-900">d</b>',
    ].join("\n");

    expect(scan({ "Fake.tsx": fake }, PAIRS)).toEqual([
      "Fake.tsx: text-teal-600 has no pair on a light background",
      "Fake.tsx: dark:text-teal-300 has no pair on a dark background",
      "Fake.tsx: text-zinc-500/50 cannot be resolved",
      "Fake.tsx: opacity-50 cannot be resolved",
      "Fake.tsx: md:text-zinc-900 cannot be resolved",
    ]);
    expect(check([{ text: "text-zinc-500/50", on: "bg-white", where: "a note" }], colours)).toEqual([
      "text-zinc-500/50 on bg-white (a note): cannot be resolved",
    ]);
  });

  it("refuses a pair that puts a dark-theme text class on a light-theme background", () => {
    // 16:1 apart, so only the mix of themes can fail it. No element shows this pairing.
    expect(check([{ text: "dark:text-zinc-900", on: "bg-zinc-100", where: "a mistyped pair" }], colours)).toEqual([
      "dark:text-zinc-900 on bg-zinc-100 (a mistyped pair): a dark-theme text class on a light-theme background",
    ]);
    // The other way round is real: a text class with no dark twin shows in both themes.
    expect(check([{ text: "text-zinc-100", on: "dark:bg-zinc-900", where: "cited lines" }], colours)).toEqual([]);
  });

  it("reads class strings past apostrophes and comments", () => {
    const fake = [
      "export const Fake = ({ tone }: { tone: string }) => (",
      "  <p>",
      '    {/* it\'s */} <span className="text-teal-600">it\'s</span>',
      "    {/* a `stray` tick */} <b className={`font-bold ${tone} text-teal-700`}>b</b> {`don't`}",
      "  </p>",
      ");",
    ].join("\n");

    expect(scan({ "Fake.tsx": fake }, PAIRS)).toEqual([
      "Fake.tsx: text-teal-600 has no pair on a light background",
      "Fake.tsx: text-teal-600 has no pair on a dark background",
      "Fake.tsx: text-teal-700 has no pair on a light background",
      "Fake.tsx: text-teal-700 has no pair on a dark background",
    ]);
  });

  it("finds the components whichever way their paths are separated", () => {
    const paths = [
      "components\\Chat.tsx",
      "components/Chat.test.tsx",
      "components\\Chat.test.tsx",
      "lib/chat.ts",
      "app\\api\\ask\\route.ts",
      "app/page.tsx",
      "app\\layout.tsx",
    ];
    expect(componentPaths(paths)).toEqual(["components/Chat.tsx", "app/page.tsx", "app/layout.tsx"]);
  });
});
