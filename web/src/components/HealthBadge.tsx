import type { ApiHealth } from "@/lib/api";

const LABEL: Record<ApiHealth, string> = {
  ok: "API ok",
  degraded: "API degraded: database unavailable",
  unavailable: "API unavailable",
};

const TONE: Record<ApiHealth, string> = {
  ok: "bg-emerald-50 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  degraded: "bg-amber-50 text-amber-900 dark:bg-amber-950 dark:text-amber-200",
  unavailable: "bg-rose-50 text-rose-800 dark:bg-rose-950 dark:text-rose-200",
};

// The ok dot pulses, behind motion-safe:, so a reader who asks for reduced motion sees it still.
const DOT: Record<ApiHealth, string> = {
  ok: "bg-emerald-600 motion-safe:animate-pulse-ring dark:bg-emerald-400",
  degraded: "bg-amber-500",
  unavailable: "bg-rose-500",
};

export function HealthBadge({ status }: { status: ApiHealth }) {
  return (
    <p
      role="status"
      className={`inline-flex w-fit items-center gap-2 rounded-full px-3 py-1 text-sm font-semibold ${TONE[status]}`}
    >
      <span aria-hidden="true" className={`size-2 rounded-full ${DOT[status]}`} />
      {LABEL[status]}
    </p>
  );
}
