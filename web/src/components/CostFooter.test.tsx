import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Usage } from "@/lib/chat";
import { USAGE } from "@/lib/events.fixture";

import { CostFooter } from "./CostFooter";

const usage = (cost_usd: number | null): Usage => ({ ...USAGE, cost_usd });

describe("CostFooter", () => {
  it("sums the session cost", () => {
    const { container } = render(<CostFooter usages={[usage(0.012), usage(0.031)]} />);
    expect(container).toHaveTextContent("$0.043 for 2 answers");
    expect(container).toHaveTextContent("list prices as of 2026-11-26");
    expect(container).not.toHaveTextContent("unknown");

    const undated = render(<CostFooter usages={[{ ...usage(0.012), prices_as_of: "" }]} />);
    expect(undated.container).toHaveTextContent("$0.012 for 1 answer, estimated at list prices.");
  });

  it("says when a cost is unknown", () => {
    const { container } = render(<CostFooter usages={[usage(null)]} />);
    expect(container).toHaveTextContent("The cost of 1 answer is unknown.");
    expect(container).not.toHaveTextContent("$");

    const mixed = render(<CostFooter usages={[usage(0.012), usage(null)]} />);
    expect(mixed.container).toHaveTextContent("$0.012 for 1 answer");
    expect(mixed.container).toHaveTextContent("The cost of 1 answer is unknown.");
  });

  it("shows nothing before the first answer", () => {
    const { container } = render(<CostFooter usages={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});
