export type ApiHealth = "ok" | "degraded" | "unavailable";

/** Whether the API can answer: "unknown" when /health does not say, as before answers existed. */
export type Answers = "enabled" | "no_key" | "unknown";

export type Health = { status: ApiHealth; answers: Answers };

type HealthReport = { status: string; answers?: unknown };

function isHealthReport(body: unknown): body is HealthReport {
  return typeof body === "object" && body !== null && typeof (body as HealthReport).status === "string";
}

/** Reads the API's /health. Anything other than a well-formed report counts as "unavailable". */
export async function getApiHealth(baseUrl: string, fetchImpl: typeof fetch = fetch): Promise<Health> {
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
    return { status: "unavailable", answers: "unknown" };
  }
  if (!isHealthReport(body)) return { status: "unavailable", answers: "unknown" };
  const answers = body.answers === "enabled" || body.answers === "no_key" ? body.answers : "unknown";
  if (body.status === "ok" && ok) return { status: "ok", answers };
  if (body.status === "degraded") return { status: "degraded", answers };
  return { status: "unavailable", answers };
}

/** This calendar month's answer costs, estimated at list prices, and the limit the operator set, if any. */
export type Spend = { month_usd: number; limit_usd: number | null };

function isSpend(body: unknown): body is Spend {
  if (typeof body !== "object" || body === null) return false;
  const { month_usd: month, limit_usd: limit } = body as Record<string, unknown>;
  return typeof month === "number" && (limit === null || typeof limit === "number");
}

/** Reads the API's /spend, or null when it cannot: the header then shows no spend. */
export async function getSpend(baseUrl: string, fetchImpl: typeof fetch = fetch): Promise<Spend | null> {
  try {
    const response = await fetchImpl(`${baseUrl}/spend`, { cache: "no-store", signal: AbortSignal.timeout(3000) });
    const body: unknown = await response.json();
    return response.ok && isSpend(body) ? body : null;
  } catch {
    return null; // unreachable, timed out or not JSON
  }
}

/** The message of an error response: FastAPI's `detail`, the messages of a validation error, or the status. */
export async function errorMessage(response: Response): Promise<string> {
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    body = null; // not JSON, such as a proxy's error page: the status is all there is to show
  }
  const detail = typeof body === "object" && body !== null ? (body as { detail?: unknown }).detail : undefined;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => (item as { msg?: unknown })?.msg).filter((msg) => typeof msg === "string");
    if (messages.length > 0) return messages.join("; ");
  }
  return `The web server answered ${response.status}.`;
}
