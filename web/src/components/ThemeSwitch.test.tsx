import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import { THEME_KEY } from "@/lib/theme";

import { ThemeSwitch } from "./ThemeSwitch";

/** Stubs the system's colour scheme, with a way to change it as the system would. */
function system(dark: boolean) {
  const listeners = new Set<() => void>();
  const query = {
    matches: dark,
    addEventListener: (_type: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_type: string, listener: () => void) => listeners.delete(listener),
  };
  const matchMedia = vi.fn(() => query);
  vi.stubGlobal("matchMedia", matchMedia);
  return {
    matchMedia,
    listeners,
    change(next: boolean) {
      query.matches = next;
      act(() => listeners.forEach((listener) => listener()));
    },
  };
}

/** Each button's name and whether it says it is the theme in use. */
const buttons = () =>
  screen.getAllByRole("button").map((button) => [button.textContent, button.getAttribute("aria-pressed")]);

const LIGHT_IN_USE = [
  ["Light", "true"],
  ["Dark", "false"],
];
const DARK_IN_USE = [
  ["Light", "false"],
  ["Dark", "true"],
];

describe("ThemeSwitch", () => {
  afterEach(() => {
    // The switch goes first: while it is mounted, clearing the choice below makes it read the system's setting.
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
    delete document.documentElement.dataset.theme;
  });

  it("shows the system's theme until the reader chooses", () => {
    const scheme = system(true);
    const { unmount } = render(<ThemeSwitch />);

    expect(screen.getByRole("group", { name: "Theme" })).toBeInTheDocument();
    expect(scheme.matchMedia).toHaveBeenCalledWith("(prefers-color-scheme: dark)");
    expect(buttons()).toEqual(DARK_IN_USE);

    scheme.change(false);
    expect(buttons()).toEqual(LIGHT_IN_USE);

    // Showing the system's theme chooses nothing.
    expect(document.documentElement.dataset.theme).toBeUndefined();
    expect(localStorage.getItem(THEME_KEY)).toBeNull();

    unmount();
    expect(scheme.listeners.size).toBe(0);
  });

  it("shows the reader's choice over the system's setting", () => {
    document.documentElement.dataset.theme = "light";
    const scheme = system(true);
    render(<ThemeSwitch />);

    expect(buttons()).toEqual(LIGHT_IN_USE);

    scheme.change(false);
    scheme.change(true);
    expect(buttons()).toEqual(LIGHT_IN_USE);
  });

  it("switches the page and keeps the choice", async () => {
    system(false);
    render(<ThemeSwitch />);
    expect(buttons()).toEqual(LIGHT_IN_USE);

    fireEvent.click(screen.getByRole("button", { name: "Dark" }));

    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem(THEME_KEY)).toBe("dark");
    await vi.waitFor(() => expect(buttons()).toEqual(DARK_IN_USE));

    fireEvent.click(screen.getByRole("button", { name: "Light" }));

    expect(document.documentElement.dataset.theme).toBe("light");
    expect(localStorage.getItem(THEME_KEY)).toBe("light");
    await vi.waitFor(() => expect(buttons()).toEqual(LIGHT_IN_USE));
  });

  it("still switches when storage refuses access", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("The operation is insecure.", "SecurityError");
    });
    system(false);
    render(<ThemeSwitch />);

    fireEvent.click(screen.getByRole("button", { name: "Dark" }));

    expect(document.documentElement.dataset.theme).toBe("dark");
    await vi.waitFor(() => expect(buttons()).toEqual(DARK_IN_USE));
  });

  it("marks neither theme on the server", () => {
    // The server sees neither the reader's storage nor the system's setting.
    const html = renderToString(<ThemeSwitch />);

    expect(html).toContain('aria-label="Theme"');
    expect(html.match(/<button/g)).toHaveLength(2);
    expect(html).not.toContain("aria-pressed");
  });
});
