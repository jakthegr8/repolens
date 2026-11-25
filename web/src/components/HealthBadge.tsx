import type { ApiHealth } from "@/lib/api";

const LABEL: Record<ApiHealth, string> = {
  ok: "API ok",
  degraded: "API degraded: database unavailable",
  unavailable: "API unavailable",
};

const DOT: Record<ApiHealth, string> = {
  ok: "bg-emerald-500",
  degraded: "bg-amber-500",
  unavailable: "bg-rose-500",
};

export function HealthBadge({ status }: { status: ApiHealth }) {
  return (
    <p
      role="status"
      className="inline-flex w-fit items-center gap-2 rounded-full border border-zinc-200 px-3 py-1 text-sm text-zinc-700 dark:border-zinc-800 dark:text-zinc-300"
    >
      <span aria-hidden="true" className={`size-2 rounded-full ${DOT[status]}`} />
      {LABEL[status]}
    </p>
  );
}
