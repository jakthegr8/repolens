// @vitest-environment node
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { useCountUp } from "./useCountUp";

function Shown({ value }: { value: number }) {
  return <span>{useCountUp(value)}</span>;
}

describe("useCountUp on the server", () => {
  it("renders the value, never a zero", () => {
    expect(renderToStaticMarkup(<Shown value={806} />)).toBe("<span>806</span>");
  });
});
