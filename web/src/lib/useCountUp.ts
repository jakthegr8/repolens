import { useEffect, useRef, useState } from "react";

// How long a count takes. A parameter, not a measurement.
const DURATION_MS = 1200;

/** Whether this browser can animate and the reader has not asked for reduced motion. False on the server. */
function canAnimate(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    typeof window.requestAnimationFrame === "function" &&
    !window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

/**
 * The value, counted up once from zero, or from the value shown before it changed, over 1.2 s and easing out
 * (web-redesign, design decision 5). Without motion it is the value itself, at once. Use it only for values that
 * arrive on the client: the server renders the value, and the client's first render starts the count from zero.
 */
export function useCountUp(value: number): number {
  const [shown, setShown] = useState<number | null>(null);
  // Where the next count starts: the number on screen when the value changes.
  const latest = useRef(0);

  useEffect(() => {
    if (!canAnimate()) return;
    const start = latest.current;
    let begun: number | null = null;
    let frame = window.requestAnimationFrame(function step(now) {
      begun ??= now;
      const progress = Math.min(1, (now - begun) / DURATION_MS);
      latest.current = start + (value - start) * (1 - (1 - progress) ** 3);
      setShown(latest.current);
      if (progress < 1) frame = window.requestAnimationFrame(step);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [value]);

  if (!canAnimate()) return value;
  return shown ?? 0;
}
