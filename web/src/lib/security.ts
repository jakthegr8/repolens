/**
 * The Content-Security-Policy every page sends (design.md, decision 17). Answers render with no raw HTML, so the
 * policy's job is to stop an answer from loading anything remote. Inline scripts are allowed because Next.js
 * hydrates with them, and the layout's theme script is one too. Inline styles are allowed because shiki colours
 * with them, and eval only on the development server, where React's debugging needs it.
 */
export function contentSecurityPolicy(dev: boolean): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "frame-src 'none'",
    "frame-ancestors 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
}
