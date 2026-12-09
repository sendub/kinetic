// verify-full.mjs: the full run's stages, with a fake command runner and
// a fake file check (no build, browser or pytest).
import { EventEmitter } from "node:events";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { UsageError } from "./scenarios/options.mjs";
import {
  childRunner,
  LOG_TAIL,
  logReport,
  parseArgs,
  passed,
  planStages,
  runStages,
  summaryLines,
  USAGE,
} from "./verify-full.mjs";

const player = "/repo/player";
const root = "/repo";
const extractDemo = join(root, ".tmp", "extract-demo");
const restLog = join(root, ".tmp", "verify-full-pytest-rest.log");
const rest =
  "(from the repo root) .venv/bin/python tools/run_pytest.py --half rest -n 2";
const browser =
  "(from the repo root) .venv/bin/python tools/run_pytest.py --half browser";
const names = [
  "build",
  "scenarios",
  "pytest (rest, alongside)",
  "pytest (browser)",
  "package-proof",
];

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
    read: () => "",
    now: () => clock,
    say: () => {},
  });
  return { ran, results, shown: ran.map((s) => s.display) };
}

describe("planStages", () => {
  it("builds, then runs both engines' scenarios, pytest's halves and package-proof", async () => {
    const { shown, ran, results } = await fakeRun([]);
    expect(shown).toEqual([
      "node scripts/build.mjs",
      "node scripts/scenarios/run.mjs --engine=all",
      rest,
      browser,
      "node scripts/package-proof.mjs",
    ]);
    expect(ran[0].args).toEqual([join(player, "scripts/build.mjs")]);
    // From the repo root (its test paths are relative to it), with the
    // caller's TMPDIR (pytest's tmp_path stays out of the checkout); the
    // rest half at two workers, its output in a log under .tmp/.
    expect(ran[2]).toMatchObject({
      command: join(root, ".venv/bin/python"),
      args: [join(root, "tools/run_pytest.py"), "--half", "rest", "-n", "2"],
      cwd: root,
      ownTmp: true,
      log: restLog,
    });
    expect(ran[3]).toMatchObject({
      command: join(root, ".venv/bin/python"),
      args: [join(root, "tools/run_pytest.py"), "--half", "browser"],
      cwd: root,
      ownTmp: true,
    });
    expect(ran[3].log).toBeUndefined();
    expect(ran.filter((s) => s.ownTmp)).toHaveLength(2);
    expect(ran.filter((s) => s.log)).toHaveLength(1);
    expect(results.map((r) => [r.name, r.status])).toEqual(
      names.map((name) => [name, "PASS"]),
    );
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
    for (const step of [ran[0], ran[2], ran[3], ran[4]]) {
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
      "skipped",
    ]);
    expect(passed(results)).toBe(true);
  });

  it("runs both pytest halves when only the scenarios are skipped", async () => {
    const { shown } = await fakeRun(["--skip-scenarios"]);
    expect(shown).toEqual([
      "node scripts/build.mjs",
      rest,
      browser,
      "node scripts/package-proof.mjs",
    ]);
  });

  it("refuses a --skip- naming no stage", () => {
    expect(() => planStages(["--skip-build"])).toThrow(/--skip-build/);
  });
});

describe("parseArgs", () => {
  it("asks for the usage on --help or -h, whatever else is given", () => {
    for (const args of [["--help"], ["-h"], ["smoke", "--bogus", "--help"]]) {
      expect(parseArgs(args)).toEqual({ help: true });
    }
    expect(() => planStages(["--help"])).toThrow(UsageError);
  });

  it("passes on filters and the runner options it forwards", () => {
    const args = ["smoke", "--smoke", "--jobs=2", "--webkit-jobs=6", "map"];
    expect(parseArgs(["--skip-pytest", ...args])).toEqual({
      help: false,
      skip: new Set(["pytest"]),
      forScenarios: args,
    });
  });

  it("refuses an option it does not know, naming it", () => {
    for (const arg of ["--bogus", "--skip-build", "-x", "--jobs"]) {
      expect(() => parseArgs(["smoke", arg])).toThrow(UsageError);
      expect(() => parseArgs(["smoke", arg])).toThrow(arg);
    }
  });

  it("refuses the runner's engine and child-process options", () => {
    for (const arg of ["--engine=all", "--engine", "--webkit"]) {
      expect(() => parseArgs([arg])).toThrow(
        /runs the scenarios with --engine=all/,
      );
    }
    for (const arg of [
      "--child=a",
      "--part=0",
      "--folders={}",
      "--shapes=[]",
    ]) {
      expect(() => parseArgs([arg])).toThrow(/the runner's own/);
    }
  });

  it("lists in its usage every option it takes", () => {
    for (const option of [
      "--help",
      "--skip-scenarios",
      "--skip-pytest",
      "--skip-package-proof",
      "--smoke",
      "--jobs=N",
      "--webkit-jobs=N",
    ]) {
      expect(USAGE).toContain(`  ${option}`);
    }
    expect(USAGE).not.toMatch(/^ {2}--(engine|webkit |child)/m);
  });
});

describe("runStages", () => {
  it("makes .tmp/extract-demo before package-proof when it is missing", async () => {
    const { ran } = await fakeRun([], { extracted: false });
    expect(ran.slice(4).map((s) => [s.command, s.args, s.cwd])).toEqual([
      [
        join(root, ".venv/bin/kinetic"),
        [
          "extract",
          "fixtures/renpy_demo",
          ".tmp/extract-demo",
          "--statement-hook",
          "fixtures/renpy_demo/chat_hook.py:chat",
        ],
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
      status: { "run.mjs": 1, "--half browser": 3 },
    });
    expect(shown).toHaveLength(5);
    expect(results.map((r) => r.status)).toEqual([
      "PASS",
      "FAIL",
      "PASS",
      "FAIL",
      "PASS",
    ]);
    expect(passed(results)).toBe(false);
  });

  it("fails the run when only the rest half beside the scenarios fails", async () => {
    const { shown, results } = await fakeRun([], {
      status: { "--half rest": 1 },
    });
    expect(shown).toHaveLength(5);
    expect(results.map((r) => r.status)).toEqual([
      "PASS",
      "PASS",
      "FAIL",
      "PASS",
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
      "not run",
    ]);
  });
});

const settle = async () => {
  for (let i = 0; i < 5; i += 1) await Promise.resolve();
};

/**
 * A runner whose steps end only when the test ends them: `started` lists
 * the displays started, in order; `end(text, status)` ends the running
 * step whose display includes `text`, then lets the stage loop move on.
 */
function heldRunner() {
  const started = [];
  const held = new Map();
  return {
    started,
    run: (step) =>
      new Promise((resolve) => {
        started.push(step.display);
        held.set(step.display, resolve);
      }),
    async end(text, status = 0) {
      const display = [...held.keys()].find((d) => d.includes(text));
      held.get(display)(status);
      held.delete(display);
      await settle();
    },
    running: () => [...held.keys()],
  };
}

describe("the rest half alongside the scenarios", () => {
  it("starts with the scenarios; the browser half only once both have ended", async () => {
    for (const last of ["run.mjs", "--half rest"]) {
      const runner = heldRunner();
      const done = runStages(planStages([], { player, root }), {
        run: runner.run,
        exists: () => true,
        read: () => "",
        say: () => {},
      });
      await settle();
      await runner.end("build.mjs");
      expect(runner.running()).toEqual([
        "node scripts/scenarios/run.mjs --engine=all",
        rest,
      ]);
      const first = last === "run.mjs" ? "--half rest" : "run.mjs";
      await runner.end(first);
      expect(runner.running()).toHaveLength(1);
      expect(runner.started).not.toContain(browser);
      await runner.end(last);
      expect(runner.running()).toEqual([browser]);
      await runner.end("--half browser");
      await runner.end("package-proof");
      const results = await done;
      expect(results.map((r) => r.name)).toEqual(names);
      expect(passed(results)).toBe(true);
    }
  });

  it("times each of the two by its own start and end", async () => {
    const runner = heldRunner();
    let clock = 0;
    const done = runStages(planStages([], { player, root }), {
      run: runner.run,
      exists: () => true,
      read: () => "",
      now: () => clock,
      say: () => {},
    });
    await settle();
    await runner.end("build.mjs");
    clock = 100_000;
    await runner.end("--half rest");
    clock = 300_000;
    await runner.end("run.mjs");
    await runner.end("--half browser");
    await runner.end("package-proof");
    const secs = Object.fromEntries((await done).map((r) => [r.name, r.secs]));
    expect(secs["pytest (rest, alongside)"]).toBe(100);
    expect(secs.scenarios).toBe(300);
  });

  it("reports the rest half's log: where it is, its summary, and on a failure its tail", async () => {
    const said = [];
    const log = [
      'run_pytest.py: -m "not browser" -n 2',
      ...Array.from({ length: 70 }, (_, i) => `line ${i}`),
      "FAILED tools/test_x.py::test_y",
      "======= 1 failed, 2800 passed, 500 deselected in 230.12s (0:03:50) =======",
      'run_pytest.py: -m "not browser": exit 1 in 3 min 51 s',
      "",
    ].join("\n");
    const results = await runStages(planStages([], { player, root }), {
      run: async (step) => (step.display === rest ? 1 : 0),
      exists: () => true,
      read: (path) => (path === restLog ? log : ""),
      say: (line) => said.push(line),
    });
    expect(results[2].status).toBe("FAIL");
    expect(said).toContain(
      `\n== verify:full pytest (rest, alongside): ${rest} (output to ${restLog})`,
    );
    const report = said.slice(
      said.indexOf(
        `\n== verify:full pytest (rest, alongside): exit 1 (output in ${restLog})`,
      ),
    );
    expect(report.slice(1, 3)).toEqual([
      "======= 1 failed, 2800 passed, 500 deselected in 230.12s (0:03:50) =======",
      'run_pytest.py: -m "not browser": exit 1 in 3 min 51 s',
    ]);
    expect(report[3]).toBe(`-- the last ${LOG_TAIL} lines of ${restLog}:`);
    expect(report.slice(4, 4 + LOG_TAIL)).toEqual(
      log.split("\n").slice(-LOG_TAIL - 1, -1),
    );
  });
});

describe("logReport", () => {
  const step = { log: "/r/x.log", summary: /^=+ .* in [\d.]+s/ };

  it("gives the summary lines only when the step passed", () => {
    const text = "a\nb\n===== 3 passed in 1.50s =====\n";
    expect(logReport("pytest (rest, alongside)", step, text, 0)).toEqual([
      "\n== verify:full pytest (rest, alongside): exit 0 (output in /r/x.log)",
      "===== 3 passed in 1.50s =====",
    ]);
  });

  it("gives a short log whole on a failure, and survives an empty one", () => {
    expect(logReport("p", step, "a\nb\n", 2)).toEqual([
      "\n== verify:full p: exit 2 (output in /r/x.log)",
      "-- the last 2 lines of /r/x.log:",
      "a",
      "b",
    ]);
    expect(logReport("p", step, "", null)).toEqual([
      "\n== verify:full p: exit null (output in /r/x.log)",
      "-- the last 0 lines of /r/x.log:",
    ]);
  });
});

describe("summaryLines", () => {
  it("gives each stage's result and time, then PASS", () => {
    const lines = summaryLines(
      [
        { name: "build", status: "PASS", secs: 9.84 },
        { name: "scenarios", status: "PASS", secs: 300 },
        { name: "pytest (rest, alongside)", status: "PASS", secs: 200 },
        { name: "pytest (browser)", status: "skipped", secs: null },
        { name: "package-proof", status: "PASS", secs: 80 },
      ],
      389.9,
    );
    expect(lines).toEqual([
      "",
      "== verify:full: 5 stages in 389.9 s (6 min 30 s)",
      "build                     PASS        9.8 s",
      "scenarios                 PASS      300.0 s",
      "pytest (rest, alongside)  PASS      200.0 s",
      "pytest (browser)          skipped",
      "package-proof             PASS       80.0 s",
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

describe("childRunner", () => {
  /** Fake child processes that record their signals and end on one. */
  function fakeSpawn() {
    const spawned = [];
    const spawnChild = (command, args, options) => {
      const child = new EventEmitter();
      child.signals = [];
      child.kill = (signal) => {
        child.signals.push(signal);
        child.emit("close", null);
      };
      spawned.push({ command, args, options, child });
      return child;
    };
    return { spawned, spawnChild };
  }

  it("sends a log step's output to its file and the rest to the terminal", async () => {
    const { spawned, spawnChild } = fakeSpawn();
    const opened = [];
    const closed = [];
    const { run } = childRunner({
      env: { TMPDIR: "/chrome-tmp" },
      spawnChild,
      openLog: (path) => opened.push(path) && 7,
      closeLog: (fd) => closed.push(fd),
    });
    const [restStep] = planStages([], { player, root })[2].steps(() => true);
    const ending = run(restStep);
    spawned[0].child.emit("close", 0);
    expect(await ending).toBe(0);
    expect(opened).toEqual([restLog]);
    expect(closed).toEqual([7]);
    expect(spawned[0].options.stdio).toEqual(["ignore", 7, 7]);
    // pytest keeps the caller's TMPDIR.
    expect(spawned[0].options.env).toBe(process.env);
    const scenarios = run({ command: "node", args: [], display: "x" });
    expect(spawned[1].options).toMatchObject({
      stdio: "inherit",
      env: { TMPDIR: "/chrome-tmp" },
    });
    spawned[1].child.emit("close", 1);
    expect(await scenarios).toBe(1);
  });

  it("stops both stages running together on Ctrl-C, and starts no other", async () => {
    const { spawned, spawnChild } = fakeSpawn();
    const children = childRunner({
      env: {},
      spawnChild,
      openLog: () => 3,
      closeLog: () => {},
    });
    let interrupted = false;
    const run = async (step) => {
      const status = children.run(step);
      // The build passes; Ctrl-C comes once the scenarios and the rest
      // half are both running.
      if (step.display.includes("build.mjs")) {
        spawned[0].child.emit("close", 0);
      } else if (spawned.length === 3) {
        interrupted = true;
        children.stop("SIGINT");
      }
      return status;
    };
    const results = await runStages(planStages([], { player, root }), {
      run,
      exists: () => true,
      read: () => "",
      say: () => {},
      stopped: () => interrupted,
    });
    expect(spawned.map((s) => s.child.signals)).toEqual([
      [],
      ["SIGINT"],
      ["SIGINT"],
    ]);
    expect(results.map((r) => r.status)).toEqual([
      "PASS",
      "FAIL",
      "FAIL",
      "not run",
      "not run",
    ]);
  });
});
