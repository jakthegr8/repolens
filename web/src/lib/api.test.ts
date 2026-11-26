import { describe, expect, it } from "vitest";

import { errorMessage, getApiHealth } from "./api";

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

  it("maps a report it does not expect as unavailable", async () => {
    // A status the page has no words for.
    expect((await getApiHealth(API, respond(200, report("starting", "ok")))).status).toBe("unavailable");
    // "ok" in the body does not outweigh a failing HTTP status.
    expect((await getApiHealth(API, respond(500, report("ok", "ok")))).status).toBe("unavailable");
    // JSON, but not a report.
    for (const body of ["null", "[]", '"ok"', '{"status": 200}']) {
      expect(await getApiHealth(API, respond(200, body)), body).toEqual({ status: "unavailable", answers: "unknown" });
    }
  });
});

describe("errorMessage", () => {
  const error = (body: string, status = 502) => new Response(body, { status });

  it("gives the detail of an API error", async () => {
    expect(await errorMessage(error('{"detail": "no repository is indexed"}', 404))).toBe("no repository is indexed");
  });

  it("joins the messages of a validation error", async () => {
    const detail = [
      { loc: ["body", "question"], msg: "String should have at least 1 character" },
      { loc: ["body", "mode"], msg: "Input should be 'agent' or 'single_shot'" },
    ];
    expect(await errorMessage(error(JSON.stringify({ detail }), 422))).toBe(
      "String should have at least 1 character; Input should be 'agent' or 'single_shot'",
    );
  });

  it("falls back to the status when the body gives no message", async () => {
    for (const body of [
      "<html>bad gateway</html>",
      "",
      "null",
      '"down"',
      "{}",
      '{"detail": 7}',
      '{"detail": []}',
      '{"detail": [null, {"loc": ["body"]}, {"msg": 3}]}',
    ]) {
      expect(await errorMessage(error(body)), body).toBe("The web server answered 502.");
    }
  });
});
