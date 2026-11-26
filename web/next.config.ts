import type { NextConfig } from "next";

import { contentSecurityPolicy } from "./src/lib/security";

const nextConfig: NextConfig = {
  // A self-contained server in .next/standalone, so the image ships no node_modules.
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  // gzip would hold back the answer stream until its buffer fills. The app is served locally.
  compress: false,
  async headers() {
    const policy = contentSecurityPolicy(process.env.NODE_ENV === "development");
    return [{ source: "/:path*", headers: [{ key: "Content-Security-Policy", value: policy }] }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
