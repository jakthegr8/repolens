import Markdown, { type Components } from "react-markdown";

import type { Answer as AnswerData } from "@/lib/chat";

import { CitationChip } from "./CitationChip";

const STOPS: Partial<Record<AnswerData["stop_reason"], string>> = {
  tool_budget: "This run stopped at its tool budget.",
  time_budget: "This run stopped at its time budget.",
  token_budget: "This run stopped at its token budget.",
  max_tokens: "This run stopped at its output token limit.",
};

/**
 * A validated answer. Its Markdown renders with no raw HTML, images as their alt text, and links as plain text,
 * except `#cite-n` references to one of the answer's citations, which render as chips.
 */
export function Answer({ answer }: { answer: AnswerData }) {
  const citations = new Map(answer.citations.map((citation) => [citation.n, citation]));
  const components: Components = {
    a: ({ href, children }) => {
      const reference = /^#cite-(\d+)$/.exec(href ?? "");
      const citation = reference ? citations.get(Number(reference[1])) : undefined;
      return citation ? <CitationChip citation={citation} /> : <>{children}</>;
    },
    img: ({ alt }) => <>{alt}</>,
  };
  const dropped = answer.dropped.length;
  const notices = [
    STOPS[answer.stop_reason],
    dropped === 1 && "1 citation could not be verified and was removed.",
    dropped > 1 && `${dropped} citations could not be verified and were removed.`,
  ].filter((notice): notice is string => typeof notice === "string");

  return (
    <div className="flex flex-col gap-3">
      {notices.length > 0 && (
        <div
          role="note"
          className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200"
        >
          {notices.map((notice) => (
            <p key={notice}>{notice}</p>
          ))}
        </div>
      )}
      <div className="flex flex-col gap-3 leading-7 [&_code]:font-mono [&_ol]:list-decimal [&_ol]:pl-6 [&_pre]:overflow-x-auto [&_pre]:rounded-md [&_pre]:bg-zinc-100 [&_pre]:p-3 [&_pre]:text-sm dark:[&_pre]:bg-zinc-900 [&_ul]:list-disc [&_ul]:pl-6">
        <Markdown components={components}>{answer.text}</Markdown>
      </div>
    </div>
  );
}
