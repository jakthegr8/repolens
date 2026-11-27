import { afterEach, describe, expect, it, vi } from "vitest";

import nextConfig from "../../next.config";
import { contentSecurityPolicy } from "./security";

// The policy exactly as design.md (decision 17) lists it.
const POLICY =
  "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; " +
  "img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'none'; frame-ancestors 'none'; " +
  "object-src 'none'; base-uri 'self'; form-action 'self'";

afterEach(() => {
  vi.unstubAllEnvs();
});

describe("contentSecurityPolicy", () => {
  it("builds the policy", async () => {
    const policy = contentSecurityPolicy(false);
    expect(policy).toBe(POLICY);
    for (const directive of [
      "img-src 'self' data:",
      "connect-src 'self'",
      "frame-src 'none'",
      "frame-ancestors 'none'",
      "object-src 'none'",
      "script-src 'self' 'unsafe-inline'",
    ]) {
      expect(policy.split("; ")).toContain(directive);
    }

    // The production build sends it on every path.
    vi.stubEnv("NODE_ENV", "production");
    expect(await nextConfig.headers?.()).toEqual([
      { source: "/:path*", headers: [{ key: "Content-Security-Policy", value: POLICY }] },
    ]);
  });

  it("allows eval only on the development server", async () => {
    expect(contentSecurityPolicy(true)).toBe(
      POLICY.replace("script-src 'self' 'unsafe-inline'", "script-src 'self' 'unsafe-inline' 'unsafe-eval'"),
    );
    vi.stubEnv("NODE_ENV", "development");
    const [rule] = (await nextConfig.headers?.()) ?? [];
    expect(rule.headers[0].value).toContain("'unsafe-eval'");
  });

  it("keeps media to the app's own origin", () => {
    // With no media-src, a <video> falls back to default-src 'self': the demo video loads, and a video from
    // another host would not.
    for (const development of [false, true]) {
      const directives = contentSecurityPolicy(development).split("; ");
      expect(directives.filter((directive) => directive.startsWith("media-src"))).toEqual([]);
      expect(directives).toContain("default-src 'self'");
    }
  });
});
