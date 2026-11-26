// The motion check (web-redesign, design decision 5). Only the tests import this module.

import ts from "typescript";

/** The animations a stylesheet's theme defines, by name, from its `--animate-*` variables. */
export function animations(css: string): Set<string> {
  return new Set([...css.matchAll(/--animate-([a-z0-9-]+)\s*:/g)].map(([, name]) => name));
}

/**
 * The text of each string literal in a TSX source, with a template's pieces joined. TypeScript's parser finds them,
 * so a quote in an element's text or a comment cannot hide the class string beside it.
 */
function literals(source: string): string[] {
  const found: string[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isStringLiteralLike(node)) found.push(node.text);
    if (ts.isTemplateExpression(node)) {
      found.push([node.head.text, ...node.templateSpans.map((span) => span.literal.text)].join(" "));
    }
    ts.forEachChild(node, visit);
  };
  visit(ts.createSourceFile("component.tsx", source, ts.ScriptTarget.Latest, false, ts.ScriptKind.TSX));
  return found;
}

/**
 * Each `animate-` class in the components that is not behind `motion-safe:` alone, or that names an animation the
 * theme does not define. `animate-none` stops an animation, so it needs neither.
 */
export function scanMotion(files: Record<string, string>, defined: Set<string>): string[] {
  const problems: string[] = [];
  for (const [file, source] of Object.entries(files)) {
    for (const token of literals(source).flatMap((literal) => literal.split(/\s+/))) {
      const parts = token.split(":");
      const utility = parts.at(-1) ?? "";
      if (!utility.startsWith("animate-") || utility === "animate-none") continue;
      if (parts.length !== 2 || parts[0] !== "motion-safe") problems.push(`${file}: ${token} needs motion-safe:`);
      else if (!defined.has(utility.slice("animate-".length))) {
        problems.push(`${file}: ${token} names no animation in the theme`);
      }
    }
  }
  return problems;
}
