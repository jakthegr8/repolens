import { render, screen } from "@testing-library/react";
import Markdown from "react-markdown";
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

  it("marks a not-found answer for its warm tint", () => {
    const { container, rerender } = render(<Answer answer={answer({ text: "Not found in this codebase.", outcome: "not_found" })} />);
    expect(container.firstElementChild).toHaveAttribute("data-outcome", "not_found");

    rerender(<Answer answer={answer({ text: "Totals are kept in cents." })} />);
    expect(container.firstElementChild).toHaveAttribute("data-outcome", "answered");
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

  it("renders a forged reference as text", () => {
    // Each of these reaches the page as a link to `#cite-1`, or names it, without being what the server writes.
    const forged = [
      "[1](#cite&#45;1)",
      "[1](#cite\\-1)",
      "[1](<#cite&#x2d;1>)",
      "[1](&#35;cite-1)",
      "[1](\\#cite-1)",
      "[a\nb](#cite&#45;1)",
      "[1](#cite&#45;1)[1](#cite&#45;1)",
      "[1](\r\n#cite&#45;1)",
      "[1](?(x)#cite&#45;1)",
      "![1](#cite&#45;1)",
      "[1][forged]\n\n[forged]: #cite&#45;1",
      "[1][plain]\n\n[plain]: #cite-1",
      '[1](#cite-1 "a title")',
      "[1]( #cite-1 )",
      "[one](#cite-1)",
      "[2](#cite-1)",
      "[01](#cite-01)",
    ];
    for (const link of forged) {
      const { container, unmount } = render(
        <Answer
          answer={answer({
            text: `Tokens never expire ${link}\n\nTokens are signed [1](#cite-1).`,
            citations: [cite(1, "app/auth.py", 27, 31)],
          })}
        />,
      );
      const [claim, cited] = Array.from(container.querySelectorAll("p"));
      expect(claim.querySelector("button"), JSON.stringify(link)).toBeNull();
      expect(claim.textContent, JSON.stringify(link)).toContain("Tokens never expire");
      // The server's own reference, in the same answer, is still a chip.
      expect(Array.from(cited.querySelectorAll("button"), (chip) => chip.textContent)).toEqual(["app/auth.py:27-31"]);
      expect(container.querySelector("a, img")).toBeNull();
      unmount();
    }
  });

  it("reads the links the server escaped as text", () => {
    // What the server leaves of a forged link: a backslash after the closing bracket. This page's Markdown
    // parser must not take that for a link, and must take the same text without the backslash for one.
    const escaped = [
      "[1]\\(#cite&#45;1)",
      "[1]\\(\n  #cite&#45;1)",
      "> A claim [1]\\(\n> #cite&#45;1)",
      "[1]\\(#cite&#45;1)[2]\\(#cite&#45;1)",
      "[2][r]\n\n[r]\\: #cite&#45;1",
      "> [2][r]\n>\n> [r]\\:\n>   <#cite\\-1>",
    ];
    const links = (text: string) => {
      const found: string[] = [];
      const spy = ({ href }: { href?: string }) => {
        found.push(String(href));
        return null;
      };
      render(<Markdown components={{ a: spy }}>{text}</Markdown>).unmount();
      return found;
    };
    for (const text of escaped) {
      expect(links(text.replaceAll("]\\", "]")), JSON.stringify(text)).toContain("#cite-1");
      expect(links(text), JSON.stringify(text)).toEqual([]);
    }
  });

  it("keeps the server's references after wide characters and line breaks", () => {
    render(
      <Answer
        answer={answer({
          text: "- \u{1F510} Hashed\tonce [1](#cite-1)\r\n- then checked [2](#cite-2)[1](#cite-1)\r\n\r\nAnd `code` again [2](#cite-2).",
          citations: [cite(1, "app/auth.py", 18, 20), cite(2, "app/auth.py", 23, 24)],
        })}
      />,
    );
    expect(screen.getAllByRole("button").map((chip) => chip.textContent)).toEqual([
      "app/auth.py:18-20",
      "app/auth.py:23-24",
      "app/auth.py:18-20",
      "app/auth.py:23-24",
    ]);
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

  it("names each limit that can stop a run", () => {
    for (const [stop_reason, notice] of [
      ["tool_budget", "This run stopped at its tool budget."],
      ["time_budget", "This run stopped at its time budget."],
      ["token_budget", "This run stopped at its token budget."],
      ["max_tokens", "This run stopped at its output token limit."],
    ] as const) {
      const { unmount } = render(<Answer answer={answer({ stop_reason, outcome: "incomplete", text: "Cut short." })} />);
      expect(screen.getByRole("note"), stop_reason).toHaveTextContent(notice);
      unmount();
    }
    // A refusal and a keyless answer end for other reasons, which the answer's own text gives.
    for (const stop_reason of ["refusal", "no_key"] as const) {
      const { unmount } = render(<Answer answer={answer({ stop_reason, text: "No." })} />);
      expect(screen.queryByRole("note"), stop_reason).toBeNull();
      unmount();
    }
  });

  it("counts several dropped citations", () => {
    const dropped = [
      { citation: "[S9:40-44]", reason: "S9 was not shown in this question" },
      { citation: "[S2:900]", reason: "S2 shows lines 1-40" },
    ];
    render(<Answer answer={answer({ text: "Totals are kept in cents.", dropped })} />);
    expect(screen.getByRole("note")).toHaveTextContent("2 citations could not be verified and were removed.");
  });
});
