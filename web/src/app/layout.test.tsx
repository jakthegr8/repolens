// @vitest-environment node
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { themeScript } from "@/lib/theme";

import RootLayout, { metadata } from "./layout";

describe("RootLayout", () => {
  it("sets the language, the page's base colours and the title", () => {
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>the page</RootLayout>);

    expect(html).toContain('<html lang="en">');
    // The contrast test's page pairs rest on these: sage-900 text on the sage-50 ground, and sage-100 on sage-950 in
    // the dark theme. The fonts are the self-hosted families the theme names.
    const body = /<body class="([^"]*)">the page<\/body>/.exec(html)?.[1].split(" ");
    expect(body).toEqual(
      expect.arrayContaining(["bg-sage-50", "text-sage-900", "dark:bg-sage-950", "dark:text-sage-100", "font-sans"]),
    );
    expect(metadata.title).toBe("RepoLens");
  });

  it("runs the theme script before the body", () => {
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>the page</RootLayout>);

    // Inline in <head>, with no src, async or defer: the browser runs it before it parses the body, so the stored
    // theme is on <html> for the first paint.
    expect(html).toContain(`<head><script>${themeScript}</script></head><body`);
  });
});
