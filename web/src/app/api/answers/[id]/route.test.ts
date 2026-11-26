// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LEDGER_ROW } from "@/lib/events.fixture";

import { GET } from "./route";

let upstream: ReturnType<typeof vi.fn<typeof fetch>>;

beforeEach(() => {
  upstream = vi.fn<typeof fetch>(async () => Response.json(LEDGER_ROW));
  vi.stubGlobal("fetch", upstream);
  vi.stubEnv("API_URL", "http://api.test:8000");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function get(id: string, host = "localhost:3000"): Promise<Response> {
  const request = new Request(`http://localhost:3000/api/answers/${encodeURIComponent(id)}`, { headers: { host } });
  return GET(request, { params: Promise.resolve({ id }) });
}

describe("GET /api/answers/[id]", () => {
  it("refuses a foreign host", async () => {
    for (const [id, host] of [
      ["12", "attacker.example:3000"],
      ["12", "localhost.attacker.example:3000"],
      ["12abc", "attacker.example:3000"],
    ]) {
      const response = await get(id, host);
      expect(response.status, host).toBe(403);
    }
    expect(upstream).not.toHaveBeenCalled();
  });

  it("refuses an id that is not digits", async () => {
    for (const id of ["12abc", "-1", "1.5", " 12", "", "1e3", "０１", "١٢", "12/../../repos/current"]) {
      const response = await get(id);
      expect(response.status, JSON.stringify(id)).toBe(400);
      expect(typeof (await response.json()).detail).toBe("string");
    }
    expect(upstream).not.toHaveBeenCalled();
  });

  it("passes the API's answer through", async () => {
    const found = await get("12");
    expect(found.status).toBe(200);
    expect(await found.json()).toEqual(LEDGER_ROW);
    expect(upstream.mock.calls[0][0]).toBe("http://api.test:8000/answers/12");
    expect(upstream.mock.calls[0][1]?.method).toBe("GET");

    for (const [status, detail] of [
      [404, "no answer has the id 12"],
      [503, "the database is unavailable"],
    ] as const) {
      upstream.mockResolvedValueOnce(Response.json({ detail }, { status }));
      const response = await get("12");
      expect(response.status).toBe(status);
      expect(await response.json()).toEqual({ detail });
    }
  });
});
