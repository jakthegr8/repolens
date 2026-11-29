import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { IngestPanel } from "./IngestPanel";

type Reply = [status: number, body: unknown];

/**
 * Stubs fetch with the replies each `METHOD path` gets, in order, and records every call. A function gives the reply
 * of the moment instead: a test that watches a report change sets each one once it has seen the one before, so a
 * poll cannot move a phase on before the test has looked, however late the test runs.
 */
function api(replies: Record<string, Reply[] | (() => Reply)>) {
  const calls: Array<{ key: string; body: unknown }> = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${input}`;
      // The form asks for the operator's example once per load. Unless a test serves one there is none, and the call
      // is not counted.
      if (key === "GET /api/example" && !(key in replies)) return Response.json({ source: null });
      calls.push({ key, body: init?.body });
      const next = replies[key];
      const reply = typeof next === "function" ? next() : next?.shift();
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

/** The number a tile of the served index shows under its label. */
const tile = (label: string) =>
  screen.getByText(label, { selector: "dt" }).parentElement?.querySelector("dd")?.textContent;

/** The text of each item in a named list. */
const items = (name: string) =>
  within(screen.getByRole("list", { name }))
    .getAllByRole("listitem")
    .map((item) => item.textContent);

/** The phase and state of each step in the phase list. */
const phases = () =>
  within(screen.getByRole("list", { name: "Ingest phases" }))
    .getAllByRole("listitem")
    .map((item) => [item.dataset.phase, item.dataset.state]);

describe("IngestPanel", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("shows progress until ready", async () => {
    let report: Reply = NOTHING;
    const fake = api({
      "GET /api/repos/current": () => report,
      "POST /api/repos": [[202, { id: 2, status: "indexing" }]],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("No repository is indexed yet.");

    report = [200, { index: null, last_attempt: running("walk") }];
    submit("tiny-shop");

    expect(await screen.findByText("Indexing /sources/tiny-shop: walk")).toBeInTheDocument();
    report = [200, { index: null, last_attempt: running("embed") }];
    expect(await screen.findByText("Indexing /sources/tiny-shop: embed")).toBeInTheDocument();
    report = [200, { index: INDEX, last_attempt: null }];
    expect(await screen.findByText("Files", { selector: "dt" })).toBeInTheDocument();
    expect([tile("Files"), tile("Chunks"), tile("Skipped files")]).toEqual(["9", "24", "2"]);
    expect(items("Skipped, by reason")).toEqual(["lockfile 1", "secret 1"]);
    expect(items("Flagged, never dropped")).toEqual(["Text that addresses an AI assistant in 1 chunk"]);
    expect(screen.queryByText(/^Indexing/)).toBeNull();
    expect(fake.calls.find((call) => call.key === "POST /api/repos")?.body).toBe('{"source":"tiny-shop"}');

    // Ready ends the polling.
    const asked = fake.gets();
    await settle();
    expect(fake.gets()).toBe(asked);
  });

  it("asks once for each load and each poll", async () => {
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

    // The first load, the load after the submit, and two polls. No phase is looked for on the way, so the count
    // is the same however late the test runs.
    await screen.findByText("Files", { selector: "dt" });
    await settle();
    expect(fake.gets()).toBe(4);
  });

  it("shows the phases of a running ingest", async () => {
    api({ "GET /api/repos/current": [[200, { index: null, last_attempt: running("embed") }]] });
    render(<IngestPanel pollMs={60_000} />);
    await screen.findByText("Indexing /sources/tiny-shop: embed");

    expect(phases()).toEqual([
      ["fetch", "done"],
      ["scan", "done"],
      ["walk", "done"],
      ["chunk", "done"],
      ["embed", "running"],
      ["store", "waiting"],
    ]);
    // Each state is in words too, for a screen reader.
    expect(screen.getByText(", running")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Indexing" })).toBeDisabled();
  });

  it("shows an unknown phase as text only", async () => {
    api({ "GET /api/repos/current": [[200, { index: null, last_attempt: running("verify") }]] });
    render(<IngestPanel pollMs={60_000} />);

    expect(await screen.findByText("Indexing /sources/tiny-shop: verify")).toBeInTheDocument();
    expect(phases().map(([, state]) => state)).toEqual(Array(6).fill("waiting"));
  });

  it("shows the served index", async () => {
    const index = {
      ...INDEX,
      revision: "f8c6c14e8b2d4a6f",
      files: 223,
      chunks: 806,
      skipped: 29,
      long_lines: 7,
      skips_by_reason: { empty: 11, environment_file: 2 },
      flags_by_kind: { hidden_characters: 3, instruction_like: 1 },
    };
    api({ "GET /api/repos/current": [[200, { index, last_attempt: null }]] });
    render(<IngestPanel pollMs={POLL_MS} />);

    expect(await screen.findByRole("heading", { name: "/sources/tiny-shop" })).toBeInTheDocument();
    expect(screen.getByText("f8c6c14")).toBeInTheDocument();
    expect(screen.getByText("BAAI/bge-small-en-v1.5")).toBeInTheDocument();
    expect([tile("Files"), tile("Chunks"), tile("Skipped files"), tile("Long lines, full-text only")]).toEqual([
      "223",
      "806",
      "29",
      "7",
    ]);
    expect(items("Skipped, by reason")).toEqual(["empty 11", "environment file 2"]);
    expect(items("Flagged, never dropped")).toEqual([
      "Hidden characters in 3 chunks",
      "Text that addresses an AI assistant in 1 chunk",
    ]);
  });

  it("shows an index that predates the revision, embedder and long-line count", async () => {
    const { revision, embedder, long_lines, ...older } = INDEX;
    expect([revision, embedder, long_lines]).toHaveLength(3);
    api({ "GET /api/repos/current": [[200, { index: older, last_attempt: null }]] });
    render(<IngestPanel pollMs={POLL_MS} />);

    expect(await screen.findByRole("heading", { name: "/sources/tiny-shop" })).toBeInTheDocument();
    expect(screen.queryByText("BAAI/bge-small-en-v1.5")).toBeNull();
    expect(screen.queryByText("Long lines, full-text only")).toBeNull();
    expect(tile("Files")).toBe("9");
  });

  it("names an unknown flag kind as sent", async () => {
    api({ "GET /api/repos/current": [[200, { index: { ...INDEX, flags_by_kind: { zero_width: 2 } }, last_attempt: null }]] });
    render(<IngestPanel pollMs={POLL_MS} />);

    await screen.findByRole("list", { name: "Flagged, never dropped" });
    expect(items("Flagged, never dropped")).toEqual(["zero_width in 2 chunks"]);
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
    let report: Reply = [200, { index: INDEX, last_attempt: null }];
    const fake = api({
      "GET /api/repos/current": () => report,
      "POST /api/repos": [[409, { detail: "an ingest is already running" }]],
    });
    render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("Files", { selector: "dt" });

    report = [200, { index: INDEX, last_attempt: running("chunk") }];
    submit("tiny-shop");

    expect(await screen.findByRole("alert")).toHaveTextContent("An ingest is already running.");
    expect(await screen.findByText("Indexing /sources/tiny-shop: chunk")).toBeInTheDocument();
    report = [200, { index: INDEX, last_attempt: running("store") }];
    expect(await screen.findByText("Indexing /sources/tiny-shop: store")).toBeInTheDocument();
    report = [200, { index: { ...INDEX, id: 3, chunks: 25 }, last_attempt: null }];
    await vi.waitFor(() => expect(tile("Chunks")).toBe("25"));
    expect(screen.queryByRole("alert")).toBeNull();
    // Ready ends the polling.
    const asked = fake.gets();
    await settle();
    expect(fake.gets()).toBe(asked);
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
    expect(tile("Files")).toBe("9");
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
    // The failed submit starts no polling: one load, one submit. The form's example is asked for besides.
    expect(fetchMock.mock.calls.filter(([input]) => input !== "/api/example")).toHaveLength(2);
  });

  it("stops asking once it is removed", async () => {
    // Removed while an ingest runs: no poll starts after that. Every report says the ingest still runs, so only the
    // removal can end the polling. A loaded machine can poll again before the removal, so the count is read then.
    const reports = vi.fn(async () => Response.json({ index: null, last_attempt: running("embed") }));
    vi.stubGlobal("fetch", reports);
    const polling = render(<IngestPanel pollMs={POLL_MS} />);
    await screen.findByText("Indexing /sources/tiny-shop: embed");
    polling.unmount();
    const asked = reports.mock.calls.length;
    await settle();
    expect(reports).toHaveBeenCalledTimes(asked);

    // Removed while a report is on its way: the late report starts no polling either.
    let arrive!: (response: Response) => void;
    const fetchMock = vi.fn((input: string) =>
      input === "/api/example"
        ? Promise.resolve(Response.json({ source: null }))
        : new Promise<Response>((resolve) => {
            arrive = resolve;
          }),
    );
    const reportsAsked = () => fetchMock.mock.calls.filter(([input]) => input !== "/api/example").length;
    vi.stubGlobal("fetch", fetchMock);
    const waiting = render(<IngestPanel pollMs={POLL_MS} />);
    await vi.waitFor(() => expect(reportsAsked()).toBe(1));
    waiting.unmount();
    arrive(Response.json({ index: null, last_attempt: running("embed") }));
    await settle();
    expect(reportsAsked()).toBe(1);
  });

  describe("a replaced index's report", () => {
    const OTHER = "https://github.com/acme/other-shop";
    const other = (phase: string) => ({ ...running(phase), id: 3, source: OTHER });
    const served = () => screen.queryByText("Files", { selector: "dt" });
    const particles = () => document.querySelectorAll("[data-particles] span").length;

    /** jsdom has no Web Animations: this stands in, so the dissolve runs as it would in a browser. */
    function animations() {
      const animate = vi.fn<Element["animate"]>(
        () => ({ cancel: vi.fn(), finished: Promise.resolve() }) as unknown as Animation,
      );
      Object.assign(Element.prototype, { animate });
      return animate;
    }

    /** Serves INDEX, then reports `next` once Index is pressed for OTHER. */
    async function replace(next: Reply) {
      let report: Reply = [200, { index: INDEX, last_attempt: null }];
      api({ "GET /api/repos/current": () => report, "POST /api/repos": [[202, { id: 3, status: "indexing" }]] });
      render(<IngestPanel pollMs={POLL_MS} />);
      await screen.findByText("Files", { selector: "dt" });
      report = next;
      submit(OTHER);
      await screen.findByText(new RegExp(`Indexing ${OTHER}`, "i"), { selector: "p" });
      return (later: Reply) => {
        report = later;
      };
    }

    afterEach(() => {
      delete (Element.prototype as Partial<Element>).animate;
      document.querySelectorAll("[data-particles]").forEach((layer) => layer.remove());
    });

    it("dissolves the served report when another source is indexed", async () => {
      const animate = animations();

      await replace([200, { index: INDEX, last_attempt: other("fetch") }]);

      // It breaks into particles first, then goes, and a note names the index that still answers.
      expect(particles()).toBeGreaterThan(50);
      expect(animate).toHaveBeenCalled();
      // Each particle holds its faded end and finishes before the layer goes, so none pops back over the report.
      const dots = animate.mock.calls.flatMap(([, options], call) =>
        (animate.mock.contexts[call] as Element).closest("[data-particles]") ? [options as KeyframeAnimationOptions] : [],
      );
      expect(dots.length).toBeGreaterThan(50);
      expect(dots.every(({ fill }) => fill === "forwards" || fill === "both")).toBe(true);
      expect(Math.max(...dots.map(({ duration, delay = 0 }) => Number(duration) + delay))).toBeLessThanOrEqual(800);
      await vi.waitFor(() => expect(served()).toBeNull(), { timeout: 3000 });
      expect(particles()).toBe(0);
      expect(screen.getByText(/Questions keep working on \/sources\/tiny-shop/)).toBeInTheDocument();
    });

    it("keeps the served report while its own source is indexed", async () => {
      animations();
      let report: Reply = [200, { index: INDEX, last_attempt: null }];
      api({ "GET /api/repos/current": () => report, "POST /api/repos": [[202, { id: 3, status: "indexing" }]] });
      render(<IngestPanel pollMs={POLL_MS} />);
      await screen.findByText("Files", { selector: "dt" });

      report = [200, { index: INDEX, last_attempt: running("chunk") }];
      submit("tiny-shop");
      expect(await screen.findByText("Indexing /sources/tiny-shop: chunk")).toBeInTheDocument();
      await settle();

      expect(served()).toBeInTheDocument();
      expect(particles()).toBe(0);
    });

    it("brings the served report back when the new ingest fails", async () => {
      animations();
      const then = await replace([200, { index: INDEX, last_attempt: other("fetch") }]);
      await vi.waitFor(() => expect(served()).toBeNull(), { timeout: 3000 });

      then([200, { index: INDEX, last_attempt: { ...other("fetch"), status: "failed", error: "repository too large" } }]);

      expect(await screen.findByText(/The last ingest of .* failed: repository too large/)).toBeInTheDocument();
      expect(served()).toBeInTheDocument();
    });

    it("removes the served report at once for reduced motion", async () => {
      const animate = animations();
      vi.stubGlobal("matchMedia", (query: string) => ({ matches: query === "(prefers-reduced-motion: reduce)" }));

      await replace([200, { index: INDEX, last_attempt: other("fetch") }]);

      expect(served()).toBeNull();
      expect(particles()).toBe(0);
      expect(animate).not.toHaveBeenCalled();
    });

    it("brings the report back whole when the ingest fails mid-dissolve", async () => {
      const animate = animations();
      const then = await replace([200, { index: INDEX, last_attempt: other("fetch") }]);

      // The failure arrives while the particles still fly.
      then([200, { index: INDEX, last_attempt: { ...other("fetch"), status: "failed", error: "repository too large" } }]);

      expect(await screen.findByText(/The last ingest of .* failed: repository too large/)).toBeInTheDocument();
      expect(particles()).toBe(0);
      // The report's own fade is undone, so it does not come back see-through.
      const report = served();
      const fades = animate.mock.contexts.flatMap((element, call) =>
        (element as Element).contains(report) ? [animate.mock.results[call].value as Animation] : [],
      );
      expect(fades).toHaveLength(1);
      expect(fades[0].cancel).toHaveBeenCalled();
    });

    it("shows no served report when the page opens during a replacement", async () => {
      const animate = animations();
      api({ "GET /api/repos/current": () => [200, { index: INDEX, last_attempt: other("fetch") }] });
      render(<IngestPanel pollMs={POLL_MS} />);
      await screen.findByText(new RegExp(`Indexing ${OTHER}`, "i"), { selector: "p" });

      expect(served()).toBeNull();
      expect(particles()).toBe(0);
      expect(animate).not.toHaveBeenCalled();
    });
  });

  describe("the operator's example", () => {
    const EXAMPLE = "https://github.com/acme/tiny-shop";
    const field = () => screen.getByLabelText<HTMLInputElement>("GitHub URL or folder name");
    const posted = (fake: ReturnType<typeof api>) => fake.calls.filter((call) => call.key === "POST /api/repos");

    it("fills the box with the operator's example, and indexes only on Index", async () => {
      let report: Reply = NOTHING;
      const fake = api({
        "GET /api/example": [[200, { source: EXAMPLE }]],
        "GET /api/repos/current": () => report,
        "POST /api/repos": [[202, { id: 3, status: "indexing" }]],
      });
      render(<IngestPanel pollMs={POLL_MS} />);

      fireEvent.click(await screen.findByRole("button", { name: EXAMPLE }));

      // The box holds the example, the button has gone, and nothing was sent.
      expect(field().value).toBe(EXAMPLE);
      expect(screen.queryByRole("button", { name: EXAMPLE })).toBeNull();
      await settle();
      expect(posted(fake)).toHaveLength(0);

      // Index sends it, as it sends anything typed there.
      report = [200, { index: null, last_attempt: { ...running("fetch"), source: EXAMPLE } }];
      fireEvent.click(screen.getByRole("button", { name: "Index" }));
      await vi.waitFor(() => expect(posted(fake).map((call) => call.body)).toEqual([JSON.stringify({ source: EXAMPLE })]));

      // The button comes back once the box holds something else.
      fireEvent.change(field(), { target: { value: "tiny-shop" } });
      expect(screen.getByRole("button", { name: EXAMPLE })).toBeInTheDocument();
    });

    it("shows no example when none is set or it cannot be read", async () => {
      const unreadable: Reply[] = [
        [200, { source: null }],
        [200, { source: 7 }],
        [200, "not JSON"],
        [500, { detail: "the web server failed" }],
      ];
      for (const reply of unreadable) {
        const fake = api({ "GET /api/example": [reply], "GET /api/repos/current": [NOTHING] });
        const panel = render(<IngestPanel pollMs={POLL_MS} />);
        await screen.findByText("No repository is indexed yet.");
        await settle();
        // The form did ask, and what came back gave it nothing to show.
        expect(fake.calls.map((call) => call.key)).toContain("GET /api/example");
        expect(screen.queryByText(/^Example/), JSON.stringify(reply)).toBeNull();
        panel.unmount();
      }
    });
  });

  it("tells the page which index it shows", async () => {
    const onIndex = vi.fn();
    let report: Reply = NOTHING;
    api({
      "GET /api/repos/current": () => report,
      "POST /api/repos": [[202, { id: 3, status: "indexing" }]],
    });
    render(<IngestPanel pollMs={POLL_MS} onIndex={onIndex} />);
    await screen.findByText("No repository is indexed yet.");
    // No index yet: the page is told so, once. The panel calls back from an effect, which React may run after the
    // render this test waited for, so each check of a callback waits for it.
    await vi.waitFor(() => expect(onIndex.mock.calls).toEqual([[null]]));

    // While the ingest runs, the index being served has not changed, so nothing more is said.
    report = [200, { index: null, last_attempt: running("embed") }];
    submit("tiny-shop");
    await screen.findByText("Indexing /sources/tiny-shop: embed");
    expect(onIndex.mock.calls).toEqual([[null]]);

    // Ready: the index is named by its source and revision.
    report = [200, { index: INDEX, last_attempt: null }];
    await screen.findByText("Files", { selector: "dt" });
    await vi.waitFor(() =>
      expect(onIndex.mock.calls).toEqual([
        [null],
        [JSON.stringify(["/sources/tiny-shop", "5d41402abc4b2a76b9719d911017c592"])],
      ]),
    );
  });

  it("passes the index's suggested questions on", async () => {
    const onSuggestions = vi.fn();
    const suggestions = ["What does this repository do, and where does it start?", "How does authentication work?"];
    api({ "GET /api/repos/current": [[200, { index: { ...INDEX, suggestions }, last_attempt: null }]] });
    render(<IngestPanel pollMs={POLL_MS} onSuggestions={onSuggestions} />);

    await screen.findByRole("heading", { name: "/sources/tiny-shop" });
    await vi.waitFor(() => expect(onSuggestions.mock.calls).toEqual([[suggestions]]));
  });

  it("passes no suggestions on for an index made before them", async () => {
    const onSuggestions = vi.fn();
    api({ "GET /api/repos/current": [[200, { index: INDEX, last_attempt: null }]] });
    render(<IngestPanel pollMs={POLL_MS} onSuggestions={onSuggestions} />);

    await screen.findByRole("heading", { name: "/sources/tiny-shop" });
    await vi.waitFor(() => expect(onSuggestions.mock.calls).toEqual([[[]]]));
  });

  it("names an index without a revision by its source", async () => {
    const { revision, ...older } = INDEX;
    expect(revision).toBeTruthy();
    const onIndex = vi.fn();
    api({ "GET /api/repos/current": [[200, { index: older, last_attempt: null }]] });
    render(<IngestPanel pollMs={POLL_MS} onIndex={onIndex} />);

    await screen.findByRole("heading", { name: "/sources/tiny-shop" });
    await vi.waitFor(() => expect(onIndex.mock.calls).toEqual([[JSON.stringify(["/sources/tiny-shop", null])]]));
  });

  it("keeps apart two indexes whose source and revision join to the same text", async () => {
    // Joined with "@", `a@b` at `c` and `a` at `b@c` would read alike.
    const named: string[] = [];
    for (const [source, revision] of [
      ["a@b", "c"],
      ["a", "b@c"],
    ]) {
      const onIndex = vi.fn();
      api({ "GET /api/repos/current": [[200, { index: { ...INDEX, source, revision }, last_attempt: null }]] });
      const { unmount } = render(<IngestPanel pollMs={POLL_MS} onIndex={onIndex} />);
      await vi.waitFor(() => expect(onIndex).toHaveBeenCalledTimes(1));
      named.push(onIndex.mock.calls[0][0]);
      unmount();
    }
    expect(new Set(named).size).toBe(2);
  });
});
