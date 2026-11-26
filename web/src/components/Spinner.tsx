/** A small spinning ring. It is decoration: text beside it says what is running. */
export function Spinner({ className = "" }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block size-3.5 shrink-0 rounded-full border-2 border-lens-700/25 border-t-lens-700 motion-safe:animate-spin dark:border-lens-400/25 dark:border-t-lens-400 ${className}`}
    />
  );
}
