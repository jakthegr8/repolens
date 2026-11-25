export type ApiHealth = "ok" | "degraded" | "unavailable";

type HealthReport = { status: string };

function isHealthReport(body: unknown): body is HealthReport {
  return typeof body === "object" && body !== null && typeof (body as HealthReport).status === "string";
}

/** Reads the API's /health. Anything other than a well-formed report counts as "unavailable". */
export async function getApiHealth(baseUrl: string, fetchImpl: typeof fetch = fetch): Promise<ApiHealth> {
  let ok: boolean;
  let body: unknown;
  try {
    const response = await fetchImpl(`${baseUrl}/health`, {
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    });
    ok = response.ok;
    body = await response.json();
  } catch {
    // Unreachable, timed out or not JSON: the page shows "unavailable" instead of an error.
    return "unavailable";
  }
  if (!isHealthReport(body)) return "unavailable";
  if (body.status === "ok" && ok) return "ok";
  if (body.status === "degraded") return "degraded";
  return "unavailable";
}
