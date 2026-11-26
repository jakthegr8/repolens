import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useCountUp } from "./useCountUp";

afterEach(() => {
  vi.unstubAllGlobals();
});

/** A reader's motion setting, as `matchMedia` reports it. */
const motion = (reduce: boolean) =>
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: reduce && query.includes("reduce") }));

/** Animation frames that run only when the test says, at the time it gives. */
function frames() {
  const queue: { id: number; run: FrameRequestCallback }[] = [];
  let next = 0;
  const cancel = vi.fn((id: number) => {
    const at = queue.findIndex((frame) => frame.id === id);
    if (at >= 0) queue.splice(at, 1);
  });
  vi.stubGlobal("requestAnimationFrame", (run: FrameRequestCallback) => {
    queue.push({ id: ++next, run });
    return next;
  });
  vi.stubGlobal("cancelAnimationFrame", cancel);
  const tick = (now: number) => act(() => queue.shift()!.run(now));
  return { queue, tick, cancel };
}

describe("useCountUp", () => {
  it("shows the value at once without motion", () => {
    // The test environment has no matchMedia at all.
    expect(renderHook(() => useCountUp(806)).result.current).toBe(806);

    motion(true);
    frames();
    expect(renderHook(() => useCountUp(806)).result.current).toBe(806);

    motion(false);
    vi.stubGlobal("requestAnimationFrame", undefined);
    expect(renderHook(() => useCountUp(806)).result.current).toBe(806);
  });

  it("counts up to the value", () => {
    motion(false);
    const { queue, tick, cancel } = frames();
    const { result, rerender, unmount } = renderHook(({ value }) => useCountUp(value), { initialProps: { value: 806 } });

    expect(result.current).toBe(0);
    tick(1000); // the first frame sets the start
    expect(result.current).toBe(0);
    tick(1600);
    expect(result.current).toBeGreaterThan(0);
    expect(result.current).toBeLessThan(806);
    tick(2200);
    expect(result.current).toBe(806);
    expect(queue).toHaveLength(0);
    unmount();
  });

  it("counts on from the number shown when the value changes", () => {
    motion(false);
    const { queue, tick, cancel } = frames();
    const { result, rerender, unmount } = renderHook(({ value }) => useCountUp(value), { initialProps: { value: 806 } });
    tick(1000);
    tick(2200);
    expect(result.current).toBe(806);

    // A new value counts on from the one shown, not from zero.
    rerender({ value: 1000 });
    expect(result.current).toBe(806);
    tick(3000);
    tick(3600);
    expect(result.current).toBeGreaterThan(806);
    expect(result.current).toBeLessThan(1000);

    // Unmounting mid-count cancels the frame it was waiting for.
    unmount();
    expect(cancel).toHaveBeenCalled();
    expect(queue).toHaveLength(0);
  });
});
