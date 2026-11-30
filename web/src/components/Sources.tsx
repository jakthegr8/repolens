import type { Answer } from "@/lib/chat";

type Range = { start: number; end: number };

/** Each cited file once, in the order first cited, with its ranges by line and without repeats. */
function byFile(answers: Answer[]): [string, Range[]][] {
  const files = new Map<string, Map<string, Range>>();
  for (const { citations } of answers) {
    for (const { path, start_line: start, end_line: end } of citations) {
      const ranges = files.get(path) ?? new Map<string, Range>();
      files.set(path, ranges.set(`${start}-${end}`, { start, end }));
    }
  }
  return [...files].map(([path, ranges]) => [
    path,
    [...ranges.values()].sort((a, b) => a.start - b.start || a.end - b.end),
  ]);
}

/**
 * The citations of the session's answers, by file, beside the thread (web-redesign, design decision 9). Every one
 * passed the server's check, so the count says "checked". With no citation it shows nothing.
 */
export function Sources({ answers }: { answers: Answer[] }) {
  const total = answers.reduce((sum, answer) => sum + answer.citations.length, 0);
  if (total === 0) return null;
  return (
    <aside
      aria-labelledby="sources-heading"
      className="flex flex-col gap-4 rounded-3xl border border-sage-200 bg-white p-5 shadow-sm motion-safe:animate-rise lg:sticky lg:top-24 dark:border-sage-800 dark:bg-sage-900"
    >
      <div className="flex items-center justify-between gap-2">
        <h3 id="sources-heading" className="text-base font-semibold">
          Sources in this thread
        </h3>
        <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
          {`${total} checked`}
        </span>
      </div>
      <ul className="flex flex-col gap-3">
        {byFile(answers).map(([path, ranges]) => (
          <li key={path} data-path={path} className="flex min-w-0 flex-col gap-1.5">
            <span className="break-all font-mono text-sm font-medium">{path}</span>
            <span className="flex flex-wrap gap-1.5">
              {ranges.map(({ start, end }) => (
                <span
                  key={`${start}-${end}`}
                  data-range
                  className="rounded-md bg-sage-100 px-1.5 py-0.5 font-mono text-xs text-sage-900 dark:bg-sage-850 dark:text-sage-100"
                >
                  {start === end ? `${start}` : `${start}-${end}`}
                </span>
              ))}
            </span>
          </li>
        ))}
      </ul>
    </aside>
  );
}
