// The font check (web-redesign, design decision 2). Only the tests import this module.

// An address on another host, in an @import, a url() or a <link href>: absolute, or protocol-relative.
const REMOTE = /(?:@import\s+(?:url\(\s*)?|url\(\s*|<link\b[^>]*?\bhref=)["']?((?:https?:)?\/\/[^"')\s]+)/g;

/** Each remote address a stylesheet or the layout would load a font or stylesheet from, named with its file. */
export function remoteFonts(files: Record<string, string>): string[] {
  return Object.entries(files).flatMap(([file, text]) =>
    [...text.matchAll(REMOTE)].map(([, address]) => `${file}: ${address}`),
  );
}
