import { afterEach, describe, expect, it, vi } from "vitest";

import { THEME_KEY, themeScript } from "./theme";

/** Runs the script as the browser does in <head>: as plain text, outside React. */
const run = () => new Function(themeScript)();

describe("themeScript", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  });

  it("applies the stored choice", () => {
    expect(THEME_KEY).toBe("repolens-theme");
    for (const theme of ["dark", "light"]) {
      localStorage.setItem(THEME_KEY, theme);
      run();
      expect(document.documentElement.dataset.theme).toBe(theme);
    }
  });

  it("ignores a value that is not a theme", () => {
    run();
    expect(document.documentElement.dataset.theme, "nothing stored").toBeUndefined();

    for (const stored of ["", "blue", "DARK", "system", '{"theme":"dark"}']) {
      localStorage.setItem(THEME_KEY, stored);
      run();
      expect(document.documentElement.dataset.theme, stored).toBeUndefined();
    }
  });

  it("leaves the page alone when storage refuses access", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new DOMException("The operation is insecure.", "SecurityError");
    });

    expect(run).not.toThrow();
    expect(document.documentElement.dataset.theme).toBeUndefined();
  });
});
