"use client";

import { useState } from "react";

import type { Citation } from "@/lib/chat";
import { highlight, languageOf, type Highlighted } from "@/lib/highlight";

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
      <button
        type="button"
        aria-expanded={open}
        onClick={toggle}
        className="mx-0.5 rounded border border-zinc-300 bg-zinc-100 px-1.5 py-0.5 font-mono text-xs text-zinc-700 hover:bg-zinc-200 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-700"
      >
        {label}
      </button>
      {open && (
        <span
          role="group"
          aria-label={label}
          data-language={highlighted ? language : "text"}
          className="my-2 block overflow-x-auto rounded-md border border-zinc-800 bg-zinc-900 py-2 font-mono text-xs leading-5 text-zinc-100"
        >
          {lines.map((line, i) => (
            <span key={start_line + i} data-line={start_line + i} className="flex">
              <span className="w-12 shrink-0 select-none pr-3 text-right text-zinc-400">{start_line + i}</span>
              <code className="whitespace-pre pr-3">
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
          {failed && (
            <span className="mt-2 block px-3 text-zinc-300">Highlighting could not load, so the lines are plain text.</span>
          )}
          {permalink && <span className="mt-2 block break-all px-3 text-zinc-300">{permalink}</span>}
        </span>
      )}
    </span>
  );
}
