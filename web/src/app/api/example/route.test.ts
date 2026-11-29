// @vitest-environment node
import { afterEach, describe, expect, it, vi } from "vitest";

import { GET } from "./route";

const EXAMPLE = "https://github.com/acme/tiny-shop";
const ask = (host = "localhost:3000") => GET(new Request("http://localhost:3000/api/example", { headers: { host } }));

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("GET /api/example", () => {
  it("answers the setting, trimmed, or null", async () => {
    vi.stubEnv("WEB_EXAMPLE_SOURCE", `  ${EXAMPLE}\n`);
    const set = ask();
    expect(set.status).toBe(200);
    expect(set.headers.get("cache-control")).toBe("no-store");
    expect(await set.json()).toEqual({ source: EXAMPLE });

    // Read on each request: the next one sees the setting as it is then.
    vi.stubEnv("WEB_EXAMPLE_SOURCE", "   ");
    expect(await ask().json()).toEqual({ source: null });
    vi.unstubAllEnvs();
    expect(await ask().json()).toEqual({ source: null });
  });

  it("refuses a host it does not serve", async () => {
    vi.stubEnv("WEB_EXAMPLE_SOURCE", EXAMPLE);
    const refused = ask("evil.example");
    expect(refused.status).toBe(403);
    expect(await refused.json()).toEqual({ detail: "this host name is not served" });
  });
});
