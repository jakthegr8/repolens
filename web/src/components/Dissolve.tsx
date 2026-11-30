"use client";

import { useLayoutEffect, useRef, useState, type ReactNode } from "react";

const REDUCE = "(prefers-reduced-motion: reduce)";
const DISSOLVE_MS = 800;
const PARTICLES = 200;
// The theme's own colours, so the dust looks like the card it comes from.
const COLOURS = ["var(--color-sage-400)", "var(--color-lens-500)", "var(--color-sun-400)", "var(--color-sage-600)"];

/** Whether to let the children go at once: the reader asks for less motion, or the browser cannot animate. */
function instant(): boolean {
  return window.matchMedia?.(REDUCE)?.matches === true || typeof Element.prototype.animate !== "function";
}

/** A layer of particles over the box, each drifting up and away as it fades. */
function scatter(box: DOMRect): HTMLElement {
  const layer = document.createElement("div");
  layer.dataset.particles = "";
  layer.setAttribute("aria-hidden", "true");
  Object.assign(layer.style, { position: "fixed", inset: "0", pointerEvents: "none", zIndex: "40" });
  for (let i = 0; i < PARTICLES; i += 1) {
    const dot = document.createElement("span");
    const size = 3 + Math.random() * 4;
    Object.assign(dot.style, {
      position: "absolute",
      left: `${box.left + Math.random() * box.width}px`,
      top: `${box.top + Math.random() * box.height}px`,
      width: `${size}px`,
      height: `${size}px`,
      borderRadius: "1px",
      background: COLOURS[i % COLOURS.length],
    });
    layer.append(dot);
    const away = `translate(${(Math.random() - 0.3) * 200}px, ${-(60 + Math.random() * 200)}px)`;
    dot.animate(
      [
        // It drifts up and away the whole time: it appears, stays solid until 40% of its flight, then fades.
        { transform: "translate(0, 0)", opacity: 0, easing: "cubic-bezier(0.2, 0.7, 0.3, 1)" },
        { opacity: 1, offset: 0.12 },
        { opacity: 1, offset: 0.4, easing: "ease-in" },
        { transform: `${away} rotate(${Math.random() * 270}deg)`, opacity: 0 },
      ],
      // It is unseen before its delay and holds its faded end, and it ends by DISSOLVE_MS, when the layer goes: no
      // particle pops in early or back over the report.
      { duration: 400 + Math.random() * 250, delay: Math.random() * 150, fill: "both" },
    );
  }
  document.body.append(layer);
  return layer;
}

/**
 * Its children, until `gone`: then they break into particles and fade out, and go. They go at once for a reader
 * who asks for less motion, and children gone from the first render never show. When `gone` turns false again, they
 * come back.
 */
export function Dissolve({ gone, children }: { gone: boolean; children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  // True once a dissolve has finished, so the children stay gone. Children gone from the start have nothing to
  // dissolve.
  const [over, setOver] = useState(gone);
  if (!gone && over) setOver(false);

  // A layout effect, so the particles go and the fade is undone in the commit that brings the children back, before
  // the browser paints: no frame shows particles over children that are back.
  useLayoutEffect(() => {
    const card = box.current;
    if (!gone || !card || instant()) return;
    const layer = scatter(card.getBoundingClientRect());
    const fade = card.animate(
      [
        { opacity: 1, filter: "blur(0)", transform: "scale(1)" },
        { opacity: 0, filter: "blur(8px)", transform: "scale(0.98)" },
      ],
      { duration: DISSOLVE_MS * 0.75, easing: "ease-in", fill: "forwards" },
    );
    const timer = window.setTimeout(() => {
      layer.remove();
      setOver(true);
    }, DISSOLVE_MS);
    return () => {
      window.clearTimeout(timer);
      layer.remove();
      // Children that come back mid-dissolve must not stay faded out.
      fade.cancel();
    };
  }, [gone]);

  if (gone && (over || instant())) return null;
  return <div ref={box}>{children}</div>;
}
