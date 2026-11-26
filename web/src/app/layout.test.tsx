// @vitest-environment node
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import RootLayout, { metadata } from "./layout";

describe("RootLayout", () => {
  it("sets the language, the page's base colours and the title", () => {
    const html = renderToStaticMarkup(<RootLayout params={Promise.resolve({})}>the page</RootLayout>);

    expect(html).toContain('<html lang="en">');
    // The contrast test's page pairs rest on these: dark text on white, and light text on zinc-950 in the dark theme.
    const body = /<body class="([^"]*)">the page<\/body>/.exec(html)?.[1].split(" ");
    expect(body).toEqual(
      expect.arrayContaining(["bg-white", "text-zinc-900", "dark:bg-zinc-950", "dark:text-zinc-100"]),
    );
    expect(metadata.title).toBe("RepoLens");
  });
});
