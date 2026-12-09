#!/usr/bin/env node
// The full pre-release run as one command (docs/plan.md Phase 62 items 8
// and 9c). From player/:  npm run verify:full [-- [--skip-STAGE...] [ARGS...]]
//
// Stages, each timed:
//
// 1. build: `node scripts/build.mjs`, once. If it fails nothing else runs.
// 2. scenarios: `node scripts/scenarios/run.mjs --engine=all ARGS`, both
//    engines' units in one queue under the runner's memory budget. ARGS
//    (scenario filters such as `smoke`, or runner options such as
//    `--jobs=2`) go to this stage only.
// 3. pytest (rest, alongside): `.venv/bin/python tools/run_pytest.py
//    --half rest -n 2` from the repo root, started with the scenarios and
//    running beside them: pytest's tests without browsers, at two workers
//    so the scenarios' timing checks keep their CPU. Its output goes to
//    .tmp/verify-full-pytest-rest.log (the path is printed); when it ends
//    its summary lines are printed, and on a failure the log's last 60
//    lines.
// 4. pytest (browser): `run_pytest.py --half browser`, once the scenarios
//    and the rest half have both ended.
// 5. package-proof: `node scripts/package-proof.mjs`, after making
//    .tmp/extract-demo with `.venv/bin/kinetic extract fixtures/renpy_demo
//    .tmp/extract-demo --statement-hook
//    fixtures/renpy_demo/chat_hook.py:chat` (from the repo root; the hook
//    converts the demo's phone chat) when it is missing.
//
// Both pytest halves run with this script's own TMPDIR: run_pytest.py
// sets the browsers' folder itself and keeps pytest's tmp_path folders
// out of the checkout, where the repo's node_modules would sit above them.
// `--skip-scenarios`, `--skip-pytest` (both halves) and
// `--skip-package-proof` leave stages out. `--help` (or `-h`) prints the
// usage and runs nothing; an option neither this script nor the runner's
// table (scenarios/options.mjs) passes on is refused (exit 2) before the
// build. Every stage after the build runs even when an earlier one failed.
// The other stages' commands run with TMPDIR and MAC_CHROMIUM_TMPDIR set
// to .tmp/chrome-tmp, as the shared-Mac rule asks of browser jobs.
// The end prints each stage's result and time, the run's wall time, then
// `verify:full: PASS` or `verify:full: FAIL`. Exit status: 0 when every
// stage run passed, 1 otherwise, 130 when interrupted (Ctrl-C stops the
// running stages, both when two run together, and starts no other), 2 bad
// arguments.
//
// The stage logic (planStages, runStages, logReport, summaryLines) takes
// its commands and checks as arguments, so verify-full.test.mjs drives it
// with fakes.

import { spawn } from "node:child_process";
import {
  closeSync,
  existsSync,
  mkdirSync,
  openSync,
  readFileSync,
} from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
  optionLines,
  RUN_OPTIONS,
  runOption,
  UsageError,
} from "./scenarios/options.mjs";

const playerDir = join(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = join(playerDir, "..");

/** The stages a run can leave out, by their `--skip-` names. */
export const SKIPPABLE = ["scenarios", "pytest", "package-proof"];

/**
 * This script's arguments `args`: `{ help: true }` when they ask for the
 * usage (whatever else they hold), else `{ help: false, skip,
 * forScenarios }`, the stages `--skip-` names and the arguments for the
 * scenario stage. Those are filters and the runner options its table
 * (scenarios/options.mjs) marks `forward`; the engine is always `all`.
 * Throws a UsageError for anything else.
 */
export function parseArgs(args) {
  if (args.some((arg) => arg === "--help" || arg === "-h"))
    return { help: true };
  const skip = new Set();
  const forScenarios = [];
  for (const arg of args) {
    if (arg.startsWith("--skip-")) {
      const name = arg.slice("--skip-".length);
      if (!SKIPPABLE.includes(name)) {
        throw new UsageError(
          `verify:full: ${arg}: it can skip only ${SKIPPABLE.map((s) => `--skip-${s}`).join(", ")}`,
        );
      }
      skip.add(name);
    } else if (arg.startsWith("-")) {
      const { name, spec } = runOption(arg, "verify:full");
      if (!spec.forward) {
        throw new UsageError(
          `verify:full: ${name} ${spec.internal ? "is the runner's own, for its child processes" : "is not for verify:full, which runs the scenarios with --engine=all"} (--help lists the options)`,
        );
      }
      forScenarios.push(arg);
    } else forScenarios.push(arg);
  }
  return { help: false, skip, forScenarios };
}

/** This script's usage. */
export const USAGE = [
  "Usage: npm run verify:full [-- [--skip-STAGE...] [OPTION...] [FILTER...]]",
  "",
  "The full pre-release run: build, the scenarios on both engines with",
  "pytest's tests without browsers beside them, pytest's browser tests,",
  "package-proof. FILTERs and OPTIONs go to the scenario stage only",
  "(scripts/scenarios/run.mjs --engine=all). docs/verify-player.md has",
  "the details.",
  "",
  ...optionLines({
    "--help": RUN_OPTIONS["--help"],
    ...Object.fromEntries(
      SKIPPABLE.map((stage) => [
        `--skip-${stage}`,
        {
          help:
            stage === "pytest"
              ? "leave out both pytest stages"
              : `leave out ${stage}`,
        },
      ]),
    ),
    ...Object.fromEntries(
      Object.entries(RUN_OPTIONS).filter(([, spec]) => spec.forward),
    ),
  }),
].join("\n");

/**
 * The run's stages for `args` (this script's arguments), in the order the
 * end table lists them: each `{ name, fatal, alongside, skipped, steps }`,
 * where `steps(exists)` gives the commands to run in turn when the stage
 * starts, each `{ command, args, cwd, display, ownTmp, log, summary }`
 * (`ownTmp`: run with the caller's TMPDIR, not .tmp/chrome-tmp; `log`: a
 * file taking its output; `summary`: what marks the log's summary lines).
 * An `alongside` stage starts with the stage before it. `exists` answers
 * whether a path exists then. Throws a UsageError for arguments parseArgs
 * refuses or that ask for the usage.
 */
export function planStages(args, { player = playerDir, root = repoRoot } = {}) {
  const parsed = parseArgs(args);
  if (parsed.help) throw new UsageError("verify:full: --help runs no stages");
  const { skip, forScenarios } = parsed;
  const node = (script, extra = []) => ({
    command: process.execPath,
    args: [join(player, script), ...extra],
    cwd: player,
    display: ["node", script, ...extra].join(" "),
  });
  const extractDemo = join(root, ".tmp", "extract-demo");
  const pytest = (half, extra = []) => ({
    command: join(root, ".venv", "bin", "python"),
    args: [join(root, "tools", "run_pytest.py"), "--half", half, ...extra],
    cwd: root,
    display: [
      "(from the repo root) .venv/bin/python tools/run_pytest.py --half",
      half,
      ...extra,
    ].join(" "),
    ownTmp: true,
  });
  const stages = [
    { name: "build", fatal: true, steps: () => [node("scripts/build.mjs")] },
    {
      name: "scenarios",
      steps: () => [
        node("scripts/scenarios/run.mjs", ["--engine=all", ...forScenarios]),
      ],
    },
    {
      name: "pytest (rest, alongside)",
      skipName: "pytest",
      alongside: true,
      steps: () => [
        {
          ...pytest("rest", ["-n", "2"]),
          log: join(root, ".tmp", "verify-full-pytest-rest.log"),
          // run_pytest.py's own line per half and pytest's closing line.
          summary: /^run_pytest\.py: -m .*: exit |^=+ .* in [\d.]+s/,
        },
      ],
    },
    {
      name: "pytest (browser)",
      skipName: "pytest",
      steps: () => [pytest("browser")],
    },
    {
      name: "package-proof",
      steps: (exists) => [
        ...(exists(extractDemo)
          ? []
          : [
              {
                command: join(root, ".venv", "bin", "kinetic"),
                args: [
                  "extract",
                  "fixtures/renpy_demo",
                  ".tmp/extract-demo",
                  "--statement-hook",
                  "fixtures/renpy_demo/chat_hook.py:chat",
                ],
                cwd: root,
                display:
                  "(from the repo root) .venv/bin/kinetic extract fixtures/renpy_demo .tmp/extract-demo --statement-hook fixtures/renpy_demo/chat_hook.py:chat",
              },
            ]),
        node("scripts/package-proof.mjs"),
      ],
    },
  ];
  return stages.map(({ skipName, ...stage }) => ({
    fatal: false,
    alongside: false,
    ...stage,
    skipped: skip.has(skipName ?? stage.name),
  }));
}

/** How many of a failed log's last lines logReport prints. */
export const LOG_TAIL = 60;

/**
 * The lines printed when a step with a log ends with `status`: where the
 * log is, the log's lines `step.summary` matches, and on a failure its
 * last LOG_TAIL lines.
 */
export function logReport(stageName, step, text, status) {
  const lines = text.split("\n");
  if (lines.at(-1) === "") lines.pop();
  return [
    `\n== verify:full ${stageName}: exit ${status} (output in ${step.log})`,
    ...lines.filter((line) => step.summary?.test(line)),
    ...(status === 0
      ? []
      : [
          `-- the last ${Math.min(LOG_TAIL, lines.length)} lines of ${step.log}:`,
          ...lines.slice(-LOG_TAIL),
        ]),
  ];
}

/**
 * Run `stages` in order, a stage and the `alongside` stages after it
 * together, the next only once all of those have ended. Each stage runs
 * its steps in turn until one fails, each through `run(step)`, which
 * resolves with its exit status (null when a signal ended it); a step
 * with a `log` is reported, when it ends, with logReport on its text from
 * `read(path)`. A stage after a failed `fatal` one, or after `stopped()`
 * turns true, does not run. Resolves with one result per stage, in
 * order, `{ name, status, secs }`, status "PASS", "FAIL", "skipped" or
 * "not run" (secs null unless it ran).
 */
export async function runStages(
  stages,
  {
    run,
    exists = existsSync,
    read = readLog,
    now = Date.now,
    say = console.log,
    stopped = () => false,
  },
) {
  const runStage = async (stage) => {
    const started = now();
    let ok = true;
    for (const step of stage.steps(exists)) {
      say(
        `\n== verify:full ${stage.name}: ${step.display}${step.log ? ` (output to ${step.log})` : ""}`,
      );
      const status = await run(step);
      if (step.log) {
        for (const line of logReport(stage.name, step, read(step.log), status))
          say(line);
      }
      if (status !== 0) {
        ok = false;
        break;
      }
    }
    const secs = (now() - started) / 1000;
    return { name: stage.name, status: ok ? "PASS" : "FAIL", secs };
  };
  const results = [];
  let halt = false;
  for (let first = 0; first < stages.length; ) {
    let end = first + 1;
    while (end < stages.length && stages[end].alongside) end += 1;
    const group = stages.slice(first, end);
    first = end;
    const stop = halt || stopped();
    const ran = await Promise.all(
      group.map((stage) =>
        stage.skipped || stop
          ? {
              name: stage.name,
              status: stage.skipped ? "skipped" : "not run",
              secs: null,
            }
          : runStage(stage),
      ),
    );
    results.push(...ran);
    if (group.some((stage, i) => stage.fatal && ran[i].status === "FAIL"))
      halt = true;
  }
  return results;
}

/** A log's text, or "" when it cannot be read. */
function readLog(path) {
  try {
    return readFileSync(path, "utf8");
  } catch {
    return "";
  }
}

/** Whether runStages' results make the run pass. */
export const passed = (results) =>
  results.every((r) => r.status === "PASS" || r.status === "skipped");

/** The lines ending the run, given runStages' results and the run's time. */
export function summaryLines(results, secs) {
  const width = Math.max(...results.map((r) => r.name.length));
  const failed = results.filter((r) => r.status === "FAIL").length;
  const incomplete = results.some((r) => r.status === "not run");
  const whole = Math.round(secs);
  const minutes = `${Math.floor(whole / 60)} min ${whole % 60} s`;
  return [
    "",
    `== verify:full: ${results.length} stages in ${secs.toFixed(1)} s (${minutes})`,
    ...results.map(
      (r) =>
        `${r.name.padEnd(width)}  ${r.status.padEnd(7)}${r.secs === null ? "" : ` ${r.secs.toFixed(1).padStart(7)} s`}`,
    ),
    passed(results)
      ? "verify:full: PASS"
      : `verify:full: FAIL (${failed} ${failed === 1 ? "stage" : "stages"} failed${incomplete ? ", some not run" : ""})`,
  ];
}

/**
 * Steps run as child processes: `run(step)` spawns one (through `spawn`),
 * its output to the terminal or, for a step with a `log`, to that file,
 * and resolves with its exit status; `stop(signal)` sends `signal` to
 * every child still running, both when two stages run together. A step
 * with `ownTmp` gets this process's environment, the rest `env`.
 */
export function childRunner({
  env,
  spawnChild = spawn,
  openLog = (path) => openSync(path, "w"),
  closeLog = closeSync,
  complain = console.error,
}) {
  const children = new Set();
  const run = (step) =>
    new Promise((resolve) => {
      const out = step.log ? openLog(step.log) : null;
      const child = spawnChild(step.command, step.args, {
        cwd: step.cwd,
        env: step.ownTmp ? process.env : env,
        stdio: out === null ? "inherit" : ["ignore", out, out],
      });
      if (out !== null) closeLog(out);
      children.add(child);
      child.on("error", (error) => {
        complain(`${step.display}: ${error.message}`);
        children.delete(child);
        resolve(1);
      });
      child.on("close", (code) => {
        children.delete(child);
        resolve(code);
      });
    });
  const stop = (signal) => {
    for (const child of children) child.kill(signal);
  };
  return { run, stop };
}

async function main() {
  let stages;
  try {
    if (parseArgs(process.argv.slice(2)).help) {
      console.log(USAGE);
      return;
    }
    stages = planStages(process.argv.slice(2));
  } catch (error) {
    if (!(error instanceof UsageError)) throw error;
    console.error(error.message);
    process.exit(2);
  }
  const chromeTmp = join(repoRoot, ".tmp", "chrome-tmp");
  mkdirSync(chromeTmp, { recursive: true });
  const env = {
    ...process.env,
    TMPDIR: chromeTmp,
    MAC_CHROMIUM_TMPDIR: chromeTmp,
  };
  // Ctrl-C reaches the running stages' processes too (one process group);
  // a kill of this process alone is passed on. Either way no stage after
  // them starts.
  const children = childRunner({ env });
  let interrupted = false;
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => {
      interrupted = true;
      children.stop(signal);
    });
  }
  const started = Date.now();
  const results = await runStages(stages, {
    run: children.run,
    stopped: () => interrupted,
  });
  for (const line of summaryLines(results, (Date.now() - started) / 1000)) {
    console.log(line);
  }
  process.exitCode = interrupted ? 130 : passed(results) ? 0 : 1;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) await main();
