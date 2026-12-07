// The scenario runner's queue across engines (docs/plan.md Phase 62 item
// 8): which engines a run asks for, each engine's scenario root and times
// file, the order its units start in, and the lines that head and total
// the run. `--engine all` puts both engines' units in one queue under one
// budget (budget.mjs), so one engine's tail overlaps the other's start;
// each block and total then names its engine. run.mjs does the running;
// queue.test.mjs drives all of this with plain values (no browser).
import { readFileSync, renameSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { ENGINE_MB, FREE_FLOOR } from "./budget.mjs";
import { ALL_ENGINES, ENGINES } from "./engines.mjs";

/**
 * The engines a run's arguments ask for and the arguments left (filters
 * and other options): `--engine=E` or `--engine E` (chrome, webkit or
 * all), or `--webkit`, the last one given winning; else `fallback` (the
 * caller's KINETIC_ENGINE, or chrome). Throws on an unknown engine.
 */
export function parseEngines(args, fallback = "chrome") {
  const rest = [];
  let chosen = fallback || "chrome";
  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i];
    if (arg === "--webkit") chosen = "webkit";
    else if (arg === "--engine") {
      i += 1;
      chosen = args[i] ?? "";
    } else if (arg.startsWith("--engine=")) chosen = arg.slice(9);
    else rest.push(arg);
  }
  if (chosen === "all") return { engines: [...ALL_ENGINES], rest };
  if (!ALL_ENGINES.includes(chosen)) {
    throw new Error(
      `--engine must be one of ${ALL_ENGINES.join(", ")} or all, got "${chosen}"`,
    );
  }
  return { engines: [chosen], rest };
}

/**
 * Engine `engine`'s scenario root in a run: `root` itself, except that in
 * a run of both engines WebKit's is `root` + "-webkit", so the same unit
 * on two engines never shares a folder or profile.
 */
export const engineRoot = (root, engine, mixed) =>
  mixed && engine !== "chrome" ? `${root}-${engine}` : root;

/** The file under `dir` holding `engine`'s last unit times. */
export const timesFile = (dir, engine) =>
  join(
    dir,
    engine === "chrome"
      ? "scenario-times.json"
      : `scenario-times-${engine}.json`,
  );

export function readTimes(path) {
  try {
    return JSON.parse(readFileSync(path, "utf8"));
  } catch {
    return {};
  }
}

export function writeTimes(path, times) {
  const rounded = Object.fromEntries(
    Object.entries(times).map(([k, v]) => [k, Math.round(v * 10) / 10]),
  );
  try {
    writeFileSync(`${path}.part`, `${JSON.stringify(rounded, null, 2)}\n`);
    renameSync(`${path}.part`, path);
  } catch {
    // Only the next run's order depends on it.
  }
}

/**
 * `units` (each `{ engine, key }`) longest first by `times[engine][key]`,
 * the last recorded seconds of each engine's units, across engines; units
 * with no time yet first, in their given order.
 */
export function orderUnits(units, times) {
  const secs = (u) => times[u.engine]?.[u.key] ?? Number.POSITIVE_INFINITY;
  return [...units].sort((a, b) => {
    const [x, y] = [secs(a), secs(b)];
    return x === y ? 0 : y > x ? 1 : -1;
  });
}

/**
 * One engine's times with the keys of deleted files dropped, and those of
 * a file this run ran (`ran`) that are not among `current`, its units on
 * that engine now (a file split into parts, merged back, or no longer run
 * on that engine). `exists` holds every scenario file's name.
 */
export function prunedTimes(times, { exists, ran, current }) {
  return Object.fromEntries(
    Object.entries(times).filter(([key]) => {
      const file = key.split("/")[0];
      return exists.has(file) && (!ran.has(file) || current.has(key));
    }),
  );
}

const skippedOn = (engine) => `skipped on ${ENGINES[engine]}`;
const tag = (engine, mixed) => (mixed ? ` [${engine}]` : "");

/**
 * The heading of one file's block on `engine` (its checks follow):
 * `secs` its units' total time, `parts` how many ran, `skipped` how many
 * the engine left out. In a run of both engines (`mixed`) it names the
 * engine.
 */
export function blockHeading(
  { name, title, engine, secs, parts, skipped },
  mixed,
) {
  const split =
    parts > 1 || skipped > 0
      ? ` in ${parts} ${parts === 1 ? "part" : "parts"}`
      : "";
  const left = skipped > 0 ? `, ${skipped} ${skippedOn(engine)}` : "";
  return `== ${name}${tag(engine, mixed)}: ${title} (${secs.toFixed(1)} s${split}${left})`;
}

/** The heading of a file none of whose units runs on `engine`. */
export const idleHeading = ({ name, title, engine }, mixed) =>
  `== ${name}${tag(engine, mixed)}: ${title} (${skippedOn(engine)})`;

const unitCount = (n) => `${n} ${n === 1 ? "unit" : "units"}`;
const tally = (checks) => {
  const count = (status) => checks.filter((c) => c.status === status).length;
  return `${checks.length} checks: ${count("PASS")} pass, ${count("PARTIAL")} partial, ${count("FAIL")} fail`;
};
const label = (plans) => plans.map((p) => ENGINES[p.engine]).join(" and ");

/**
 * The run's first line. `plans` holds one `{ engine, units, skipped }`
 * per engine run (units queued, units its engines leave out); `files`
 * the scenario files matched, `cap` and `engineCaps` the caps (budget.mjs
 * jobCaps), `free` the memory note. A one-engine run names the cap that
 * applies to it; a run of both names each engine's cap and the cap on all.
 */
export function headerLine(plans, { files, cap, engineCaps, free }) {
  const limit = (engine) => Math.min(cap, engineCaps[engine] ?? cap);
  const limits =
    plans.length === 1
      ? `${limit(plans[0].engine)}`
      : `${plans
          .filter(({ engine }) => limit(engine) < cap)
          .map(({ engine }) => `${limit(engine)} ${ENGINES[engine]} units and `)
          .join("")}${cap} in all`;
  const budget = `up to ${limits} at a time while ${FREE_FLOOR * 100}% of memory stays free`;
  if (plans.length === 1) {
    const [{ engine, units, skipped }] = plans;
    const left = skipped === 0 ? "" : ` (${skipped} ${skippedOn(engine)})`;
    return `${ENGINES[engine]}: ${files} scenario files, ${unitCount(units)}${left}, ${budget} (${ENGINE_MB[engine]} MB a unit; ${free})`;
  }
  const each = plans
    .map(
      ({ engine, units, skipped }) =>
        `${ENGINES[engine]} ${units}${skipped === 0 ? "" : `, ${skipped} skipped`}`,
    )
    .join("; ");
  const total = plans.reduce((sum, p) => sum + p.units, 0);
  const figures = plans
    .map(({ engine }) => `${ENGINE_MB[engine]} MB a ${ENGINES[engine]} unit`)
    .join(", ");
  return `${label(plans)}: ${files} scenario files, ${unitCount(total)} (${each}), ${budget} (${figures}; ${free})`;
}

/**
 * The run's closing lines. `plans` as for headerLine, each also with
 * `idle` (files with no unit on its engine) and `checks` (its checks,
 * each with a `status`); `peak` the most units that ran at once, `peaks`
 * the most of each engine, `wall` the run's seconds. A run of both
 * engines gives each engine's peak, a line per engine and one for both.
 */
export function totalsLines(plans, { files, peak, peaks = {}, wall }) {
  const idleNote = (idle) => (idle === 0 ? "" : ` (${idle} skipped)`);
  const each =
    plans.length === 1
      ? ""
      : ` (${plans.map(({ engine }) => `${ENGINES[engine]} ${peaks[engine] ?? 0}`).join(", ")})`;
  const time = `up to ${peak} at a time${each}, ${wall.toFixed(1)} s`;
  if (plans.length === 1) {
    const [{ engine, units, skipped, idle, checks }] = plans;
    const left = skipped === 0 ? "" : `, ${skipped} ${skippedOn(engine)}`;
    return [
      `(${unitCount(units)}${left}, ${time})`,
      `${ENGINES[engine]}: ${files} scenarios${idleNote(idle)}, ${tally(checks)}`,
    ];
  }
  const units = plans.reduce((sum, p) => sum + p.units, 0);
  const skipped = plans.reduce((sum, p) => sum + p.skipped, 0);
  return [
    `(${unitCount(units)}${skipped === 0 ? "" : `, ${skipped} skipped`}, ${time})`,
    ...plans.map(
      (p) =>
        `${ENGINES[p.engine]}: ${files} scenarios${idleNote(p.idle)}, ${unitCount(p.units)}${p.skipped === 0 ? "" : ` (${p.skipped} skipped)`}, ${tally(p.checks)}`,
    ),
    `${label(plans)}: ${tally(plans.flatMap((p) => p.checks))}`,
  ];
}
