"use client";

import { useEffect, useState, type FormEvent } from "react";

import { errorMessage } from "@/lib/api";

// The fields of `GET /repos/current` that the panel shows.
type IndexReport = {
  source: string;
  files: number;
  skipped: number;
  chunks: number;
  skips_by_reason: Record<string, number>;
  flags_by_kind: Record<string, number>;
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

const counts = (byName: Record<string, number>) =>
  Object.entries(byName)
    .map(([name, count]) => `${name} ${count}`)
    .join(", ");

/**
 * Starts an ingest from a GitHub URL or a folder name, and shows the index being served and the latest attempt.
 * While an attempt runs, it polls the report every `pollMs`.
 */
export function IngestPanel({ pollMs = 1000 }: { pollMs?: number }) {
  const [source, setSource] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  // Bumped after starting an ingest, or finding one running, to load the report again and poll it.
  const [watch, setWatch] = useState(0);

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
  const index = report?.index;

  return (
    <section aria-labelledby="ingest-heading" className="flex flex-col gap-3">
      <h2 id="ingest-heading" className="text-lg font-semibold">
        Repository
      </h2>
      <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row sm:items-end">
        <label className="flex grow flex-col gap-1 text-sm">
          GitHub URL or folder name
          <input
            value={source}
            onChange={(event) => setSource(event.target.value)}
            required
            maxLength={2048}
            placeholder="https://github.com/owner/repo"
            className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 text-base placeholder:text-zinc-500 dark:border-zinc-700 dark:placeholder:text-zinc-400"
          />
        </label>
        <button
          type="submit"
          disabled={running}
          className="rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
        >
          Index
        </button>
      </form>
      {message && (
        <p role="alert" className="text-sm text-rose-600 dark:text-rose-400">
          {message}
        </p>
      )}
      {conflict && running && (
        <p role="alert" className="text-sm text-amber-700 dark:text-amber-400">
          An ingest is already running.
        </p>
      )}
      {running && (
        <p role="status" className="text-sm">
          {`Indexing ${attempt.source}: ${attempt.phase ?? "starting"}`}
        </p>
      )}
      {attempt?.status === "failed" && (
        <p className="text-sm text-rose-600 dark:text-rose-400">
          {`The last ingest of ${attempt.source} failed: ${attempt.error ?? "no reason recorded"}`}
        </p>
      )}
      {report && !index && !attempt && <p className="text-sm text-zinc-500 dark:text-zinc-400">No repository is indexed yet.</p>}
      {index && (
        <div className="text-sm text-zinc-600 dark:text-zinc-400">
          <p>{`${index.source}: ${index.files} files, ${index.chunks} chunks, ${index.skipped} skipped`}</p>
          {Object.keys(index.skips_by_reason).length > 0 && <p>{`Skipped: ${counts(index.skips_by_reason)}`}</p>}
          {Object.keys(index.flags_by_kind).length > 0 && <p>{`Flags: ${counts(index.flags_by_kind)}`}</p>}
        </div>
      )}
    </section>
  );
}
