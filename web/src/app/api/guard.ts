// The names the web app is served on. A page whose DNS name was rebound to 127.0.0.1 still sends its own name.
const LOCAL_NAMES = new Set(["localhost", "127.0.0.1", "[::1]"]);

/**
 * Refuses what a page on another site could send to the proxy routes (design.md, decision 18): a `Host` outside
 * the local names (403), an `Origin` other than this app's own (403), and a body that is not JSON (415). Returns
 * the refusal, or null to let the request through.
 */
export function guard(request: Request): Response | null {
  const host = parse(`http://${request.headers.get("host")}`);
  if (!host || !LOCAL_NAMES.has(host.hostname)) return refuse(403, "this host name is not served");
  const origin = request.headers.get("origin");
  // A browser sends Origin with every POST. A request without one comes from a client on this machine.
  if (origin !== null && parse(origin)?.host !== host.host) return refuse(403, "requests from other sites are refused");
  if (request.method !== "GET" && mediaType(request.headers.get("content-type")) !== "application/json") {
    return refuse(415, "the body must be JSON, sent as application/json");
  }
  return null;
}

function parse(url: string): URL | null {
  try {
    return new URL(url);
  } catch {
    return null; // not a URL, such as the Origin "null": refused by the caller
  }
}

function mediaType(contentType: string | null): string {
  return (contentType ?? "").split(";")[0].trim().toLowerCase();
}

function refuse(status: number, detail: string): Response {
  return Response.json({ detail }, { status });
}
