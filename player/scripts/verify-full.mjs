#!/usr/bin/env node
// The full pre-release run as one command (docs/plan.md Phase 62 item 8).
// From player/:  npm run verify:full [-- [--skip-STAGE...] [ARGS...]]
//
// Stages, in order, each timed:
//
// 1. build: `node scripts/build.mjs`, once. If it fails nothing else runs.
// 2. scenarios: `node scripts/scenarios/run.mjs --engine=all ARGS`, both
//    engines' units in one queue under the runner's memory budget. ARGS
//    (scenario filters such as `smoke`, or runner options such as
//    `--jobs=2`) go to this stage only.
// 3. pytest: `.venv/bin/python tools/run_pytest.py` from the repo root
//    (its two halves over converter/ and tools/, after its own memory
//    check), with this script's own TMPDIR: it sets the browsers' folder
//    itself and keeps pytest's tmp_path folders out of the checkout,
//    where the repo's node_modules would sit above them.
// 4. package-proof: `node scripts/package-proof.mjs`, after making
//    .tmp/extract-demo with `.venv/bin/kinetic extract fixtures/renpy_demo
//    .tmp/extract-demo` (from the repo root) when it is missing.
//
// `--skip-scenarios`, `--skip-pytest` and `--skip-package-proof` leave a
// stage out. Every stage after the build runs even when an earlier one
// failed. The other stages' commands run with TMPDIR and
// MAC_CHROMIUM_TMPDIR set to .tmp/chrome-tmp, as the shared-Mac rule asks
// of browser jobs.
// The end prints each stage's result and time, then `verify:full: PASS`
// or `verify:full: FAIL`. Exit status: 0 when every stage run passed, 1
// otherwise, 130 when interrupted (Ctrl-C stops the running stage and
// starts no other), 2 bad arguments.
//
// The stage logic (planStages, runStages, summaryLines) takes its commands
// and checks as arguments, so verify-full.test.mjs drives it with fakes.

import { spawn } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const playerDir = join(dirname(fileURLToPath(import.meta.url)), "..");
const repoRoot = join(playerDir, "..");

/** The stages a run can leave out, by their `--skip-` names. */
export const SKIPPABLE = ["scenarios", "pytest", "package-proof"];

/**
 * The run's stages for `args` (this script's arguments): each `{ name,
 * fatal, skipped, steps }`, where `steps(exists)` gives the commands to
 * run in turn when the stage starts, each `{ command, args, cwd, display,
 * ownTmp }` (`ownTmp`: run with the caller's TMPDIR, not .tmp/chrome-tmp).
 * `exists` answers whether a path exists then. Throws on a `--skip-`
 * naming no stage.
 */
export function planStages(args, { player = playerDir, root = repoRoot } = {}) {
  const skip = new Set();
  const forScenarios = [];
  for (const arg of args) {
    if (arg.startsWith("--skip-")) {
      const name = arg.slice("--skip-".length);
      if (!SKIPPABLE.includes(name)) {
        throw new Error(
          `${arg}: verify:full can skip only ${SKIPPABLE.map((s) => `--skip-${s}`).join(", ")}`,
        );
      }
      skip.add(name);
    } else forScenarios.push(arg);
  }
  const node = (script, extra = []) => ({
    command: process.execPath,
    args: [join(player, script), ...extra],
    cwd: player,
    display: ["node", script, ...extra].join(" "),
  });
  const extractDemo = join(root, ".tmp", "extract-demo");
  const stages = [
    { name: "build", fatal: true, steps: () => [node("scripts/build.mjs")] },
    {
      name: "scenarios",
      steps: () => [
        node("scripts/scenarios/run.mjs", ["--engine=all", ...forScenarios]),
      ],
    },
    {
      name: "pytest",
      steps: () => [
        {
          command: join(root, ".venv", "bin", "python"),
          args: [join(root, "tools", "run_pytest.py")],
          cwd: root,
          display: "(from the repo root) .venv/bin/python tools/run_pytest.py",
          ownTmp: true,
        },
      ],
    },
    {
      name: "package-proof",
      steps: (exists) => [
        ...(exists(extractDemo)
          ? []
          : [
              {
                command: join(root, ".venv", "bin", "kinetic"),
                args: ["extract", "fixtures/renpy_demo", ".tmp/extract-demo"],
                cwd: root,
                display:
                  "(from the repo root) .venv/bin/kinetic extract fixtures/renpy_demo .tmp/extract-demo",
              },
            ]),
        node("scripts/package-proof.mjs"),
      ],
    },
  ];
  return stages.map((stage) => ({
    fatal: false,
    ...stage,
    skipped: skip.has(stage.name),
  }));
}

/**
 * Run `stages` in order: each stage's steps in turn until one fails, each
 * through `run(step)`, which resolves with its exit status (null when a
 * signal ended it). A stage after a failed `fatal` one, or after
 * `stopped()` turns true, does not run. Resolves with one result per
 * stage, `{ name, status, secs }`, status "PASS", "FAIL", "skipped" or
 * "not run" (secs null unless it ran).
 */
export async function runStages(
  stages,
  {
    run,
    exists = existsSync,
    now = Date.now,
    say = console.log,
    stopped = () => false,
  },
) {
  const results = [];
  let halt = false;
  for (const stage of stages) {
    if (stage.skipped || halt || stopped()) {
      results.push({
        name: stage.name,
        status: stage.skipped ? "skipped" : "not run",
        secs: null,
      });
      continue;
    }
    const started = now();
    let ok = true;
    for (const step of stage.steps(exists)) {
      say(`\n== verify:full ${stage.name}: ${step.display}`);
      const status = await run(step);
      if (status !== 0) {
        ok = false;
        break;
      }
    }
    const secs = (now() - started) / 1000;
    results.push({ name: stage.name, status: ok ? "PASS" : "FAIL", secs });
    if (!ok && stage.fatal) halt = true;
  }
  return results;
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

async function main() {
  let stages;
  try {
    stages = planStages(process.argv.slice(2));
  } catch (error) {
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
  // Ctrl-C reaches the running stage's processes too (one process group);
  // a kill of this process alone is passed on. Either way no stage after
  // it starts.
  let child = null;
  let interrupted = false;
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => {
      interrupted = true;
      child?.kill(signal);
    });
  }
  const run = (step) =>
    new Promise((resolve) => {
      child = spawn(step.command, step.args, {
        cwd: step.cwd,
        env: step.ownTmp ? process.env : env,
        stdio: "inherit",
      });
      child.on("error", (error) => {
        console.error(`${step.display}: ${error.message}`);
        resolve(1);
      });
      child.on("close", (code) => {
        child = null;
        resolve(code);
      });
    });
  const started = Date.now();
  const results = await runStages(stages, {
    run,
    stopped: () => interrupted,
  });
  for (const line of summaryLines(results, (Date.now() - started) / 1000)) {
    console.log(line);
  }
  process.exitCode = interrupted ? 130 : passed(results) ? 0 : 1;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) await main();
