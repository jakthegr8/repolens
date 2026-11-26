"use client";

import { useReducer, useState, type FormEvent } from "react";

import type { Answers } from "@/lib/api";
import { ask } from "@/lib/ask";
import { busy, chatReducer, type Step, type Turn } from "@/lib/chat";

import { Answer } from "./Answer";
import { CostFooter } from "./CostFooter";
import { SearchModeBanner } from "./SearchModeBanner";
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

function TurnView({ turn }: { turn: Turn }) {
  return (
    <article className="flex flex-col gap-3 border-t border-zinc-200 pt-4 dark:border-zinc-800">
      <p className="font-medium">{turn.question}</p>
      {turn.steps.length > 0 && (
        <ul className="flex flex-col gap-1 font-mono text-xs text-zinc-500 dark:text-zinc-400">
          {turn.steps.map((step, i) => (
            <li key={i} className="break-all">
              {describe(step)}
            </li>
          ))}
        </ul>
      )}
      {turn.answer && <Answer answer={turn.answer} />}
      {turn.text && <p className="whitespace-pre-wrap text-zinc-600 dark:text-zinc-400">{turn.text}</p>}
      {turn.answerId !== null && <WhyThisAnswer answerId={turn.answerId} />}
      {turn.error && (
        <p role="alert" className="text-sm text-rose-600 dark:text-rose-400">
          {turn.error.message}
        </p>
      )}
      {!turn.done && (
        <p role="status" className="text-sm text-zinc-500 dark:text-zinc-400">
          Working…
        </p>
      )}
    </article>
  );
}

/** Questions and their streamed answers, for this page's session. */
export function Chat({ answers }: { answers: Answers }) {
  const [state, dispatch] = useReducer(chatReducer, { turns: [] });
  const [question, setQuestion] = useState("");
  const running = busy(state);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (!text || running) return;
    setQuestion("");
    await ask(text, state, dispatch);
  }

  return (
    <section aria-labelledby="chat-heading" className="flex flex-col gap-4">
      <h2 id="chat-heading" className="text-lg font-semibold">
        Questions
      </h2>
      <SearchModeBanner answers={answers} searchMode={state.turns.some((turn) => turn.answer?.mode === "search")} />
      {state.turns.map((turn, i) => (
        <TurnView key={i} turn={turn} />
      ))}
      <form onSubmit={submit} className="flex flex-col gap-2">
        <label htmlFor="question" className="text-sm">
          Question
        </label>
        <textarea
          id="question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          required
          maxLength={2000}
          rows={3}
          placeholder="How are passwords hashed?"
          className="rounded-md border border-zinc-300 bg-transparent px-3 py-2 text-base placeholder:text-zinc-500 dark:border-zinc-700 dark:placeholder:text-zinc-400"
        />
        <button
          type="submit"
          disabled={running}
          className="w-fit rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
        >
          Ask
        </button>
      </form>
      <CostFooter usages={state.turns.flatMap((turn) => (turn.usage ? [turn.usage] : []))} />
    </section>
  );
}
