import { Suspense } from "react";

import { DemoVideo } from "@/components/DemoVideo";
import { HealthBadge } from "@/components/HealthBadge";
import { Logo } from "@/components/Logo";
import { Spinner } from "@/components/Spinner";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import { Workspace } from "@/components/Workspace";
import { getApiHealth, type Health } from "@/lib/api";

/** The API's status, and whether answers are on, once the health check settles. */
async function Status({ health }: { health: Promise<Health> }) {
  const { status, answers } = await health;
  return (
    <>
      <HealthBadge status={status} />
      {answers === "enabled" && (
        <span className="inline-flex items-center gap-2 rounded-full border border-sage-200 bg-white px-3 py-1 text-sm font-semibold text-sage-900 dark:border-sage-800 dark:bg-sage-900 dark:text-sage-100">
          <svg viewBox="0 0 14 14" fill="none" aria-hidden="true" className="size-3.5 stroke-lens-700 dark:stroke-lens-400">
            <path d="M2.5 3.5H11.5V9.5H6.5L4 11.5V9.5H2.5Z" strokeWidth="1.5" strokeLinejoin="round" />
          </svg>
          Claude answers on
        </span>
      )}
    </>
  );
}

/** The ingest panel and the chat, once the health check says whether answers are on. */
async function Ready({ health }: { health: Promise<Health> }) {
  const { answers } = await health;
  return <Workspace answers={answers} />;
}

export default function Home() {
  // Started once and awaited in both boundaries below, so the page asks /health one time. API_URL is read at request
  // time, so one image works wherever the API lives.
  const health = getApiHealth(process.env.API_URL ?? "http://localhost:8000");
  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-10 px-6 pb-16 pt-6">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sage-200 bg-white/85 py-2.5 pl-4 pr-3 shadow-sm backdrop-blur-md motion-safe:animate-rise dark:border-sage-800 dark:bg-sage-900/85">
        <div className="flex items-center gap-2.5">
          <Logo />
          <h1 className="text-xl font-bold tracking-tight">RepoLens</h1>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Suspense
            fallback={
              <p className="inline-flex items-center gap-2 text-sm text-sage-600 dark:text-sage-400">
                <Spinner />
                Checking the API…
              </p>
            }
          >
            <Status health={health} />
          </Suspense>
          <ThemeSwitch />
        </div>
      </header>
      <main className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_420px] lg:items-center">
        <section className="flex flex-col gap-5 motion-safe:animate-rise [animation-delay:60ms]">
          <p className="text-xs font-semibold uppercase tracking-[0.08em] text-sage-700 dark:text-sage-400">
            Code questions, cited answers
          </p>
          <p className="text-5xl font-semibold leading-[1.04] tracking-[-0.025em] text-balance sm:text-6xl">
            Ask a codebase. Every answer cites <span className="marker motion-safe:animate-mark">its lines</span>.
          </p>
          <p className="max-w-[58ch] text-lg leading-relaxed text-sage-600 dark:text-sage-400">
            RepoLens indexes one repository, from a public GitHub URL or a local folder, and answers questions about
            it. The server checks each citation against the indexed code and keeps only the ones that hold.
          </p>
          <DemoVideo />
        </section>
        <Suspense fallback={null}>
          <Ready health={health} />
        </Suspense>
      </main>
    </div>
  );
}
