import { guard } from "../guard";

// The setting is read on each request, as API_URL is, so one image serves any deployment.
export const dynamic = "force-dynamic";

/** The operator's example source for the ingest form, or null when `WEB_EXAMPLE_SOURCE` is unset or blank. */
export function GET(request: Request): Response {
  const refused = guard(request);
  if (refused) return refused;
  const source = (process.env.WEB_EXAMPLE_SOURCE ?? "").trim();
  return Response.json({ source: source || null }, { headers: { "cache-control": "no-store" } });
}
