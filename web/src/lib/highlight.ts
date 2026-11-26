import type { HighlighterCore, ThemedToken } from "shiki/core";

// The bundled grammars, each loaded the first time a chip opens a file in its language.
const GRAMMARS = {
  python: () => import("shiki/langs/python.mjs"),
  javascript: () => import("shiki/langs/javascript.mjs"),
  jsx: () => import("shiki/langs/jsx.mjs"),
  typescript: () => import("shiki/langs/typescript.mjs"),
  tsx: () => import("shiki/langs/tsx.mjs"),
  json: () => import("shiki/langs/json.mjs"),
  yaml: () => import("shiki/langs/yaml.mjs"),
  toml: () => import("shiki/langs/toml.mjs"),
  markdown: () => import("shiki/langs/markdown.mjs"),
  shellscript: () => import("shiki/langs/shellscript.mjs"),
};

export type Language = keyof typeof GRAMMARS;

const EXTENSIONS: Record<string, Language> = {
  py: "python",
  js: "javascript",
  mjs: "javascript",
  cjs: "javascript",
  jsx: "jsx",
  ts: "typescript",
  mts: "typescript",
  cts: "typescript",
  tsx: "tsx",
  json: "json",
  yaml: "yaml",
  yml: "yaml",
  toml: "toml",
  md: "markdown",
  sh: "shellscript",
  bash: "shellscript",
};

const THEME = "github-dark";

/** The language of a file by its extension, or null when no grammar is bundled for it. */
export function languageOf(path: string): Language | null {
  const name = path.slice(path.lastIndexOf("/") + 1);
  const dot = name.lastIndexOf(".");
  return dot > 0 ? (EXTENSIONS[name.slice(dot + 1).toLowerCase()] ?? null) : null;
}

export type Highlighted = { tokens: ThemedToken[][]; fg: string; bg: string };

let highlighter: Promise<HighlighterCore> | undefined;

async function createHighlighter(): Promise<HighlighterCore> {
  const [{ createHighlighterCore }, { createJavaScriptRegexEngine }] = await Promise.all([
    import("shiki/core"),
    import("shiki/engine/javascript"),
  ]);
  return createHighlighterCore({
    themes: [import("shiki/themes/github-dark.mjs")],
    langs: [],
    engine: createJavaScriptRegexEngine(),
  });
}

/** Colours the lines. Shiki's core, its JavaScript regex engine and the theme load on the first call. */
export async function highlight(lines: string[], language: Language): Promise<Highlighted> {
  highlighter ??= createHighlighter().catch((error: unknown) => {
    highlighter = undefined; // not kept, so the next chip that opens tries again
    throw error;
  });
  const shiki = await highlighter;
  if (!shiki.getLoadedLanguages().includes(language)) await shiki.loadLanguage(GRAMMARS[language]());
  const { tokens, fg = "", bg = "" } = shiki.codeToTokens(lines.join("\n"), { lang: language, theme: THEME });
  return { tokens, fg, bg };
}
