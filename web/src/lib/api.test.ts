import { describe, expect, it } from "vitest";

import { getApiHealth } from "./api";

const API = "http://api.test";

function respond(status: number, body: string): typeof fetch {
  return async () => new Response(body, { status, headers: { "content-type": "application/json" } });
}

const report = (status: string, db: string) => JSON.stringify({ status, db, version: "0.1.0" });

describe("getApiHealth", () => {
  it("maps ok", async () => {
    expect(await getApiHealth(API, respond(200, report("ok", "ok")))).toBe("ok");
  });

  it("maps 503 degraded", async () => {
    expect(await getApiHealth(API, respond(503, report("degraded", "unavailable")))).toBe("degraded");
  });

  it("maps a network failure", async () => {
    const unreachable: typeof fetch = async () => {
      throw new TypeError("fetch failed");
    };
    expect(await getApiHealth(API, unreachable)).toBe("unavailable");
  });

  it("maps a malformed body", async () => {
    expect(await getApiHealth(API, respond(200, "<html>proxy error</html>"))).toBe("unavailable");
  });

  it("asks the health endpoint without caching", async () => {
    let called: { url: string; init?: RequestInit } | undefined;
    const spy: typeof fetch = async (input, init) => {
      called = { url: String(input), init };
      return new Response(report("ok", "ok"), { status: 200 });
    };

    await getApiHealth(API, spy);

    expect(called?.url).toBe(`${API}/health`);
    expect(called?.init?.cache).toBe("no-store");
  });
});
