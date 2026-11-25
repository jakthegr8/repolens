import { Suspense } from "react";

import { HealthBadge } from "@/components/HealthBadge";
import { getApiHealth } from "@/lib/api";

async function ApiStatus() {
  // API_URL is read at request time, so one image works wherever the API lives.
  const status = await getApiHealth(process.env.API_URL ?? "http://localhost:8000");
  return <HealthBadge status={status} />;
}

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center gap-6 px-6">
      <h1 className="text-4xl font-semibold tracking-tight">RepoLens</h1>
      <p className="text-lg text-zinc-600 dark:text-zinc-400">
        Ask questions about a codebase and get answers that cite the files and lines they come from.
      </p>
      <Suspense fallback={<p className="text-sm text-zinc-500">Checking the API…</p>}>
        <ApiStatus />
      </Suspense>
    </main>
  );
}
