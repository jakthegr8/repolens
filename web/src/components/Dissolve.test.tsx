import { render } from "@testing-library/react";
import { useLayoutEffect } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Dissolve } from "./Dissolve";

const particles = () => document.querySelectorAll("[data-particles] span").length;

describe("Dissolve", () => {
  afterEach(() => {
    delete (Element.prototype as Partial<Element>).animate;
    document.querySelectorAll("[data-particles]").forEach((layer) => layer.remove());
  });

  it("drops its particles in the same commit that brings its children back", () => {
    // jsdom has no Web Animations: this stands in, so the dissolve runs as it would in a browser.
    const animate = vi.fn<Element["animate"]>(
      () => ({ cancel: vi.fn(), finished: Promise.resolve() }) as unknown as Animation,
    );
    Object.assign(Element.prototype, { animate });
    // A layout effect runs in each commit, before the browser paints, after React has run the cleanups of the layout
    // effects that changed. What it counts is what that frame shows, however fast the machine.
    const counts: number[] = [];
    function Frame() {
      useLayoutEffect(() => {
        counts.push(particles());
      });
      return null;
    }
    const view = (gone: boolean) => (
      <>
        <Dissolve gone={gone}>
          <p>report</p>
        </Dissolve>
        <Frame />
      </>
    );

    const { rerender } = render(view(false));
    rerender(view(true));
    expect(particles()).toBeGreaterThan(0);

    rerender(view(false));
    expect(counts.at(-1)).toBe(0);
  });
});
