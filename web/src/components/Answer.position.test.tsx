import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { expect, it, vi } from "vitest";

import { Answer } from "./Answer";

type Link = (props: { node?: unknown; children: ReactNode }) => ReactNode;

// In place of the parser: each link named here reaches the answer's own link renderer with the node given.
// The parser's types allow a link with no node, no position or no offset, so the renderer must take each.
const parsed = vi.hoisted(() => ({ links: {} as Record<string, unknown> }));

vi.mock("react-markdown", () => ({
  default: ({ components }: { components: { a: Link } }) => (
    <p>
      {Object.entries(parsed.links).map(([name, node]) => (
        <components.a key={name} node={node}>
          {name}
        </components.a>
      ))}
    </p>
  ),
}));

it("renders a link as text when the parser does not say where its source is", () => {
  const point = { line: 1, column: 1 };
  parsed.links = {
    whole: { position: { start: { ...point, offset: 0 }, end: { ...point, offset: 12 } } },
    "no node": undefined,
    "no position": {},
    "no start": { position: { start: point, end: { ...point, offset: 12 } } },
    "no end": { position: { start: { ...point, offset: 0 }, end: point } },
  };

  const { container } = render(
    <Answer
      answer={{
        mode: "agent",
        outcome: "answered",
        stop_reason: "end_turn",
        text: "[1](#cite-1)",
        citations: [{ n: 1, path: "app/auth.py", start_line: 27, end_line: 27, permalink: null, lines: ["x = 1"] }],
        dropped: [],
      }}
    />,
  );

  // The link with a whole position is the server's reference, so it is a chip. The others stay text.
  expect(screen.getAllByRole("button").map((chip) => chip.textContent)).toEqual(["app/auth.py:27"]);
  expect(container).toHaveTextContent("no nodeno positionno startno end");
});
