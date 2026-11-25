import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { HealthBadge } from "./HealthBadge";

describe("HealthBadge", () => {
  it("shows ok", () => {
    render(<HealthBadge status="ok" />);
    expect(screen.getByRole("status")).toHaveTextContent("API ok");
  });

  it("shows degraded", () => {
    render(<HealthBadge status="degraded" />);
    expect(screen.getByRole("status")).toHaveTextContent("API degraded: database unavailable");
  });

  it("shows unavailable", () => {
    render(<HealthBadge status="unavailable" />);
    expect(screen.getByRole("status")).toHaveTextContent("API unavailable");
  });
});
