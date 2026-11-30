import type { Metadata } from "next";
import "@fontsource-variable/instrument-sans";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";

import { themeScript } from "@/lib/theme";

export const metadata: Metadata = {
  title: "RepoLens",
  description: "Ask questions about a codebase and get answers that cite their sources.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The script sets data-theme on this element before React hydrates, so its attributes may differ from the render.
    <html lang="en" className="sm:scroll-pt-24" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="bg-sage-50 font-sans text-sage-900 antialiased dark:bg-sage-950 dark:text-sage-100">{children}</body>
    </html>
  );
}
