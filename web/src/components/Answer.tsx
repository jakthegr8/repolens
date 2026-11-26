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

  // A not-found answer sits on a warm tint, so it reads apart from a cited one.
  const body =
    answer.outcome === "not_found"
      ? "rounded-2xl bg-amber-50 px-5 py-4 text-amber-900 dark:bg-amber-950 dark:text-amber-200"
      : "";

  return (
    <div data-outcome={answer.outcome} className="flex flex-col gap-3">
      {notices.length > 0 && (
        <div
          role="note"
          className="rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200"
        >
          {notices.map((notice) => (
            <p key={notice}>{notice}</p>
          ))}
        </div>
      )}
      <div
        className={`flex flex-col gap-3 text-lg leading-relaxed [&_code]:font-mono [&_code]:text-base [&_ol]:list-decimal [&_ol]:space-y-2 [&_ol]:pl-6 [&_pre]:overflow-x-auto [&_pre]:rounded-2xl [&_pre]:bg-sage-100 [&_pre]:p-4 [&_pre]:text-sm dark:[&_pre]:bg-sage-850 [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-6 ${body}`}
      >
        <Markdown components={components}>{answer.text}</Markdown>
      </div>
    </div>
  );
}
