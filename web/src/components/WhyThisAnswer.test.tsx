import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ANSWER_EVENTS, eventStream, LEDGER_ROW, sse } from "@/lib/events.fixture";

import { Chat } from "./Chat";
import { WhyThisAnswer } from "./WhyThisAnswer";

const WHY = { name: "Why this answer" };

/** Stubs fetch with one reply per `METHOD url`, made fresh for each call. */
function stubFetch(replies: Record<string, () => Response>) {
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

  /** Opens the drawer on a row with these chunks, and returns the drawer and its similarity scale. */
  async function drawerWith(retrieved: object[]) {
    stubFetch({ "GET /api/answers/12": () => Response.json({ ...LEDGER_ROW, retrieved }) });
    render(<WhyThisAnswer answerId={12} />);
    const drawer = openDrawer();
    await within(drawer).findByRole("table");
    return { drawer, scale: drawer.querySelector<HTMLElement>("[data-similarity-scale]") };
  }

  /** Each dot on the scale: its label, its row, and its place along the scale in percent. */
  const dots = (scale: HTMLElement | null) =>
    Array.from(scale?.querySelectorAll<HTMLElement>("[data-chunk]") ?? [], (dot) => [
      dot.textContent,
      dot.dataset.row,
      parseFloat(dot.style.left),
    ]);

  it("shows how close each chunk is to the question", async () => {
    const { scale } = await drawerWith(LEDGER_ROW.retrieved);

    // The table is what a screen reader reads; the scale repeats it as a picture.
    expect(scale).toHaveAttribute("aria-hidden", "true");
    expect(dots(scale)).toEqual([
      ["1", "0", 81.23],
      ["2", "0", 64.01],
    ]);
    // The question itself sits at 1.
    expect(scale?.querySelector<HTMLElement>("[data-question]")?.style.left).toBe("100%");
  });

  it("keeps close dots apart", async () => {
    const [first, second] = LEDGER_ROW.retrieved;
    const { drawer, scale } = await drawerWith([
      { ...first, rank: 1, similarity: 0.8 },
      { ...second, rank: 2, similarity: 0.805 },
      { ...second, rank: 3, similarity: 0.4 },
      { ...second, rank: 4, similarity: -0.05 },
    ]);

    // The two at 0.8 would overlap, so the second goes up a row. A negative value sits at 0.
    expect(dots(scale)).toEqual([
      ["1", "0", 80],
      ["2", "1", 80.5],
      ["3", "0", 40],
      ["4", "0", 0],
    ]);
    // The table prints each value as it is.
    expect(within(drawer).getByRole("table")).toHaveTextContent("-0.050");
  });

  it("says when a chunk's similarity was not recorded", async () => {
    // A row written before chunks kept their similarity.
    const older = LEDGER_ROW.retrieved.map((hit) => {
      const row: Record<string, unknown> = { ...hit };
      delete row.similarity;
      return row;
    });
    const { drawer, scale } = await drawerWith(older);

    const last = within(within(drawer).getByRole("table"))
      .getAllByRole("row")
      .slice(1)
      .map((row) => row.querySelector("td:last-child")?.textContent);
    expect(last).toEqual(["not recorded", "not recorded"]);
    expect(dots(scale)).toEqual([]);
    expect(drawer).toHaveTextContent("Not recorded for this answer.");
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
