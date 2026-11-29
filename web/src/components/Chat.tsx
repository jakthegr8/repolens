"use client";

import { useRouter } from "next/navigation";
import { useReducer, useState, type FormEvent } from "react";

import type { Answers } from "@/lib/api";
import { ask } from "@/lib/ask";
import { busy, chatReducer, type Step, type Turn } from "@/lib/chat";

import { AccountBanner } from "./AccountBanner";
import { Answer } from "./Answer";
import { CostFooter } from "./CostFooter";
import { SearchModeBanner } from "./SearchModeBanner";
import { Sources } from "./Sources";
import { Spinner } from "./Spinner";
import { WhyThisAnswer } from "./WhyThisAnswer";

function describe(step: Step): string {
  switch (step.kind) {
    case "rewrite":
      return `Rewrote the question as: ${step.question}`;
    case "rewrite_skipped":
      return `Kept the question as asked: ${step.reason}`;
    case "history_trimmed":
      return `Kept ${step.kept} earlier turns`;
    case "retrieve":
      return `Retrieved ${step.hits} passages`;
    case "tool":
      return `${step.name} ${JSON.stringify(step.input)}${step.ok ? "" : " (failed)"}`;
    case "retry":
      return `Retrying, attempt ${step.attempt}: ${step.reason}`;
    case "repair":
      return "Repairing the citations";
    case "final_pass":
      return `Answering from what was read: ${step.reason}`;
  }
}

const CARD = "rounded-[28px] border border-sage-200 bg-white p-6 shadow-sm sm:p-8 dark:border-sage-800 dark:bg-sage-900";

/** Three dots that rise in turn while a run works. Decoration: the running line says it in words. */
function Dots() {
  return (
    <span aria-hidden="true" className="inline-flex items-center gap-1">
      {[0, 150, 300].map((delay) => (
        <span
          key={delay}
          style={{ animationDelay: `${delay}ms` }}
          className="size-1.5 rounded-full bg-lens-700 motion-safe:animate-dot dark:bg-lens-400"
        />
      ))}
    </span>
  );
}

function TurnView({ turn }: { turn: Turn }) {
  const waiting = !turn.done && !turn.text && !turn.answer && !turn.error;
  return (
    <article className={`${CARD} flex flex-col gap-4 motion-safe:animate-rise`}>
      <div className="flex flex-col gap-2">
        <span className="text-xs font-semibold uppercase tracking-[0.08em] text-sage-600 dark:text-sage-400">
          Question
        </span>
        <p className="text-2xl font-semibold leading-tight tracking-tight">{turn.question}</p>
      </div>
      {turn.steps.length > 0 && (
        <ol aria-label="Steps" className="flex flex-col gap-2">
          {turn.steps.map((step, i) => (
            <li key={i} className="flex items-start gap-2.5">
              <span
                aria-hidden="true"
                className="mt-0.5 grid size-4 shrink-0 place-items-center rounded-full bg-lens-700 dark:bg-lens-400"
              >
                <svg viewBox="0 0 12 12" fill="none" className="size-2.5 stroke-white dark:stroke-sage-950">
                  <path d="M2.5 6.5L5 9L9.5 3.5" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <span className="min-w-0 break-all font-mono text-xs leading-5 text-sage-600 dark:text-sage-400">
                {describe(step)}
              </span>
            </li>
          ))}
        </ol>
      )}
      {!turn.done && (
        <p role="status" className="flex items-center gap-2 text-sm font-semibold text-lens-800 dark:text-lens-300">
          <Spinner />
          Working…
          <Dots />
        </p>
      )}
      {turn.answer && <Answer answer={turn.answer} />}
      {turn.text && (
        <p className="whitespace-pre-wrap text-lg leading-relaxed">
          {turn.text}
          {!turn.done && (
            <span
              data-cursor
              aria-hidden="true"
              className="ml-0.5 inline-block h-[1.1em] w-0.5 bg-lens-700 align-text-bottom motion-safe:animate-blink dark:bg-lens-400"
            />
          )}
        </p>
      )}
      {waiting && (
        <div aria-hidden="true" className="flex flex-col gap-2.5">
          {["w-11/12", "w-2/3"].map((width) => (
            <span key={width} data-placeholder className={`block h-3 rounded-full ${width} skeleton motion-safe:animate-shimmer`} />
          ))}
        </div>
      )}
      {!turn.done && !turn.answer && (
        <p className="text-sm text-sage-600 dark:text-sage-400">Citations are checked when the answer finishes.</p>
      )}
      {turn.answerId !== null && <WhyThisAnswer answerId={turn.answerId} />}
      {turn.error && (
        <p role="alert" className="text-sm font-semibold text-rose-700 dark:text-rose-300">
          {turn.error.message}
        </p>
      )}
    </article>
  );
}

/**
 * Questions and their streamed answers, for this page's session and one index. `index` names the index the ingest
 * panel shows, once its first report is in. When it changes, the conversation starts over. While no answer runs,
 * suggested questions show as buttons that ask them: the index's `suggestions` before the first question, then the
 * latest answer's own, or the index's that no turn has asked when it has none.
 */
export function Chat({
  answers,
  index,
  suggestions = [],
}: {
  answers: Answers;
  index?: string | null;
  suggestions?: string[];
}) {
  const router = useRouter();
  const [state, dispatch] = useReducer(chatReducer, { turns: [] });
  const [question, setQuestion] = useState("");
  const [served, setServed] = useState(index);
  if (index !== served) {
    setServed(index);
    // The turns so far, and the history they would send, are about code that is no longer served. The first
    // report is not a change: a question asked before it was already about that index.
    if (served !== undefined) dispatch({ type: "restart" });
  }
  const running = busy(state);

  async function send(text: string) {
    if (!text || running) return;
    await ask(text, state, dispatch);
    // The server renders the header again, so it shows this month's spend with this answer in it.
    router.refresh();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    // Only a typed question empties the box: a clicked suggestion leaves the reader's draft alone.
    if (text && !running) setQuestion("");
    await send(text);
  }

  const answered = state.turns.flatMap((turn) => (turn.answer ? [turn.answer] : []));
  const cited = answered.some((answer) => answer.citations.length > 0);
  const asked = new Set(state.turns.map((turn) => turn.question));
  const unasked = (questions: string[]) => questions.filter((question) => !asked.has(question));
  const latest = unasked(state.turns.at(-1)?.suggestions ?? []);
  const offered = latest.length > 0 ? latest : unasked(suggestions);

  return (
    <section aria-labelledby="chat-heading" className="flex flex-col gap-5 lg:col-span-2">
      <h2
        id="chat-heading"
        className="text-xs font-semibold uppercase tracking-[0.08em] text-sage-600 dark:text-sage-400"
      >
        Questions
      </h2>
      <SearchModeBanner answers={answers} searchMode={state.turns.some((turn) => turn.answer?.mode === "search")} />
      {/* The latest finished answer, so the banner stays up while the next question runs. */}
      <AccountBanner code={state.turns.filter((turn) => turn.done).at(-1)?.error?.code} />
      <div className={`grid items-start gap-6 ${cited ? "lg:grid-cols-[minmax(0,1fr)_300px]" : ""}`}>
        <div className="flex min-w-0 flex-col gap-5">
          {state.turns.map((turn, i) => (
            <TurnView key={i} turn={turn} />
          ))}
          <form
            onSubmit={submit}
            className="flex flex-col gap-3 rounded-3xl border border-sage-200 bg-white p-4 shadow-sm dark:border-sage-800 dark:bg-sage-900"
          >
            <label htmlFor="question" className="text-sm font-semibold text-sage-600 dark:text-sage-400">
              Question
            </label>
            <textarea
              id="question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              required
              maxLength={2000}
              rows={3}
              placeholder="Ask about this repository"
              className="resize-y rounded-[14px] border border-sage-500 bg-sage-50 px-4 py-3 text-base text-sage-900 placeholder:text-sage-600 dark:bg-sage-950 dark:text-sage-100 dark:placeholder:text-sage-400"
            />
            {!running && offered.length > 0 && (
              <div role="group" aria-label="Suggested questions" className="flex flex-wrap gap-2">
                {offered.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => void send(suggestion)}
                    className="cursor-pointer rounded-full bg-lens-50 px-3.5 py-1.5 text-left text-sm font-semibold text-lens-800 transition hover:bg-lens-100 dark:bg-lens-950 dark:text-lens-300 dark:hover:bg-lens-900"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            )}
            {running ? (
              <button
                type="submit"
                disabled
                className="inline-flex h-11 w-fit items-center gap-2.5 self-end rounded-full bg-lens-50 px-5 text-sm font-semibold text-lens-800 dark:bg-lens-950 dark:text-lens-300"
              >
                <Spinner />
                Answering
              </button>
            ) : (
              <button
                type="submit"
                className="inline-flex h-11 w-fit items-center gap-3 self-end rounded-full bg-lens-700 pl-5 pr-1.5 text-sm font-semibold text-white transition hover:-translate-y-px hover:bg-lens-800 hover:shadow-lg dark:bg-lens-400 dark:text-sage-950 dark:hover:bg-lens-300"
              >
                Ask
                <span aria-hidden="true" className="grid size-8 place-items-center rounded-full bg-white text-lens-700 dark:bg-sage-950 dark:text-lens-400">
                  <svg viewBox="0 0 16 16" fill="none" className="size-4 stroke-current">
                    <path d="M3 8H13M9 4L13 8L9 12" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
              </button>
            )}
          </form>
          <CostFooter usages={state.turns.flatMap((turn) => (turn.usage ? [turn.usage] : []))} />
        </div>
        <Sources answers={answered} />
      </div>
    </section>
  );
}
