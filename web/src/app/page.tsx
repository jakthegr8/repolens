import { Suspense } from "react";

import { DemoVideo } from "@/components/DemoVideo";
import { HealthBadge } from "@/components/HealthBadge";
import { Logo } from "@/components/Logo";
import { SiteFooter } from "@/components/SiteFooter";
import { Spinner } from "@/components/Spinner";
import { ThemeSwitch } from "@/components/ThemeSwitch";
import { Workspace } from "@/components/Workspace";
import { getApiHealth, getSpend, type Health, type Spend } from "@/lib/api";

/** Dollars to the cent, and a whole number without cents: "$0.42", "$20". */
const dollars = (amount: number) =>
  amount.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: Number.isInteger(amount) ? 0 : 2,
    maximumFractionDigits: 2,
  });

const NEAR_LIMIT_PERCENT = 80; // design parameter: the share of the limit at which the header warns (spend-alerts)

const SPEND_LOOKS = {
  ok: "border-sage-200 bg-white text-sage-900 dark:border-sage-800 dark:bg-sage-900 dark:text-sage-100",
  near: "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-900 dark:bg-amber-950 dark:text-amber-200",
  over: "border-rose-200 bg-rose-50 text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200",
};

/** This month's spend, and against the limit when one is set, said in words as well as colour near and past it. */
function MonthSpend({ month }: { month: Spend }) {
  const { month_usd: spent, limit_usd: limit } = month;
  // Compared in whole cents, so floating point cannot move a spend across a line: 2.4 is 80% of 3. A limit of 0
  // is reached at any spend.
  const cents = (amount: number) => Math.round(amount * 100);
  const state =
    limit === null
      ? "ok"
      : cents(spent) >= cents(limit)
        ? "over"
        : cents(spent) * 100 >= cents(limit) * NEAR_LIMIT_PERCENT
          ? "near"
          : "ok";
  const note = { ok: "", near: " · near the limit", over: " · limit reached" }[state];
  return (
    <span
      title="Estimated at list prices from RepoLens's own record of answers. Anthropic's console has the billed amount."
      className={`inline-flex items-center rounded-full border px-3 py-1 text-sm font-semibold ${SPEND_LOOKS[state]}`}
    >
      {limit === null
        ? `${dollars(spent)} this month`
        : `${dollars(spent)} of ${dollars(limit)} this month${note}`}
    </span>
  );
}

/** The API's status, whether answers are on, and this month's spend when they are, once the checks settle. */
async function Status({ health, spend }: { health: Promise<Health>; spend: Promise<Spend | null> }) {
  const { status, answers } = await health;
  const month = await spend;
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
      {answers === "enabled" && month && <MonthSpend month={month} />}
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
  const api = process.env.API_URL ?? "http://localhost:8000";
  const health = getApiHealth(api);
  // Asked only when answers are on: without a key, nothing is spent.
  const spend = health.then(({ answers }) => (answers === "enabled" ? getSpend(api) : null));
  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-10 px-6 pb-16 pt-6">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-sage-200 bg-white/85 py-2.5 pl-4 pr-3 shadow-sm backdrop-blur-md motion-safe:animate-rise sm:sticky sm:top-3 sm:z-30 dark:border-sage-800 dark:bg-sage-900/85">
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
            <Status health={health} spend={spend} />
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
      <SiteFooter />
    </div>
  );
}
