import type { ServerEvent } from "./sse";

// Shapes from the event contract in openspec/changes/m2-answers/design.md.

export type Step =
  | { kind: "rewrite"; question: string }
  | { kind: "rewrite_skipped"; reason: string }
  | { kind: "history_trimmed"; kept: number }
  | { kind: "retrieve"; hits: number }
  | { kind: "tool"; name: string; input: Record<string, unknown>; ok: boolean; handles: unknown[] }
  | { kind: "retry"; attempt: number; reason: string }
  | { kind: "repair"; errors: unknown }
  | { kind: "final_pass"; reason: string };

export type Citation = {
  n: number;
  path: string;
  start_line: number;
  end_line: number;
  permalink: string | null;
  /** The cited lines, one per line, escaped as in the source blocks. */
  lines: string[];
};

export type Answer = {
  mode: "agent" | "single_shot" | "search";
  outcome: "answered" | "not_found" | "incomplete" | "refused" | "search_only";
  stop_reason: "end_turn" | "tool_budget" | "time_budget" | "token_budget" | "max_tokens" | "refusal" | "no_key";
  /** Markdown, in which each citation appears as `[n](#cite-n)`. */
  text: string;
  citations: Citation[];
  dropped: { citation: string; reason: string }[];
};

export type Usage = {
  models: Record<
    string,
    { input_tokens: number; output_tokens: number; cache_read_tokens: number; cache_write_tokens: number }
  >;
  cost_usd: number | null;
  prices_as_of: string;
  model_calls: number;
  attempts: number;
  latency_ms: number;
  ttft_ms: number | null;
  prompt_version: string;
  graph_version: string;
  trace_id: string;
};

export type RunError = { code: string; message: string };

export type Turn = {
  question: string;
  steps: Step[];
  /** Provisional answer text, void once `reset`, `answer` or `error` arrives. */
  text: string;
  answer: Answer | null;
  usage: Usage | null;
  error: RunError | null;
  done: boolean;
  /** The ledger row's id, from `done`; null when the run wrote no row. */
  answerId: number | null;
  /** The questions the answer suggests asking next, from `suggestions`; empty when it sent none. */
  suggestions: string[];
};

export type ChatState = {
  turns: Turn[];
  /** A run that was streaming when the chat restarted is still going. Its events are dropped until it ends. */
  draining?: boolean;
};

export type ChatAction =
  | { type: "ask"; question: string }
  | { type: "event"; event: ServerEvent }
  /** The run ended without the stream's own end: an error before the stream, or a stream cut off. */
  | { type: "fail"; message: string }
  /** The index changed, so the turns so far are about code that is no longer served. */
  | { type: "restart" };

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  if (action.type === "restart") return { turns: [], draining: busy(state) };
  if (state.draining) {
    // The dropped run ends with its own `done`, or with the client's failure when its stream is cut off. Until
    // then the chat stays busy, so none of its events can land on a later question's turn. The form sends no
    // question while the chat is busy, which is what keeps a second run's `done` from ending this one's drain.
    const ended = action.type === "fail" || (action.type === "event" && action.event.event === "done");
    return ended ? { turns: state.turns } : state;
  }
  if (action.type === "ask") {
    const turn: Turn = {
      question: action.question,
      steps: [],
      text: "",
      answer: null,
      usage: null,
      error: null,
      done: false,
      answerId: null,
      suggestions: [],
    };
    return { turns: [...state.turns, turn] };
  }
  const turn = state.turns.at(-1);
  if (!turn || turn.done) return state;
  const next =
    action.type === "fail"
      ? { ...turn, text: "", error: turn.error ?? { code: "client", message: action.message }, done: true }
      : apply(turn, action.event);
  return { turns: [...state.turns.slice(0, -1), next] };
}

// Event data is checked where the page could break on it. Step fields are only printed inside strings, so a wrong
// field shows as wrong text. Of usage, the page reads only `cost_usd` and `prices_as_of`, both checked here.
function apply(turn: Turn, { event, data }: ServerEvent): Turn {
  switch (event) {
    case "step":
      return { ...turn, steps: [...turn.steps, data as Step] };
    case "token":
      return { ...turn, text: turn.text + (typeof data.text === "string" ? data.text : "") };
    case "reset":
      return { ...turn, text: "" };
    case "answer":
      return isAnswer(data)
        ? { ...turn, text: "", answer: data }
        : { ...turn, text: "", error: { code: "client", message: UNREADABLE_ANSWER } };
    case "suggestions": {
      // Each question becomes a button's text, so anything but a list of strings offers none.
      const { questions } = data;
      const valid = Array.isArray(questions) && questions.every((question) => typeof question === "string");
      return { ...turn, suggestions: valid ? questions : [] };
    }
    case "usage": {
      // A cost that is not a number is unknown, never zero.
      const cost_usd = typeof data.cost_usd === "number" ? data.cost_usd : null;
      const prices_as_of = typeof data.prices_as_of === "string" ? data.prices_as_of : "";
      return { ...turn, usage: { ...(data as Usage), cost_usd, prices_as_of } };
    }
    case "error": {
      const code = typeof data.code === "string" ? data.code : "internal";
      const message = typeof data.message === "string" ? data.message : "The run failed.";
      return { ...turn, text: "", error: { code, message } };
    }
    case "done": {
      // The id goes into a URL path, so anything but a positive integer counts as no row.
      const id = data.answer_id;
      const answerId = typeof id === "number" && Number.isSafeInteger(id) && id > 0 ? id : null;
      return { ...turn, done: true, answerId };
    }
    default:
      return turn;
  }
}

const UNREADABLE_ANSWER = "The answer did not match the event contract, so it is not shown.";

// The fields the page reads from an answer. Anything else would break rendering, so the answer is refused.
function isAnswer(data: Record<string, unknown>): data is Answer {
  const { text, citations, dropped } = data;
  return typeof text === "string" && Array.isArray(dropped) && Array.isArray(citations) && citations.every(isCitation);
}

function isCitation(value: unknown): value is Citation {
  if (typeof value !== "object" || value === null) return false;
  const { n, path, start_line, end_line, permalink, lines } = value as Record<string, unknown>;
  return (
    typeof n === "number" &&
    typeof path === "string" &&
    typeof start_line === "number" &&
    typeof end_line === "number" &&
    (permalink === null || typeof permalink === "string") &&
    Array.isArray(lines) &&
    lines.every((line) => typeof line === "string")
  );
}

/** A run is in progress, so the chat takes no new question yet. */
export function busy(state: ChatState): boolean {
  return state.draining === true || state.turns.at(-1)?.done === false;
}

// The request limits of POST /ask: up to 20 earlier turns, each answer up to 20,000 characters.
const HISTORY_TURNS = 20;
const ANSWER_CHARS = 20_000;

/** The earlier turns that have an answer, newest last, cut to what /ask accepts. */
export function history(state: ChatState): { question: string; answer: string }[] {
  return state.turns
    .filter((turn) => turn.answer !== null)
    .slice(-HISTORY_TURNS)
    .map((turn) => ({ question: turn.question, answer: turn.answer!.text.slice(0, ANSWER_CHARS) }));
}
