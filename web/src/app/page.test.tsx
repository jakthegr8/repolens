// @vitest-environment node
import { readFileSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { prerender } from "react-dom/static";
import { afterEach, describe, expect, it, vi } from "vitest";

import Home from "./page";

const BANNER = "Answers need an Anthropic API key.";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

/** Answers /spend with `spend`, and everything else with `health`, which by default answers /spend too. */
function api(health: () => Promise<Response>, spend: () => Promise<Response> = health) {
  const fetchMock = vi.fn<typeof fetch>(async (input) => (String(input).endsWith("/spend") ? spend() : health()));
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("API_URL", "http://api.test:8000");
  return fetchMock;
}

const report = (fields: object, status = 200) =>
  Response.json({ status: "ok", db: "ok", answers: "enabled", version: "0.4.0", ...fields }, { status });

/** The home page's HTML as the server sends it, once the health check inside Suspense has settled. */
async function render(): Promise<string> {
  const { prelude } = await prerender(<Home />);
  return new Response(prelude).text();
}

describe("Home", () => {
  it("shows the API's status, the ingest panel and the chat", async () => {
    const fetchMock = api(async () => report({}));

    const html = await render();

    // Answers are on, so the header asks for this month's spend too.
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "http://api.test:8000/health",
      "http://api.test:8000/spend",
    ]);
    expect(html).toContain(">RepoLens</h1>");
    expect(html).toContain("API ok");
    expect(html).toContain("GitHub URL or folder name");
    expect(html).toContain('placeholder="Ask about this repository"');
    expect(html).not.toContain(BANNER);
    expect(html).not.toContain("Checking the API");
  });

  it("shows the header with the logo", async () => {
    api(async () => report({}));

    const html = await render();
    const header = /<header[^>]*>([\s\S]*?)<\/header>/.exec(html)?.[1] ?? "";

    // The mark is decoration: the wordmark beside it is the page's heading.
    expect(header).toMatch(/<svg[^>]*aria-hidden="true"/);
    expect(header).toContain(">RepoLens</h1>");
    expect(header).toContain("API ok");
    expect(header).toContain("Claude answers on");
    expect(html).toContain("Ask a codebase. Every answer cites");
  });

  it("keeps the header at the top while the page scrolls", async () => {
    api(async () => report({}));

    const html = await render();
    const classes = (/<header class="([^"]*)"/.exec(html)?.[1] ?? "").split(" ");

    // From 1024 px wide, where the header fits one row: sticky, a little below the window's top edge, and above the
    // page's cards; the dissolve's particles (40) and the demo's modal dialog still pass over it. Narrower, the header
    // wraps to two or three rows, so it scrolls with the page there.
    expect(classes).toEqual(expect.arrayContaining(["lg:sticky", "lg:top-3", "lg:z-30"]));
    expect(classes).not.toContain("sticky");
  });

  it("shows the theme switch in the header", async () => {
    api(async () => report({}));

    const html = await render();
    const header = /<header[^>]*>([\s\S]*?)<\/header>/.exec(html)?.[1] ?? "";
    const group = /<div role="group" aria-label="Theme"[^>]*>([\s\S]*?)<\/div>/.exec(header)?.[1] ?? "";

    expect(group.match(/<button/g)).toHaveLength(2);
    expect(group).toContain("Light");
    expect(group).toContain("Dark");
    // The server sees neither the reader's storage nor the system's setting, so it marks neither as in use.
    expect(group).not.toContain("aria-pressed");
  });

  it("shows this month's spend beside Claude answers on", async () => {
    api(async () => report({}), async () => Response.json({ month_usd: 0.42, limit_usd: 20 }));
    const header = /<header[^>]*>([\s\S]*?)<\/header>/.exec(await render())?.[1] ?? "";
    expect(header).toMatch(/Claude answers on[\s\S]*\$0\.42 of \$20 this month/);

    api(async () => report({}), async () => Response.json({ month_usd: 0.42, limit_usd: null }));
    const unlimited = /<header[^>]*>([\s\S]*?)<\/header>/.exec(await render())?.[1] ?? "";
    expect(unlimited).toContain("$0.42 this month");
    expect(unlimited).not.toContain(" of $");
  });

  it("marks the spend near and over the limit", async () => {
    const header = async (month_usd: number, limit_usd = 5) => {
      api(async () => report({}), async () => Response.json({ month_usd, limit_usd }));
      return /<header[^>]*>([\s\S]*?)<\/header>/.exec(await render())?.[1] ?? "";
    };

    // On the line, in cents, so floating point cannot move it: 2.4 is 80% of 3.
    expect(await header(4)).toContain("$4 of $5 this month · near the limit");
    expect(await header(2.4, 3)).toContain("$2.40 of $3 this month · near the limit");
    expect(await header(5)).toContain("$5 of $5 this month · limit reached");
    expect(await header(0, 0)).toContain("$0 of $0 this month · limit reached");

    const near = await header(4.1);
    expect(near).toContain("$4.10 of $5 this month · near the limit");
    expect(near).toContain("bg-amber-50");

    const over = await header(5.2);
    expect(over).toContain("$5.20 of $5 this month · limit reached");
    expect(over).toContain("bg-rose-50");

    const under = await header(1);
    expect(under).toContain("$1 of $5 this month");
    expect(under).not.toMatch(/near the limit|limit reached|bg-amber-50|bg-rose-50/);
  });

  it("shows no spend when it cannot be read", async () => {
    api(async () => report({}), async () => new Response("unavailable", { status: 503 }));
    expect(await render()).not.toContain("this month");

    api(async () => report({}), async () => Response.json({ month_usd: "a lot" }));
    expect(await render()).not.toContain("this month");

    // Without a key the page does not ask for the spend at all.
    const fetchMock = api(async () => report({ answers: "no_key" }), async () => Response.json({ month_usd: 1 }));
    expect(await render()).not.toContain("this month");
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["http://api.test:8000/health"]);
  });

  it("shows the search-only banner when the API has no key", async () => {
    api(async () => report({ answers: "no_key" }));
    const html = await render();
    expect(html).toContain(BANNER);
    expect(html).not.toContain("Claude answers on");
  });

  it("still renders when the API is degraded or cannot be reached", async () => {
    api(async () => report({ status: "degraded", db: "unavailable" }, 503));
    const degraded = await render();
    expect(degraded).toContain("API degraded: database unavailable");
    expect(degraded).toContain("GitHub URL or folder name");

    api(async () => {
      throw new TypeError("fetch failed");
    });
    const unreachable = await render();
    expect(unreachable).toContain("API unavailable");
    expect(unreachable).toContain("GitHub URL or folder name");
    expect(unreachable).toContain('placeholder="Ask about this repository"');
    // Health said nothing about a key, so the page claims neither that one is missing nor that answers are on.
    expect(unreachable).not.toContain(BANNER);
    expect(unreachable).not.toContain("Claude answers on");
  });

  it("names its author, with contact, source and licence links", async () => {
    api(async () => report({}));

    const html = await render();
    // The page's own footer comes after <main>, once; the chat's session-cost footer sits inside it.
    expect(html.match(/<\/main>\s*<footer/g)).toHaveLength(1);
    const footer = /<\/main>\s*<footer[^>]*>([\s\S]*?)<\/footer>/.exec(html)?.[1] ?? "";
    const links = [...footer.matchAll(/<a ([^>]*)>([\s\S]*?)<\/a>/g)].map(([, attributes, text]) => ({
      href: /href="([^"]*)"/.exec(attributes)?.[1],
      text: text.replace(/<[^>]*>/g, ""),
      newTab: /target="_blank"/.test(attributes) && /rel="noopener noreferrer"/.test(attributes),
    }));

    expect(links).toEqual([
      { href: "https://akj.is-a.dev", text: "Arun Kumar Jayakodi", newTab: true },
      { href: "https://akj.is-a.dev/#contact", text: "Contact", newTab: true },
      { href: "https://github.com/jakthegr8", text: "GitHub", newTab: true },
      { href: "https://github.com/jakthegr8/repolens", text: "Source", newTab: true },
      { href: "https://github.com/jakthegr8/repolens/blob/main/LICENSE", text: "MIT licence", newTab: true },
    ]);
    expect(footer).toContain("Built by");
    expect(footer).toContain("© 2026 Arun Kumar Jayakodi");
    // The contact is the author's own site: the page holds no mail address to scrape. The address check reads the
    // markup without its scripts, whose payloads may hold text such as `package@1.2.3`.
    expect(html).not.toContain("mailto:");
    expect(html.replace(/<script[\s\S]*?<\/script>/g, "")).not.toMatch(/[\w.+-]+@[\w-]+\.[a-z]{2,}/i);
  });

  it("offers the demo behind a button", async () => {
    api(async () => report({}));

    const html = await render();
    const dialog = /<dialog[^>]*>[\s\S]*?<\/dialog>/.exec(html)?.[0] ?? "";
    const tag = /<video[^>]*>/.exec(dialog)?.[0] ?? "";

    // The label sits inside one button, not across two.
    expect(html).toMatch(/<button[^>]*>(?:(?!<\/button>)[\s\S])*Watch the demo(?:(?!<\/button>)[\s\S])*<\/button>/);
    // No page shows the video: its one element sits in a dialog that is closed.
    expect(html.match(/<video/g)).toHaveLength(1);
    expect(/<dialog[^>]*>/.exec(dialog)?.[0]).not.toMatch(/\sopen/);
    expect(tag).toMatch(/\scontrols=""/);
    expect(tag).toMatch(/\spreload="none"/);
    // A still image would load with the page, so it waits for the dialog to open.
    expect(tag).not.toMatch(/poster/);
    expect(tag).not.toMatch(/autoplay/i);
    expect(dialog).toContain('<source src="/demo/repolens-demo.mp4" type="video/mp4"/>');
    expect(dialog).toContain("Kevin MacLeod");
    expect(dialog).toContain("CC BY 4.0");
  });

  it("serves the video from the app itself", () => {
    const demo = fileURLToPath(new URL("../../public/demo/", import.meta.url));
    const video = readFileSync(`${demo}repolens-demo.mp4`);
    const still = readFileSync(`${demo}repolens-demo-poster.jpg`);

    // An MP4 file opens with a box whose type is "ftyp", and a JPEG with the bytes FF D8.
    expect(video.subarray(4, 8).toString("latin1")).toBe("ftyp");
    expect(still.subarray(0, 2).toString("hex")).toBe("ffd8");
    // A size limit keeps the image small.
    expect(statSync(`${demo}repolens-demo.mp4`).size).toBeLessThan(10_000_000);
  });

  it("asks the local API when API_URL is not set", async () => {
    const fetchMock = api(async () => report({}));
    vi.stubEnv("API_URL", undefined);

    await render();

    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8000/health");
  });
});
