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
  /** Cosine similarity to the question. Rows written before it was kept have none. */
  similarity?: number | null;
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

// The strip's tick steps, smallest first, and the most gaps it may have between ticks. Parameters, sized to the
// drawer's width (chunk-closeness, design decision 5).
const STEPS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5];
const MOST_GAPS = 8;

/** The ticks around the lowest and highest value, at the smallest step that needs at most MOST_GAPS gaps. */
function ticksAround(low: number, high: number): number[] {
  // Rounded, so a value on a tick is not pushed past it by floating-point error.
  const steps = (value: number, step: number) => Math.round((value / step) * 1e9) / 1e9;
  const span = (step: number) => {
    const first = Math.floor(steps(low, step));
    return [first, Math.max(Math.ceil(steps(high, step)), first + 1)];
  };
  let step = STEPS[0];
  for (step of STEPS) {
    const [first, last] = span(step);
    if (last - first <= MOST_GAPS) break;
  }
  const [first, last] = span(step);
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step);
}

// The lines of one chunk, as `GET /answers/{id}/chunks/{position}` gives them.
type ChunkLines = {
  compared_with: string;
  lines: { number: number; text: string; similarity: number | null }[];
};
type Opened = { position: number; lines?: ChunkLines; error?: string };

const GONE = "These lines are no longer in the index: a later ingest replaced it.";

function isChunkLines(value: unknown): value is ChunkLines {
  return isObject(value) && Array.isArray(value.lines) && value.lines.every(isObject);
}

/** A chunk's lines from the API, or what to say instead. */
async function loadLines(answerId: number, position: number): Promise<Omit<Opened, "position">> {
  let response: Response;
  try {
    response = await fetch(`/api/answers/${answerId}/chunks/${position}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(LOAD_TIMEOUT_MS),
    });
  } catch {
    return { error: "The chunk's lines could not be loaded." };
  }
  if (response.status === 410) return { error: GONE };
  if (!response.ok) return { error: await errorMessage(response) };
  const body: unknown = await response.json().catch(() => null);
  return isChunkLines(body) ? { lines: body } : { error: "The web server sent lines this page cannot read." };
}

// A word's parts, so `apply_discount` and `verifyToken` count as their words (design decision 7).
const WORD = /[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+/g;
// Words of a question too common to mark.
const QUESTION_WORDS = new Set(
  "the and for how does did what where which when who why are was were with from this that into its can there their have has".split(" "),
);
const singular = (word: string) => word.toLowerCase().replace(/s$/, "");

/** The words of the compared text worth marking: three letters or more, and not a question word. */
function wordsOf(text: string): Set<string> {
  const words = (text.match(WORD) ?? []).filter((word) => word.length >= 3 && !QUESTION_WORDS.has(word.toLowerCase()));
  return new Set(words.map(singular));
}

/** The line as text, with each word it shares with the compared text marked. */
function marked(text: string, words: Set<string>): ReactNode[] {
  const parts: ReactNode[] = [];
  let shown = 0;
  for (const match of text.matchAll(WORD)) {
    if (!words.has(singular(match[0]))) continue;
    parts.push(
      text.slice(shown, match.index),
      <mark key={match.index} className="rounded-sm bg-sun-800 text-sage-100">
        {match[0]}
      </mark>,
    );
    shown = match.index + match[0].length;
  }
  parts.push(text.slice(shown));
  return parts;
}

/** A chunk's lines, each shaded from the chunk's least similar line to its most, with its similarity printed. */
function Lines({ lines }: { lines: ChunkLines }) {
  const scored = lines.lines.flatMap((line) => (typeof line.similarity === "number" ? [line.similarity] : []));
  const [least, most] = [Math.min(...scored), Math.max(...scored)];
  const words = wordsOf(String(lines.compared_with));
  return (
    <>
      <p className="text-xs text-sage-600 dark:text-sage-400">{`Compared with: ${lines.compared_with}`}</p>
      {/* Dark in both themes, as cited lines are. */}
      <div className="overflow-x-auto rounded-2xl bg-sage-950 py-1.5 font-mono text-xs leading-6 text-sage-100">
        {lines.lines.map((line) => {
          const shade =
            typeof line.similarity === "number" ? (most > least ? (line.similarity - least) / (most - least) : 1) : undefined;
          return (
            <div
              key={line.number}
              data-line={line.number}
              data-shade={shade?.toFixed(2)}
              style={
                shade === undefined
                  ? undefined
                  : // At most 40%, where the sage-300 numbers still meet AA on sage-950, at 5.5:1.
                    { backgroundColor: `color-mix(in srgb, var(--color-lens-500) ${Math.round(6 + 34 * shade)}%, transparent)` }
              }
              className="grid w-max min-w-full grid-cols-[3rem_3.5rem_1fr] gap-2 pr-3"
            >
              <span className="text-right text-sage-300">{line.number}</span>
              <span data-similarity className="text-right text-sage-300">
                {typeof line.similarity === "number" ? line.similarity.toFixed(2) : "—"}
              </span>
              <span className="whitespace-pre">
                {marked(String(line.text), words)}
              </span>
            </div>
          );
        })}
      </div>
      <p className="text-sm text-sage-600 dark:text-sage-400">
        Each line is embedded on its own, without the chunk&apos;s header, and shaded from the chunk&apos;s least similar
        line to its most. Marked words also appear in the text it was compared with.
      </p>
    </>
  );
}

/**
 * Each chunk's similarity to the question, on a strip zoomed to this answer's chunks, one row per chunk, closest
 * first. Each row is a button that opens the chunk's lines below the strip.
 */
function Closeness({ hits, answerId }: { hits: Hit[]; answerId: number }) {
  const [opened, setOpened] = useState<Opened | null>(null);
  const panel = useId();
  const rows = hits
    .map((hit, position) => ({ hit, position, similarity: hit.similarity }))
    .filter((row): row is typeof row & { similarity: number } => typeof row.similarity === "number")
    .sort((a, b) => b.similarity - a.similarity);
  if (rows.length === 0) return <p>Not recorded for this answer.</p>;
  const ticks = ticksAround(rows[rows.length - 1].similarity, rows[0].similarity);
  const [low, high] = [ticks[0], ticks[ticks.length - 1]];
  const at = (value: number) => `${((100 * (value - low)) / (high - low)).toFixed(2)}%`;
  const chunk = (hit: Hit) => `${hit.path}:${hit.start_line}-${hit.end_line}`;

  async function open(position: number) {
    if (opened?.position === position) return setOpened(null); // pressed again, it closes
    setOpened({ position });
    const loaded = await loadLines(answerId, position);
    // Another row may have been pressed while this one loaded.
    setOpened((current) => (current?.position === position ? { position, ...loaded } : current));
  }

  const shown = opened === null ? undefined : hits[opened.position];
  // Said once, not the whole panel: errors are alerts, and the lines themselves stay out of the live region.
  const status =
    shown === undefined || opened?.error
      ? ""
      : opened?.lines
        ? `Showing ${opened.lines.lines.length} lines of ${chunk(shown)}`
        : `Loading the lines of ${chunk(shown)}…`;
  return (
    <>
      <div data-similarity-scale className="flex flex-col gap-1">
        <ul className="flex flex-col gap-0.5">
          {rows.map(({ hit, position, similarity }) => (
            <li key={position}>
              <button
                type="button"
                data-chunk={hit.rank}
                aria-pressed={opened?.position === position}
                aria-controls={opened?.position === position ? panel : undefined}
                aria-label={`${chunk(hit)}, similarity ${similarity.toFixed(3)}`}
                onClick={() => open(position)}
                className="grid w-full grid-cols-[minmax(0,15rem)_1fr] items-center gap-3 rounded-xl px-2 py-1 text-left transition hover:bg-sage-50 aria-pressed:ring-2 aria-pressed:ring-lens-700 dark:hover:bg-sage-850 dark:aria-pressed:ring-lens-400"
              >
                <span className="truncate font-mono text-xs">
                  {chunk(hit)} <span className="text-sage-600 dark:text-sage-400">{similarity.toFixed(3)}</span>
                </span>
                <span aria-hidden="true" className="relative mx-2.5 h-5">
                  <span className="absolute inset-x-0 top-1/2 h-px bg-sage-200 dark:bg-sage-700" />
                  <span
                    data-dot
                    style={{ left: at(similarity) }}
                    className="absolute top-1/2 grid size-5 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-lens-700 text-xs font-bold text-white dark:bg-lens-400 dark:text-sage-950"
                  >
                    {hit.rank}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
        <div aria-hidden="true" className="grid grid-cols-[minmax(0,15rem)_1fr] gap-3 px-2">
          <span />
          <span className="relative mx-2.5 h-5 border-t border-sage-300 dark:border-sage-700">
            {ticks.map((tick) => (
              <span
                key={tick}
                data-tick
                style={{ left: at(tick) }}
                className="absolute top-1 -translate-x-1/2 font-mono text-xs text-sage-600 dark:text-sage-400"
              >
                {tick.toFixed(2)}
              </span>
            ))}
          </span>
        </div>
      </div>
      <p className="text-sm text-sage-600 dark:text-sage-400">
        {`Each row is a chunk, its rank on the dot, placed by its cosine similarity to the question. The strip spans only this answer's chunks, ${low.toFixed(2)} to ${high.toFixed(2)}, so small differences look large. Press a chunk to read its lines.`}
      </p>
      <p role="status" className="sr-only">
        {status}
      </p>
      {opened !== null && shown && (
        <section id={panel} aria-label={`Lines of ${chunk(shown)}`} className="flex flex-col gap-2">
          {opened.error ? (
            <p role="alert" className="font-semibold text-rose-700 dark:text-rose-300">
              {opened.error}
            </p>
          ) : opened.lines ? (
            <Lines lines={opened.lines} />
          ) : (
            <p className="text-sage-600 dark:text-sage-400">Loading lines…</p>
          )}
        </section>
      )}
    </>
  );
}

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
function Row({ row, answerId }: { row: LedgerRow; answerId: number }) {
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
            <table className="w-full min-w-[34rem] text-left text-sm tabular-nums">
              <thead className="bg-sage-50 text-sage-600 dark:bg-sage-850 dark:text-sage-400">
                <tr>
                  {["Chunk", "Rank", "Dense rank", "Full-text rank", "Score", "Similarity"].map((heading) => (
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
                    <td className="px-3 py-2 font-mono text-xs">
                      {typeof hit.similarity === "number" ? hit.similarity.toFixed(3) : "not recorded"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Part>
      {row.retrieved.length > 0 && (
        <Part title="Closeness to the question">
          <Closeness hits={row.retrieved} answerId={answerId} />
        </Part>
      )}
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
    // Only the limit aborts this signal. Engines differ on the error an aborted fetch rejects with, so the signal,
    // not the error, says whether the limit passed.
    const limit = AbortSignal.timeout(LOAD_TIMEOUT_MS);
    let response: Response;
    try {
      response = await fetch(`/api/answers/${answerId}`, { cache: "no-store", signal: limit });
    } catch {
      // fetch rejects when no response came back at all, or none within the limit; the drawer shows which.
      setError(limit.aborted ? TOO_SLOW : "The web server could not be reached.");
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
    } catch {
      // Not JSON, such as another server's page, or a body that stalled past the limit: reported below.
      body = null;
      late = limit.aborted;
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
          {row && <Row row={row} answerId={answerId} />}
        </section>
      )}
    </div>
  );
}
