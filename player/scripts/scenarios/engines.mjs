// Which engines a scenario unit runs on (docs/plan.md Phase 62 item 6). A
// scenario file may export `engines` (e.g. `["chrome"]`), and a part may
// carry its own (`runsOn(engines, part)` in the file's `parts`), the part's
// winning over the file's; with neither, a unit runs on both. run.mjs plans
// each file's units for an engine with planUnits and skips the rest, so a
// queue can mix engines unit by unit. No browser here: engines.test.mjs
// drives it with plain modules.
//
// A run of both engines plans every unit from one load of each file (made
// with KINETIC_ENGINE unset), so a file's `parts` must be the same list on
// every engine: an engine-only part is `runsOn(["webkit"], part)`, never
// left out of the list by the engine at load (Phase 62 item 8b: a part
// spread in only `onWebKit` never ran in a mixed run, and shifted the
// indexes of the parts after it). readShapes loads the files once per
// engine, in child processes, and refuseEngineShapes stops the run, naming
// the file, when they differ.

import { fork } from "node:child_process";

/** Every engine, the default for a file or part that names none. */
export const ALL_ENGINES = ["chrome", "webkit"];
/** Each engine's name in the runner's output. */
export const ENGINES = { chrome: "Chrome", webkit: "WebKit" };

/** `part`, run only on `engines` whatever its file exports. */
export function runsOn(engines, part) {
  part.engines = engines;
  return part;
}

/**
 * The units of scenario module `mod` (file name `name`) on `engine`: one
 * per part, or one for a default function, in part order, each `{ part,
 * key }` (`part` the index in `parts`, undefined for a default function),
 * and how many of them its engines leave out. Throws on an `engines` that
 * is not a non-empty list of known engines, so a typo cannot skip a unit
 * everywhere.
 */
export function planUnits(name, mod, engine) {
  const fileEngines = checked(name, mod.engines);
  const parts = Array.isArray(mod.parts) ? mod.parts : [null];
  const units = [];
  let skipped = 0;
  parts.forEach((part, index) => {
    const label = part === null ? name : `${name}/${part.name || index}`;
    const engines = checked(label, part?.engines) ?? fileEngines ?? ALL_ENGINES;
    if (!engines.includes(engine)) {
      skipped += 1;
      return;
    }
    units.push({ part: part === null ? undefined : index, key: label });
  });
  return { units, skipped };
}

function checked(label, engines) {
  if (engines === undefined) return undefined;
  if (
    !Array.isArray(engines) ||
    engines.length === 0 ||
    !engines.every((e) => ALL_ENGINES.includes(e))
  ) {
    throw new Error(
      `${label}: engines must be a non-empty list of ${ALL_ENGINES.join(", ")}, got ${JSON.stringify(engines)}`,
    );
  }
  return engines;
}

/**
 * What planUnits reads of scenario module `mod`: the file's engines and
 * each part's name (its index when anonymous) and engines; `parts` null
 * for a default function.
 */
export function partShape(mod) {
  return {
    engines: mod.engines ?? null,
    parts: Array.isArray(mod.parts)
      ? mod.parts.map((part, index) => ({
          name: part.name || String(index),
          engines: part.engines ?? null,
        }))
      : null,
  };
}

/**
 * Each engine's shapes of scenario files `files` (names in the scenario
 * folder), as `{ engine: { file: partShape } }`: `script` (run.mjs) with
 * `--shapes` loads them in a child per engine with that KINETIC_ENGINE,
 * since a module is loaded once per process. Rejects with a child's output
 * when one fails to report.
 */
export function readShapes(script, files) {
  return Promise.all(
    ALL_ENGINES.map(
      (engine) =>
        new Promise((resolve, reject) => {
          const child = fork(script, [`--shapes=${JSON.stringify(files)}`], {
            silent: true,
            env: { ...process.env, KINETIC_ENGINE: engine },
          });
          const chunks = [];
          child.stdout.on("data", (d) => chunks.push(d));
          child.stderr.on("data", (d) => chunks.push(d));
          let shapes = null;
          child.on("message", (m) => {
            shapes = m;
          });
          child.on("close", (code) => {
            if (shapes !== null) resolve([engine, shapes]);
            else
              reject(
                new Error(
                  `loading the scenario files on ${engine} failed (exit ${code}):\n${Buffer.concat(chunks)}`,
                ),
              );
          });
        }),
    ),
  ).then(Object.fromEntries);
}

/**
 * Throws, naming each file, when `shapes` (readShapes's) give a file other
 * parts or engines on one engine than on another.
 */
export function refuseEngineShapes(shapes) {
  const [first, ...others] = Object.keys(shapes);
  const problems = [];
  for (const file of Object.keys(shapes[first])) {
    const engine = others.find(
      (e) =>
        JSON.stringify(shapes[e][file]) !== JSON.stringify(shapes[first][file]),
    );
    if (engine === undefined) continue;
    problems.push(
      `${file}: its parts differ between engines (${difference({
        [first]: shapes[first][file],
        [engine]: shapes[engine][file],
      })}). A run of both engines plans every unit from one load, so a part for one engine must be in the list on every engine, as runsOn(engines, part) (engines.mjs), not left out by the engine at load.`,
    );
  }
  if (problems.length > 0) throw new Error(problems.join("\n"));
}

/** Where two engines' shapes of one file first differ, in words. */
function difference(pair) {
  const [[a, one], [b, two]] = Object.entries(pair);
  const said = (x) =>
    x === undefined
      ? "none"
      : x.engines === null
        ? x.name
        : `${x.name} [${x.engines.join(", ")}]`;
  if (JSON.stringify(one.engines) !== JSON.stringify(two.engines)) {
    return `file engines ${JSON.stringify(one.engines)} on ${a}, ${JSON.stringify(two.engines)} on ${b}`;
  }
  if (one.parts === null || two.parts === null) {
    const kind = (x) => (x.parts === null ? "a default function" : "parts");
    return `${kind(one)} on ${a}, ${kind(two)} on ${b}`;
  }
  const longest = Math.max(one.parts.length, two.parts.length);
  const at = Array.from({ length: longest }).findIndex(
    (_, i) => JSON.stringify(one.parts[i]) !== JSON.stringify(two.parts[i]),
  );
  return `${one.parts.length} parts on ${a}, ${two.parts.length} on ${b}; part ${at} is ${said(one.parts[at])} on ${a}, ${said(two.parts[at])} on ${b}`;
}
