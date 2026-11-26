import type { Answers } from "@/lib/api";

/** Says that answers need a key, when /health reports none or an answer came back in search mode. */
export function SearchModeBanner({ answers, searchMode }: { answers: Answers; searchMode: boolean }) {
  if (answers !== "no_key" && !searchMode) return null;
  return (
    <p
      role="note"
      className="rounded-2xl border border-lens-100 bg-lens-50 px-4 py-3 text-sm text-lens-800 dark:border-lens-900 dark:bg-lens-950 dark:text-lens-300"
    >
      Answers need an Anthropic API key. Without one, the results shown are search results, not answers.
    </p>
  );
}
