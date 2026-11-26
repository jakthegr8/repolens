/**
 * The RepoLens mark: a lens over code brackets, in the four logo colours (web-redesign, design decision 3). It is
 * decoration, so assistive technology skips it: the wordmark beside it names the app.
 */
export function Logo({ className = "size-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" aria-hidden="true" className={className}>
      <circle cx="13.5" cy="13.5" r="9.5" strokeWidth="3" className="fill-lens-50 stroke-lens-600 dark:fill-lens-950" />
      <path
        d="M10.6 10.2L7.7 13.5L10.6 16.8M16.4 10.2L19.3 13.5L16.4 16.8"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="stroke-lens-500"
      />
      <path d="M8.3 9.4A6.3 6.3 0 0 1 11.2 7.3" strokeWidth="2" strokeLinecap="round" className="stroke-sun-400" />
      <path d="M21.2 21.2L27.6 27.6" strokeWidth="3.6" strokeLinecap="round" className="stroke-ember-500" />
    </svg>
  );
}
