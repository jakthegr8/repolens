// The author's own site carries his profile and contact details, so this page holds no mail address (design
// decision 1 of author-footer).
const AUTHOR = "Arun Kumar Jayakodi";
const SITE = "https://akj.is-a.dev";
const REPOSITORY = "https://github.com/jakthegr8/repolens";

const LINKS = [
  { href: `${SITE}/#contact`, label: "Contact" },
  { href: "https://github.com/jakthegr8", label: "GitHub" },
  { href: REPOSITORY, label: "Source" },
  { href: `${REPOSITORY}/blob/main/LICENSE`, label: "MIT licence" },
];

// Hover underlines only: the text keeps the footer's colours, whose contrast the theme's test already checks.
const LINK = "underline-offset-2 hover:underline";

/** Who built RepoLens, how to reach him, and the rights. Each link opens in a new tab, so the demo stays open. */
export function SiteFooter() {
  return (
    <footer className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t border-sage-200 pt-6 text-sm text-sage-600 dark:border-sage-800 dark:text-sage-400">
      <p>
        Built by{" "}
        <a href={SITE} target="_blank" rel="noopener noreferrer" className={`font-semibold ${LINK}`}>
          {AUTHOR}
        </a>
      </p>
      <nav aria-label="About RepoLens" className="flex flex-wrap items-center gap-x-4 gap-y-1">
        {LINKS.map(({ href, label }) => (
          <a key={href} href={href} target="_blank" rel="noopener noreferrer" className={LINK}>
            {label}
          </a>
        ))}
      </nav>
      <p>{`© 2026 ${AUTHOR}`}</p>
    </footer>
  );
}
