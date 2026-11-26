import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as highlighting from "@/lib/highlight";

import { CitationChip } from "./CitationChip";

// app/auth.py lines 12 to 18 of the tiny-shop fixture.
const LINES = [
  "",
  "",
  "def _secret() -> bytes:",
  '    return os.environ["TINY_SHOP_SECRET"].encode()',
  "",
  "",
  "def hash_password(password: str, salt: bytes) -> bytes:",
];

function rows(group: HTMLElement) {
  return Array.from(group.querySelectorAll("[data-line]"));
}

describe("CitationChip", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("opens the cited lines", async () => {
    const permalink = "https://github.com/acme/tiny-shop/blob/0123abc/app/auth.py#L12-L18";
    const { container } = render(
      <CitationChip
        citation={{ n: 1, path: "app/auth.py", start_line: 12, end_line: 18, permalink, lines: LINES }}
      />,
    );
    const chip = screen.getByRole("button", { name: "app/auth.py:12-18" });
    expect(chip).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(chip);

    expect(chip).toHaveAttribute("aria-expanded", "true");
    const group = screen.getByRole("group", { name: "app/auth.py:12-18" });
    const numbered = LINES.map((line, i) => `${12 + i}${line}`);
    expect(rows(group).map((row) => row.getAttribute("data-line"))).toEqual(["12", "13", "14", "15", "16", "17", "18"]);
    expect(rows(group).map((row) => row.textContent)).toEqual(numbered);

    await waitFor(() => expect(group).toHaveAttribute("data-language", "python"), { timeout: 5000 });
    const keywords = within(group).getAllByText("def");
    expect(keywords).toHaveLength(2);
    for (const keyword of keywords) expect(keyword.style.color).not.toBe("");
    expect(rows(group).map((row) => row.textContent)).toEqual(numbered);

    expect(within(group).getByText(permalink)).toBeInTheDocument();
    expect(container.querySelector("a")).toBeNull();

    fireEvent.click(chip);
    expect(screen.queryByRole("group")).toBeNull();
  });

  it("falls back to plain text", () => {
    render(
      <CitationChip
        citation={{
          n: 2,
          path: "data/orders.xyz",
          start_line: 3,
          end_line: 4,
          permalink: null,
          lines: ["id,total_cents", "17,4200"],
        }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "data/orders.xyz:3-4" }));

    const group = screen.getByRole("group", { name: "data/orders.xyz:3-4" });
    expect(group).toHaveAttribute("data-language", "text");
    expect(rows(group).map((row) => row.textContent)).toEqual(["3id,total_cents", "417,4200"]);
    expect(group.querySelector("[style]")).toBeNull();
  });

  it("says when highlighting cannot load", async () => {
    vi.spyOn(highlighting, "highlight").mockRejectedValueOnce(new Error("a chunk failed to load"));
    render(
      <CitationChip
        citation={{ n: 1, path: "app/auth.py", start_line: 14, end_line: 15, permalink: null, lines: LINES.slice(2, 4) }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "app/auth.py:14-15" }));

    const group = screen.getByRole("group", { name: "app/auth.py:14-15" });
    expect(await within(group).findByText("Highlighting could not load, so the lines are plain text.")).toBeInTheDocument();
    expect(group).toHaveAttribute("data-language", "text");
    expect(rows(group).map((row) => row.textContent)).toEqual(["14" + LINES[2], "15" + LINES[3]]);

    // Opened again, the chip tries again.
    const chip = screen.getByRole("button", { name: "app/auth.py:14-15" });
    fireEvent.click(chip);
    fireEvent.click(chip);
    const reopened = screen.getByRole("group", { name: "app/auth.py:14-15" });
    await waitFor(() => expect(reopened).toHaveAttribute("data-language", "python"), { timeout: 5000 });
    expect(within(reopened).queryByText(/could not load/)).toBeNull();
  });

  it("labels a one-line citation with its line alone", () => {
    render(
      <CitationChip
        citation={{ n: 3, path: "app/main.py", start_line: 44, end_line: 44, permalink: null, lines: ["    return order.summary()"] }}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "app/main.py:44" }));

    const group = screen.getByRole("group", { name: "app/main.py:44" });
    expect(rows(group).map((row) => row.getAttribute("data-line"))).toEqual(["44"]);
    // A local source has no permalink, so none is shown.
    expect(within(group).queryByText(/github\.com/)).toBeNull();
  });
});
