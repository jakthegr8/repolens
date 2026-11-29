import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ANSWER_EVENTS, eventStream } from "@/lib/events.fixture";

import { Workspace } from "./Workspace";

const ready = (id: number, source: string, revision: string, embedder = "BAAI/bge-small-en-v1.5") => ({
  index: {
    id,
    source,
    provider: "local",
    revision,
    status: "ready",
    embedder,
    chunker_version: "3",
    files: 9,
    skipped: 0,
    chunks: 24,
    long_lines: 0,
    skips_by_reason: {},
    flags_by_kind: {},
    flagged_files: [],
    finished_at: "2026-11-26T09:00:12Z",
  },
  last_attempt: null,
});

function ask(question: string) {
  fireEvent.change(screen.getByLabelText("Question"), { target: { value: question } });
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
}

function index(source: string) {
  fireEvent.change(screen.getByLabelText("GitHub URL or folder name"), { target: { value: source } });
  fireEvent.click(screen.getByRole("button", { name: "Index" }));
}

describe("Workspace", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  /** Stubs the three routes the page calls, and records what each question carried. */
  function api(first: object) {
    const served = { report: first };
    const asked: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string, init?: RequestInit) => {
        if (input === "/api/example") return Response.json({ source: null });
        if (input === "/api/repos/current") return Response.json(served.report);
        if (input === "/api/repos") return Response.json({ id: 3, status: "indexing" }, { status: 202 });
        asked.push(JSON.parse(String(init?.body)));
        return eventStream(ANSWER_EVENTS);
      }),
    );
    return { served, asked };
  }

  it("offers the served index's suggestions in the chat", async () => {
    const suggestions = ["What does this repository do, and where does it start?", "How does authentication work?"];
    const report = ready(2, "/sources/tiny-shop", "5d41402abc4b2a76b9719d911017c592");
    api({ ...report, index: { ...report.index, suggestions } });
    render(<Workspace answers="enabled" />);

    expect(await screen.findByRole("button", { name: "How does authentication work?" })).toBeInTheDocument();
  });

  it("starts a new conversation when another repository is indexed", async () => {
    const { served, asked } = api(ready(2, "/sources/tiny-shop", "5d41402abc4b2a76b9719d911017c592"));
    render(<Workspace answers="enabled" />);
    await screen.findByRole("heading", { name: "/sources/tiny-shop" });
    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();

    served.report = ready(3, "/sources/other-shop", "77e550a73bb49dd2967622c5ed11bf7a49603c93");
    index("other-shop");
    await screen.findByRole("heading", { name: "/sources/other-shop" });

    // The turn about the first repository is gone, and so is the history it would have sent.
    await waitFor(() => expect(screen.queryByRole("article")).toBeNull());
    ask("Where is the router?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();
    expect(asked).toEqual([
      { question: "How are passwords hashed?", history: [] },
      { question: "Where is the router?", history: [] },
    ]);
  });

  it("keeps the conversation when the same code is indexed again", async () => {
    const { served, asked } = api(ready(2, "/sources/tiny-shop", "5d41402abc4b2a76b9719d911017c592"));
    render(<Workspace answers="enabled" />);
    await screen.findByRole("heading", { name: "/sources/tiny-shop" });
    ask("How are passwords hashed?");
    expect(await screen.findByRole("button", { name: "app/auth.py:18-24" })).toBeInTheDocument();

    // A new index, with its own id and another embedder, of the same source at the same revision: the same code.
    // The embedder's name on the page shows that the new report has arrived.
    served.report = ready(
      3,
      "/sources/tiny-shop",
      "5d41402abc4b2a76b9719d911017c592",
      "jinaai/jina-embeddings-v2-base-code",
    );
    index("tiny-shop");
    await screen.findByText("jinaai/jina-embeddings-v2-base-code");

    expect(screen.getAllByRole("article")).toHaveLength(1);
    ask("Where is it called?");
    await waitFor(() => expect(asked).toHaveLength(2));
    expect(asked[1]).toMatchObject({
      question: "Where is it called?",
      history: [{ question: "How are passwords hashed?" }],
    });
  });
});
