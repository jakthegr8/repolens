// @vitest-environment node
import { prerender } from "react-dom/static";
import { afterEach, describe, expect, it, vi } from "vitest";

import Home from "./page";

const BANNER = "Answers need an Anthropic API key.";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function api(health: () => Promise<Response>) {
  const fetchMock = vi.fn<typeof fetch>(health);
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

    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["http://api.test:8000/health"]);
    expect(html).toContain(">RepoLens</h1>");
    expect(html).toContain("API ok");
    expect(html).toContain("GitHub URL or folder name");
    expect(html).toContain('placeholder="How are passwords hashed?"');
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
    expect(unreachable).toContain('placeholder="How are passwords hashed?"');
    // Health said nothing about a key, so the page claims neither that one is missing nor that answers are on.
    expect(unreachable).not.toContain(BANNER);
    expect(unreachable).not.toContain("Claude answers on");
  });

  it("asks the local API when API_URL is not set", async () => {
    const fetchMock = api(async () => report({}));
    vi.stubEnv("API_URL", undefined);

    await render();

    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8000/health");
  });
});
