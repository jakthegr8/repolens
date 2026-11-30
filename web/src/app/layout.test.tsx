// @vitest-environment node
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { themeScript } from "@/lib/theme";

import RootLayout, { metadata } from "./layout";

describe("RootLayout", () => {
  it("sets the language, the page's base colours and the title", () => {
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>the page</RootLayout>);

    expect(html).toMatch(/<html lang="en"[ >]/);
    // The contrast test's page pairs rest on these: sage-900 text on the sage-50 ground, and sage-100 on sage-950 in
    // the dark theme. The fonts are the self-hosted families the theme names.
    const body = /<body class="([^"]*)">the page<\/body>/.exec(html)?.[1].split(" ");
    expect(body).toEqual(
      expect.arrayContaining(["bg-sage-50", "text-sage-900", "dark:bg-sage-950", "dark:text-sage-100", "font-sans"]),
    );
    expect(metadata.title).toBe("RepoLens");
  });

  it("leaves room under the sticky header", () => {
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>the page</RootLayout>);

    // Scrolling to a focused control or an in-page link stops this far below the top, clear of the sticky header,
    // which wraps to more rows on a narrow screen.
    const root = (/<html [^>]*class="([^"]*)"/.exec(html)?.[1] ?? "").split(" ");
    expect(root).toEqual(expect.arrayContaining(["scroll-pt-36", "sm:scroll-pt-24"]));
  });

  it("runs the theme script before the body", () => {
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>the page</RootLayout>);

    // Inline in <head>, with no src, async or defer: the browser runs it before it parses the body, so the stored
    // theme is on <html> for the first paint.
    expect(html).toContain(`<head><script>${themeScript}</script></head><body`);
  });
});
