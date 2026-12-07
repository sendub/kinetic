// Scenario suite runner (docs/verify-player.md). Every scenario file in this
// folder (`*.scenario.mjs`) exports `title` and either a default async
// function or `parts`, a list of async functions that share nothing (each
// opens its own browsers). Each receives `{ check, open, folders }`:
// `open(name, options)` opens a session with FRESH storage on the demo
// (harness.openScenario: on Chrome a browser context in a Chrome the unit
// shares; the session's `close()` ends it early) and `check(name, ok,
// evidence)` records one result. No state crosses sessions, scenarios or
// parts. The runner adds a "console stayed clean" check for every session a
// scenario opened, closes it, and keeps going after a crashed scenario.
//
// Each default function or part (a "unit") runs in a child process of its
// own (this script with `--child=<file>`), several side by side under a
// memory budget (budget.mjs): a unit starts only while free memory, less
// its figure (800 MB a Chrome unit, 200 MB a WebKit one) and those of
// units just started, stays above 20% of the total, never more than
// `--jobs=N` Chrome units at a time (default DEFAULT_CAP, 4;
// KINETIC_SCENARIO_JOBS sets it too) and never more than `--webkit-jobs=N`
// units in all (default DEFAULT_WEBKIT_CAP, 6, never below --jobs;
// KINETIC_SCENARIO_WEBKIT_JOBS sets it too), so the units past the Chrome
// cap are WebKit ones. --jobs=1 runs one at a time unless --webkit-jobs is
// given. A unit waiting on memory says so every 10 s. The run holds
// .tmp/scenario-run.lock throughout, so a second run from this checkout
// waits for it (saying who holds it every 10 s).
// A file or part may name the engines it runs on (engines.mjs): a unit
// whose engines leave out the run's is skipped and counted as such in the
// file's block and the totals. Units start longest first, by the times the
// last run recorded in .tmp/scenario-times.json (units with no time yet
// start first). A file's
// block is printed once all its units have finished, its checks in the
// order a serial run would give, so blocks never interleave.
//
// `--engine all` runs both engines' units in one queue under the one
// budget (queue.mjs), longest first across both by each engine's own times
// file, each unit counted at its engine's figure and run with its engine.
// Each file then has a block per engine, its heading tagged `[chrome]` or
// `[webkit]`, and the totals give each engine's and both. WebKit's units
// get their own scenario root (the root + "-webkit"), so the same unit on
// both engines shares no folder.
//
// Each unit has a wall-clock limit (KINETIC_SCENARIO_TIMEOUT_MS, default
// SCENARIO_TIMEOUT_MS). Past it the unit gets a FAIL naming the session and
// the last check it reached, its browsers are killed, and the run goes on
// (exiting non-zero at the end).
//
//   node scripts/scenarios/run.mjs            every scenario
//   node scripts/scenarios/run.mjs branches   only files whose name matches
//   node scripts/scenarios/run.mjs --smoke    the ~5 s smoke file only
//   node scripts/scenarios/run.mjs --jobs=1   one unit at a time
//   node scripts/scenarios/run.mjs --webkit --webkit-jobs=4
//                                             at most 4 WebKit units at once
//   node scripts/scenarios/run.mjs --webkit branches
//                                             on WebKit (as --engine=webkit;
//                                             the children get
//                                             KINETIC_ENGINE=webkit)
//   node scripts/scenarios/run.mjs --engine all branches
//                                             on Chrome and WebKit, one queue
//   node scripts/scenarios/run.mjs --help     the options (-h too)
//
// The options are options.mjs's table; any other `-` argument is refused
// (exit 2) before anything is built, locked or launched.

import { fork } from "node:child_process";
import { mkdirSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import {
  acquireLock,
  DEFAULT_CAP,
  jobCaps,
  readMemory,
  runQueue,
} from "./budget.mjs";
import {
  partShape,
  planUnits,
  readShapes,
  refuseEngineShapes,
} from "./engines.mjs";
import { parseRunArgs, RUN_USAGE } from "./options.mjs";
import {
  blockHeading,
  engineRoot,
  headerLine,
  idleHeading,
  orderUnits,
  prunedTimes,
  readTimes,
  timesFile,
  totalsLines,
  writeTimes,
} from "./queue.mjs";

// Kept from when playall ran as one ~97 s unit (about 3x that); the slowest
// part now takes under 50 s even in a full parallel run. A hang still ends
// in minutes, not never, and holds only its own job slot meanwhile.
const SCENARIO_TIMEOUT_MS = 300000;
const limitMs = positiveInt(
  "KINETIC_SCENARIO_TIMEOUT_MS (milliseconds)",
  process.env.KINETIC_SCENARIO_TIMEOUT_MS,
  SCENARIO_TIMEOUT_MS,
);

// The cap stays 4 whatever the core count: each unit drives a browser that
// is mostly waiting (a serial run uses under half a core), but the timing
// checks (auto-forward holds, countdowns, skip dwell, the 300 ms map open)
// need it unstarved, and this machine is often shared. Measured on 8 cores
// (2026-11-08): 4 at a time about 115 s and 8 at a time about 75 s with
// every check passing, against 450 s one at a time. With other sessions
// loading the machine (load average 30-50), 8 at a time failed timing
// checks and once lost a Chrome at launch, and 4 at a time once missed the
// 300 ms map open by 10 ms. --jobs=8 suits a quiet machine. WebKit takes
// the same cap: 4 drivers side by side ran the full suite in about 175 s
// (Chrome 131 s) with every check passing at load average 7-19
// (2026-11-09). Memory, not the cap, is what stops a busy machine's run
// (2026-12-06: a shared 16 GB Mac ran out of it). WebKit units past the
// Chrome cap, up to 6 in all, use the slots a cap-bound run of both
// engines left idle (Phase 62 item 9: free memory never under 40% at 4).

const here = dirname(fileURLToPath(import.meta.url));
// Usage and refusals come before anything is built, locked or launched.
let parsed;
try {
  parsed = parseRunArgs(process.argv.slice(2), process.env.KINETIC_ENGINE);
} catch (error) {
  console.error(error.message);
  process.exit(2);
}
if (parsed.help) {
  console.log(RUN_USAGE);
  process.exit(0);
}
const runEngines = parsed.engines;
const mixed = runEngines.length > 1;
const option = (name) => parsed.values[name];

// The engine travels as KINETIC_ENGINE, which each child gets with its
// unit's engine, so the harness (which reads it) is imported only once a
// one-engine run has set it.
if (!mixed) process.env.KINETIC_ENGINE = runEngines[0];
const {
  assembleFolders,
  killLiveBrowsers,
  openScenario,
  recorder,
  repoRoot,
  scenarioRoot,
} = await import("./harness.mjs");

function positiveInt(label, raw, fallback) {
  if (raw === undefined || raw === "") return fallback;
  const n = Number(raw);
  if (!Number.isInteger(n) || n <= 0) {
    console.error(`${label} must be a positive integer, got "${raw}"`);
    process.exit(2);
  }
  return n;
}

const nameOf = (file) => file.replace(/\.scenario\.mjs$/, "");
const loadScenario = (file) => import(pathToFileURL(join(here, file)).href);

if (option("shapes") !== undefined) {
  await sendShapes(JSON.parse(option("shapes")));
} else if (option("child") !== undefined) {
  await runChild(option("child"), option("part"));
} else {
  await runAll();
}

/** readShapes's child: each of `files` as loaded on this engine. */
async function sendShapes(files) {
  const shapes = {};
  for (const file of files) shapes[file] = partShape(await loadScenario(file));
  await new Promise((resolve) => process.send(shapes, resolve));
  process.disconnect();
}

/**
 * One unit, in this (child) process: run it under the time limit, add the
 * console checks, close its browsers and send its checks to the parent.
 */
async function runChild(file, partArg) {
  // A parent stopping the run (Ctrl-C, or its own backstop) must not leave
  // this unit's Chromes behind: puppeteer starts them detached.
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => {
      killLiveBrowsers();
      process.exit(1);
    });
  }
  const folders = JSON.parse(option("folders") ?? "{}");
  const mod = await loadScenario(file);
  const name = nameOf(file);
  const part = partArg === undefined ? null : mod.parts[Number(partArg)];
  const run = part ?? mod.default;
  const rec = recorder(name);
  const sessions = [];
  // Once the limit fires the unit's function is abandoned, not stopped: it
  // may still be awaiting. Its browsers are killed (so its next CDP call
  // throws), it cannot open another, and its late checks are dropped.
  let timedOut = false;
  let lastSession = "(none opened)";
  const check = (...a) => {
    if (!timedOut) rec.check(...a);
  };
  const open = async (session, options) => {
    if (timedOut) throw new Error(`${name}: past its time limit`);
    lastSession = session;
    const opened = await openScenario(`${name}-${session}`, options);
    if (timedOut) {
      await opened.close();
      throw new Error(`${name}: past its time limit`);
    }
    sessions.push({ session, ...opened });
    return opened;
  };
  const started = Date.now();
  let timer;
  const limit = new Promise((resolve) => {
    timer = setTimeout(() => {
      timedOut = true;
      resolve();
    }, limitMs);
  });
  try {
    await Promise.race([run({ check, open, folders }), limit]);
  } catch (error) {
    check(
      part === null ? "scenario completed" : `${part.name} completed`,
      false,
      String(error?.stack ?? error),
    );
  }
  clearTimeout(timer);
  if (timedOut) {
    const last = rec.checks.at(-1)?.name;
    rec.check(
      `finished within ${limitMs} ms (KINETIC_SCENARIO_TIMEOUT_MS)`,
      false,
      `timed out in session "${lastSession}", after check ${
        last === undefined ? "(none yet)" : `"${last}"`
      }`,
    );
    killLiveBrowsers();
  }
  const checks = rec.checks.splice(0);
  for (const s of sessions) {
    if (!timedOut) {
      rec.check(
        `console stayed clean (${s.session})`,
        s.errors.length === 0,
        s.errors.join(" | "),
      );
    }
    await s.close();
  }
  // A browser left by a session that failed to close is killed here.
  killLiveBrowsers();
  const secs = (Date.now() - started) / 1000;
  await new Promise((resolve) =>
    process.send(
      { secs, timedOut, checks, consoleChecks: rec.checks },
      resolve,
    ),
  );
  // An abandoned unit's pending timers or sockets must not keep this
  // process alive; the unref'd timer only fires if something else still does.
  setTimeout(() => process.exit(), 2000).unref();
  process.disconnect();
}

/** A cap from `--NAME=N`, else the variable `env`, else `fallback`. */
function capOption(name, env, fallback) {
  return positiveInt(
    option(name) === undefined ? env : `--${name}`,
    option(name) ?? process.env[env],
    fallback,
  );
}

/**
 * Every matching file's units on the run's engines, in one queue under the
 * memory budget and the caps (jobCaps), holding the run's lock; then the
 * totals.
 */
async function runAll() {
  const caps = jobCaps(
    capOption("jobs", "KINETIC_SCENARIO_JOBS", DEFAULT_CAP),
    capOption("webkit-jobs", "KINETIC_SCENARIO_WEBKIT_JOBS", undefined),
  );
  const filters = parsed.smoke ? ["smoke"] : parsed.filters;
  const everyFile = readdirSync(here)
    .filter((f) => f.endsWith(".scenario.mjs"))
    .sort();
  const files = everyFile.filter(
    (f) => filters.length === 0 || filters.some((x) => f.includes(x)),
  );
  // A file whose parts the engine changes at load would plan the wrong
  // units in a run of both engines (engines.mjs): refuse it, on any run.
  try {
    refuseEngineShapes(await readShapes(fileURLToPath(import.meta.url), files));
  } catch (error) {
    console.error(error.message);
    process.exit(2);
  }

  // One plan per engine: its scenario root and times, and one entry per
  // file, its results filled in by unit index (its parts that run on this
  // engine, in part order).
  const plans = runEngines.map((engine) => ({
    engine,
    root: engineRoot(scenarioRoot, engine, mixed),
    timesFile: timesFile(join(repoRoot, ".tmp"), engine),
    scenarios: [],
    units: 0,
    skipped: 0,
    checks: [],
  }));
  let units = [];
  for (const file of files) {
    const mod = await loadScenario(file);
    for (const plan of plans) {
      const { engine } = plan;
      let planned;
      try {
        planned = planUnits(nameOf(file), mod, engine);
      } catch (error) {
        console.error(error.message);
        process.exit(2);
      }
      plan.skipped += planned.skipped;
      plan.units += planned.units.length;
      const scenario = {
        name: nameOf(file),
        title: mod.title,
        engine,
        results: new Array(planned.units.length).fill(null),
        skipped: planned.skipped,
        output: [],
      };
      plan.scenarios.push(scenario);
      planned.units.forEach(({ part, key }, index) => {
        units.push({ engine, file, scenario, index, part, key, plan });
      });
    }
  }
  // Ctrl-C or a kill: start nothing more and let the running children reap
  // their browsers (they get the signal too) before this process exits,
  // which releases the lock. Before any unit has started, exit at once.
  let stopped = false;
  const queue = [];
  const children = new Set();
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => {
      if (queue.length === 0 && children.size === 0) process.exit(130);
      stopped = true;
      queue.length = 0;
      for (const child of children) child.kill(signal);
    });
  }
  mkdirSync(join(repoRoot, ".tmp"), { recursive: true });
  const release = await acquireLock(
    join(repoRoot, ".tmp", "scenario-run.lock"),
  );
  process.on("exit", release);
  if (units.some((u) => u.engine === "webkit")) await preflightWebKit();
  const memory = await readMemory();
  const free =
    memory === null
      ? "free memory unknown"
      : `${Math.round((100 * memory.free) / memory.total)}% of ${(memory.total / 1024 ** 3).toFixed(1)} GB free now`;
  console.log(headerLine(plans, { files: files.length, ...caps, free }));
  // Longest first across the engines, each unit by its engine's last time.
  const times = Object.fromEntries(
    plans.map((p) => [p.engine, readTimes(p.timesFile)]),
  );
  units = orderUnits(units, times);

  // A file with every unit skipped has its block now: nothing will finish.
  for (const plan of plans) {
    plan.idle = plan.scenarios.filter((s) => s.results.length === 0).length;
    for (const scenario of plan.scenarios) {
      if (scenario.results.length === 0) {
        console.log(`\n${idleHeading(scenario, mixed)}`);
      }
    }
  }

  const folders = Object.fromEntries(
    plans.map((p) => [p.engine, assembleFolders(p.root)]),
  );
  const started = Date.now();
  queue.push(...units);
  const { peak, peaks } = await runQueue(queue, {
    ...caps,
    nameOf: (unit) => (mixed ? `${unit.key} [${unit.engine}]` : unit.key),
    run: async (unit) => {
      const { plan, scenario } = unit;
      const result = await runUnit(unit, plan.root, folders, children);
      // A unit cut off by its limit says nothing about its normal time.
      if (result.secs !== null && !result.timedOut)
        times[unit.engine][unit.key] = result.secs;
      scenario.results[unit.index] = result;
      if (result.output !== "") scenario.output.push(result.output);
      if (scenario.results.every((r) => r !== null)) {
        plan.checks.push(...printScenario(scenario));
      }
    },
  });
  if (stopped) process.exit(130);
  // Drop the keys of deleted files, and the old keys of a file that ran
  // split into parts (or merged back, or no longer on that engine).
  const exists = new Set(everyFile.map(nameOf));
  const ran = new Set(files.map(nameOf));
  for (const plan of plans) {
    const current = new Set(
      units.filter((u) => u.engine === plan.engine).map((u) => u.key),
    );
    writeTimes(
      plan.timesFile,
      prunedTimes(times[plan.engine], { exists, ran, current }),
    );
  }

  const wall = (Date.now() - started) / 1000;
  console.log(
    `\n${totalsLines(plans, { files: files.length, peak, peaks, wall }).join("\n")}`,
  );
  const failed = plans.some((p) => p.checks.some((c) => c.status === "FAIL"));
  process.exitCode = failed ? 1 : 0;
}

/**
 * Before any unit starts: build the WebKit driver if its sources changed
 * (once, here, not in every child) and start it once, so a missing
 * toolchain, a missing private hook or a window that would show stops the
 * run with one plain error instead of failing every unit.
 */
async function preflightWebKit() {
  const { ensureDriver } = await import("../webkit/build.mjs");
  const { launchWebKit } = await import("../webkit/puppet.mjs");
  try {
    const t0 = Date.now();
    const driver = ensureDriver();
    const browser = await launchWebKit();
    await browser.close();
    console.log(
      `WebKit driver ${driver} ready in ${((Date.now() - t0) / 1000).toFixed(1)} s, window off screen at ${browser.ready.offscreen}`,
    );
  } catch (error) {
    console.error(error.message);
    process.exit(2);
  }
}

/**
 * Print one finished file on one engine: any stray output its units
 * wrote, then its checks in part order, then every session's console
 * check in part order (what one process running the parts in turn
 * printed); its heading counts the parts its engine leaves out, if any,
 * and in a run of both engines names the engine. Returns the checks.
 */
function printScenario(scenario) {
  const { results, output } = scenario;
  for (const text of output) process.stdout.write(text);
  const secs = results.reduce((sum, r) => sum + (r.secs ?? 0), 0);
  const checks = [
    ...results.flatMap((r) => r.checks),
    ...results.flatMap((r) => r.consoleChecks),
  ];
  console.log(
    `\n${blockHeading({ ...scenario, secs, parts: results.length }, mixed)}`,
  );
  for (const c of checks) {
    console.log(`${c.status.padEnd(7)} ${c.name}`);
    if (c.status !== "PASS" && c.evidence) console.log(`        ${c.evidence}`);
  }
  return checks;
}

/**
 * Run one unit in a child process. Resolves, once the child has gone, with
 * its output (stdout and stderr in arrival order), its checks and its time;
 * a child that died without reporting gets a FAIL. A child still alive well
 * past the limit (its own limit failed) is killed.
 */
function runUnit(unit, root, folders, children) {
  return new Promise((resolve) => {
    const child = fork(
      fileURLToPath(import.meta.url),
      [
        `--child=${unit.file}`,
        ...(unit.part === undefined ? [] : [`--part=${unit.part}`]),
        `--folders=${JSON.stringify(folders[unit.engine])}`,
      ],
      {
        silent: true,
        env: {
          ...process.env,
          KINETIC_ENGINE: unit.engine,
          KINETIC_SCENARIO_ROOT: root,
        },
      },
    );
    children.add(child);
    const chunks = [];
    child.stdout.on("data", (d) => chunks.push(d));
    child.stderr.on("data", (d) => chunks.push(d));
    let report = null;
    child.on("message", (m) => {
      report = m;
    });
    const backstop = setTimeout(() => {
      child.kill("SIGTERM");
      setTimeout(() => child.kill("SIGKILL"), 15000).unref();
    }, limitMs + 60000);
    child.on("close", (code, signal) => {
      clearTimeout(backstop);
      children.delete(child);
      const output = Buffer.concat(chunks).toString();
      if (report !== null) {
        resolve({ ...report, output });
        return;
      }
      const rec = recorder(unit.scenario.name);
      rec.check(
        `${unit.key} completed`,
        false,
        `its child process exited (code ${code}, signal ${signal}) without reporting`,
      );
      resolve({ secs: null, checks: rec.checks, consoleChecks: [], output });
    });
  });
}
