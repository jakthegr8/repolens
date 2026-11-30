import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Answer, Citation } from "@/lib/chat";

import { Sources } from "./Sources";

const cite = (n: number, path: string, start: number, end: number): Citation => ({
  n,
  path,
  start_line: start,
  end_line: end,
  permalink: null,
  lines: [],
});

const answer = (citations: Citation[]): Answer => ({
  mode: "agent",
  outcome: "answered",
  stop_reason: "end_turn",
  text: "",
  citations,
  dropped: [],
});

/** Each listed file with its ranges, as shown. */
const listed = (container: HTMLElement) =>
  [...container.querySelectorAll<HTMLElement>("[data-path]")].map((file) => [
    file.dataset.path,
    [...file.querySelectorAll("[data-range]")].map((range) => range.textContent),
  ]);

describe("Sources", () => {
  it("groups citations by file", () => {
    const { container } = render(
      <Sources
        answers={[
          answer([cite(1, "app/auth.py", 18, 24), cite(2, "app/db.py", 12, 14), cite(3, "app/auth.py", 18, 24)]),
          answer([cite(1, "app/auth.py", 11, 11), cite(2, "app/auth.py", 18, 20)]),
        ]}
      />,
    );

    expect(screen.getByRole("heading", { name: "Sources in this thread" })).toBeInTheDocument();
    expect(listed(container)).toEqual([
      ["app/auth.py", ["11", "18-20", "18-24"]],
      ["app/db.py", ["12-14"]],
    ]);
    // Every citation counts, repeats included; files keep the order they were first cited in.
    expect(screen.getByText("5 checked")).toBeInTheDocument();
  });

  it("sticks below the page's header on wide screens", () => {
    const { container } = render(<Sources answers={[answer([cite(1, "app/auth.py", 18, 24)])]} />);

    // The page's header is sticky too, at the top: the panel stops below it instead of sliding under it.
    const classes = (container.firstElementChild?.getAttribute("class") ?? "").split(" ");
    expect(classes).toEqual(expect.arrayContaining(["lg:sticky", "lg:top-24"]));
    expect(classes).not.toContain("lg:top-6");
  });

  it("shows nothing without citations", () => {
    expect(render(<Sources answers={[]} />).container).toBeEmptyDOMElement();
    expect(render(<Sources answers={[answer([])]} />).container).toBeEmptyDOMElement();
  });
});
