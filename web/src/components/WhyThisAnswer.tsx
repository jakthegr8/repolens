"use client";

import { useId, useState, type ReactNode } from "react";

import { errorMessage } from "@/lib/api";
import type { Usage } from "@/lib/chat";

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

const count = (value: unknown) => (typeof value === "number" ? value.toLocaleString("en-US") : "unknown");
const seconds = (ms: unknown) => (typeof ms === "number" ? `${(ms / 1000).toFixed(1)} s` : "none");
const rank = (value: unknown) => (value === null || value === undefined ? "—" : String(value));

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      <h3 className="font-medium">{title}</h3>
      {children}
    </div>
  );
}

// Every value from the row is rendered as text: the question, the tool inputs and the paths come from the user, the
// model or the repository.
function Row({ row }: { row: LedgerRow }) {
  const { usage } = row;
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
          <div className="overflow-x-auto">
            <table className="text-left font-mono text-xs">
              <thead className="text-zinc-600 dark:text-zinc-400">
                <tr>
                  {["Chunk", "Rank", "Dense rank", "Full-text rank", "Score"].map((heading) => (
                    <th key={heading} scope="col" className="pr-4 font-normal">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {row.retrieved.map((hit, i) => (
                  <tr key={i}>
                    <td className="break-all pr-4">{`${hit.path}:${hit.start_line}-${hit.end_line}`}</td>
                    <td className="pr-4">{rank(hit.rank)}</td>
                    <td className="pr-4">{rank(hit.dense_rank)}</td>
                    <td className="pr-4">{rank(hit.fts_rank)}</td>
                    <td>{typeof hit.score === "number" ? hit.score.toFixed(4) : "—"}</td>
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
          <ul className="flex flex-col gap-1 font-mono text-xs">
            {row.tools.map((tool, i) => (
              <li key={i} className="break-all">
                {`${tool.name} ${JSON.stringify(tool.input)}${tool.is_error ? " (failed)" : ""}`}
              </li>
            ))}
          </ul>
        )}
      </Part>
      <Part title="Usage">
        {usage === null ? (
          <p>No model was called.</p>
        ) : (
          <>
            <ul className="flex flex-col gap-1">
              {Object.entries(usage.models).map(([model, tokens]) => (
                <li key={model}>
                  {`${model}: ${count(tokens.input_tokens)} input, ${count(tokens.output_tokens)} output, ` +
                    `${count(tokens.cache_read_tokens)} cache read and ${count(tokens.cache_write_tokens)} cache write tokens`}
                </li>
              ))}
            </ul>
            <p>{`Cost: ${typeof usage.cost_usd === "number" ? usd(usage.cost_usd) : "unknown"}`}</p>
            <p>{`Latency: ${seconds(usage.latency_ms)}`}</p>
            <p>{`First token: ${seconds(usage.ttft_ms)}`}</p>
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
          <>
            <p>{`Prompt version: ${usage.prompt_version}`}</p>
            <p>{`Graph version: ${usage.graph_version}`}</p>
            <p>{`Models: ${Object.keys(usage.models).join(", ") || "none"}`}</p>
          </>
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
      response = await fetch(`/api/answers/${answerId}`, { cache: "no-store" });
    } catch {
      // fetch rejects only when no response came back at all; the drawer shows that instead.
      setError("The web server could not be reached.");
      setLoading(false);
      return;
    }
    if (!response.ok) {
      setError(await errorMessage(response));
      setLoading(false);
      return;
    }
    let body: unknown;
    try {
      body = await response.json();
    } catch {
      body = null; // not JSON, such as another server's page: reported below as unreadable
    }
    if (isLedgerRow(body)) setRow(body);
    else setError(UNREADABLE);
    setLoading(false);
  }

  function toggle() {
    // A row that loaded is kept; after a failed load, opening the drawer again tries again.
    if (!open && !row && !loading) load();
    setOpen(!open);
  }

  return (
    <div className="flex flex-col gap-2">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={drawer}
        onClick={toggle}
        className="w-fit text-sm text-zinc-700 underline underline-offset-2 dark:text-zinc-300"
      >
        Why this answer
      </button>
      {open && (
        <section
          id={drawer}
          aria-label="Why this answer"
          className="flex flex-col gap-4 rounded-md border border-zinc-200 p-4 text-sm dark:border-zinc-800"
        >
          {error && (
            <p role="alert" className="text-rose-600 dark:text-rose-400">
              {error}
            </p>
          )}
          {loading && <p className="text-zinc-600 dark:text-zinc-400">Loading…</p>}
          {row && <Row row={row} />}
        </section>
      )}
    </div>
  );
}
