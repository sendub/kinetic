// Which engines a scenario unit runs on (docs/plan.md Phase 62 item 6). A
// scenario file may export `engines` (e.g. `["chrome"]`), and a part may
// carry its own (`runsOn(engines, part)` in the file's `parts`), the part's
// winning over the file's; with neither, a unit runs on both. run.mjs plans
// each file's units for an engine with planUnits and skips the rest, so a
// queue can mix engines unit by unit. No browser here: engines.test.mjs
// drives it with plain modules.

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
