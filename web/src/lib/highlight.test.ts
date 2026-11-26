import { describe, expect, it, vi } from "vitest";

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
});
