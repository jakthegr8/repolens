// Event text for tests, written by hand from the event contract in
// openspec/changes/archive/2026-11-26-m2-answers/design.md, in the wire format /ask streams: `event: <name>`,
// `data: <one JSON object>`, then a blank line. `done` carries the ledger row's id, as m3-quality's design adds.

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
  sse("done", { answer_id: 12 }),
];

/** The questions an answer's `suggestions` event offers next. */
export const SUGGESTED = ["How is the salt stored?", "Where is verify_password called?"];

/** The same run as `ANSWER_EVENTS`, with `suggestions` between `answer` and `usage`. */
export const SUGGESTING_EVENTS = [
  ...ANSWER_EVENTS.slice(0, 5),
  sse("suggestions", { questions: SUGGESTED }),
  ...ANSWER_EVENTS.slice(5),
];

/** A run that fails before any model call: `error`, then `done`, and no `answer`. Its ledger row is still written. */
export const ERROR_EVENTS = [
  sse("error", { code: "upstream", message: "The model API is overloaded. Try again in a minute." }),
  sse("done", { answer_id: 13 }),
];

/** `GET /answers/12`: the ledger row of a rewritten follow-up, in the shape m3-quality's design.md gives it. */
export const LEDGER_ROW = {
  id: 12,
  created_at: "2026-11-26T10:15:04.512Z",
  trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
  repo: { id: 3, revision: "5d41402abc4b2a76b9719d911017c592" },
  question: "And which discount codes does it accept?",
  history_turns: 1,
  rewritten: "Which discount codes does the order system accept, and what rate does each give?",
  mode: "agent",
  outcome: "answered",
  stop_reason: "end_turn",
  error: null,
  text: "It accepts SAVE10 and SAVE20 [1](#cite-1).",
  citations: [
    {
      n: 1,
      path: "app/orders.py",
      start_line: 12,
      end_line: 13,
      permalink: null,
      lines: ['DISCOUNTS = {"SAVE10": 0.10,', '             "SAVE20": 0.20}'],
    },
  ],
  dropped: [{ citation: "[S9:40-44]", reason: "S9 was not shown in this question" }],
  retrieved: [
    {
      handle: "S1",
      path: "app/orders.py",
      start_line: 12,
      end_line: 13,
      rank: 1,
      dense_rank: 2,
      fts_rank: 1,
      score: 0.0325,
      similarity: 0.8123,
    },
    {
      handle: "S2",
      path: "app/main.py",
      start_line: 40,
      end_line: 43,
      rank: 2,
      dense_rank: 1,
      fts_rank: null,
      score: 0.0164,
      similarity: 0.6401,
    },
  ],
  tools: [
    { name: "search_code", input: { query: "discount codes", mode: "hybrid", k: 6 }, is_error: false, result_chars: 2311 },
    { name: "open_file", input: { path: "app/billing.py" }, is_error: true, result_chars: 88 },
  ],
  usage: USAGE,
};

/** What `GET /answers/12/chunks/1` returns: the row's second chunk, each line with its own similarity. */
export const CHUNK_LINES = {
  path: "app/main.py",
  start_line: 40,
  end_line: 43,
  compared_with: LEDGER_ROW.rewritten,
  lines: [
    { number: 40, text: "def apply_discount(order, code):", similarity: 0.52 },
    { number: 41, text: '    """The order total after its discount code."""', similarity: 0.61 },
    { number: 42, text: "", similarity: null },
    { number: 43, text: "    return order.total_cents * (1 - DISCOUNTS[code])", similarity: 0.47 },
  ],
};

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
