// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { POST as postAsk } from "./ask/route";
import { GET as getCurrent } from "./repos/current/route";
import { POST as postRepos } from "./repos/route";

type Headers = Record<string, string | undefined>;

const SAME_ORIGIN: Headers = {
  host: "localhost:3000",
  origin: "http://localhost:3000",
  "content-type": "application/json",
};
const BODY = '{"question": "How are passwords hashed?"}';

function request(method: string, headers: Headers): Request {
  const set = Object.entries(headers).filter((entry): entry is [string, string] => entry[1] !== undefined);
  return new Request("http://localhost:3000/api/route", {
    method,
    headers: set,
    body: method === "GET" ? undefined : BODY,
  });
}

let upstream: ReturnType<typeof vi.fn<typeof fetch>>;

beforeEach(() => {
  upstream = vi.fn<typeof fetch>(async () => Response.json({ id: 1, status: "indexing" }, { status: 202 }));
  vi.stubGlobal("fetch", upstream);
  vi.stubEnv("API_URL", "http://api.test:8000");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("the proxy routes' guard", () => {
  it("refuses cross-site requests", async () => {
    const refused: Array<[Headers, number]> = [
      [{ origin: "https://attacker.example" }, 403],
      [{ origin: "http://localhost:8080" }, 403],
      [{ origin: "null" }, 403],
      [{ "content-type": "text/plain" }, 415],
      [{ "content-type": "application/x-www-form-urlencoded" }, 415],
      [{ "content-type": "multipart/form-data; boundary=x" }, 415],
      [{ "content-type": undefined }, 415],
      // A host name rebound to 127.0.0.1 by its DNS: the page counts as same-origin, so only the Host gives it away.
      [{ host: "attacker.example:3000", origin: "http://attacker.example:3000" }, 403],
      [{ host: "localhost.attacker.example:3000", origin: undefined }, 403],
      [{ host: undefined, origin: undefined }, 403],
    ];
    for (const route of [postAsk, postRepos]) {
      for (const [headers, status] of refused) {
        const response = await route(request("POST", { ...SAME_ORIGIN, ...headers }));
        expect(response.status, JSON.stringify(headers)).toBe(status);
        expect(typeof (await response.json()).detail).toBe("string");
      }
    }
    expect((await getCurrent(request("GET", { host: "attacker.example:3000" }))).status).toBe(403);
    expect((await getCurrent(request("GET", { host: "localhost:3000", origin: "https://x.example" }))).status).toBe(403);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("forwards same-origin requests to the API", async () => {
    const allowed: Headers[] = [
      SAME_ORIGIN,
      { host: "127.0.0.1:3000", origin: "http://127.0.0.1:3000", "content-type": "application/json; charset=utf-8" },
      { host: "[::1]:3000", origin: "http://[::1]:3000", "content-type": "Application/JSON" },
      // No Origin: not sent by a browser page, such as curl on this machine.
      { host: "localhost:3000", "content-type": "application/json" },
    ];
    for (const headers of allowed) {
      upstream.mockClear();
      const response = await postRepos(request("POST", headers));
      expect(response.status, JSON.stringify(headers)).toBe(202);
      expect(await response.json()).toEqual({ id: 1, status: "indexing" });
      const [url, init] = upstream.mock.calls[0];
      expect(url).toBe("http://api.test:8000/repos");
      expect(init?.method).toBe("POST");
      expect(new TextDecoder().decode(init?.body as ArrayBuffer)).toBe(BODY);
    }

    upstream.mockClear();
    await postAsk(request("POST", SAME_ORIGIN));
    expect(upstream.mock.calls[0][0]).toBe("http://api.test:8000/ask");

    upstream.mockClear();
    upstream.mockResolvedValueOnce(Response.json({ detail: "no repository has been ingested" }, { status: 404 }));
    const current = await getCurrent(request("GET", { host: "localhost:3000" }));
    expect(upstream.mock.calls[0][0]).toBe("http://api.test:8000/repos/current");
    expect(upstream.mock.calls[0][1]?.method).toBe("GET");
    expect(current.status).toBe(404);
    expect(await current.json()).toEqual({ detail: "no repository has been ingested" });
  });

  it("answers 502 when the API cannot be reached", async () => {
    upstream.mockRejectedValueOnce(new TypeError("fetch failed"));
    const response = await postAsk(request("POST", SAME_ORIGIN));
    expect(response.status).toBe(502);
    expect(await response.json()).toEqual({ detail: "the API could not be reached" });
  });

  it("refuses a POST that says nothing about its body", async () => {
    // No body and no content type, as `curl -X POST` sends. The other cases here carry a body, which gives the
    // request a content type of its own.
    const bare = new Request("http://localhost:3000/api/repos", { method: "POST", headers: { host: "localhost:3000" } });
    expect(bare.headers.get("content-type")).toBeNull();

    const response = await postRepos(bare);

    expect(response.status).toBe(415);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("asks the local API when API_URL is not set", async () => {
    vi.stubEnv("API_URL", undefined);
    await getCurrent(request("GET", { host: "localhost:3000" }));
    expect(upstream.mock.calls[0][0]).toBe("http://localhost:8000/repos/current");
  });

  it("serves the host names listed in WEB_ALLOWED_HOSTS", async () => {
    const demo: Headers = { ...SAME_ORIGIN, host: "demo.example.org", origin: "https://demo.example.org" };
    vi.stubEnv("WEB_ALLOWED_HOSTS", undefined);
    expect((await postRepos(request("POST", demo))).status).toBe(403);

    // Spaces, capitals and an empty entry, as an operator may write the list.
    vi.stubEnv("WEB_ALLOWED_HOSTS", " Demo.Example.org, ,other.example ");
    for (const host of ["demo.example.org", "other.example"]) {
      upstream.mockClear();
      const response = await postRepos(request("POST", { ...demo, host, origin: `https://${host}` }));
      expect(response.status, host).toBe(202);
      expect(upstream).toHaveBeenCalledOnce();
    }
    expect((await postRepos(request("POST", SAME_ORIGIN))).status).toBe(202);

    upstream.mockClear();
    const refused: Headers[] = [
      { ...demo, host: "attacker.example", origin: "https://attacker.example" },
      { ...demo, origin: "https://attacker.example" },
      // A listed name inside a longer one is not that name.
      { ...demo, host: "demo.example.org.attacker.example", origin: undefined },
    ];
    for (const headers of refused) {
      expect((await postRepos(request("POST", headers))).status, JSON.stringify(headers)).toBe(403);
    }
    expect(upstream).not.toHaveBeenCalled();
  });

  it("passes on only the headers the page needs", async () => {
    upstream.mockResolvedValueOnce(
      new Response("{}", {
        headers: {
          "content-type": "application/json",
          "x-request-id": "4bf92f3577b34da6a3ce929d0e0e4736",
          "set-cookie": "session=1",
          server: "uvicorn",
        },
      }),
    );
    const response = await getCurrent(request("GET", { host: "localhost:3000" }));
    expect([...response.headers.keys()].sort()).toEqual(["content-type", "x-request-id"]);
  });
});
