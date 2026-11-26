import type { Usage } from "@/lib/chat";

const USD = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 3,
});

/** An amount in US dollars, to the tenth of a cent. */
export const usd = (amount: number) => USD.format(amount);

const answers = (count: number) => (count === 1 ? "1 answer" : `${count} answers`);

/** The summed, estimated cost of this session's answers. An unknown cost is reported, never counted as zero. */
export function CostFooter({ usages }: { usages: Usage[] }) {
  if (usages.length === 0) return null;
  const known = usages.filter((usage) => usage.cost_usd !== null);
  const unknown = usages.length - known.length;
  const total = known.reduce((sum, usage) => sum + (usage.cost_usd ?? 0), 0);
  const asOf = known.at(-1)?.prices_as_of;
  return (
    <footer className="text-sm text-zinc-500 dark:text-zinc-400">
      {known.length > 0 && (
        <p>
          {`Session cost: ${usd(total)} for ${answers(known.length)}, estimated at list prices`}
          {asOf ? ` as of ${asOf}.` : "."}
        </p>
      )}
      {unknown > 0 && <p>The cost of {answers(unknown)} is unknown.</p>}
    </footer>
  );
}
