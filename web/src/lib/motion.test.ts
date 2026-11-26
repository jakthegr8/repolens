// @vitest-environment node
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { animations, scanMotion } from "./motion";

// Tailwind's theme, then the app's, as the build sees them.
const theme =
  readFileSync(createRequire(import.meta.url).resolve("tailwindcss/theme.css"), "utf8") +
  readFileSync(fileURLToPath(new URL("../app/globals.css", import.meta.url)), "utf8");

/** Every .tsx file under src/components and src/app, tests left out, keyed by its path under src/. */
function components(): Record<string, string> {
  const src = fileURLToPath(new URL("../", import.meta.url));
  const paths = readdirSync(src, { recursive: true, encoding: "utf8" })
    .map((path) => path.replaceAll("\\", "/"))
    .filter((path) => /^(components|app)\//.test(path) && path.endsWith(".tsx") && !path.endsWith(".test.tsx"));
  return Object.fromEntries(paths.map((path) => [path, readFileSync(src + path, "utf8")]));
}

describe("motion", () => {
  it("every animation is motion-safe", () => {
    const defined = animations(theme);
    // The app's own animations (web-redesign, design decision 5), beside Tailwind's spin.
    for (const name of ["spin", "rise", "grow", "mark", "shimmer", "sweep", "blink", "dot", "pulse-ring"]) {
      expect(defined, name).toContain(name);
    }

    expect(scanMotion(components(), defined)).toEqual([]);
  });

  it("flags an unguarded animation", () => {
    const fake = [
      '<i className="animate-spin" />',
      '<i className="hover:animate-rise" />',
      '<i className="motion-safe:animate-wobble" />',
      '<i className="motion-safe:animate-spin motion-reduce:animate-none" />',
      "<p>It's a quote in text, not a class: animate-spin</p>",
    ].join("\n");

    expect(scanMotion({ "Fake.tsx": fake }, animations(theme))).toEqual([
      "Fake.tsx: animate-spin needs motion-safe:",
      "Fake.tsx: hover:animate-rise needs motion-safe:",
      "Fake.tsx: motion-safe:animate-wobble names no animation in the theme",
    ]);
  });
});
