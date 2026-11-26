import { guard } from "./guard";

/**
 * Sends a guarded request on to the API, and passes the API's response back unchanged: its status, its content
 * type, cache control and request id, and its body streamed as it arrives.
 */
export async function proxy(request: Request, path: string): Promise<Response> {
  const refused = guard(request);
  if (refused) return refused;
  const hasBody = request.method !== "GET";
  let upstream: Response;
  try {
    // API_URL is read at request time, so one image works wherever the API lives.
    upstream = await fetch(`${process.env.API_URL ?? "http://localhost:8000"}${path}`, {
      method: request.method,
      // identity: a compressed stream would be decoded here and its events held back to fill a buffer.
      headers: hasBody
        ? { "content-type": "application/json", "accept-encoding": "identity" }
        : { "accept-encoding": "identity" },
      body: hasBody ? await request.arrayBuffer() : undefined,
      // Aborted when the browser leaves, which closes the API's connection and cancels its run.
      signal: request.signal,
      cache: "no-store",
    });
  } catch {
    // Any failure to reach the API, reported to the page in the API's own error shape.
    return Response.json({ detail: "the API could not be reached" }, { status: 502 });
  }
  const headers = new Headers();
  for (const name of ["content-type", "cache-control", "x-request-id"]) {
    const value = upstream.headers.get(name);
    if (value) headers.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers });
}
