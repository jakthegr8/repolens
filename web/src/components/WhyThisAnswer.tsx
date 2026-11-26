"use client";

import { useId, useState, type ReactNode } from "react";

import { errorMessage } from "@/lib/api";
import type { Usage } from "@/lib/chat";
import { useCountUp } from "@/lib/useCountUp";

import { usd } from "./CostFooter";

// The fields of a ledger row that the drawer shows (m3-quality's design.md, "The ledger row").
type Hit = {
  path: string;
  start_line: number;
  end_line: number;
  rank: number;
  dense_rank: number | null;
  fts_rank: number | null;
  score: number;
};
type LedgerRow = {
  question: string;
  rewritten: string | null;
  retrieved: Hit[];
  tools: { name: string; input: unknown; is_error: boolean }[];
  dropped: { citation: string; reason: string }[];
  usage: Usage | null;
};

const UNREADABLE = "The web server sent an answer record this page cannot read.";
const TOO_SLOW = "The answer record took too long to load.";

// How long the drawer waits for the row. A parameter, not a measurement.
const LOAD_TIMEOUT_MS = 10_000;

// An AbortSignal.timeout() rejection, told by its name so that it holds for any realm's DOMException.
const timedOut = (error: unknown) => (error as { name?: unknown } | null | undefined)?.name === "TimeoutError";

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

// The lists and objects the drawer walks. Every other value is printed inside a string, so a wrong one shows as
// wrong text, never as a crash.
function isLedgerRow(value: unknown): value is LedgerRow {
  if (!isObject(value)) return false;
  const { retrieved, tools, dropped, usage } = value;
  const lists = [retrieved, tools, dropped].every((list) => Array.isArray(list) && list.every(isObject));
  return lists && (usage === null || (isObject(usage) && isObject(usage.models) && Object.values(usage.models).every(isObject)));
}

const rank = (value: unknown) => (value === null || value === undefined ? "—" : String(value));

/** A number from the row, counting up once; "unknown" when the row does not report it. */
function Count({ value, format = (n) => Math.round(n).toLocaleString("en-US") }: { value: unknown; format?: (n: number) => string }) {
  const shown = useCountUp(typeof value === "number" ? value : 0);
  return <>{typeof value === "number" ? format(shown) : "unknown"}</>;
}

const seconds = (ms: number) => `${(ms / 1000).toFixed(1)} s`;

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-2.5 border-t border-sage-200 pt-4 first-of-type:border-t-0 first-of-type:pt-0 dark:border-sage-800">
      <h3 className="text-xs font-semibold uppercase tracking-[0.08em] text-sage-600 dark:text-sage-400">{title}</h3>
      {children}
    </div>
  );
}

/** A figure from the usage, label over value. The hidden colon keeps "Cost: $0.012" as one phrase for readers. */
function Figure({ label, children }: { label: string; children: ReactNode }) {
  return (
    <p className="flex flex-col gap-1 rounded-2xl bg-sage-50 px-3.5 py-3 dark:bg-sage-850">
      <span className="text-xs text-sage-600 dark:text-sage-400">
        {label}
        <span className="sr-only">: </span>
      </span>
      <span className="text-xl font-semibold tabular-nums">{children}</span>
    </p>
  );
}

// Every value from the row is rendered as text: the question, the tool inputs and the paths come from the user, the
// model or the repository.
function Row({ row }: { row: LedgerRow }) {
  const { usage } = row;
  const best = Math.max(0, ...row.retrieved.map((hit) => (typeof hit.score === "number" ? hit.score : 0)));
  return (
    <>
      <Part title="Question">
        <p>{`Asked: ${row.question}`}</p>
        <p>{row.rewritten === null ? "The question was not rewritten." : `Rewritten as: ${row.rewritten}`}</p>
      </Part>
      <Part title="Retrieved chunks">
        {row.retrieved.length === 0 ? (
          <p>No chunks were retrieved.</p>
        ) : (
          <div className="overflow-x-auto rounded-2xl border border-sage-200 dark:border-sage-800">
            <table className="w-full min-w-[30rem] text-left text-sm tabular-nums">
              <thead className="bg-sage-50 text-sage-600 dark:bg-sage-850 dark:text-sage-400">
                <tr>
                  {["Chunk", "Rank", "Dense rank", "Full-text rank", "Score"].map((heading) => (
                    <th key={heading} scope="col" className="px-3 py-2 font-semibold">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {row.retrieved.map((hit, i) => (
                  <tr key={i} className="border-t border-sage-200 dark:border-sage-800">
                    <td className="break-all px-3 py-2 font-mono text-xs">{`${hit.path}:${hit.start_line}-${hit.end_line}`}</td>
                    <td className="px-3 py-2 font-semibold">{rank(hit.rank)}</td>
                    <td className="px-3 py-2">{rank(hit.dense_rank)}</td>
                    <td className="px-3 py-2">{rank(hit.fts_rank)}</td>
                    <td className="px-3 py-2">
                      {typeof hit.score === "number" ? (
                        <span className="flex items-center gap-2">
                          <span aria-hidden="true" className="block h-1.5 w-16 shrink-0 overflow-hidden rounded-full bg-lens-50 dark:bg-lens-950">
                            <span
                              style={{ width: `${best > 0 ? (100 * hit.score) / best : 0}%`, animationDelay: `${60 * i}ms` }}
                              className="block h-full origin-left rounded-full bg-lens-700 motion-safe:animate-grow dark:bg-lens-400"
                            />
                          </span>
                          <span className="font-mono text-xs">
                            <Count value={hit.score} format={(n) => n.toFixed(4)} />
                          </span>
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Part>
      <Part title="Tool steps">
        {row.tools.length === 0 ? (
          <p>No tools were called.</p>
        ) : (
          <ol className="flex flex-col gap-2">
            {row.tools.map((tool, i) => (
              <li key={i} className="flex items-start gap-3 rounded-2xl bg-sage-50 px-3 py-2.5 dark:bg-sage-850">
                <span
                  aria-hidden="true"
                  className="grid size-6 shrink-0 place-items-center rounded-full bg-lens-700 text-xs font-bold text-white dark:bg-lens-400 dark:text-sage-950"
                >
                  {i + 1}
                </span>
                <span className="min-w-0 break-all font-mono text-xs leading-6">
                  {`${tool.name} ${JSON.stringify(tool.input)}${tool.is_error ? " (failed)" : ""}`}
                </span>
              </li>
            ))}
          </ol>
        )}
      </Part>
      <Part title="Usage">
        {usage === null ? (
          <p>No model was called.</p>
        ) : (
          <>
            <ul className="flex flex-col gap-1.5 text-sm">
              {Object.entries(usage.models).map(([model, tokens]) => (
                <li key={model}>
                  <span className="font-mono">{model}</span>
                  {": "}
                  <Count value={tokens.input_tokens} />
                  {" input, "}
                  <Count value={tokens.output_tokens} />
                  {" output, "}
                  <Count value={tokens.cache_read_tokens} />
                  {" cache read and "}
                  <Count value={tokens.cache_write_tokens} />
                  {" cache write tokens"}
                </li>
              ))}
            </ul>
            <div className="grid grid-cols-[repeat(auto-fit,minmax(min(130px,100%),1fr))] gap-2.5">
              <Figure label="Cost">
                {typeof usage.cost_usd === "number" ? <Count value={usage.cost_usd} format={usd} /> : "unknown"}
              </Figure>
              <Figure label="Latency">
                <Count value={usage.latency_ms} format={seconds} />
              </Figure>
              <Figure label="First token">
                {typeof usage.ttft_ms === "number" ? <Count value={usage.ttft_ms} format={seconds} /> : "none"}
              </Figure>
            </div>
          </>
        )}
      </Part>
      <Part title="Dropped citations">
        {row.dropped.length === 0 ? (
          <p>None.</p>
        ) : (
          <ul className="flex flex-col gap-1">
            {row.dropped.map((dropped, i) => (
              <li key={i}>{`${dropped.citation}: ${dropped.reason}`}</li>
            ))}
          </ul>
        )}
      </Part>
      <Part title="Versions">
        {usage === null ? (
          <p>No model was called, so no versions were recorded.</p>
        ) : (
          <div className="flex flex-col gap-1 font-mono text-xs">
            <p>{`Prompt version: ${usage.prompt_version}`}</p>
            <p>{`Graph version: ${usage.graph_version}`}</p>
            <p>{`Models: ${Object.keys(usage.models).join(", ") || "none"}`}</p>
          </div>
        )}
      </Part>
    </>
  );
}

/** A "Why this answer" button, and the drawer it opens on the answer's ledger row, loaded the first time it opens. */
export function WhyThisAnswer({ answerId }: { answerId: number }) {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [row, setRow] = useState<LedgerRow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const drawer = useId();

  async function load() {
    setLoading(true);
    setError(null);
    let response: Response;
    try {
      const signal = AbortSignal.timeout(LOAD_TIMEOUT_MS);
      response = await fetch(`/api/answers/${answerId}`, { cache: "no-store", signal });
    } catch (error) {
      // fetch rejects when no response came back at all, or none within the limit; the drawer shows which.
      setError(timedOut(error) ? TOO_SLOW : "The web server could not be reached.");
      setLoading(false);
      return;
    }
    if (!response.ok) {
      setError(await errorMessage(response));
      setLoading(false);
      return;
    }
    let body: unknown;
    let late = false;
    try {
      body = await response.json();
    } catch (error) {
      // Not JSON, such as another server's page, or a body that stalled past the limit: reported below.
      body = null;
      late = timedOut(error);
    }
    if (isLedgerRow(body)) setRow(body);
    else setError(late ? TOO_SLOW : UNREADABLE);
    setLoading(false);
  }

  function toggle() {
    // A row that loaded is kept; after a failed load, opening the drawer again tries again.
    if (!open && !row && !loading) load();
    setOpen(!open);
  }

  return (
    <div className="flex flex-col gap-3">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? drawer : undefined}
        onClick={toggle}
        className={
          open
            ? "inline-flex h-11 w-fit items-center gap-2 rounded-full border border-lens-700 bg-lens-50 px-4 text-sm font-semibold text-lens-800 dark:border-lens-400 dark:bg-lens-950 dark:text-lens-300"
            : "inline-flex h-11 w-fit items-center gap-2 rounded-full border border-sage-300 bg-white px-4 text-sm font-semibold text-sage-900 transition hover:border-lens-700 hover:text-lens-800 dark:border-sage-700 dark:bg-sage-900 dark:text-sage-100 dark:hover:border-lens-400 dark:hover:text-lens-300"
        }
      >
        <svg viewBox="0 0 16 16" fill="none" aria-hidden="true" className="size-4 stroke-current">
          <path d="M2.5 4H13.5M2.5 8H10M2.5 12H8" strokeWidth="1.6" strokeLinecap="round" />
          <circle cx="12" cy="11.5" r="2" strokeWidth="1.5" />
        </svg>
        Why this answer
      </button>
      {open && (
        <section
          id={drawer}
          aria-label="Why this answer"
          className="flex flex-col gap-4 overflow-hidden rounded-3xl border border-sage-200 bg-white p-5 text-sm shadow-lg motion-safe:animate-rise sm:p-6 dark:border-sage-800 dark:bg-sage-900"
        >
          <span
            aria-hidden="true"
            className="-mx-6 -mt-6 mb-1 block h-1 bg-gradient-to-r from-lens-500 via-sun-400 to-ember-500 max-sm:-mx-5 max-sm:-mt-5"
          />
          {error && (
            <p role="alert" className="font-semibold text-rose-700 dark:text-rose-300">
              {error}
            </p>
          )}
          {loading && (
            <>
              <p className="text-sage-600 dark:text-sage-400">Loading…</p>
              <div aria-hidden="true" className="flex flex-col gap-2.5">
                {["w-full", "w-11/12", "w-3/4"].map((width) => (
                  <span key={width} data-placeholder className={`block h-3 rounded-full ${width} skeleton motion-safe:animate-shimmer`} />
                ))}
              </div>
            </>
          )}
          {row && <Row row={row} />}
        </section>
      )}
    </div>
  );
}
