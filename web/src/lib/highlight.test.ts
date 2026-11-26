import { afterEach, describe, expect, it, vi } from "vitest";

import { highlight, languageOf } from "./highlight";

// Shiki's core fails to load once, as a chunk can when the server is restarted with a new build.
vi.mock("shiki/core", async (importOriginal) => {
  const shiki = await importOriginal<typeof import("shiki/core")>();
  let calls = 0;
  return {
    ...shiki,
    createHighlighterCore: (...args: Parameters<typeof shiki.createHighlighterCore>) => {
      calls += 1;
      if (calls === 1) return Promise.reject(new Error("a chunk failed to load"));
      return shiki.createHighlighterCore(...args);
    },
  };
});

describe("highlight", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("loads again after a failed load", async () => {
    await expect(highlight(["x = 1"], "python")).rejects.toThrow("a chunk failed to load");

    const { tokens } = await highlight(["x = 1"], "python");

    expect(tokens.map((line) => line.map((token) => token.content).join(""))).toEqual(["x = 1"]);
  });

  it("names the language by extension", () => {
    expect(languageOf("app/auth.py")).toBe("python");
    expect(languageOf("web/src/OrderList.tsx")).toBe("tsx");
    expect(languageOf("config/settings.YML")).toBe("yaml");
    expect(languageOf("Makefile")).toBeNull();
    expect(languageOf(".env.example")).toBeNull();
    expect(languageOf("notes/data.xyz")).toBeNull();
  });

  it("colours a line in every language it bundles", async () => {
    // Shiki stops colouring a line once 500 ms have passed on the clock. A language's first line also compiles its
    // grammar's patterns, and a loaded machine can take longer than that over them. The clock stands still here, so
    // a slow run cannot cost a sample its colours.
    vi.spyOn(Date, "now").mockReturnValue(0);
    // One file per extension the chips know, each with a line its grammar splits into more than one colour.
    const samples: Array<[file: string, language: string, line: string]> = [
      ["app/auth.py", "python", "def f(x): return 1"],
      ["web/api.js", "javascript", "const x = 1;"],
      ["web/api.mjs", "javascript", "export const x = 1;"],
      ["web/api.cjs", "javascript", "module.exports = { x: 1 };"],
      ["web/List.jsx", "jsx", "const x = <b>1</b>;"],
      ["web/api.ts", "typescript", "const x: number = 1;"],
      ["web/api.mts", "typescript", "export const x: number = 1;"],
      ["web/api.cts", "typescript", "const x: number = 1;"],
      ["web/List.tsx", "tsx", "const x = <b>1</b>;"],
      ["web/package.json", "json", '{"x": 1}'],
      ["config/settings.yaml", "yaml", "x: 1"],
      ["config/ci.yml", "yaml", "x: 1"],
      ["api/pyproject.toml", "toml", "x = 1"],
      ["README.md", "markdown", "- run `make check` first"],
      ["scripts/smoke.sh", "shellscript", 'echo "$x"'],
      ["scripts/smoke.bash", "shellscript", 'echo "$x"'],
    ];
    for (const [file, language, line] of samples) {
      expect(languageOf(file), file).toBe(language);
      const { tokens } = await highlight([line], languageOf(file)!);
      expect(tokens.map((row) => row.map((token) => token.content).join("")), file).toEqual([line]);
      expect(new Set(tokens[0].map((token) => token.color)).size, file).toBeGreaterThan(1);
    }
    // Ten grammars load here for the first time, so a slow machine gets more than the default five seconds.
  }, 20_000);
});
