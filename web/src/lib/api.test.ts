import { describe, expect, it } from "vitest";

import { getApiHealth } from "./api";

const API = "http://api.test";

function respond(status: number, body: string): typeof fetch {
  return async () => new Response(body, { status, headers: { "content-type": "application/json" } });
}

const report = (status: string, db: string) => JSON.stringify({ status, db, version: "0.1.0" });

describe("getApiHealth", () => {
  it("maps ok", async () => {
    expect((await getApiHealth(API, respond(200, report("ok", "ok")))).status).toBe("ok");
  });

  it("maps 503 degraded", async () => {
    expect((await getApiHealth(API, respond(503, report("degraded", "unavailable")))).status).toBe("degraded");
  });

  it("maps a network failure", async () => {
    const unreachable: typeof fetch = async () => {
      throw new TypeError("fetch failed");
    };
    expect(await getApiHealth(API, unreachable)).toEqual({ status: "unavailable", answers: "unknown" });
  });

  it("maps a malformed body", async () => {
    expect((await getApiHealth(API, respond(200, "<html>proxy error</html>"))).status).toBe("unavailable");
  });

  it("reads whether answers are enabled", async () => {
    const answers = async (value: unknown) => {
      const body = JSON.stringify({ status: "ok", db: "ok", answers: value, version: "0.2.0" });
      return (await getApiHealth(API, respond(200, body))).answers;
    };
    expect(await answers("enabled")).toBe("enabled");
    expect(await answers("no_key")).toBe("no_key");
    expect(await answers("maybe")).toBe("unknown");
    expect((await getApiHealth(API, respond(200, report("ok", "ok")))).answers).toBe("unknown");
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
