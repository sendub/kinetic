// Stable ids on re-conversion (docs/plan.md Phase 61 item 15;
// docs/extracting.md, "Re-converting: stable ids"). The Ren'Py demo is
// converted, a reader goes into a route and the player saves the place;
// then the script gains a line near the start and one in that route, and
// is converted again with `kinetic extract --previous` naming the first
// folder. The reader's saved state record (openGame's `savedState`)
// opens the new folder on the same line, inside the same route, and
// Space reads on to the route's new line. Converted again without
// `--previous`, the saved id would name another line.

import { execFileSync } from "node:child_process";
import {
  copyFileSync,
  cpSync,
  existsSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { join, resolve } from "node:path";
import { openGame } from "../testing/kinetic.mjs";
import { engine, playerDir, repoRoot, scenarioRoot } from "./harness.mjs";

export const title =
  "stable ids: a place saved in a converted game opens on the same line, in the same route, after converting again with --previous";

const KINETIC = join(repoRoot, ".venv", "bin", "kinetic");
const DEMO_GAME = join(repoRoot, "fixtures", "renpy_demo");
const ROUTE_LINE = "The gravel sounds louder at night.";
const ADDED_START = "The harbour lights are out tonight.";
const ADDED_ROUTE = "A gull calls over the harbour.";

/** Runs `kinetic extract` with `args`; throws with its output on failure. */
function extract(args) {
  try {
    execFileSync(KINETIC, ["extract", ...args], {
      cwd: repoRoot,
      stdio: "pipe",
      maxBuffer: 64 * 1024 * 1024,
    });
  } catch (error) {
    throw new Error(
      `kinetic extract ${args.join(" ")} failed:\n${error.stdout ?? ""}${error.stderr ?? error}`,
    );
  }
}

/** A copy of the demo game with the two lines added to its script. */
function changedGame(dir) {
  cpSync(DEMO_GAME, dir, { recursive: true });
  const script = join(dir, "game", "script.rpy");
  const text = readFileSync(script, "utf8");
  const changed = text
    .replace(
      '    a "Welcome to the house."\n',
      `    a "Welcome to the house."\n    a "${ADDED_START}"\n`,
    )
    .replace(
      `            g "${ROUTE_LINE}"\n`,
      `            g "${ROUTE_LINE}"\n            "${ADDED_ROUTE}"\n`,
    );
  if (!changed.includes(ADDED_START) || !changed.includes(ADDED_ROUTE)) {
    throw new Error("the demo script no longer has the lines to add after");
  }
  writeFileSync(script, changed);
}

/** Copies the built player into a converted folder. */
function addPlayer(folder) {
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(playerDir, "dist", file), join(folder, file));
  }
}

const readManifest = (folder) =>
  JSON.parse(readFileSync(join(folder, "manifest.json"), "utf8"));

/** Polls `read()` until `ready(value)` or 5 s pass; the last value. */
async function settle(read, ready) {
  const until = Date.now() + 5000;
  for (;;) {
    const value = await read();
    if (ready(value) || Date.now() >= until) return value;
    await new Promise((done) => setTimeout(done, 50));
  }
}

export default async function ({ check }) {
  if (!existsSync(KINETIC)) {
    check(
      "the converter is installed (.venv/bin/kinetic; AGENTS.md, Commands)",
      false,
    );
    return;
  }
  const root = resolve(scenarioRoot, "stableids");
  rmSync(root, { recursive: true, force: true });
  const oldFolder = join(root, "old");
  const newFolder = join(root, "new");
  const freshFolder = join(root, "fresh");
  const game = join(root, "renpy_demo");
  extract([DEMO_GAME, oldFolder]);
  changedGame(game);
  extract([game, newFolder, "--previous", oldFolder]);
  extract([game, freshFolder]);
  addPlayer(oldFolder);
  addPlayer(newFolder);
  const before = readManifest(oldFolder);
  const after = readManifest(newFolder);
  const fresh = readManifest(freshFolder);
  const textOf = (manifest, id) =>
    manifest.items.find((item) => item.id === id)?.text;

  const opened = [];
  const errors = [];
  try {
    // A reader of the first conversion goes into the garden route.
    const reader = await openGame(oldFolder, {
      engine,
      log: null,
      playAll: false,
    });
    opened.push(reader);
    await reader.spaceUntil((now) => now.choice !== null);
    const inRoute = await reader.pickRoute(2);
    const saved = await settle(
      () => reader.savedState(),
      (record) => record?.ctx?.lastShown === inRoute.id,
    );
    const frame = saved?.ctx?.stack?.at(-1);
    check(
      "the first conversion saves the reader's place inside the garden route",
      inRoute.text === ROUTE_LINE &&
        saved?.ctx?.lastShown === inRoute.id &&
        frame !== undefined,
      { inRoute, saved },
    );
    errors.push(...reader.errors());
    await reader.close();
    opened.pop();

    const decision = after.branches?.find((b) => b.id === frame?.decision);
    check(
      "the second conversion keeps the saved line's id on that line, and the decision and route ids the record names",
      textOf(after, saved?.ctx?.lastShown) === ROUTE_LINE &&
        decision?.routes.some((route) => route.id === frame?.route),
      { saved: saved?.ctx, decisions: after.branches?.map((b) => b.id) },
    );
    const added = after.items.filter(
      (item) => !before.items.some((old) => old.id === item.id),
    );
    check(
      "only the two added lines have new ids, none of them one the first folder used",
      added.map((item) => item.text).join("|") ===
        `${ADDED_START}|${ADDED_ROUTE}` &&
        before.items.every(
          (old) => textOf(after, old.id) === old.text || old.text === undefined,
        ),
      added,
    );
    check(
      "converted again without --previous, the saved id names another line",
      textOf(fresh, saved?.ctx?.lastShown) !== ROUTE_LINE,
      {
        id: saved?.ctx?.lastShown,
        there: textOf(fresh, saved?.ctx?.lastShown),
      },
    );

    // The same record opens the second conversion on that line.
    const resumed = await openGame(newFolder, {
      engine,
      log: null,
      playAll: false,
      savedState: saved,
    });
    opened.push(resumed);
    const at = await resumed.current();
    check(
      "the saved record opens the second conversion on the same line",
      at.id === saved?.ctx?.lastShown && at.text === ROUTE_LINE,
      at,
    );
    await resumed.press("Space");
    const next = await resumed.waitForItem(
      (now) => now.id !== at.id || now.choice !== null,
    );
    check(
      "Space reads on inside the route, to its new line",
      next.text === ADDED_ROUTE && next.choice === null,
      next,
    );
    const joined = await resumed.spaceUntil(
      (now) => now.text === "The night settles over the house.",
    );
    check(
      "the route ends and the story goes on where the routes meet",
      joined.choice === null,
      joined,
    );
    errors.push(...resumed.errors());
  } finally {
    for (const handle of opened) await handle.close();
  }
  check("errors() stayed empty in every open", errors.length === 0, errors);
}
