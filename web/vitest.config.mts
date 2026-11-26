import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: {
    environment: "jsdom",
    setupFiles: ["./vitest.setup.ts"],
    // Measured whenever the tests run with --coverage, as `npm test` does.
    coverage: {
      provider: "v8",
      // Every source file counts, whether or not a test loads it.
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/*.test.{ts,tsx}", "src/lib/events.fixture.ts"],
      reporter: ["text"],
      // Floors, as parameters: what the suite covered on 2026-11-27 (99.36, 95.71, 100 and 100), rounded down
      // to a whole percentage, less two. Raise one freely. Lowering one needs a reason in the pull request.
      // The README's Development section states the same four, and vitest.config.test.ts fails if they differ.
      thresholds: { statements: 97, branches: 93, functions: 98, lines: 98 },
    },
  },
});
