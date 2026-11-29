import { describe, expect, it } from "vitest";

import { busy, chatReducer, history, type ChatAction, type ChatState } from "./chat";
import {
  ANSWER_EVENTS,
  ANSWER_TEXT,
  ERROR_EVENTS,
  SUGGESTED,
  SUGGESTING_EVENTS,
  sse,
  streamOf,
  USAGE,
} from "./events.fixture";
import { readEvents } from "./sse";

async function feed(state: ChatState, events: string[]): Promise<ChatState> {
  for await (const event of readEvents(streamOf(events))) state = chatReducer(state, { type: "event", event });
  return state;
}

const asked = (question: string): ChatState => chatReducer({ turns: [] }, { type: "ask", question });

describe("chatReducer", () => {
  it("builds the answer from events", async () => {
    const streaming = await feed(asked("How are passwords hashed?"), ANSWER_EVENTS.slice(0, 4));
    expect(streaming.turns[0].text).toBe("Passwords are hashed with PBKDF2 — salted per user [S7:18-24].");
    expect(busy(streaming)).toBe(true);

    const [turn] = (await feed(streaming, ANSWER_EVENTS.slice(4))).turns;

    expect(turn.question).toBe("How are passwords hashed?");
    expect(turn.steps).toEqual([
      { kind: "retrieve", hits: 6 },
      {
        kind: "tool",
        name: "open_file",
        input: { path: "app/auth.py", start_line: 1, end_line: 40 },
        ok: true,
        handles: ["S7"],
      },
    ]);
    expect(turn.text).toBe("");
    expect(turn.answer?.text).toBe(ANSWER_TEXT);
    expect(turn.answer?.outcome).toBe("answered");
    expect(turn.answer?.citations).toEqual([
      expect.objectContaining({ n: 1, path: "app/auth.py", start_line: 18, end_line: 24 }),
    ]);
    expect(turn.usage).toEqual(USAGE);
    expect(turn.error).toBeNull();
    expect(turn.done).toBe(true);
    expect(turn.answerId).toBe(12);
  });

  it("keeps an answer's suggestions, and none that break the contract", async () => {
    const [turn] = (await feed(asked("How are passwords hashed?"), SUGGESTING_EVENTS)).turns;
    expect(turn.suggestions).toEqual(SUGGESTED);

    const [plain] = (await feed(asked("How are passwords hashed?"), ANSWER_EVENTS)).turns;
    expect(plain.suggestions).toEqual([]);

    for (const questions of [undefined, null, "How?", [1, "How?"], { 0: "How?" }]) {
      const [broken] = (await feed(asked("q"), [sse("suggestions", { questions })])).turns;
      expect(broken.suggestions, JSON.stringify(questions)).toEqual([]);
    }
  });

  it("keeps the answer id only when done carries a positive integer", async () => {
    for (const answer_id of [null, "12", -1, 0, 1.5, undefined]) {
      const [turn] = (await feed(asked("q"), [sse("done", { answer_id })])).turns;
      expect(turn.answerId, String(answer_id)).toBeNull();
      expect(turn.done).toBe(true);
    }
  });

  it("discards text on reset", async () => {
    const state = await feed(asked("How are passwords hashed?"), [
      sse("token", { text: "They are hashed with SHA-1 [S2:4]." }),
      sse("reset", {}),
      sse("token", { text: "They are hashed with PBKDF2 [S7:18-20]." }),
    ]);
    expect(state.turns[0].text).toBe("They are hashed with PBKDF2 [S7:18-20].");
  });

  it("ends on error", async () => {
    let state = await feed(asked("How are passwords hashed?"), [sse("token", { text: "Draft" }), ...ERROR_EVENTS]);

    expect(state.turns[0].error).toEqual({
      code: "upstream",
      message: "The model API is overloaded. Try again in a minute.",
    });
    expect(state.turns[0].answer).toBeNull();
    expect(state.turns[0].text).toBe("");
    expect(state.turns[0].answerId).toBe(13);
    expect(busy(state)).toBe(false);

    const next: ChatAction = { type: "ask", question: "Where is the token checked?" };
    state = chatReducer(state, next);
    expect(state.turns).toHaveLength(2);
    expect(busy(state)).toBe(true);
  });

  it("refuses an answer that breaks the contract", async () => {
    const citation = { n: 1, path: "app/auth.py", start_line: 18, end_line: 18, permalink: null, lines: ["x"] };
    const valid = {
      mode: "agent",
      outcome: "answered",
      stop_reason: "end_turn",
      text: "Hashed [1](#cite-1).",
      citations: [citation],
      dropped: [],
    };
    for (const broken of [
      { ...valid, citations: undefined },
      { ...valid, dropped: "none" },
      { ...valid, text: 42 },
      { ...valid, citations: [{ ...citation, lines: "x" }] },
      { ...valid, citations: [{ ...citation, start_line: "18" }] },
      { ...valid, citations: [{ ...citation, permalink: 7 }] },
    ]) {
      const [turn] = (await feed(asked("q"), [sse("answer", broken), sse("done", {})])).turns;
      expect(turn.answer, JSON.stringify(broken)).toBeNull();
      expect(turn.error?.message).toBe("The answer did not match the event contract, so it is not shown.");
      expect(turn.done).toBe(true);
    }
    const [turn] = (await feed(asked("q"), [sse("answer", valid), sse("done", {})])).turns;
    expect(turn.answer).toEqual(valid);
  });

  it("keeps fields it cannot read out of the chat", async () => {
    const [turn] = (
      await feed(asked("q"), [
        sse("error", { code: "internal" }),
        sse("usage", { ...USAGE, cost_usd: "0.012", prices_as_of: { date: "2026-11-26" } }),
        sse("done", {}),
      ])
    ).turns;
    expect(turn.error).toEqual({ code: "internal", message: "The run failed." });
    // An unreadable cost is unknown, never zero.
    expect(turn.usage?.cost_usd).toBeNull();
    expect(turn.usage?.prices_as_of).toBe("");
  });

  it("ignores events once the run is done", async () => {
    const state = await feed(asked("q"), [...ERROR_EVENTS, sse("token", { text: "late" })]);
    expect(state.turns[0].text).toBe("");
  });

  it("leaves the chat as it is for what it cannot place", async () => {
    // Nothing has been asked, so there is no turn to take an event or a failure.
    const empty: ChatState = { turns: [] };
    expect(await feed(empty, [sse("token", { text: "stray" }), sse("done", { answer_id: 3 })])).toBe(empty);
    expect(chatReducer(empty, { type: "fail", message: "The web server could not be reached." })).toBe(empty);

    // An event of a kind the page does not know, and a token that carries no text.
    const state = await feed(asked("q"), [
      sse("heartbeat", { at: 1 }),
      sse("token", { text: 7 }),
      sse("token", { text: "ok" }),
    ]);
    expect(state.turns[0]).toMatchObject({ text: "ok", steps: [], answer: null, error: null, done: false });
  });

  it("reads an error and a citation list that are not what the contract says", async () => {
    // An error with no code is an internal one.
    const [failed] = (await feed(asked("q"), [sse("error", { message: "boom" }), sse("done", {})])).turns;
    expect(failed.error).toEqual({ code: "internal", message: "boom" });

    // A citation that is not an object would break the chip, so the answer is refused.
    const answer = { mode: "agent", outcome: "answered", stop_reason: "end_turn", text: "Hashed.", dropped: [] };
    for (const citations of [[null], ["S1:18-24"], [7]]) {
      const [turn] = (await feed(asked("q"), [sse("answer", { ...answer, citations }), sse("done", {})])).turns;
      expect(turn.answer, JSON.stringify(citations)).toBeNull();
      expect(turn.error?.message).toBe("The answer did not match the event contract, so it is not shown.");
    }
  });

  it("keeps the API's error when the stream then stops short", async () => {
    // `error` arrived but `done` did not: the failure that ends the run does not replace the API's message.
    let state = await feed(asked("q"), [ERROR_EVENTS[0]]);
    state = chatReducer(state, { type: "fail", message: "The answer stream ended before the run finished." });
    expect(state.turns[0].error?.message).toBe("The model API is overloaded. Try again in a minute.");
    expect(busy(state)).toBe(false);
  });

  it("starts over on restart", async () => {
    const answered = await feed(asked("How are passwords hashed?"), ANSWER_EVENTS);
    expect(history(answered)).toHaveLength(1);

    const restarted = chatReducer(answered, { type: "restart" });

    expect(restarted.turns).toEqual([]);
    expect(history(restarted)).toEqual([]);
    expect(busy(restarted)).toBe(false);
  });

  it("drops a draining run's events until it ends", async () => {
    // The index changed while this run was streaming. Its turn goes, and the chat stays busy until the run ends.
    const streaming = await feed(asked("How are passwords hashed?"), ANSWER_EVENTS.slice(0, 3));
    const draining = chatReducer(streaming, { type: "restart" });
    expect(draining.turns).toEqual([]);
    expect(busy(draining)).toBe(true);

    // More text, the answer and its usage: none of it finds a turn, and the run is still going.
    const later = await feed(draining, ANSWER_EVENTS.slice(3, 6));
    expect(later.turns).toEqual([]);
    expect(busy(later)).toBe(true);
    // A second change of index meanwhile changes nothing. Nor does a question: the form is busy, so none is sent,
    // and the reducer would not start a turn for one either.
    expect(busy(chatReducer(later, { type: "restart" }))).toBe(true);
    expect(chatReducer(later, { type: "ask", question: "Too early?" })).toBe(later);

    const ended = await feed(later, ANSWER_EVENTS.slice(6));
    expect(ended.turns).toEqual([]);
    expect(busy(ended)).toBe(false);
    // A stream that is cut off ends a draining run as well.
    const cut = chatReducer(draining, { type: "fail", message: "The answer stream ended before the run finished." });
    expect(cut.turns).toEqual([]);
    expect(busy(cut)).toBe(false);

    // The next question gets a turn of its own, with nothing from the dropped run.
    const next = await feed(chatReducer(ended, { type: "ask", question: "Where is it called?" }), ANSWER_EVENTS);
    expect(next.turns.map((turn) => turn.question)).toEqual(["Where is it called?"]);
    expect(history(next)).toHaveLength(1);
  });
});
