// The scenario runner's arguments (run.mjs), in one table that the runner
// and verify-full.mjs both read: verify-full forwards to the runner only
// what this table accepts and calls `forward`.
//
// An option is `--NAME` (a flag) or `--NAME=VALUE`; `--engine` also takes
// its value as the next argument. Any other argument starting with `-` is
// refused; the rest are scenario-file filters (substrings of file names).

import { parseEngines } from "./queue.mjs";

/** Thrown for arguments the runner cannot take (exit 2). */
export class UsageError extends Error {}

/**
 * run.mjs's options by name: `value` names the value a `--NAME=VALUE`
 * option takes (none for a flag), `help` says what it does, `forward`
 * marks those verify-full passes on, and `internal` ones are what the
 * runner gives its own child processes (left out of the usage).
 */
export const RUN_OPTIONS = {
  "--help": { help: "print this and exit (-h too)" },
  "--smoke": { help: "the ~5 s smoke file only", forward: true },
  "--engine": {
    value: "NAME",
    help: "chrome (default), webkit or all (one queue); or --engine NAME",
  },
  "--webkit": { help: "as --engine=webkit" },
  "--jobs": {
    value: "N",
    help: "at most N Chrome units at once (default 4)",
    forward: true,
  },
  "--webkit-jobs": {
    value: "N",
    help: "at most N units in all (default 6, at least --jobs)",
    forward: true,
  },
  "--child": { value: "FILE", internal: true },
  "--part": { value: "N", internal: true },
  "--folders": { value: "JSON", internal: true },
  "--shapes": { value: "JSON", internal: true },
};

const isHelp = (arg) => arg === "--help" || arg === "-h";

/**
 * The option `arg` (starting with `-`) as `{ name, value, spec }`, value
 * undefined for a flag. Throws a UsageError for a name the table lacks,
 * a flag given a value or a valued option given none.
 */
export function runOption(arg, command = "run.mjs") {
  if (isHelp(arg)) return { name: "--help", spec: RUN_OPTIONS["--help"] };
  const eq = arg.indexOf("=");
  const name = eq === -1 ? arg : arg.slice(0, eq);
  const spec = Object.hasOwn(RUN_OPTIONS, name) ? RUN_OPTIONS[name] : null;
  if (spec === null) {
    throw new UsageError(
      `${command}: unknown option ${arg} (--help lists the options)`,
    );
  }
  if (spec.value === undefined && eq !== -1) {
    throw new UsageError(`${command}: ${name} takes no value, got ${arg}`);
  }
  if (spec.value !== undefined && eq === -1 && name !== "--engine") {
    throw new UsageError(
      `${command}: ${name} needs a value, as ${name}=${spec.value}`,
    );
  }
  return { name, value: eq === -1 ? undefined : arg.slice(eq + 1), spec };
}

/**
 * run.mjs's arguments `args`, KINETIC_ENGINE `envEngine` the engine when
 * none is given: `{ help: true }` when they ask for the usage (whatever
 * else they hold), else `{ help: false, engines, values, smoke, filters }`
 * (`values`: each valued option's value by its name less `--`, the last
 * given winning). Throws a UsageError for anything it cannot take.
 */
export function parseRunArgs(args, envEngine) {
  if (args.some(isHelp)) return { help: true };
  let parsed;
  try {
    parsed = parseEngines(args, envEngine);
  } catch (error) {
    throw new UsageError(`run.mjs: ${error.message}`);
  }
  const values = {};
  let smoke = false;
  const filters = [];
  for (const arg of parsed.rest) {
    if (!arg.startsWith("-")) {
      filters.push(arg);
      continue;
    }
    const { name, value } = runOption(arg);
    if (name === "--smoke") smoke = true;
    else values[name.slice(2)] = value;
  }
  return { help: false, engines: parsed.engines, values, smoke, filters };
}

/** The lines listing `options` (a RUN_OPTIONS-shaped object) for a usage. */
export function optionLines(options) {
  const shown = Object.entries(options).filter(([, spec]) => !spec.internal);
  const labels = shown.map(([name, spec]) =>
    spec.value === undefined ? name : `${name}=${spec.value}`,
  );
  const width = Math.max(...labels.map((l) => l.length));
  return shown.map(
    ([, spec], i) => `  ${labels[i].padEnd(width)}  ${spec.help}`,
  );
}

/** run.mjs's usage. */
export const RUN_USAGE = [
  "Usage: node scripts/scenarios/run.mjs [OPTION...] [FILTER...]",
  "",
  "Runs the scenario files (scripts/scenarios/*.scenario.mjs) whose name",
  "contains a FILTER, or every one; build the player first (npm run verify",
  "builds, then runs this). docs/verify-player.md has the details.",
  "",
  ...optionLines(RUN_OPTIONS),
  "",
  "KINETIC_ENGINE, KINETIC_SCENARIO_JOBS and KINETIC_SCENARIO_WEBKIT_JOBS",
  "set the engine and the two caps too.",
].join("\n");
