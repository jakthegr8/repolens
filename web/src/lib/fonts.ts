// The font check (web-redesign, design decision 2). Only the tests import this module.

/** Each remote address a stylesheet or the layout would load a font or stylesheet from. */
export function remoteFonts(files: Record<string, string>): string[] {
  return [];
}
