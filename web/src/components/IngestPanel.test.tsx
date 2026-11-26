import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { IngestPanel } from "./IngestPanel";

type Reply = [status: number, body: unknown];

/** Stubs fetch with the replies each `METHOD path` gets, in order, and records every call. */
function api(replies: Record<string, Reply[]>) {
  const calls: Array<{ key: string; body: unknown }> = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${input}`;
      calls.push({ key, body: init?.body });
      const reply = replies[key]?.shift();
      if (!reply) throw new Error(`no reply left for ${key}`);
      const [status, body] = reply;
      return typeof body === "string" ? new Response(body, { status }) : Response.json(body, { status });
    }),
  );
  return { calls, gets: () => calls.filter((call) => call.key.startsWith("GET ")).length };
}

const POLL_MS = 20;
const settle = () => new Promise((resolve) => setTimeout(resolve, POLL_MS * 5));

const running = (phase: string) => ({
  id: 2,
  source: "/sources/tiny-shop",
  status: "indexing",
  phase,
  error: null,
  created_at: "2026-11-26T09:00:00Z",
  finished_at: null,
});

const INDEX = {
  id: 2,
  source: "/sources/tiny-shop",
  provider: "local",
  revision: "5d41402abc4b2a76b9719d911017c592",
  status: "ready",
  embedder: "BAAI/bge-small-en-v1.5",
  chunker_version: "3",
  files: 9,
  skipped: 2,
  chunks: 24,
  long_lines: 0,
  skips_by_reason: { lockfile: 1, secret: 1 },
  flags_by_kind: { instruction_like: 1 },
  flagged_files: ["README.md"],
  finished_at: "2026-11-26T09:00:12Z",
};

const NOTHING = [404, { detail: "no repository has been ingested" }] satisfies Reply;

function submit(source: string) {
  fireEvent.change(screen.getByLabelText("GitHub URL or folder name"), { target: { value: source } });
  fireEvent.click(screen.getByRole("button", { name: "Index" }));
}

describe("IngestPanel", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows progress until ready", async () => {
    const fake = api({
      "GET /api/repos/current": [
        NOTHING,
        [200, { index: null, last_attempt: running("walk") }],
        [200, { index: null, last_attempt: running("embed") }],
        [200, { index: INDEX, last_attempt: null }],
      ],
      "POST /api/repos": [[202, { id: 2, status: "indexing" }]],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("No repository is indexed yet.");

    submit("tiny-shop");

    expect(await screen.findByText("Indexing /sources/tiny-shop: walk")).toBeInTheDocument();
    expect(await screen.findByText("Indexing /sources/tiny-shop: embed")).toBeInTheDocument();
    expect(await screen.findByText(/9 files, 24 chunks, 2 skipped/)).toBeInTheDocument();
    expect(screen.getByText("Skipped: lockfile 1, secret 1")).toBeInTheDocument();
    expect(screen.getByText("Flags: instruction_like 1")).toBeInTheDocument();
    expect(screen.queryByText(/^Indexing/)).toBeNull();
    expect(fake.calls.find((call) => call.key === "POST /api/repos")?.body).toBe('{"source":"tiny-shop"}');

    await settle();
    expect(fake.gets()).toBe(4);
  });

  it("shows a rejected source", async () => {
    const fake = api({
      "GET /api/repos/current": [NOTHING],
      "POST /api/repos": [[400, { detail: "only https://github.com/<owner>/<repo> URLs are accepted" }]],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("No repository is indexed yet.");

    submit("https://gitlab.com/acme/shop");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "only https://github.com/<owner>/<repo> URLs are accepted",
    );
    await settle();
    expect(fake.gets()).toBe(1);
  });

  it("shows a running ingest", async () => {
    const fake = api({
      "GET /api/repos/current": [
        [200, { index: INDEX, last_attempt: null }],
        [200, { index: INDEX, last_attempt: running("chunk") }],
        [200, { index: INDEX, last_attempt: running("store") }],
        [200, { index: { ...INDEX, id: 3, chunks: 25 }, last_attempt: null }],
      ],
      "POST /api/repos": [[409, { detail: "an ingest is already running" }]],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText(/9 files, 24 chunks/);

    submit("tiny-shop");

    expect(await screen.findByRole("alert")).toHaveTextContent("An ingest is already running.");
    expect(await screen.findByText("Indexing /sources/tiny-shop: chunk")).toBeInTheDocument();
    expect(await screen.findByText("Indexing /sources/tiny-shop: store")).toBeInTheDocument();
    expect(await screen.findByText(/9 files, 25 chunks/)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
    await settle();
    expect(fake.gets()).toBe(4);
  });

  it("shows a report it cannot read", async () => {
    const unreadable: unknown[] = [
      "<html>gateway error</html>",
      "null",
      "[]",
      { index: { ...INDEX, skips_by_reason: undefined }, last_attempt: null },
      { index: null, last_attempt: "indexing" },
    ];
    for (const body of unreadable) {
      api({ "GET /api/repos/current": [[200, body]] });
      const { unmount } = render(<IngestPanel pollMs={POLL_MS} />);
      expect(await screen.findByRole("alert"), JSON.stringify(body)).toHaveTextContent(
        "The web server sent a report this page cannot read.",
      );
      unmount();
    }
  });

  it("shows a failed ingest", async () => {
    api({
      "GET /api/repos/current": [
        [200, { index: INDEX, last_attempt: { ...running("fetch"), status: "failed", error: "repository too large" } }],
      ],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    expect(await screen.findByText("The last ingest of /sources/tiny-shop failed: repository too large")).toBeInTheDocument();
    expect(screen.getByText(/9 files, 24 chunks/)).toBeInTheDocument();
  });

  it("fills in what an attempt does not say", async () => {
    // Just begun: no phase is recorded yet.
    api({ "GET /api/repos/current": [[200, { index: null, last_attempt: { ...running("fetch"), phase: null } }]] });
    const first = render(<IngestPanel pollMs={POLL_MS} />);
    expect(await screen.findByText("Indexing /sources/tiny-shop: starting")).toBeInTheDocument();
    first.unmount();

    // Failed, with no reason recorded.
    api({
      "GET /api/repos/current": [
        [200, { index: null, last_attempt: { ...running("fetch"), status: "failed", error: null } }],
      ],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    expect(
      await screen.findByText("The last ingest of /sources/tiny-shop failed: no reason recorded"),
    ).toBeInTheDocument();
  });

  it("shows the API's error when the report cannot load", async () => {
    const fake = api({ "GET /api/repos/current": [[503, { detail: "the database is unavailable" }]] });
    render(<IngestPanel pollMs={POLL_MS} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("the database is unavailable");
    expect(screen.queryByText("No repository is indexed yet.")).toBeNull();
    await settle();
    expect(fake.gets()).toBe(1);
  });

  it("says when the web server cannot be reached", async () => {
    const unreachable = (): never => {
      throw new TypeError("Failed to fetch");
    };

    // When the panel loads.
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => unreachable()),
    );
    const first = render(<IngestPanel pollMs={POLL_MS} />);
    expect(await screen.findByRole("alert")).toHaveTextContent("The web server could not be reached.");
    first.unmount();

    // When a source is submitted.
    const fetchMock = vi.fn(async (_input: string, init?: RequestInit) =>
      init?.method === "POST" ? unreachable() : Response.json(NOTHING[1], { status: NOTHING[0] }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("No repository is indexed yet.");

    submit("tiny-shop");

    expect(await screen.findByRole("alert")).toHaveTextContent("The web server could not be reached.");
    await settle();
    // The failed submit starts no polling: one load, one submit.
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("stops asking once it is removed", async () => {
    // Removed while an ingest runs: the next poll never happens.
    const fake = api({
      "GET /api/repos/current": [
        [200, { index: null, last_attempt: running("embed") }],
        [200, { index: null, last_attempt: running("store") }],
      ],
    });
    const polling = render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("Indexing /sources/tiny-shop: embed");
    polling.unmount();
    await settle();
    expect(fake.gets()).toBe(1);

    // Removed while a report is on its way: the late report starts no polling either.
    let arrive!: (response: Response) => void;
    const fetchMock = vi.fn(
      () =>
        new Promise<Response>((resolve) => {
          arrive = resolve;
        }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const waiting = render(<IngestPanel pollMs={POLL_MS} />);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    waiting.unmount();
    arrive(Response.json({ index: null, last_attempt: running("embed") }));
    await settle();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
