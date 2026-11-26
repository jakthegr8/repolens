import type { Answers } from "@/lib/api";

/** Says that answers need a key, when /health reports none or an answer came back in search mode. */
export function SearchModeBanner({ answers, searchMode }: { answers: Answers; searchMode: boolean }) {
  if (answers !== "no_key" && !searchMode) return null;
  return (
    <p
      role="note"
      className="rounded-md border border-sky-300 bg-sky-50 px-3 py-2 text-sm text-sky-900 dark:border-sky-800 dark:bg-sky-950 dark:text-sky-200"
    >
      Answers need an Anthropic API key. Without one, the results shown are search results, not answers.
    </p>
  );
}
