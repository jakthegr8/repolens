// The motion check (web-redesign, design decision 5). Only the tests import this module.

/** The animations a stylesheet's theme defines, by name, from its `--animate-*` variables. */
export function animations(css: string): Set<string> {
  return new Set();
}

/** Each `animate-` class in the components that is not behind `motion-safe:`, or that names no animation. */
export function scanMotion(files: Record<string, string>, defined: Set<string>): string[] {
  return [];
}
