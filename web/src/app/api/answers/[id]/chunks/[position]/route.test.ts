// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CHUNK_LINES } from "@/lib/events.fixture";

import { GET } from "./route";

let upstream: ReturnType<typeof vi.fn<typeof fetch>>;

beforeEach(() => {
  upstream = vi.fn<typeof fetch>(async () => Response.json(CHUNK_LINES));
  vi.stubGlobal("fetch", upstream);
  vi.stubEnv("API_URL", "http://api.test:8000");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function get(id: string, position: string, host = "localhost:3000"): Promise<Response> {
  const path = `${encodeURIComponent(id)}/chunks/${encodeURIComponent(position)}`;
  const request = new Request(`http://localhost:3000/api/answers/${path}`, { headers: { host } });
  return GET(request, { params: Promise.resolve({ id, position }) });
}

describe("GET /api/answers/[id]/chunks/[position]", () => {
  it("refuses a foreign host", async () => {
    for (const [id, position] of [
      ["12", "0"],
      ["12abc", "0"],
      ["12", "0abc"],
    ]) {
      const response = await get(id, position, "attacker.example:3000");
      expect(response.status, `${id} ${position}`).toBe(403);
    }
    expect(upstream).not.toHaveBeenCalled();
  });

  it("refuses an id or a position that is not digits", async () => {
    for (const bad of ["12abc", "-1", "1.5", " 1", "", "1e3", "０", "١", "0/../../repos/current"]) {
      for (const [id, position] of [
        [bad, "0"],
        ["12", bad],
      ]) {
        const response = await get(id, position);
        expect(response.status, JSON.stringify([id, position])).toBe(400);
        expect(typeof (await response.json()).detail).toBe("string");
      }
    }
    expect(upstream).not.toHaveBeenCalled();
  });

  it("passes the API's answer through", async () => {
    const found = await get("12", "1");
    expect(found.status).toBe(200);
    expect(await found.json()).toEqual(CHUNK_LINES);
    expect(upstream.mock.calls[0][0]).toBe("http://api.test:8000/answers/12/chunks/1");
    expect(upstream.mock.calls[0][1]?.method).toBe("GET");

    for (const [status, detail] of [
      [404, "answer 12 has no retrieved chunk 1"],
      [410, "the index answer 12 used was replaced, and its chunks with it"],
    ] as const) {
      upstream.mockResolvedValueOnce(Response.json({ detail }, { status }));
      const response = await get("12", "1");
      expect(response.status).toBe(status);
      expect(await response.json()).toEqual({ detail });
    }
  });
});
