// @vitest-environment node
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { remoteFonts } from "./fonts";

const read = (relative: string) => readFileSync(fileURLToPath(new URL(relative, import.meta.url)), "utf8");
const packageCss = (name: string) => readFileSync(createRequire(import.meta.url).resolve(name), "utf8");

describe("fonts", () => {
  it("loads the fonts from the app itself", () => {
    const layout = read("../app/layout.tsx");
    const globals = read("../app/globals.css");

    expect(layout).toContain('import "@fontsource-variable/instrument-sans";');
    expect(layout).toContain('import "@fontsource-variable/jetbrains-mono";');
    expect(globals).toMatch(/--font-sans:\s*"Instrument Sans Variable",/);
    expect(globals).toMatch(/--font-mono:\s*"JetBrains Mono Variable",/);
    // The packages' own stylesheets point at their bundled files, which the build serves from the app.
    expect(
      remoteFonts({
        "app/layout.tsx": layout,
        "app/globals.css": globals,
        "instrument-sans": packageCss("@fontsource-variable/instrument-sans"),
        "jetbrains-mono": packageCss("@fontsource-variable/jetbrains-mono"),
      }),
    ).toEqual([]);
  });

  it("flags a remote font", () => {
    expect(
      remoteFonts({
        "a.css": '@import url("https://fonts.googleapis.com/css2?family=Inter");',
        "b.css": "@font-face { font-family: X; src: url(//cdn.example.com/x.woff2); }",
        "c.tsx": '<link rel="stylesheet" href="https://fonts.example.com/x.css" />',
        "d.css": "@font-face { font-family: Y; src: url(./files/y.woff2) format('woff2'); }",
      }),
    ).toEqual(["a.css: https://fonts.googleapis.com/css2?family=Inter", "b.css: //cdn.example.com/x.woff2", "c.tsx: https://fonts.example.com/x.css"]);
  });
});
