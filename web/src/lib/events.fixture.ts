// Event text for tests, written by hand from the event contract in openspec/changes/m2-answers/design.md, in the
// wire format /ask streams: `event: <name>`, `data: <one JSON object>`, then a blank line.

export const AUTH_LINES = [
  "def hash_password(password: str, salt: bytes) -> bytes:",
  '    """PBKDF2-HMAC-SHA256 over the password with a per-user salt."""',
  '    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)',
  "",
  "",
  "def verify_password(password: str, salt: bytes, expected: bytes) -> bool:",
  "    return hmac.compare_digest(hash_password(password, salt), expected)",
];

export const ANSWER_TEXT =
  "Passwords are hashed with PBKDF2-HMAC-SHA256 and a per-user salt, and checked in constant time [1](#cite-1).";

const answer = {
  mode: "agent",
  outcome: "answered",
  stop_reason: "end_turn",
  text: ANSWER_TEXT,
  citations: [
    { n: 1, path: "app/auth.py", start_line: 18, end_line: 24, permalink: null, lines: AUTH_LINES },
  ],
  dropped: [],
};

export const USAGE = {
  models: {
    "claude-sonnet-5-5": {
      input_tokens: 6120,
      output_tokens: 412,
      cache_read_tokens: 3904,
      cache_write_tokens: 1210,
    },
  },
  cost_usd: 0.012,
  prices_as_of: "2026-11-26",
  model_calls: 2,
  attempts: 2,
  latency_ms: 8420,
  ttft_ms: 2105,
  prompt_version: "3f2a9c1b7d4e",
  graph_version: "9b1c2d3e4f5a",
  trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
};

export function sse(event: string, data: object): string {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
}

/** A run that succeeds: steps, provisional text, then `answer`, `usage` and `done`. */
export const ANSWER_EVENTS = [
  sse("step", { kind: "retrieve", hits: 6 }),
  sse("step", {
    kind: "tool",
    name: "open_file",
    input: { path: "app/auth.py", start_line: 1, end_line: 40 },
    ok: true,
    handles: ["S7"],
  }),
  sse("token", { text: "Passwords are hashed with PBKDF2 — " }),
  sse("token", { text: "salted per user [S7:18-24]." }),
  sse("answer", answer),
  sse("usage", USAGE),
  sse("done", {}),
];

/** A run that fails before any model call: `error`, then `done`, and no `answer`. */
export const ERROR_EVENTS = [
  sse("error", { code: "upstream", message: "The model API is overloaded. Try again in a minute." }),
  sse("done", {}),
];

export function streamOf(chunks: Array<string | Uint8Array>): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(typeof chunk === "string" ? encoder.encode(chunk) : chunk);
      controller.close();
    },
  });
}

export function eventStream(events: string[], status = 200): Response {
  return new Response(streamOf(events), {
    status,
    headers: { "content-type": "text/event-stream", "cache-control": "no-cache, no-transform" },
  });
}
