import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ANSWER_EVENTS,
  ANSWER_TEXT,
  ERROR_EVENTS,
  eventStream,
  SUGGESTED,
  SUGGESTING_EVENTS,
  sse,
} from "@/lib/events.fixture";

import { Chat } from "./Chat";

const router = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

function ask(question: string) {
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
}

const form = () => screen.getByLabelText("Question").closest("form")!;

/** An event stream the test feeds by hand, so it can look at the page while a run is still going. */
function openStream() {
  const encoder = new TextEncoder();
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({
    start(started) {
      controller = started;
    },
  });
  return {
    response: new Response(body, { headers: { "content-type": "text/event-stream" } }),
    send(events: string[]) {
      for (const event of events) controller.enqueue(encoder.encode(event));
    },
    close: () => controller.close(),
  };
}

describe("Chat", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  const SUGGESTIONS = ["What does this repository do, and where does it start?", "How does authentication work?"];

  it("offers the index's suggestions until the first question", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => eventStream(SUGGESTING_EVENTS)));
    render(<Chat answers="enabled" suggestions={SUGGESTIONS} />);

    for (const suggestion of SUGGESTIONS) expect(screen.getByRole("button", { name: suggestion })).toBeInTheDocument();

    ask("How are passwords hashed?");

    expect(await screen.findByRole("button", { name: SUGGESTED[0] })).toBeInTheDocument();
    for (const suggestion of SUGGESTIONS) expect(screen.queryByRole("button", { name: suggestion })).toBeNull();
    for (const suggestion of SUGGESTED) expect(screen.getByRole("button", { name: suggestion })).toBeInTheDocument();
  });

  it("asks an answer's suggestion with the conversation so far", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () => eventStream(SUGGESTING_EVENTS))
      .mockImplementationOnce(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");
    fireEvent.click(await screen.findByRole("button", { name: SUGGESTED[1] }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    const [, init] = fetchMock.mock.calls[1] as unknown as [string, RequestInit];
    const body = JSON.parse(String(init.body));
    expect(body.question).toBe(SUGGESTED[1]);
    expect(body.history).toEqual([{ question: "How are passwords hashed?", answer: ANSWER_TEXT }]);
    await waitFor(() => expect(screen.getAllByRole("button", { name: "app/auth.py:18-24" })).toHaveLength(2));
  });

  it("offers the index's unasked suggestions after an answer without its own", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => eventStream(ANSWER_EVENTS)));
    render(<Chat answers="enabled" suggestions={SUGGESTIONS} />);

    fireEvent.click(screen.getByRole("button", { name: SUGGESTIONS[1] }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: SUGGESTIONS[0] })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: SUGGESTIONS[1] })).toBeNull();
  });

  it("offers the index's unasked suggestions when an answer's own were all asked", async () => {
    const repeating = [
      ...ANSWER_EVENTS.slice(0, 5),
      sse("suggestions", { questions: [SUGGESTED[0]] }),
      ...ANSWER_EVENTS.slice(5),
    ];
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () => eventStream(SUGGESTING_EVENTS))
      .mockImplementationOnce(async () => eventStream(repeating));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" suggestions={SUGGESTIONS} />);

    ask("How are passwords hashed?");
    fireEvent.click(await screen.findByRole("button", { name: SUGGESTED[0] }));

    await waitFor(() => expect(screen.getAllByRole("button", { name: "app/auth.py:18-24" })).toHaveLength(2));
    for (const suggestion of SUGGESTIONS) {
      expect(await screen.findByRole("button", { name: suggestion })).toBeInTheDocument();
    }
    expect(screen.queryByRole("button", { name: SUGGESTED[0] })).toBeNull();
  });

  it("announces answers paused by the account", async () => {
    const paused = (code: string) => [
      sse("error", { code, message: "Answers are paused." }),
      sse("done", { answer_id: 14 }),
    ];
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () => eventStream(paused("spend_limit")))
      .mockImplementationOnce(async () => eventStream(paused("billing")))
      .mockImplementationOnce(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");
    expect(await screen.findByText(/reached its monthly spend limit/)).toBeInTheDocument();

    ask("How are passwords hashed?");
    expect(await screen.findByText(/has a billing problem/)).toBeInTheDocument();
    expect(screen.queryByText(/reached its monthly spend limit/)).toBeNull();

    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.queryByText(/has a billing problem/)).toBeNull();
  });

  it("keeps the account banner up while the next answer runs", async () => {
    const stream = openStream();
    const fetchMock = vi
      .fn()
      .mockImplementationOnce(async () =>
        eventStream([sse("error", { code: "billing", message: "Answers are paused." }), sse("done", { answer_id: 15 })]),
      )
      .mockImplementationOnce(async () => stream.response);
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");
    expect(await screen.findByText(/has a billing problem/)).toBeInTheDocument();

    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "Answering" })).toBeInTheDocument();
    expect(screen.getByText(/has a billing problem/)).toBeInTheDocument();

    stream.send(ANSWER_EVENTS);
    stream.close();
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.queryByText(/has a billing problem/)).toBeNull();
  });

  it("announces nothing about the account for other failures", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => eventStream(ERROR_EVENTS)));
    render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");

    expect(await screen.findByText("The model API is overloaded. Try again in a minute.")).toBeInTheDocument();
    expect(screen.queryByText(/answers are paused/i)).toBeNull();
  });

  it("offers no suggestions while an answer runs", async () => {
    const stream = openStream();
    vi.stubGlobal("fetch", vi.fn(async () => stream.response));
    render(<Chat answers="enabled" suggestions={SUGGESTIONS} />);

    ask("How are passwords hashed?");
    stream.send(SUGGESTING_EVENTS.slice(0, 5));

    expect(await screen.findByRole("button", { name: "Answering" })).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Suggested questions" })).toBeNull();

    stream.send(SUGGESTING_EVENTS.slice(5));
    stream.close();

    expect(await screen.findByRole("group", { name: "Suggested questions" })).toBeInTheDocument();
  });

  it("refreshes the page after an answer", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => eventStream(ANSWER_EVENTS)));
    router.refresh.mockClear();
    render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    // The server renders the header again, with this month's spend after the answer.
    await waitFor(() => expect(router.refresh).toHaveBeenCalledTimes(1));
  });

  it("offers no suggestions when there are none", () => {
    render(<Chat answers="enabled" suggestions={[]} />);

    expect(screen.queryByRole("group", { name: "Suggested questions" })).toBeNull();
  });

  it("keeps a typed draft when a suggestion is asked", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => eventStream(ANSWER_EVENTS)));
    render(<Chat answers="enabled" suggestions={SUGGESTIONS} />);

    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "A draft" } });
    fireEvent.click(screen.getByRole("button", { name: "How does authentication work?" }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.getByLabelText("Question")).toHaveValue("A draft");
  });

  it("asks a suggestion when it is clicked", async () => {
    const fetchMock = vi.fn(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" suggestions={SUGGESTIONS} />);

    fireEvent.click(screen.getByRole("button", { name: "How does authentication work?" }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(JSON.parse(String(init.body)).question).toBe("How does authentication work?");
    expect(screen.getByText("How does authentication work?")).toBeInTheDocument();
  });

  it("asks a question and shows the streamed answer", async () => {
    const fetchMock = vi.fn(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "How are passwords hashed?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.getByText("How are passwords hashed?")).toBeInTheDocument();
    expect(screen.getByText("Retrieved 6 passages")).toBeInTheDocument();
    expect(screen.getByText(/open_file/)).toBeInTheDocument();
    expect(screen.getByText(/\$0\.012 for 1 answer/)).toBeInTheDocument();
    // Beside the thread, its sources: the one cited file and its range.
    const sources = screen.getByRole("complementary", { name: "Sources in this thread" });
    expect(sources).toHaveTextContent("app/auth.py");
    expect(sources).toHaveTextContent("18-24");
    expect(sources).toHaveTextContent("1 checked");
    expect(screen.queryByText(/answers need an Anthropic API key/i)).toBeNull();
    expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled();
    expect(screen.getByLabelText("Question")).toHaveValue("");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("prints steps it cannot read as text", async () => {
    const steps = [
      sse("step", { kind: "rewrite", question: { text: "q" } }),
      sse("step", { kind: "tool", name: ["open_file"], input: "app/auth.py", ok: 1, handles: null }),
      sse("step", { kind: 42 }),
    ];
    vi.stubGlobal("fetch", vi.fn(async () => eventStream([...steps, ...ANSWER_EVENTS])));
    render(<Chat answers="enabled" />);

    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "How are passwords hashed?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.getByText("Rewrote the question as: [object Object]")).toBeInTheDocument();
    expect(screen.getByText('open_file "app/auth.py"')).toBeInTheDocument();
  });

  it("prints every kind of step", async () => {
    const steps = [
      sse("step", { kind: "history_trimmed", kept: 2 }),
      sse("step", { kind: "rewrite", question: "Where is verify_password called from?" }),
      sse("step", { kind: "rewrite_skipped", reason: "the rewrite came back empty" }),
      sse("step", { kind: "retrieve", hits: 8 }),
      sse("step", { kind: "tool", name: "search_code", input: { query: "verify_password(" }, ok: true, handles: ["S9"] }),
      sse("step", { kind: "tool", name: "open_file", input: { path: "app/missing.py" }, ok: false, handles: [] }),
      sse("step", { kind: "retry", attempt: 1, reason: "APIConnectionError" }),
      sse("step", { kind: "repair", errors: ["[S9:40-44] lies outside S9"] }),
      sse("step", { kind: "final_pass", reason: "tool_budget" }),
    ];
    vi.stubGlobal("fetch", vi.fn(async () => eventStream([...steps, ...ANSWER_EVENTS])));
    render(<Chat answers="enabled" />);

    ask("Where is that function called from?");

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    for (const line of [
      "Kept 2 earlier turns",
      "Rewrote the question as: Where is verify_password called from?",
      "Kept the question as asked: the rewrite came back empty",
      "Retrieved 8 passages",
      'search_code {"query":"verify_password("}',
      'open_file {"path":"app/missing.py"} (failed)',
      "Retrying, attempt 1: APIConnectionError",
      "Repairing the citations",
      "Answering from what was read: tool_budget",
    ]) {
      expect(screen.getByText(line)).toBeInTheDocument();
    }
  });

  it("shows a run's error and takes the next question", async () => {
    const fetchMock = vi.fn<typeof fetch>();
    fetchMock.mockResolvedValueOnce(eventStream(ERROR_EVENTS));
    fetchMock.mockResolvedValueOnce(eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    ask("Where is the token verified?");

    expect(await screen.findByRole("alert")).toHaveTextContent("The model API is overloaded. Try again in a minute.");
    await waitFor(() => expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled());
    // The failed run wrote a ledger row too, so its record is on offer. It called no model, so no cost shows.
    expect(screen.getAllByRole("button", { name: "Why this answer" })).toHaveLength(1);
    expect(screen.queryByText(/Session cost/)).toBeNull();

    ask("How are passwords hashed?");

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(screen.getAllByRole("article")).toHaveLength(2);
    expect(screen.getByRole("alert")).toHaveTextContent("The model API is overloaded.");
    // The failed turn has no answer, so it is not sent on as history.
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toEqual({
      question: "How are passwords hashed?",
      history: [],
    });
  });

  it("shows the search-only banner once an answer comes back in search mode", async () => {
    const found = {
      mode: "search",
      outcome: "search_only",
      stop_reason: "no_key",
      text: "These are the most relevant places in the code:\n\n[1](#cite-1)",
      citations: [
        { n: 1, path: "app/orders.py", start_line: 37, end_line: 38, permalink: null, lines: ["", "class OrderRepository:"] },
      ],
      dropped: [],
    };
    const events = [sse("step", { kind: "retrieve", hits: 1 }), sse("answer", found), sse("done", { answer_id: 14 })];
    vi.stubGlobal("fetch", vi.fn(async () => eventStream(events)));
    // Health reported a key, so nothing announces search mode until an answer does.
    render(<Chat answers="enabled" />);
    expect(screen.queryByRole("note")).toBeNull();

    ask("How is the order total computed?");

    expect(await screen.findByRole("button", { name: "app/orders.py:37-38" })).toBeInTheDocument();
    expect(screen.getByRole("note")).toHaveTextContent(
      "Answers need an Anthropic API key. Without one, the results shown are search results, not answers.",
    );
    // No model was called, so no usage came and no cost shows.
    expect(screen.queryByText(/Session cost/)).toBeNull();
  });

  it("takes one question at a time", async () => {
    const stream = openStream();
    const fetchMock = vi.fn(async () => stream.response);
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");
    stream.send(ANSWER_EVENTS.slice(0, 3));

    // The run is still going: its provisional text shows, and the button is off.
    expect(await screen.findByText("Passwords are hashed with PBKDF2 —")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Working…");
    expect(screen.getByRole("button", { name: "Answering" })).toBeDisabled();

    // A question submitted meanwhile is not sent, and stays in the box.
    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "And the tokens?" } });
    fireEvent.submit(form());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByLabelText("Question")).toHaveValue("And the tokens?");

    stream.send(ANSWER_EVENTS.slice(3));
    stream.close();

    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled());
    expect(screen.queryByRole("status")).toBeNull();
    // The validated answer replaced the provisional text, with its raw handles.
    expect(screen.queryByText(/\[S7:18-24\]/)).toBeNull();
  });

  it("shows placeholders before the first text", async () => {
    const stream = openStream();
    vi.stubGlobal("fetch", vi.fn(async () => stream.response));
    const { container } = render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");
    stream.send(ANSWER_EVENTS.slice(0, 2));

    expect(await screen.findByText("Retrieved 6 passages")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Working…");
    expect(container.querySelectorAll("[data-placeholder]")).toHaveLength(2);
    expect(container.querySelector("[data-cursor]")).toBeNull();
    expect(screen.getByText("Citations are checked when the answer finishes.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Answering" })).toBeDisabled();
    stream.close();
  });

  it("shows a cursor while text streams", async () => {
    const stream = openStream();
    vi.stubGlobal("fetch", vi.fn(async () => stream.response));
    const { container } = render(<Chat answers="enabled" />);

    ask("How are passwords hashed?");
    stream.send(ANSWER_EVENTS.slice(0, 3));

    const text = await screen.findByText("Passwords are hashed with PBKDF2 —");
    expect(text.querySelector("[data-cursor]")).not.toBeNull();
    expect(container.querySelectorAll("[data-placeholder]")).toHaveLength(0);
    stream.close();
  });

  it("shows no loader once a turn ends", async () => {
    for (const events of [ANSWER_EVENTS, ERROR_EVENTS]) {
      vi.stubGlobal("fetch", vi.fn(async () => eventStream(events)));
      const { container, unmount } = render(<Chat answers="enabled" />);

      ask("How are passwords hashed?");

      await waitFor(() => expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled());
      expect(screen.queryByRole("status")).toBeNull();
      expect(container.querySelector("[data-cursor], [data-placeholder]")).toBeNull();
      expect(screen.queryByText("Citations are checked when the answer finishes.")).toBeNull();
      unmount();
    }
  });

  it("sends nothing for a question that is only spaces", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<Chat answers="enabled" />);

    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "  \n " } });
    fireEvent.submit(form());

    expect(fetchMock).not.toHaveBeenCalled();
    expect(screen.queryByRole("article")).toBeNull();
  });
});

describe("Chat, when the index changes", () => {
  const TINY_SHOP = "/sources/tiny-shop@5d41402abc4b2a76b9719d911017c592";
  const OTHER = "https://github.com/acme/shop@77e550a73bb49dd2967622c5ed11bf7a49603c93";
  type Fetch = (input: string, init?: RequestInit) => Promise<Response>;

  /** What the nth request to /api/ask carried. */
  const sent = (fetchMock: { mock: { calls: unknown[][] } }, n: number) =>
    JSON.parse(String((fetchMock.mock.calls[n][1] as RequestInit).body));

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("starts a new conversation when the index changes", async () => {
    const fetchMock = vi.fn<Fetch>(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    const { rerender } = render(<Chat answers="enabled" index={TINY_SHOP} />);
    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();

    rerender(<Chat answers="enabled" index={OTHER} />);

    // The earlier turn, its chip and its sources are about code that is no longer served.
    expect(screen.queryByRole("article")).toBeNull();
    expect(screen.queryByRole("button", { name: "app/auth.py:18-24" })).toBeNull();
    expect(screen.queryByRole("complementary", { name: "Sources in this thread" })).toBeNull();

    ask("Where is the router?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(sent(fetchMock, 1)).toEqual({ question: "Where is the router?", history: [] });
  });

  it("keeps the conversation while the index stays the same", async () => {
    const fetchMock = vi.fn<Fetch>(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    // Asked before the panel's first report: that report names the index the question was already about.
    const { rerender } = render(<Chat answers="enabled" />);
    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();

    rerender(<Chat answers="enabled" index={TINY_SHOP} />);
    rerender(<Chat answers="enabled" index={TINY_SHOP} />);

    expect(screen.getByText("How are passwords hashed?")).toBeInTheDocument();
    ask("Where is it called?");
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
    expect(sent(fetchMock, 1)).toEqual({
      question: "Where is it called?",
      history: [{ question: "How are passwords hashed?", answer: ANSWER_TEXT }],
    });
  });

  it("starts over when an index appears or goes away", async () => {
    const fetchMock = vi.fn<Fetch>();
    fetchMock.mockResolvedValueOnce(eventStream(ERROR_EVENTS));
    fetchMock.mockImplementation(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    // The panel has reported that no index is ready, and a question asked then fails.
    const { rerender } = render(<Chat answers="enabled" index={null} />);
    ask("How are passwords hashed?");
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled());

    // The first index is a change too: the failed turn was about no code at all.
    rerender(<Chat answers="enabled" index={TINY_SHOP} />);
    expect(screen.queryByRole("article")).toBeNull();

    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();

    // And so is losing the index.
    rerender(<Chat answers="enabled" index={null} />);
    expect(screen.queryByRole("article")).toBeNull();
  });

  it("keeps a typed question when the index changes", () => {
    vi.stubGlobal("fetch", vi.fn());
    const { rerender } = render(<Chat answers="enabled" index={TINY_SHOP} />);
    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "Where is the router?" } });

    rerender(<Chat answers="enabled" index={OTHER} />);

    expect(screen.getByLabelText("Question")).toHaveValue("Where is the router?");
  });

  it("drops an answer that was streaming when the index changed", async () => {
    const stream = openStream();
    const fetchMock = vi
      .fn<Fetch>()
      .mockResolvedValueOnce(stream.response)
      .mockImplementation(async () => eventStream(ANSWER_EVENTS));
    vi.stubGlobal("fetch", fetchMock);
    const { rerender } = render(<Chat answers="enabled" index={TINY_SHOP} />);
    ask("How are passwords hashed?");
    stream.send(ANSWER_EVENTS.slice(0, 3));
    expect(await screen.findByText("Passwords are hashed with PBKDF2 —")).toBeInTheDocument();

    rerender(<Chat answers="enabled" index={OTHER} />);

    // The turn is gone, and the run it belonged to is still going, so no question can go out yet.
    expect(screen.queryByRole("article")).toBeNull();
    expect(screen.getByRole("button", { name: "Answering" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Question"), { target: { value: "Where is the router?" } });
    fireEvent.submit(form());
    expect(fetchMock).toHaveBeenCalledTimes(1);

    // The rest of that run, its answer included, shows nowhere. Its end opens the form again.
    stream.send(ANSWER_EVENTS.slice(3));
    stream.close();
    expect(await screen.findByRole("button", { name: "Ask" })).toBeEnabled();
    expect(screen.queryByRole("article")).toBeNull();
    expect(screen.queryByRole("button", { name: "app/auth.py:18-24" })).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(sent(fetchMock, 1)).toEqual({ question: "Where is the router?", history: [] });
  });
});
