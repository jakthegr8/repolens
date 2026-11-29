"use client";

import { Fragment, useEffect, useState, type FormEvent } from "react";

import { Dissolve } from "./Dissolve";

import { errorMessage } from "@/lib/api";
import { useCountUp } from "@/lib/useCountUp";

import { Spinner } from "./Spinner";

// The fields of `GET /repos/current` that the panel shows. `revision`, `embedder` and `long_lines` came later, so
// the panel shows them only when they are there.
type IndexReport = {
  source: string;
  revision?: string;
  embedder?: string;
  files: number;
  skipped: number;
  chunks: number;
  long_lines?: number;
  skips_by_reason: Record<string, number>;
  flags_by_kind: Record<string, number>;
  // Absent for an index made before suggestions existed.
  suggestions?: string[];
};
type Attempt = { source: string; status: string; phase: string | null; error: string | null };
type Report = { index: IndexReport | null; last_attempt: Attempt | null };

const UNREACHABLE = "The web server could not be reached.";

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

// The objects the panel reads from. Its text fields would show as they came, but a missing object would throw.
function isReport(value: unknown): value is Report {
  if (!isObject(value)) return false;
  const { index, last_attempt } = value;
  const indexOk =
    index === null || (isObject(index) && isObject(index.skips_by_reason) && isObject(index.flags_by_kind));
  return indexOk && (last_attempt === null || isObject(last_attempt));
}

// The ingest's phases in the order the API runs them, with what each does (api/src/repolens/ingest/pipeline.py).
const PHASES = [
  { key: "fetch", name: "Fetch", note: "Clone or copy" },
  { key: "scan", name: "Scan", note: "Secret scan" },
  { key: "walk", name: "Walk", note: "Skips by reason" },
  { key: "chunk", name: "Chunk", note: "Syntax trees" },
  { key: "embed", name: "Embed", note: "Vectors" },
  { key: "store", name: "Store", note: "One transaction" },
];

// The flag kinds the API sets (api/src/repolens/guardrails/flags.py), in words. Another kind shows as sent.
const FLAGS: Record<string, string> = {
  hidden_characters: "Hidden characters",
  instruction_like: "Text that addresses an AI assistant",
};

/** A path or URL that wraps after a slash, between its parts, rather than inside a name. */
function Path({ text }: { text: string }) {
  const parts = text.split("/");
  return parts.map((part, i) => (
    <Fragment key={i}>
      {part}
      {i < parts.length - 1 && (
        <>
          /<wbr />
        </>
      )}
    </Fragment>
  ));
}

const CARD =
  "rounded-[28px] border border-sage-200 bg-white p-6 shadow-sm sm:p-7 dark:border-sage-800 dark:bg-sage-900";

/** The six phases, done up to the running one. A phase the panel does not know marks none as running. */
function Phases({ phase }: { phase: string | null }) {
  const at = PHASES.findIndex((step) => step.key === phase);
  return (
    <ol aria-label="Ingest phases" className="grid grid-cols-3 gap-x-3 gap-y-4 sm:grid-cols-6">
      {PHASES.map((step, i) => {
        const state = at < 0 || i > at ? "waiting" : i < at ? "done" : "running";
        return (
          <li key={step.key} data-phase={step.key} data-state={state} className="flex min-w-0 flex-col gap-2">
            {state === "running" ? (
              <span aria-hidden="true" className="relative block h-1.5 overflow-hidden rounded-full bg-lens-50 dark:bg-lens-950">
                <span className="absolute inset-y-0 left-0 w-2/5 rounded-full bg-gradient-to-r from-lens-500 to-lens-700 motion-safe:animate-sweep" />
              </span>
            ) : (
              <span
                aria-hidden="true"
                className={`block h-1 rounded-full ${state === "done" ? "bg-lens-700 dark:bg-lens-400" : "bg-sage-200 dark:bg-sage-800"}`}
              />
            )}
            <span className="flex items-center gap-1.5 text-sm font-semibold">
              {state === "done" && (
                <span aria-hidden="true" className="grid size-4 shrink-0 place-items-center rounded-full bg-lens-700 dark:bg-lens-400">
                  <svg viewBox="0 0 12 12" fill="none" className="size-2.5 stroke-white dark:stroke-sage-950">
                    <path d="M2.5 6.5L5 9L9.5 3.5" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
              )}
              {state === "running" && <Spinner />}
              <span
                className={
                  state === "running"
                    ? "text-lens-800 dark:text-lens-300"
                    : state === "done"
                      ? "text-sage-900 dark:text-sage-100"
                      : "text-sage-600 dark:text-sage-400"
                }
              >
                {step.name}
              </span>
              <span className="sr-only">{`, ${state}`}</span>
            </span>
            <span className="text-xs text-sage-600 dark:text-sage-400">{step.note}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** A count of the served index, counting up when it first shows or changes. */
function Tile({ label, value }: { label: string; value: number }) {
  const shown = useCountUp(value);
  return (
    <div className="flex flex-col gap-1 rounded-2xl bg-sage-50 p-4 dark:bg-sage-850">
      <dt className="text-sm text-sage-600 dark:text-sage-400">{label}</dt>
      <dd className="order-first text-3xl font-semibold tracking-tight tabular-nums">
        {Math.round(shown).toLocaleString("en-US")}
      </dd>
    </div>
  );
}

const chunks = (count: number) => (count === 1 ? "1 chunk" : `${count} chunks`);

/** The index being served: its source, revision and embedder, its counts, and its skips and flags. */
function Served({ index }: { index: IndexReport }) {
  const skips = Object.entries(index.skips_by_reason);
  const flags = Object.entries(index.flags_by_kind);
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-3">
          <h3 className="break-words text-xl font-semibold tracking-tight">
            <Path text={index.source} />
          </h3>
          {index.revision && (
            <code
              title={index.revision}
              className="rounded-lg bg-sage-100 px-2 py-0.5 text-xs text-sage-900 dark:bg-sage-850 dark:text-sage-100"
            >
              {index.revision.slice(0, 7)}
            </code>
          )}
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-sm font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          Ready
        </span>
      </div>
      {index.embedder && (
        <p className="text-sm text-sage-600 dark:text-sage-400">
          Embedded with <code className="text-sage-900 dark:text-sage-100">{index.embedder}</code>
        </p>
      )}
      <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(130px,100%),1fr))] gap-3">
        <Tile label="Files" value={index.files} />
        <Tile label="Chunks" value={index.chunks} />
        <Tile label="Skipped files" value={index.skipped} />
        {typeof index.long_lines === "number" && <Tile label="Long lines, full-text only" value={index.long_lines} />}
      </dl>
      {(skips.length > 0 || flags.length > 0) && (
        <div className="flex flex-wrap gap-6">
          {skips.length > 0 && (
            <div className="flex min-w-0 flex-[1_1_320px] flex-col gap-2.5">
              <h4 className="text-xs font-semibold uppercase tracking-[0.08em] text-sage-600 dark:text-sage-400">
                Skipped, with the reason
              </h4>
              <ul aria-label="Skipped, by reason" className="flex flex-wrap gap-2">
                {skips.map(([reason, count]) => (
                  <li
                    key={reason}
                    className="rounded-full border border-sage-200 px-3 py-1 text-sm text-sage-900 dark:border-sage-800 dark:text-sage-100"
                  >
                    {reason.replaceAll("_", " ")} <b className="tabular-nums">{count}</b>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {flags.length > 0 && (
            <div className="flex min-w-0 flex-[1_1_320px] flex-col gap-2.5">
              <h4 className="text-xs font-semibold uppercase tracking-[0.08em] text-sage-600 dark:text-sage-400">
                Flagged, never dropped
              </h4>
              <ul aria-label="Flagged, never dropped" className="flex flex-col gap-2">
                {flags.map(([kind, count]) => (
                  <li
                    key={kind}
                    className="rounded-2xl bg-amber-50 px-4 py-2.5 text-sm font-semibold text-amber-900 dark:bg-amber-950 dark:text-amber-200"
                  >
                    {`${FLAGS[kind] ?? kind} in ${chunks(count)}`}
                  </li>
                ))}
              </ul>
              <p className="text-sm text-sage-600 dark:text-sage-400">
                Flagged chunks stay searchable, and answers treat them as data.
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Starts an ingest from a GitHub URL or a folder name, and shows the index being served and the latest attempt.
 * While an attempt runs, it polls the report every `pollMs`. It tells `onIndex` which index its report shows, as
 * the source and revision in one string, or null when none is ready: once at first, then at each change. It
 * tells `onSuggestions` the served index's suggested questions in the same way.
 */
export function IngestPanel({
  pollMs = 1000,
  onIndex,
  onSuggestions,
}: {
  pollMs?: number;
  onIndex?: (index: string | null) => void;
  onSuggestions?: (questions: string[]) => void;
}) {
  const [source, setSource] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  // Bumped after starting an ingest, or finding one running, to load the report again and poll it.
  const [watch, setWatch] = useState(0);
  // The operator's example source, once the web app has said there is one.
  const [example, setExample] = useState<string | null>(null);

  useEffect(() => {
    let stopped = false;
    async function load() {
      try {
        const response = await fetch("/api/example", { cache: "no-store" });
        const body: unknown = response.ok ? await response.json() : null;
        const offered = typeof body === "object" && body !== null ? (body as { source?: unknown }).source : null;
        if (!stopped && typeof offered === "string" && offered !== "") setExample(offered);
      } catch {
        // No example is a fine state: the form works without one, so a failed read shows nothing.
      }
    }
    load();
    return () => {
      stopped = true;
    };
  }, []);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function load() {
      let response: Response;
      try {
        response = await fetch("/api/repos/current", { cache: "no-store" });
      } catch {
        // fetch rejects only when no response came back at all; the panel shows that instead.
        if (!stopped) setMessage(UNREACHABLE);
        return;
      }
      if (response.status === 404) {
        if (!stopped) setReport({ index: null, last_attempt: null });
        return;
      }
      if (!response.ok) {
        const text = await errorMessage(response);
        if (!stopped) setMessage(text);
        return;
      }
      let next: unknown;
      try {
        next = await response.json();
      } catch {
        next = null; // not JSON, such as another server's page: reported below as unreadable
      }
      if (stopped) return;
      if (!isReport(next)) {
        setMessage("The web server sent a report this page cannot read.");
        return;
      }
      setReport(next);
      if (next.last_attempt?.status === "indexing") timer = setTimeout(load, pollMs);
    }
    load();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [watch, pollMs]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage(null);
    setConflict(false);
    let response: Response;
    try {
      response = await fetch("/api/repos", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ source: source.trim() }),
      });
    } catch {
      // fetch rejects only when no response came back at all; the panel shows that instead.
      setMessage(UNREACHABLE);
      return;
    }
    if (response.status === 202 || response.status === 409) {
      setConflict(response.status === 409);
      setWatch((count) => count + 1);
    } else {
      setMessage(await errorMessage(response));
    }
  }

  const attempt = report?.last_attempt;
  const running = attempt?.status === "indexing";
  const failed = attempt?.status === "failed";
  const index = report?.index;
  // An ingest of another source will replace the served index, so its report dissolves while the new one builds.
  const replacing = Boolean(running && index && attempt.source !== index.source);
  // Undefined until the first report. Two indexes of the same source at the same revision hold the same code. The
  // pair goes out as JSON, so no source and revision can join to the text of another pair.
  const shown = report ? (index ? JSON.stringify([index.source, index.revision ?? null]) : null) : undefined;

  useEffect(() => {
    if (shown !== undefined) onIndex?.(shown);
  }, [shown, onIndex]);

  // Each poll brings a new report object, so the questions go out as JSON, to call back only when they change.
  const questions = report ? JSON.stringify(index?.suggestions ?? []) : undefined;
  useEffect(() => {
    if (questions !== undefined) onSuggestions?.(JSON.parse(questions) as string[]);
  }, [questions, onSuggestions]);

  return (
    <>
      <section
        aria-labelledby="ingest-heading"
        className={`${CARD} flex flex-col gap-4 shadow-[0_24px_60px_-32px_rgba(0,90,86,0.35)] motion-safe:animate-rise [animation-delay:120ms]`}
      >
        <h2 id="ingest-heading" className="text-base font-semibold">
          Repository
        </h2>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <label className="flex flex-col gap-1.5 text-sm text-sage-600 dark:text-sage-400">
            GitHub URL or folder name
            <input
              value={source}
              onChange={(event) => setSource(event.target.value)}
              required
              maxLength={2048}
              placeholder="https://github.com/owner/repo"
              className="h-12 rounded-[14px] border border-sage-500 bg-sage-50 px-4 font-mono text-sm text-sage-900 placeholder:text-sage-600 dark:bg-sage-950 dark:text-sage-100 dark:placeholder:text-sage-400"
            />
          </label>
          {example && example !== source.trim() && (
            <p className="flex flex-wrap items-center gap-2 text-sm text-sage-600 dark:text-sage-400">
              Example:
              <button
                type="button"
                onClick={() => setSource(example)}
                className="cursor-pointer rounded-full bg-lens-50 px-3 py-1 text-left font-mono text-xs font-semibold text-lens-800 transition [overflow-wrap:anywhere] hover:bg-lens-100 dark:bg-lens-950 dark:text-lens-300 dark:hover:bg-lens-900"
              >
                {example}
              </button>
            </p>
          )}
          {running ? (
            <button
              type="submit"
              disabled
              className="inline-flex h-12 w-fit items-center gap-2.5 rounded-full bg-lens-50 px-5 text-sm font-semibold text-lens-800 dark:bg-lens-950 dark:text-lens-300"
            >
              <Spinner />
              Indexing
            </button>
          ) : (
            <button
              type="submit"
              className="inline-flex h-12 w-fit items-center gap-3 rounded-full bg-lens-700 pl-5 pr-1.5 text-sm font-semibold text-white transition hover:-translate-y-px hover:bg-lens-800 hover:shadow-lg dark:bg-lens-400 dark:text-sage-950 dark:hover:bg-lens-300"
            >
              Index
              <span aria-hidden="true" className="grid size-9 place-items-center rounded-full bg-white text-lens-700 dark:bg-sage-950 dark:text-lens-400">
                <svg viewBox="0 0 16 16" fill="none" className="size-4 stroke-current">
                  <path d="M3 8H13M9 4L13 8L9 12" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
            </button>
          )}
        </form>
        <p className="text-sm text-sage-600 dark:text-sage-400">
          A public github.com repository, or the name of a folder under the sources root. The URL is checked before
          anything is fetched.
        </p>
        {message && (
          <p role="alert" className="text-sm font-semibold text-rose-700 dark:text-rose-300">
            {message}
          </p>
        )}
        {conflict && running && (
          <p role="alert" className="text-sm font-semibold text-amber-800 dark:text-amber-300">
            An ingest is already running.
          </p>
        )}
        {report && !index && !attempt && (
          <p className="text-sm text-sage-600 dark:text-sage-400">No repository is indexed yet.</p>
        )}
      </section>
      {(running || failed || index) && (
        <section
          aria-label="Index report"
          className={`${CARD} flex flex-col gap-6 motion-safe:animate-rise [animation-delay:180ms] lg:col-span-2`}
        >
          {running && (
            <div className="flex flex-col gap-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="break-words text-xl font-semibold tracking-tight">
                  Indexing <Path text={attempt.source} />
                </h3>
                <span className="inline-flex items-center gap-2 rounded-full bg-lens-50 px-3 py-1 text-sm font-semibold text-lens-800 dark:bg-lens-950 dark:text-lens-300">
                  <Spinner />
                  Indexing
                </span>
              </div>
              <Phases phase={attempt.phase} />
              <p role="status" className="text-sm text-sage-700 dark:text-sage-300">
                {`Indexing ${attempt.source}: ${attempt.phase ?? "starting"}`}
              </p>
              {index && (
                <p className="text-sm text-sage-600 dark:text-sage-400">
                  {`Questions keep working on ${index.source} while a new index builds. It is replaced only when the new ingest succeeds.`}
                </p>
              )}
            </div>
          )}
          {failed && (
            <p className="rounded-2xl bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-800 dark:bg-rose-950 dark:text-rose-200">
              {`The last ingest of ${attempt.source} failed: ${attempt.error ?? "no reason recorded"}`}
            </p>
          )}
          {index && (
            <Dissolve gone={replacing}>
              <Served index={index} />
            </Dissolve>
          )}
        </section>
      )}
    </>
  );
}
