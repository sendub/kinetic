// verify-full.mjs: the full run's stages, with a fake command runner and
// a fake file check (no build, browser or pytest).
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { passed, planStages, runStages, summaryLines } from "./verify-full.mjs";

const player = "/repo/player";
const root = "/repo";
const extractDemo = join(root, ".tmp", "extract-demo");

/**
 * Run the stages for `args` with each step's exit status from `status`
 * (by the step's display text; default 0) and `.tmp/extract-demo`
 * present or not. Returns the steps run, in order, and the results.
 */
async function fakeRun(args, { status = {}, extracted = true } = {}) {
  const ran = [];
  let clock = 0;
  const results = await runStages(planStages(args, { player, root }), {
    run: async (step) => {
      ran.push(step);
      clock += 1000;
      const found = Object.entries(status).find(([text]) =>
        step.display.includes(text),
      );
      return found === undefined ? 0 : found[1];
    },
    exists: (path) => (path === extractDemo ? extracted : true),
    now: () => clock,
    say: () => {},
  });
  return { ran, results, shown: ran.map((s) => s.display) };
}

describe("planStages", () => {
  it("builds, then runs both engines' scenarios, pytest and package-proof", async () => {
    const { shown, ran, results } = await fakeRun([]);
    expect(shown).toEqual([
      "node scripts/build.mjs",
      "node scripts/scenarios/run.mjs --engine=all",
      "(from the repo root) .venv/bin/python tools/run_pytest.py",
      "node scripts/package-proof.mjs",
    ]);
    expect(ran[0].args).toEqual([join(player, "scripts/build.mjs")]);
    // From the repo root (its test paths are relative to it), with the
    // caller's TMPDIR (pytest's tmp_path stays out of the checkout).
    expect(ran[2]).toMatchObject({
      command: join(root, ".venv/bin/python"),
      args: [join(root, "tools/run_pytest.py")],
      cwd: root,
      ownTmp: true,
    });
    expect(ran.filter((s) => s.ownTmp)).toHaveLength(1);
    expect(results.map((r) => [r.name, r.status, r.secs])).toEqual([
      ["build", "PASS", 1],
      ["scenarios", "PASS", 1],
      ["pytest", "PASS", 1],
      ["package-proof", "PASS", 1],
    ]);
  });

  it("passes filters and runner options to the scenario stage only", async () => {
    const { ran } = await fakeRun(["smoke", "--jobs=2", "branches"]);
    expect(ran[1].args).toEqual([
      join(player, "scripts/scenarios/run.mjs"),
      "--engine=all",
      "smoke",
      "--jobs=2",
      "branches",
    ]);
    for (const step of [ran[0], ran[2], ran[3]]) {
      expect(step.args.join(" ")).not.toMatch(/smoke|branches|jobs/);
    }
  });

  it("leaves out the stages a --skip- names", async () => {
    const { shown, results } = await fakeRun([
      "--skip-pytest",
      "--skip-package-proof",
      "smoke",
    ]);
    expect(shown).toEqual([
      "node scripts/build.mjs",
      "node scripts/scenarios/run.mjs --engine=all smoke",
    ]);
    expect(results.map((r) => r.status)).toEqual([
      "PASS",
      "PASS",
      "skipped",
      "skipped",
    ]);
    expect(passed(results)).toBe(true);
  });

  it("refuses a --skip- naming no stage", () => {
    expect(() => planStages(["--skip-build"])).toThrow(/--skip-build/);
  });
});

describe("runStages", () => {
  it("makes .tmp/extract-demo before package-proof when it is missing", async () => {
    const { ran } = await fakeRun([], { extracted: false });
    expect(ran.slice(3).map((s) => [s.command, s.args, s.cwd])).toEqual([
      [
        join(root, ".venv/bin/kinetic"),
        ["extract", "fixtures/renpy_demo", ".tmp/extract-demo"],
        root,
      ],
      [process.execPath, [join(player, "scripts/package-proof.mjs")], player],
    ]);
  });

  it("fails package-proof without running it when the extract fails", async () => {
    const { shown, results } = await fakeRun([], {
      extracted: false,
      status: { "kinetic extract": 1 },
    });
    expect(shown.at(-1)).toMatch(/kinetic extract/);
    expect(results.at(-1)).toEqual({
      name: "package-proof",
      status: "FAIL",
      secs: 1,
    });
  });

  it("runs every stage after a failed one, and the run fails", async () => {
    const { shown, results } = await fakeRun([], {
      status: { "run.mjs": 1, run_pytest: 3 },
    });
    expect(shown).toHaveLength(4);
    expect(results.map((r) => r.status)).toEqual([
      "PASS",
      "FAIL",
      "FAIL",
      "PASS",
    ]);
    expect(passed(results)).toBe(false);
  });

  it("counts a stage ended by a signal as failed", async () => {
    const { results } = await fakeRun([], {
      status: { "package-proof": null },
    });
    expect(results.at(-1).status).toBe("FAIL");
  });

  it("runs nothing more after a failed build", async () => {
    const { shown, results } = await fakeRun([], {
      status: { "build.mjs": 1 },
    });
    expect(shown).toEqual(["node scripts/build.mjs"]);
    expect(results.map((r) => r.status)).toEqual([
      "FAIL",
      "not run",
      "not run",
      "not run",
    ]);
  });

  it("starts no stage once stopped", async () => {
    let stop = false;
    const shown = [];
    const results = await runStages(planStages([], { player, root }), {
      run: async (step) => {
        shown.push(step.display);
        stop = true;
        return 130;
      },
      exists: () => true,
      say: () => {},
      stopped: () => stop,
    });
    expect(shown).toEqual(["node scripts/build.mjs"]);
    expect(results.map((r) => r.status)).toEqual([
      "FAIL",
      "not run",
      "not run",
      "not run",
    ]);
  });
});

describe("summaryLines", () => {
  it("gives each stage's result and time, then PASS", () => {
    const lines = summaryLines(
      [
        { name: "build", status: "PASS", secs: 9.84 },
        { name: "scenarios", status: "PASS", secs: 300 },
        { name: "pytest", status: "skipped", secs: null },
        { name: "package-proof", status: "PASS", secs: 80 },
      ],
      389.9,
    );
    expect(lines).toEqual([
      "",
      "== verify:full: 4 stages in 389.9 s (6 min 30 s)",
      "build          PASS        9.8 s",
      "scenarios      PASS      300.0 s",
      "pytest         skipped",
      "package-proof  PASS       80.0 s",
      "verify:full: PASS",
    ]);
  });

  it("ends with FAIL and the failed count", () => {
    const results = [
      { name: "build", status: "PASS", secs: 1 },
      { name: "scenarios", status: "FAIL", secs: 2 },
      { name: "pytest", status: "FAIL", secs: 3 },
    ];
    expect(summaryLines(results, 6).at(-1)).toBe(
      "verify:full: FAIL (2 stages failed)",
    );
    const halted = [
      { name: "build", status: "FAIL", secs: 1 },
      { name: "scenarios", status: "not run", secs: null },
    ];
    expect(summaryLines(halted, 1).at(-1)).toBe(
      "verify:full: FAIL (1 stage failed, some not run)",
    );
    expect(summaryLines(halted, 119.6)[1]).toBe(
      "== verify:full: 2 stages in 119.6 s (2 min 0 s)",
    );
  });
});
