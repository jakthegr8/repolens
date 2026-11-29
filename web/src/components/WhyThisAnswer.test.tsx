import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ANSWER_EVENTS, CHUNK_LINES, eventStream, LEDGER_ROW, sse } from "@/lib/events.fixture";

import { Chat } from "./Chat";
import { WhyThisAnswer } from "./WhyThisAnswer";

const WHY = { name: "Why this answer" };

/** Stubs fetch with one reply per `METHOD url`, made fresh for each call. */
function stubFetch(replies: Record<string, () => Response | Promise<Response>>) {
  const fetchMock = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${String(input)}`;
    const reply = replies[key];
    if (!reply) throw new Error(`unexpected ${key}`);
    return reply();
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

async function askInChat() {
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: "How are passwords hashed?" } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  await screen.findByRole("button", { name: "app/auth.py:18-24" });
  // `done` has arrived once the chat takes a new question.
  await waitFor(() => expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled());
}

function openDrawer() {
  fireEvent.click(screen.getByRole("button", WHY));
  return screen.getByRole("region", WHY);
}

describe("WhyThisAnswer", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("names the drawer it controls only while the drawer is open", async () => {
    stubFetch({ "GET /api/answers/12": () => Response.json(LEDGER_ROW) });
    render(<WhyThisAnswer answerId={12} />);
    const button = screen.getByRole("button", WHY);
    // Closed, the drawer is not in the page, so the button has nothing to point at.
    expect(button).not.toHaveAttribute("aria-controls");

    const drawer = openDrawer();

    expect(drawer.id).not.toBe("");
    expect(button).toHaveAttribute("aria-controls", drawer.id);
    await within(drawer).findByRole("table");
    fireEvent.click(button);
    expect(button).not.toHaveAttribute("aria-controls");
  });

  it("says when the row takes too long, and tries again when opened again", async () => {
    const TOO_SLOW = "The answer record took too long to load.";
    const timedOut = () => new DOMException("The operation timed out.", "TimeoutError");
    const aborted = () => new DOMException("The operation was aborted.", "AbortError");
    // The signal the drawer gets once its limit has passed.
    const expired = () => {
      const controller = new AbortController();
      controller.abort(timedOut());
      return controller.signal;
    };
    const timeout = vi.spyOn(AbortSignal, "timeout");
    const fetchMock = vi.fn<typeof fetch>();
    vi.stubGlobal("fetch", fetchMock);
    render(<WhyThisAnswer answerId={12} />);
    const button = screen.getByRole("button", WHY);
    // Closes the drawer and opens it again, and waits for the load that starts.
    const reopen = async (loads: number) => {
      fireEvent.click(button);
      fireEvent.click(button);
      await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(loads));
      return screen.getByRole("region", WHY);
    };

    // No response within the limit: fetch rejects with the signal's reason, as the standard says.
    timeout.mockReturnValueOnce(expired());
    fetchMock.mockRejectedValueOnce(timedOut());
    const drawer = openDrawer();
    expect(await within(drawer).findByRole("alert")).toHaveTextContent(TOO_SLOW);
    expect(within(drawer).queryByText("Loading…")).toBeNull();
    expect(timeout).toHaveBeenCalledWith(10_000);
    expect(fetchMock.mock.calls[0][1]?.signal).toBe(timeout.mock.results[0].value);

    // The same from an engine that rejects an aborted fetch with AbortError, whatever the reason was.
    timeout.mockReturnValueOnce(expired());
    fetchMock.mockRejectedValueOnce(aborted());
    expect(await within(await reopen(2)).findByRole("alert")).toHaveTextContent(TOO_SLOW);

    // A response whose body stalls past the limit.
    timeout.mockReturnValueOnce(expired());
    const stalled = new ReadableStream({ start: (controller) => controller.error(aborted()) });
    fetchMock.mockResolvedValueOnce(new Response(stalled, { headers: { "content-type": "application/json" } }));
    expect(await within(await reopen(3)).findByRole("alert")).toHaveTextContent(TOO_SLOW);

    // Opened once more, with the limit not reached, it loads.
    fetchMock.mockResolvedValueOnce(Response.json(LEDGER_ROW));
    expect(await within(await reopen(4)).findByRole("table")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows the ledger row", async () => {
    const fetchMock = stubFetch({ "GET /api/answers/12": () => Response.json(LEDGER_ROW) });
    render(<WhyThisAnswer answerId={12} />);

    const drawer = openDrawer();

    const table = await within(drawer).findByRole("table");
    expect(within(drawer).getByText(`Asked: ${LEDGER_ROW.question}`)).toBeInTheDocument();
    expect(within(drawer).getByText(`Rewritten as: ${LEDGER_ROW.rewritten}`)).toBeInTheDocument();
    const cells = within(table)
      .getAllByRole("row")
      .map((row) => Array.from(row.querySelectorAll("th, td"), (cell) => cell.textContent));
    expect(cells).toEqual([
      ["Chunk", "Rank", "Dense rank", "Full-text rank", "Score", "Similarity"],
      ["app/orders.py:12-13", "1", "2", "1", "0.0325", "0.812"],
      ["app/main.py:40-43", "2", "1", "—", "0.0164", "0.640"],
    ]);
    expect(within(drawer).getByText('search_code {"query":"discount codes","mode":"hybrid","k":6}')).toBeInTheDocument();
    expect(within(drawer).getByText('open_file {"path":"app/billing.py"} (failed)')).toBeInTheDocument();
    expect(drawer).toHaveTextContent(
      "claude-sonnet-5-5: 6,120 input, 412 output, 3,904 cache read and 1,210 cache write tokens",
    );
    expect(drawer).toHaveTextContent("Cost: $0.012");
    expect(drawer).toHaveTextContent("Latency: 8.4 s");
    expect(drawer).toHaveTextContent("First token: 2.1 s");
    expect(within(drawer).getByText("[S9:40-44]: S9 was not shown in this question")).toBeInTheDocument();
    expect(drawer).toHaveTextContent("Prompt version: 3f2a9c1b7d4e");
    expect(drawer).toHaveTextContent("Graph version: 9b1c2d3e4f5a");
    expect(drawer).toHaveTextContent("Models: claude-sonnet-5-5");

    // Closed and opened again, the drawer keeps the row it loaded.
    fireEvent.click(screen.getByRole("button", WHY));
    expect(screen.queryByRole("region", WHY)).toBeNull();
    fireEvent.click(screen.getByRole("button", WHY));
    expect(within(screen.getByRole("region", WHY)).getByRole("table")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  /** Opens the drawer on a row with these chunks, and returns the drawer, its similarity strip and the fetch stub. */
  async function drawerWith(retrieved: object[], replies: Record<string, () => Response | Promise<Response>> = {}) {
    const fetchMock = stubFetch({ "GET /api/answers/12": () => Response.json({ ...LEDGER_ROW, retrieved }), ...replies });
    render(<WhyThisAnswer answerId={12} />);
    const drawer = openDrawer();
    await within(drawer).findByRole("table");
    return { drawer, strip: drawer.querySelector<HTMLElement>("[data-similarity-scale]"), fetchMock };
  }

  /** Each chunk on the strip, top to bottom: its rank, and its dot's place along the strip in percent. */
  const dots = (strip: HTMLElement | null) =>
    Array.from(strip?.querySelectorAll<HTMLElement>("[data-chunk]") ?? [], (row) => [
      row.dataset.chunk,
      parseFloat(row.querySelector<HTMLElement>("[data-dot]")?.style.left ?? ""),
    ]);

  const ticks = (strip: HTMLElement | null) =>
    Array.from(strip?.querySelectorAll<HTMLElement>("[data-tick]") ?? [], (tick) => tick.textContent);

  it("shows how close each chunk is to the question", async () => {
    const { strip } = await drawerWith(LEDGER_ROW.retrieved);

    // 0.8123 and 0.6401: the strip runs between the ticks around them, at the smallest step with 8 or fewer gaps.
    expect(ticks(strip)).toEqual(["0.60", "0.65", "0.70", "0.75", "0.80", "0.85"]);
    expect(dots(strip)).toEqual([
      ["1", 84.92],
      ["2", 16.04],
    ]);
    // Each row is a button named by its chunk and similarity, and 1 is no longer on the strip.
    const rows = within(strip!).getAllByRole("button");
    expect(rows.map((row) => row.getAttribute("aria-label"))).toEqual([
      "app/orders.py:12-13, similarity 0.812",
      "app/main.py:40-43, similarity 0.640",
    ]);
    expect(rows.map((row) => row.getAttribute("aria-pressed"))).toEqual(["false", "false"]);
    expect(strip?.querySelector("[data-question]")).toBeNull();
  });

  it("gives every chunk its own row", async () => {
    const [first, second] = LEDGER_ROW.retrieved;
    const { strip } = await drawerWith([
      { ...first, rank: 1, similarity: 0.8 },
      { ...second, rank: 2, similarity: 0.805 },
    ]);

    // Closest first, each on its own row, on a strip zoomed so far that their dots sit half of it apart.
    expect(ticks(strip)).toEqual(["0.80", "0.81"]);
    expect(dots(strip)).toEqual([
      ["2", 50],
      ["1", 0],
    ]);
  });

  it("says when a chunk's similarity was not recorded", async () => {
    // A row written before chunks kept their similarity.
    const older = LEDGER_ROW.retrieved.map((hit) => {
      const row: Record<string, unknown> = { ...hit };
      delete row.similarity;
      return row;
    });
    const { drawer, strip } = await drawerWith(older);

    const last = within(within(drawer).getByRole("table"))
      .getAllByRole("row")
      .slice(1)
      .map((row) => row.querySelector("td:last-child")?.textContent);
    expect(last).toEqual(["not recorded", "not recorded"]);
    expect(dots(strip)).toEqual([]);
    expect(drawer).toHaveTextContent("Not recorded for this answer.");
  });

  it("opens a chunk's lines with their closeness", async () => {
    const { drawer, strip, fetchMock } = await drawerWith(LEDGER_ROW.retrieved, {
      "GET /api/answers/12/chunks/1": () => Response.json(CHUNK_LINES),
    });

    const row = within(strip!).getByRole("button", { name: "app/main.py:40-43, similarity 0.640" });
    fireEvent.click(row);

    const panel = await within(drawer).findByRole("region", { name: "Lines of app/main.py:40-43" });
    await waitFor(() => expect(panel.querySelectorAll("[data-line]")).toHaveLength(4));
    expect(row).toHaveAttribute("aria-pressed", "true");
    expect(fetchMock).toHaveBeenCalledWith("/api/answers/12/chunks/1", expect.anything());
    expect(panel).toHaveTextContent(`Compared with: ${LEDGER_ROW.rewritten}`);
    // Each line's number and similarity, and its shade: from the chunk's least similar line, 0, to its most, 1.
    const lines = Array.from(panel.querySelectorAll<HTMLElement>("[data-line]"), (line) => [
      line.dataset.line,
      line.querySelector("[data-similarity]")?.textContent,
      line.dataset.shade,
    ]);
    expect(lines).toEqual([
      ["40", "0.52", "0.36"],
      ["41", "0.61", "1.00"],
      ["42", "—", undefined],
      ["43", "0.47", "0.00"],
    ]);
    // The words a line shares with the compared text, inside identifiers too, and ignoring case and a final "s".
    const marked = new Set(Array.from(panel.querySelectorAll("mark"), (mark) => mark.textContent));
    expect(marked).toEqual(new Set(["discount", "order", "code", "DISCOUNTS"]));
    expect(panel).toHaveTextContent("return order.total_cents * (1 - DISCOUNTS[code])");
  });

  it("keeps the lines of the chunk pressed last, and closes them when pressed again", async () => {
    let finishFirst: (response: Response) => void = () => {};
    const { drawer, strip } = await drawerWith(LEDGER_ROW.retrieved, {
      "GET /api/answers/12/chunks/0": () => new Promise<Response>((resolve) => (finishFirst = resolve)),
      "GET /api/answers/12/chunks/1": () => Response.json(CHUNK_LINES),
    });
    const [orders, main] = within(strip!).getAllByRole("button");

    fireEvent.click(orders);
    expect(within(drawer).getByRole("status")).toHaveTextContent("Loading the lines of app/orders.py:12-13…");
    fireEvent.click(main);
    const panel = await within(drawer).findByRole("region", { name: "Lines of app/main.py:40-43" });
    await waitFor(() => expect(panel.querySelectorAll("[data-line]")).toHaveLength(4));
    // The first chunk's lines arrive after the second's, and are dropped.
    await act(async () => {
      finishFirst(Response.json({ ...CHUNK_LINES, path: "app/orders.py", lines: [] }));
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    expect(panel.querySelectorAll("[data-line]")).toHaveLength(4);
    expect(main).toHaveAttribute("aria-pressed", "true");
    expect(main).toHaveAttribute("aria-controls", panel.id);
    expect(orders).not.toHaveAttribute("aria-controls");
    expect(within(drawer).getByRole("status")).toHaveTextContent("Showing 4 lines of app/main.py:40-43");

    fireEvent.click(main);
    expect(within(drawer).queryByRole("region", { name: "Lines of app/main.py:40-43" })).toBeNull();
    expect(main).toHaveAttribute("aria-pressed", "false");
    expect(within(drawer).getByRole("status")).toHaveTextContent("");
  });

  it("says when a chunk's lines are gone", async () => {
    const detail = "the index answer 12 used was replaced, and its chunks with it";
    const { drawer, strip } = await drawerWith(LEDGER_ROW.retrieved, {
      "GET /api/answers/12/chunks/0": () => Response.json({ detail }, { status: 410 }),
    });

    fireEvent.click(within(strip!).getByRole("button", { name: "app/orders.py:12-13, similarity 0.812" }));

    const panel = await within(drawer).findByRole("region", { name: "Lines of app/orders.py:12-13" });
    expect(await within(panel).findByText("These lines are no longer in the index: a later ingest replaced it.")).toBeInTheDocument();
    expect(panel.querySelectorAll("[data-line]")).toHaveLength(0);
  });

  it("offers nothing without an answer id", async () => {
    const answered = ANSWER_EVENTS.slice(0, -1);
    for (const [done, offered] of [
      [{ answer_id: null }, false],
      [{ answer_id: 12 }, true],
    ] as const) {
      stubFetch({ "POST /api/ask": () => eventStream([...answered, sse("done", done)]) });
      const { unmount } = render(<Chat answers="enabled" />);

      await askInChat();

      expect(screen.queryByRole("button", WHY) !== null, JSON.stringify(done)).toBe(offered);
      unmount();
    }
  });

  it("shows placeholder rows while loading", async () => {
    let arrive!: (response: Response) => void;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        () =>
          new Promise<Response>((resolve) => {
            arrive = resolve;
          }),
      ),
    );
    render(<WhyThisAnswer answerId={12} />);

    const drawer = openDrawer();

    expect(within(drawer).getByText("Loading…")).toBeInTheDocument();
    expect(drawer.querySelectorAll("[data-placeholder]")).toHaveLength(3);
    arrive(Response.json(LEDGER_ROW));
    expect(await within(drawer).findByRole("table")).toBeInTheDocument();
    expect(within(drawer).queryByText("Loading…")).toBeNull();
    expect(drawer.querySelector("[data-placeholder]")).toBeNull();
  });

  it("shows a failed load", async () => {
    for (const [status, detail] of [
      [404, "no answer has the id 12"],
      [503, "the database is unavailable"],
    ] as const) {
      stubFetch({
        "POST /api/ask": () => eventStream(ANSWER_EVENTS),
        "GET /api/answers/12": () => Response.json({ detail }, { status }),
      });
      const { unmount } = render(<Chat answers="enabled" />);
      await askInChat();
      const answer = screen.getByText(/Passwords are hashed with PBKDF2-HMAC-SHA256/);
      const before = answer.outerHTML;

      const drawer = openDrawer();

      expect(await within(drawer).findByRole("alert")).toHaveTextContent(detail);
      expect(drawer.querySelector("[data-placeholder]")).toBeNull();
      expect(answer).toBeInTheDocument();
      expect(answer.outerHTML).toBe(before);
      unmount();
    }
  });

  it("says when the row cannot be read or reached", async () => {
    const replies: Array<[() => Response, string]> = [
      [() => Response.json({ ...LEDGER_ROW, retrieved: "none" }), "The web server sent an answer record this page cannot read."],
      [() => new Response("<html>gateway</html>"), "The web server sent an answer record this page cannot read."],
      [
        () => {
          throw new TypeError("Failed to fetch");
        },
        "The web server could not be reached.",
      ],
    ];
    for (const [reply, message] of replies) {
      stubFetch({ "GET /api/answers/12": reply });
      const { unmount } = render(<WhyThisAnswer answerId={12} />);

      const drawer = openDrawer();

      expect(await within(drawer).findByRole("alert")).toHaveTextContent(message);
      unmount();
    }
  });

  it("shows the row as plain text", async () => {
    const row = {
      ...LEDGER_ROW,
      question: "See [the docs](https://example.invalid) <b>now</b>",
      rewritten: "[x](javascript:alert(1)) <img src=x onerror=alert(1)>",
      tools: [
        {
          name: "search_code",
          input: { query: "[y](https://example.invalid) <script>alert(1)</script>" },
          is_error: false,
          result_chars: 1,
        },
      ],
    };
    stubFetch({ "GET /api/answers/12": () => Response.json(row) });
    render(<WhyThisAnswer answerId={12} />);

    const drawer = openDrawer();

    expect(await within(drawer).findByText(`Asked: ${row.question}`)).toBeInTheDocument();
    expect(within(drawer).getByText(`Rewritten as: ${row.rewritten}`)).toBeInTheDocument();
    expect(within(drawer).getByText(`search_code ${JSON.stringify(row.tools[0].input)}`)).toBeInTheDocument();
    expect(drawer.querySelector("a, b, img, script")).toBeNull();
  });

  it("shows a row from a run that called no model", async () => {
    // A keyless answer, or a run that failed before its first call: nothing retrieved is kept, and usage is null.
    const row = {
      ...LEDGER_ROW,
      rewritten: null,
      mode: "search",
      outcome: "search_only",
      stop_reason: "no_key",
      retrieved: [],
      tools: [],
      dropped: [],
      usage: null,
    };
    stubFetch({ "GET /api/answers/12": () => Response.json(row) });
    render(<WhyThisAnswer answerId={12} />);

    const drawer = openDrawer();

    expect(await within(drawer).findByText("The question was not rewritten.")).toBeInTheDocument();
    for (const line of [
      "No chunks were retrieved.",
      "No tools were called.",
      "No model was called.",
      "None.",
      "No model was called, so no versions were recorded.",
    ]) {
      expect(within(drawer).getByText(line)).toBeInTheDocument();
    }
    expect(within(drawer).queryByRole("table")).toBeNull();
    expect(within(drawer).queryByRole("alert")).toBeNull();
  });

  it("marks what a row leaves out", async () => {
    const row = {
      ...LEDGER_ROW,
      // A hit with no ranks from either list, no score and no similarity.
      retrieved: [{ handle: "S1", path: "README.md", start_line: 1, end_line: 5, rank: 1 }],
      // A model missing from the price table, with no text streamed and two counts not reported.
      usage: {
        ...LEDGER_ROW.usage,
        models: { "claude-sonnet-5-5": { input_tokens: 4, output_tokens: 373 } },
        cost_usd: null,
        ttft_ms: null,
      },
    };
    stubFetch({ "GET /api/answers/12": () => Response.json(row) });
    render(<WhyThisAnswer answerId={12} />);

    const drawer = openDrawer();

    const cells = Array.from((await within(drawer).findByRole("table")).querySelectorAll("td"), (cell) => cell.textContent);
    expect(cells).toEqual(["README.md:1-5", "1", "—", "—", "—", "not recorded"]);
    expect(drawer).toHaveTextContent(
      "claude-sonnet-5-5: 4 input, 373 output, unknown cache read and unknown cache write tokens",
    );
    expect(drawer).toHaveTextContent("Cost: unknown");
    expect(drawer).toHaveTextContent("First token: none");
  });
});
