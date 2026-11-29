/** What each account failure means for a reader, by the error code the answer ended with (spend-alerts). */
const PAUSED: Record<string, string> = {
  spend_limit:
    "Answers are paused: the Anthropic account behind RepoLens has reached its monthly spend limit. They resume when its owner raises the limit or it resets.",
  billing:
    "Answers are paused: the Anthropic account behind RepoLens has a billing problem, such as no credit left. They resume when its owner fixes it in the Anthropic console.",
};

/** Says that answers are paused, and why, while the latest answer ended with an account failure. */
export function AccountBanner({ code }: { code: string | undefined }) {
  const message = code === undefined ? undefined : PAUSED[code];
  if (message === undefined) return null;
  return (
    <p
      role="status"
      className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-800 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-200"
    >
      {message}
    </p>
  );
}
