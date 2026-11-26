// @vitest-environment node
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import packageJson from "./package.json";
import config from "./vitest.config.mjs";

const web = fileURLToPath(new URL(".", import.meta.url));

describe("the coverage gate", () => {
  it("measures every source file against four floors", () => {
    const coverage = config.test?.coverage;
    expect(coverage).toMatchObject({
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/**/*.test.{ts,tsx}", "src/lib/events.fixture.ts"],
    });
    const floors = (coverage as { thresholds: Record<string, unknown> }).thresholds;
    expect(Object.keys(floors).sort()).toEqual(["branches", "functions", "lines", "statements"]);
    for (const [metric, floor] of Object.entries(floors)) {
      expect(floor, metric).toBeTypeOf("number");
      expect(floor, metric).toBeGreaterThan(0);
      expect(floor, metric).toBeLessThanOrEqual(100);
    }
    // Without the flag, `make web-test` would measure nothing and check no floor.
    expect(packageJson.scripts.test).toBe("vitest run --coverage");
  });

  it("fails a run that covers too little", () => {
    // One test file alone leaves most of src/ unrun, so the floors must fail it. This holds only while the file
    // named below stays one that covers little. Its report goes to a folder of its own, away from the one the
    // run around this test is writing.
    const reports = mkdtempSync(join(tmpdir(), "repolens-coverage-"));
    try {
      const run = spawnSync(
        process.execPath,
        [
          join(web, "node_modules/vitest/vitest.mjs"),
          "run",
          "src/lib/security.test.ts",
          "--coverage",
          `--coverage.reportsDirectory=${reports}`,
        ],
        { cwd: web, encoding: "utf8" },
      );
      const output = run.stdout + run.stderr;
      expect(output).toMatch(/Coverage for (statements|branches|functions|lines) \([\d.]+%\) does not meet global threshold/);
      expect(run.status).toBe(1);
    } finally {
      rmSync(reports, { recursive: true, force: true });
    }
  }, 60_000);
});
