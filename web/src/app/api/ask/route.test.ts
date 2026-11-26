// @vitest-environment node
import { once } from "node:events";
import { createServer, type IncomingHttpHeaders } from "node:http";
import type { AddressInfo } from "node:net";

import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

import { ANSWER_EVENTS } from "@/lib/events.fixture";

import nextConfig from "../../../../next.config";
import { POST } from "./route";

const QUESTION = '{"question": "How are passwords hashed?"}';

const REQUEST_ID = "4bf92f3577b34da6a3ce929d0e0e4736";
let seen: { method?: string; url?: string; headers: IncomingHttpHeaders; body: string } | undefined;
let release: (() => void) | undefined;
let closed: Promise<unknown> = Promise.resolve();

// A fake API that sends each event only after the test has read the one before. A proxy that held events back
// would leave the test waiting, so each read proves an event arrived as the API sent it.
const api = createServer(async (req, res) => {
  let body = "";
  for await (const chunk of req) body += chunk;
  seen = { method: req.method, url: req.url, headers: req.headers, body };
  closed = once(res, "close");
  res.writeHead(200, {
    "content-type": "text/event-stream",
    "cache-control": "no-cache, no-transform",
    "x-request-id": REQUEST_ID,
  });
  for (const event of ANSWER_EVENTS) {
    res.write(event);
    await new Promise<void>((resolve) => {
      release = resolve;
    });
  }
  res.end();
});

beforeAll(async () => {
  api.listen(0, "127.0.0.1");
  await once(api, "listening");
  vi.stubEnv("API_URL", `http://127.0.0.1:${(api.address() as AddressInfo).port}`);
});

afterAll(() => {
  vi.unstubAllEnvs();
  api.closeAllConnections();
  api.close();
});

function ask(): Request {
  return new Request("http://localhost:3000/api/ask", {
    method: "POST",
    headers: { host: "localhost:3000", origin: "http://localhost:3000", "content-type": "application/json" },
    body: QUESTION,
  });
}

describe("POST /api/ask", () => {
  it("streams the API's events through unchanged", async () => {
    const response = await POST(ask());

    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toBe("text/event-stream");
    expect(response.headers.get("cache-control")).toBe("no-cache, no-transform");
    expect(response.headers.get("x-request-id")).toBe(REQUEST_ID); // so an error seen on port 3000 can be looked up
    expect(response.headers.get("content-encoding")).toBeNull();
    const reader = response.body!.getReader();
    const decoder = new TextDecoder();
    for (const event of ANSWER_EVENTS) {
      let received = "";
      while (received.length < event.length) {
        const { value, done } = await reader.read();
        if (done) break;
        received += decoder.decode(value, { stream: true });
      }
      expect(received).toBe(event);
      release?.();
    }
    expect((await reader.read()).done).toBe(true);

    expect(seen).toMatchObject({ method: "POST", url: "/ask", body: QUESTION });
    expect(seen?.headers["content-type"]).toBe("application/json");
    // Asked uncompressed from the API, and served uncompressed: gzip would hold events back to fill its buffer.
    expect(seen?.headers["accept-encoding"]).toBe("identity");
    expect(nextConfig.compress).toBe(false);
  });

  it("stops the API's stream when the caller leaves", async () => {
    const response = await POST(ask());
    const reader = response.body!.getReader();
    await reader.read();

    await reader.cancel();

    // The fake API sees its connection close, which is how the API learns to cancel the run.
    await closed;
  });
});
