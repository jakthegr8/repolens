import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Answer as AnswerData, Citation } from "@/lib/chat";

import { Answer } from "./Answer";

function cite(n: number, path: string, start_line: number, end_line: number): Citation {
  const lines = Array.from({ length: end_line - start_line + 1 }, (_, i) => `line ${start_line + i}`);
  return { n, path, start_line, end_line, permalink: null, lines };
}

function answer(fields: Partial<AnswerData>): AnswerData {
  return {
    mode: "agent",
    outcome: "answered",
    stop_reason: "end_turn",
    text: "",
    citations: [],
    dropped: [],
    ...fields,
  };
}

describe("Answer", () => {
  it("shows the budget and dropped-citation notice", () => {
    render(
      <Answer
        answer={answer({
          stop_reason: "tool_budget",
          text: "Totals are kept in cents [1](#cite-1).",
          citations: [cite(1, "app/orders.py", 10, 14)],
          dropped: [{ citation: "[S9:40-44]", reason: "S9 was not shown in this question" }],
        })}
      />,
    );
    const note = screen.getByRole("note");
    expect(note).toHaveTextContent("This run stopped at its tool budget.");
    expect(note).toHaveTextContent("1 citation could not be verified and was removed.");
  });

  it("shows no notice after a normal end", () => {
    render(<Answer answer={answer({ text: "Not found in this codebase.", outcome: "not_found" })} />);
    expect(screen.queryByRole("note")).toBeNull();
    expect(screen.getByText("Not found in this codebase.")).toBeInTheDocument();
  });

  it("renders an unknown reference as text", () => {
    const { container } = render(
      <Answer
        answer={answer({
          text: "Tokens are signed [1](#cite-1) and checked [2](#cite-2), and the docs claim more [9](#cite-9).",
          citations: [cite(1, "app/auth.py", 27, 31), cite(2, "app/auth.py", 34, 44)],
        })}
      />,
    );
    expect(screen.getAllByRole("button").map((chip) => chip.textContent)).toEqual([
      "app/auth.py:27-31",
      "app/auth.py:34-44",
    ]);
    expect(container.querySelector("p")?.textContent).toContain("the docs claim more 9.");
  });

  it("loads no remote content", () => {
    const { container } = render(
      <Answer
        answer={answer({
          text: 'See ![x](https://example.invalid/p.png) and [y](https://example.invalid). <img src="https://example.invalid/q.png">',
        })}
      />,
    );
    expect(document.querySelector("img")).toBeNull();
    expect(container.querySelector("a[href]")).toBeNull();
    expect(container).toHaveTextContent("See x and y.");
    expect(container).toHaveTextContent('<img src="https://example.invalid/q.png">');
  });
});
