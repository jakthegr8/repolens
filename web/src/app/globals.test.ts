// @vitest-environment node
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { compile } from "tailwindcss";
import { describe, expect, it } from "vitest";

const file = fileURLToPath(new URL("./globals.css", import.meta.url));
const source = readFileSync(file, "utf8");
const installed = createRequire(import.meta.url);

/** The CSS the installed Tailwind makes of the global stylesheet when these classes are in use, on one line. */
async function build(classes: string[]): Promise<string> {
  const compiler = await compile(source, {
    base: dirname(file),
    loadStylesheet: async (id, base) => {
      const path = id.startsWith(".") ? join(base, id) : installed.resolve(id === "tailwindcss" ? "tailwindcss/index.css" : id);
      return { path, base: dirname(path), content: readFileSync(path, "utf8") };
    },
  });
  return compiler.build(classes).replace(/\s+/g, " ");
}

// The two cases in which the dark theme shows (theme-switch, design decision 1).
const CHOSEN = ':where([data-theme="dark"], [data-theme="dark"] *)';
const SYSTEM_UNLESS_LIGHT = ':where(:not([data-theme="light"], [data-theme="light"] *))';
const SYSTEM = "@media (prefers-color-scheme: dark) { ";

/** For each place the value stands in the CSS, the case whose block holds it: "chosen", "system" or "none". */
function cases(css: string, value: string): string[] {
  return css
    .split(value)
    .slice(0, -1)
    .map((before) => {
      const chosen = before.lastIndexOf(`${CHOSEN} {`);
      const system = before.lastIndexOf(`${SYSTEM_UNLESS_LIGHT} {`);
      const at = Math.max(chosen, system);
      const since = before.slice(at);
      // The value is inside that block only if the block has opened more braces than it has closed.
      if (at < 0 || since.split("{").length <= since.split("}").length) return "none";
      if (chosen > system) return "chosen";
      // The system's case holds only in its media query, with nothing but the rule's subject between the two.
      const query = before.lastIndexOf(SYSTEM, at);
      return query >= 0 && !/[{}]/.test(before.slice(query + SYSTEM.length, at)) ? "system" : "none";
    });
}

// One value from each dark style the stylesheet writes by hand.
const OWN_DARK_STYLES = {
  "the ground's dots": "rgb(236 239 234 / 0.06)",
  "the ground's rings": "rgb(94 214 209 / 0.1)",
  "the ground's glows": "rgb(8 189 184 / 0.16)",
  "the hero's marker": "linear-gradient(rgb(255 207 54 / 0.35), rgb(255 207 54 / 0.35))",
  "the placeholder lines": "#1a211e 40%",
};

describe("the global stylesheet", () => {
  it("every dark style follows the reader's choice", async () => {
    const css = await build(["dark:bg-sage-950", "marker", "skeleton"]);
    const rule = "{ background-color: var(--color-sage-950); }";

    // A dark: class applies where the reader chose the dark theme, and where the system asks for it unless the
    // reader chose the light one.
    expect(css).toContain(`.dark\\:bg-sage-950${CHOSEN} ${rule}`);
    expect(css).toContain(`${SYSTEM}.dark\\:bg-sage-950${SYSTEM_UNLESS_LIGHT} ${rule} }`);

    // The stylesheet asks about the system's scheme in that one variant only, and each dark style of its own
    // comes out twice: once in the block of each case.
    expect(source.match(/prefers-color-scheme/g)).toHaveLength(1);
    for (const [what, value] of Object.entries(OWN_DARK_STYLES)) {
      expect(cases(css, value), what).toEqual(["chosen", "system"]);
    }
  });

  it("tells a dark style that stands outside both cases", () => {
    const css = [
      `a${CHOSEN} { color: red; }`,
      `${SYSTEM}a${SYSTEM_UNLESS_LIGHT} { color: red; } }`,
      // After a case's block has closed, in the system's media query with no regard for the choice, and under the
      // system's selector with no media query.
      "b { color: blue; }",
      `${SYSTEM}c { color: blue; } }`,
      `d${SYSTEM_UNLESS_LIGHT} { color: blue; }`,
    ].join(" ");

    expect(cases(css, "red")).toEqual(["chosen", "system"]);
    expect(cases(css, "blue")).toEqual(["none", "none", "none"]);
  });
});
