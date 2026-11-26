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
      ["Chunk", "Rank", "Dense rank", "Full-text rank", "Score"],
      ["app/orders.py:12-13", "1", "2", "1", "0.0325"],
      ["app/main.py:40-43", "2", "1", "—", "0.0164"],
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
});
