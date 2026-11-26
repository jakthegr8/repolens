// @vitest-environment node
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import packageJson from "./package.json";
import config from "./vitest.config.mjs";

const web = fileURLToPath(new URL(".", import.meta.url));

type Floors = { statements: number; branches: number; functions: number; lines: number };

const configured = (config.test?.coverage as { thresholds: Floors }).thresholds;

/** The floors a README's sentence about `make web-test` gives, or null when it has no such sentence. */
function statedFloors(readme: string): Floors | null {
  // The README wraps its lines, so the sentence is read with its whitespace collapsed.
  const stated = /fails below (\d+)% of statements, (\d+)% of branches, (\d+)% of functions and (\d+)% of lines/.exec(
    readme.replace(/\s+/g, " "),
  );
  if (!stated) return null;
  const [statements, branches, functions, lines] = stated.slice(1).map(Number);
  return { statements, branches, functions, lines };
}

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

  it("states the same floors in the README", () => {
    // The floors stand in two places, so one raised without the other fails here.
    const readme = readFileSync(join(web, "..", "README.md"), "utf8");
    const sentence = "README.md must say: fails below N% of statements, N% of branches, N% of functions and N% of lines";
    expect(statedFloors(readme), sentence).toEqual(configured);
  });

  it("tells a README that states other floors, or none", () => {
    const sentence = (floors: Floors) =>
      `\`make web-test\` fails below ${floors.statements}% of statements, ${floors.branches}% of branches,\n` +
      `${floors.functions}% of functions and ${floors.lines}% of lines.`;
    // The sentence is found across a line break, and its numbers are read in order.
    expect(statedFloors(sentence(configured))).toEqual(configured);
    for (const metric of ["statements", "branches", "functions", "lines"] as const) {
      const other = { ...configured, [metric]: configured[metric] - 1 };
      expect(statedFloors(sentence(other)), metric).toEqual(other);
      expect(statedFloors(sentence(other)), metric).not.toEqual(configured);
    }
    expect(statedFloors("`make web-test` runs the web tests.")).toBeNull();
  });
});
