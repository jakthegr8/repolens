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

  it("shows the search-only banner when the API has no key", async () => {
    api(async () => report({ answers: "no_key" }));
    expect(await render()).toContain(BANNER);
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
    // Health said nothing about a key, so the page does not claim one is missing.
    expect(unreachable).not.toContain(BANNER);
  });

  it("asks the local API when API_URL is not set", async () => {
    const fetchMock = api(async () => report({}));
    vi.stubEnv("API_URL", undefined);

    await render();

    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8000/health");
  });
});
