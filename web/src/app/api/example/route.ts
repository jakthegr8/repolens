import { guard } from "../guard";

/**
 * The operator's example source for the ingest form, or null when `WEB_EXAMPLE_SOURCE` is unset or blank. The guard
 * reads the request, so this runs on each request, and the setting is read then, as API_URL is: one image serves any
 * deployment.
 */
export function GET(request: Request): Response {
  const refused = guard(request);
  if (refused) return refused;
  const source = (process.env.WEB_EXAMPLE_SOURCE ?? "").trim();
  return Response.json({ source: source || null }, { headers: { "cache-control": "no-store" } });
}
