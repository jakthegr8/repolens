"use client";

import { useSyncExternalStore, type ReactNode } from "react";

import { THEME_KEY, type Theme } from "@/lib/theme";

const SYSTEM_DARK = "(prefers-color-scheme: dark)";

/** Tells React when the theme in use may have changed: the choice on <html>, or the system's setting. */
function subscribe(changed: () => void) {
  const chosen = new MutationObserver(changed);
  chosen.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  const system = window.matchMedia(SYSTEM_DARK);
  system.addEventListener("change", changed);
  return () => {
    chosen.disconnect();
    system.removeEventListener("change", changed);
  };
}

/** The theme the page shows: the reader's choice, or else the system's setting. */
function inUse(): Theme {
  const chosen = document.documentElement.dataset.theme;
  if (chosen === "light" || chosen === "dark") return chosen;
  return window.matchMedia(SYSTEM_DARK).matches ? "dark" : "light";
}

function choose(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(THEME_KEY, theme);
  } catch {
    // Storage can refuse access. The choice then holds until the page loads again.
  }
}

// The option in use is filled. The theme itself fills it, through dark:, so it is right before React runs.
const OPTIONS: Array<{ theme: Theme; label: string; tone: string; icon: ReactNode }> = [
  {
    theme: "light",
    label: "Light",
    tone: "bg-sage-900 text-white dark:bg-transparent dark:text-sage-400",
    icon: (
      <>
        <circle cx="7" cy="7" r="2.6" />
        <path d="M7 1V2.4M7 11.6V13M1 7H2.4M11.6 7H13M2.76 2.76L3.75 3.75M10.25 10.25L11.24 11.24M2.76 11.24L3.75 10.25M10.25 3.75L11.24 2.76" />
      </>
    ),
  },
  {
    theme: "dark",
    label: "Dark",
    tone: "text-sage-600 dark:bg-sage-100 dark:text-sage-950",
    icon: <path d="M12.25 7.46A5.25 5.25 0 1 1 6.54 1.75A4.08 4.08 0 0 0 12.25 7.46Z" />,
  },
];

/** The reader's choice of the light or the dark theme (theme-switch, design decision 4). */
export function ThemeSwitch() {
  // Null on the server, which sees neither the reader's storage nor the system's setting.
  const theme = useSyncExternalStore<Theme | null>(subscribe, inUse, () => null);
  return (
    <div
      role="group"
      aria-label="Theme"
      className="inline-flex rounded-full border border-sage-200 bg-sage-50 p-0.5 dark:border-sage-800 dark:bg-sage-950"
    >
      {OPTIONS.map((option) => (
        <button
          key={option.theme}
          type="button"
          aria-pressed={theme === null ? undefined : theme === option.theme}
          onClick={() => choose(option.theme)}
          className={`inline-flex cursor-pointer items-center gap-1.5 rounded-full px-2.5 py-0.5 text-sm font-semibold ${option.tone}`}
        >
          <svg
            viewBox="0 0 14 14"
            fill="none"
            aria-hidden="true"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="size-3.5 stroke-current"
          >
            {option.icon}
          </svg>
          {option.label}
        </button>
      ))}
    </div>
  );
}
