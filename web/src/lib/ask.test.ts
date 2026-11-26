import { describe, expect, it, vi } from "vitest";

import { ask } from "./ask";
import { busy, chatReducer, type ChatAction, type ChatState } from "./chat";
import { ANSWER_EVENTS, ANSWER_TEXT, eventStream, sse } from "./events.fixture";

function chat() {
  const box: { state: ChatState } = { state: { turns: [] } };
  const dispatch = (action: ChatAction) => {
    box.state = chatReducer(box.state, action);
  };
  return { box, dispatch };
}

function answered(text: string): string[] {
  const answer = { mode: "agent", outcome: "answered", stop_reason: "end_turn", text, citations: [], dropped: [] };
  return [sse("answer", answer), sse("done", {})];
}

describe("ask", () => {
  it("shows a JSON error before the stream", async () => {
    const errors: Array<[number, string]> = [
      [409, "the index was built with BAAI/bge-small-en-v1.5, but the API loads another embedder"],
      [404, "no repository has been indexed"],
    ];
    for (const [status, detail] of errors) {
      const { box, dispatch } = chat();

      await ask("Where is the auth token verified?", box.state, dispatch, async () =>
        Response.json({ detail }, { status }),
      );

      expect(box.state.turns[0].error?.message).toBe(detail);
      expect(busy(box.state)).toBe(false);

      await ask("How are passwords hashed?", box.state, dispatch, async () => eventStream(ANSWER_EVENTS));

      expect(box.state.turns[1].answer?.text).toBe(ANSWER_TEXT);
      expect(busy(box.state)).toBe(false);
    }
  });

  it("joins the messages of a validation error", async () => {
    const { box, dispatch } = chat();
    const detail = [{ loc: ["body", "question"], msg: "String should have at most 2000 characters" }];
    await ask("q", box.state, dispatch, async () => Response.json({ detail }, { status: 422 }));
    expect(box.state.turns[0].error?.message).toBe("String should have at most 2000 characters");
  });

  it("posts the question with the answered turns as history", async () => {
    const { box, dispatch } = chat();
    await ask("First?", box.state, dispatch, async () => eventStream(answered("x".repeat(25_000))));
    await ask("Fails?", box.state, dispatch, async () => Response.json({ detail: "busy" }, { status: 409 }));
    for (let i = 0; i < 20; i++) {
      await ask(`Q${i}?`, box.state, dispatch, async () => eventStream(answered(`A${i}.`)));
    }
    const spy = vi.fn(async () => eventStream(answered("Last.")));

    await ask("Last?", box.state, dispatch, spy);

    const [url, init] = spy.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/ask");
    expect(init.method).toBe("POST");
    expect(new Headers(init.headers).get("content-type")).toBe("application/json");
    const body = JSON.parse(String(init.body));
    expect(body.question).toBe("Last?");
    // The newest 20 answered turns; the failed turn has no answer to send.
    expect(body.history).toHaveLength(20);
    expect(body.history[0]).toEqual({ question: "Q0?", answer: "A0." });
    expect(body.history[19]).toEqual({ question: "Q19?", answer: "A19." });

    const first = chat();
    await ask("First?", first.box.state, first.dispatch, async () => eventStream(answered("x".repeat(25_000))));
    const capped = vi.fn(async () => eventStream(answered("ok")));
    await ask("Next?", first.box.state, first.dispatch, capped);
    const sent = JSON.parse(String((capped.mock.calls[0] as unknown as [string, RequestInit])[1].body));
    expect(sent.history[0].answer).toHaveLength(20_000);
  });

  it("ends the run when the stream stops before done", async () => {
    const { box, dispatch } = chat();
    await ask("q", box.state, dispatch, async () => eventStream(ANSWER_EVENTS.slice(0, 3)));
    expect(box.state.turns[0].error?.message).toBe("The answer stream ended before the run finished.");
    expect(busy(box.state)).toBe(false);
  });

  it("ends the run when the web server cannot be reached", async () => {
    const { box, dispatch } = chat();
    await ask("q", box.state, dispatch, async () => {
      throw new TypeError("Failed to fetch");
    });
    expect(box.state.turns[0].error?.message).toBe("The web server could not be reached.");
    expect(busy(box.state)).toBe(false);
  });
});
