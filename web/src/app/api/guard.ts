// The names the web app is served on. A page whose DNS name was rebound to 127.0.0.1 still sends its own name.
const LOCAL_NAMES = new Set(["localhost", "127.0.0.1", "[::1]"]);

/**
 * Refuses what a page on another site could send to the proxy routes (design.md, decision 18): a `Host` outside
 * the served names (403), an `Origin` other than this app's own (403), and a body that is not JSON (415). Returns
 * the refusal, or null to let the request through.
 */
export function guard(request: Request): Response | null {
  const host = parse(`http://${request.headers.get("host")}`);
  if (!host || !served(host.hostname)) return refuse(403, "this host name is not served");
  const origin = request.headers.get("origin");
  // A browser sends Origin with every POST. A request without one comes from a client that is not a browser: on
  // this machine, or past the demo proxy's password.
  if (origin !== null && parse(origin)?.host !== host.host) return refuse(403, "requests from other sites are refused");
  if (request.method !== "GET" && mediaType(request.headers.get("content-type")) !== "application/json") {
    return refuse(415, "the body must be JSON, sent as application/json");
  }
  return null;
}

/** The local names, and the names in `WEB_ALLOWED_HOSTS`, comma-separated, read on each request as `API_URL` is. */
function served(hostname: string): boolean {
  const listed = (process.env.WEB_ALLOWED_HOSTS ?? "").split(",").map((name) => name.trim().toLowerCase());
  return LOCAL_NAMES.has(hostname) || listed.includes(hostname);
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
