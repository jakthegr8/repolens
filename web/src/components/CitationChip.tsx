"use client";

import { useState } from "react";

import type { Citation } from "@/lib/chat";
import { highlight, languageOf, type Highlighted } from "@/lib/highlight";

const CHIP = "mx-0.5 rounded-lg px-2 py-0.5 align-baseline font-mono text-xs transition-colors";
const CLOSED = `${CHIP} bg-lens-50 text-lens-800 hover:bg-lens-100 dark:bg-lens-950 dark:text-lens-300 dark:hover:bg-lens-900`;
const OPEN = `${CHIP} bg-lens-700 text-white dark:bg-lens-400 dark:text-sage-950`;

/**
 * A citation as a chip that names the path and lines. Opening it shows the cited lines, numbered, highlighted when
 * a grammar is bundled for the file's language and plain otherwise, with the permalink as text. Everything inside
 * is phrasing content, since the chip sits in a paragraph of the answer.
 */
export function CitationChip({ citation }: { citation: Citation }) {
  const [open, setOpen] = useState(false);
  const [highlighted, setHighlighted] = useState<Highlighted | null>(null);
  const [failed, setFailed] = useState(false);
  const { path, start_line, end_line, lines, permalink } = citation;
  const label = start_line === end_line ? `${path}:${start_line}` : `${path}:${start_line}-${end_line}`;
  const language = languageOf(path);

  function toggle() {
    setOpen(!open);
    if (!open && language && !highlighted) {
      setFailed(false);
      // A grammar or shiki itself failed to load: the lines stay plain, and the chip says so until it is reopened.
      highlight(lines, language).then(setHighlighted, () => setFailed(true));
    }
  }

  return (
    <span>
      <button type="button" aria-expanded={open} onClick={toggle} className={open ? OPEN : CLOSED}>
        {label}
      </button>
      {open && (
        <span
          role="group"
          aria-label={label}
          data-language={highlighted ? language : "text"}
          className="my-3 block overflow-hidden rounded-2xl bg-sage-950 font-mono text-xs leading-6 text-sage-100 shadow-lg"
        >
          <span className="flex flex-wrap items-center justify-between gap-2 border-b border-sage-800 px-4 py-2.5">
            <span className="break-all text-sage-100">{label}</span>
            <span className="inline-flex items-center gap-1.5 font-sans font-semibold text-emerald-300">
              <svg viewBox="0 0 14 14" fill="none" aria-hidden="true" className="size-3.5 stroke-current">
                <path d="M3 7.5L5.8 10L11 4" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Checked against the index
            </span>
          </span>
          <span className="block overflow-x-auto py-2">
            {lines.map((line, i) => (
              <span
                key={start_line + i}
                data-line={start_line + i}
                className="flex min-w-max shadow-[inset_3px_0_0_var(--color-sun-400)]"
              >
                <span className="w-12 shrink-0 select-none pr-3 text-right text-sage-400">{start_line + i}</span>
                <code className="whitespace-pre pr-4">
                  {highlighted?.tokens[i]
                    ? highlighted.tokens[i].map((token, j) => (
                        <span key={j} style={{ color: token.color }}>
                          {token.content}
                        </span>
                      ))
                    : line}
                </code>
              </span>
            ))}
          </span>
          {failed && (
            <span className="block px-4 pb-3 text-sage-300">Highlighting could not load, so the lines are plain text.</span>
          )}
          {permalink && (
            <span className="block break-all border-t border-sage-800 px-4 py-2.5 text-sage-300">{permalink}</span>
          )}
        </span>
      )}
    </span>
  );
}
