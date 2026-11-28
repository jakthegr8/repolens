"use client";

import { useState } from "react";

import type { Answers } from "@/lib/api";

import { Chat } from "./Chat";
import { IngestPanel } from "./IngestPanel";

/** The ingest panel and the chat. The index the panel shows goes on to the chat, whose conversation belongs to it. */
export function Workspace({ answers }: { answers: Answers }) {
  // Undefined until the panel's first report.
  const [index, setIndex] = useState<string | null>();
  const [suggestions, setSuggestions] = useState<string[]>([]);
  return (
    <>
      <IngestPanel onIndex={setIndex} onSuggestions={setSuggestions} />
      <Chat answers={answers} index={index} suggestions={suggestions} />
    </>
  );
}
