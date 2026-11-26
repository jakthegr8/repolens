import { Suspense } from "react";

import { Chat } from "@/components/Chat";
import { HealthBadge } from "@/components/HealthBadge";
import { IngestPanel } from "@/components/IngestPanel";
import { getApiHealth } from "@/lib/api";

async function Workspace() {
  // API_URL is read at request time, so one image works wherever the API lives.
  const health = await getApiHealth(process.env.API_URL ?? "http://localhost:8000");
  return (
    <>
      <HealthBadge status={health.status} />
      <IngestPanel />
      <Chat answers={health.answers} />
    </>
  );
}

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-8 px-6 py-12">
      <header className="flex flex-col gap-3">
        <h1 className="text-4xl font-semibold tracking-tight">RepoLens</h1>
        <p className="text-lg text-zinc-600 dark:text-zinc-400">
          Ask questions about a codebase and get answers that cite the files and lines they come from.
        </p>
      </header>
      <Suspense fallback={<p className="text-sm text-zinc-500 dark:text-zinc-400">Checking the API…</p>}>
        <Workspace />
      </Suspense>
    </main>
  );
}
