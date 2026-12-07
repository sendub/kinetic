// The scenario runner's memory budget and lock (docs/plan.md Phase 62
// item 3). run.mjs hands runQueue its units, each naming its engine, and
// a function that runs one; runQueue starts them in order while memory
// allows, at most `cap` at a time and at most `engineCaps[engine]` of one
// engine (item 9b: 4 Chrome units, 6 in all). acquireLock keeps two runs from one
// checkout from stacking. Memory, time and process checks are injectable,
// so budget.test.mjs drives all of it with fakes.
import { execFile } from "node:child_process";
import { linkSync, readFileSync, unlinkSync, writeFileSync } from "node:fs";
import { freemem, platform, totalmem } from "node:os";

/** What one unit of each engine is counted at, in MB (Phase 62's figures). */
export const ENGINE_MB = { chrome: 800, webkit: 200 };
/** The share of memory that must stay free after a unit starts. */
export const FREE_FLOOR = 0.2;
/** The default cap on Chrome units (`--jobs`). */
export const DEFAULT_CAP = 4;
/** The default cap on all units together (`--webkit-jobs`). */
export const DEFAULT_WEBKIT_CAP = 6;
/** How often a wait (on memory, or on the lock) says so. */
export const SAY_EVERY_MS = 10000;
/** How often a wait re-reads free memory, or the lock. */
export const POLL_MS = 1000;
// How long a started unit counts at its figure on top of the reading. The
// reading already holds a running unit's memory once its browser is up, so
// counting every running unit at its figure would count most of them
// twice: four Chrome units could never run together with 55% of 16 GB
// free. Counting none would let units started a moment ago, whose browser
// has not loaded yet, be missed, and every slot fill at once on one
// reading. A unit's first browser and page are up within a few seconds,
// so 15 s, with margin, counts it until the reading holds it. A unit that
// opens more browsers later grows past that; the next start's fresh
// reading sees it, and the 20% floor (3.3 GB of 16 GB) is the margin
// meanwhile.
export const SETTLE_MS = 15000;

const MB = 1024 * 1024;
const gb = (bytes) => `${(bytes / 1024 / MB).toFixed(1)} GB`;
const pct = (part, whole) => `${Math.round((100 * part) / whole)}%`;

/**
 * Free and total memory in bytes, read now: on macOS the free percentage
 * `memory_pressure` reports (the figure the shared-Mac rule reads) times
 * the total, elsewhere os.freemem(). Null when macOS's reading fails
 * (os.freemem() there counts only unused pages, far below what is free).
 */
export function readMemory() {
  const total = totalmem();
  if (platform() !== "darwin") {
    return Promise.resolve({ free: freemem(), total });
  }
  return new Promise((resolve) => {
    execFile("memory_pressure", { timeout: 30000 }, (error, stdout) => {
      const found = /System-wide memory free percentage:\s*(\d+)%/.exec(
        error ? "" : stdout,
      );
      resolve(found ? { free: (Number(found[1]) / 100) * total, total } : null);
    });
  });
}

/**
 * runQueue's caps from `jobs` (`--jobs`, the Chrome cap) and `webkitJobs`
 * (`--webkit-jobs`, the cap on all units, so the units past `jobs` are
 * WebKit ones; undefined when not given): `{ cap, engineCaps }`. A WebKit
 * unit weighs a quarter of a Chrome one and mostly waits, so up to
 * DEFAULT_WEBKIT_CAP run in all (item 9's trial: free memory never under
 * 40% at 4). `jobs` 1 keeps a run serial unless `webkitJobs` is given, and
 * the cap on all units is never below the Chrome cap, so `--jobs=8` alone
 * still runs 8 Chrome units.
 */
export function jobCaps(jobs = DEFAULT_CAP, webkitJobs = undefined) {
  const all = webkitJobs ?? (jobs === 1 ? 1 : DEFAULT_WEBKIT_CAP);
  return { cap: Math.max(jobs, all), engineCaps: { chrome: jobs } };
}

/**
 * Start `queue`'s units in order, each once memory allows, fewer than
 * `cap` run and fewer than `engineCaps[engine]` of its engine run (an
 * engine not named has only `cap`), and resolve, once every started unit
 * has finished, with the most that ran at once (`peak`) and the most of
 * each engine (`peaks`). A unit starts only while free memory, less its
 * figure and the figures of units started within SETTLE_MS, stays above
 * FREE_FLOOR of the total; when none is running it needs only more than
 * FREE_FLOOR free (the shared-Mac rule for one heavy job), so a unit whose
 * figure alone would cross the floor still runs alone. Until then it
 * waits, saying so every SAY_EVERY_MS, however long that takes. Units keep
 * their order: a later, lighter unit never passes one waiting on memory.
 * Only a head held by its engine's cap alone is passed, by the first unit
 * behind it whose engine has room. Emptying `queue` (Ctrl-C) starts nothing more. A null reading leaves
 * only the cap, with one line saying so.
 */
export async function runQueue(
  queue,
  {
    cap,
    engineCaps = {},
    run,
    engineOf = (unit) => unit.engine,
    nameOf = (unit) => unit.key,
    read = readMemory,
    say = console.log,
    now = Date.now,
  },
) {
  const running = new Map(); // unit -> the time it started
  let peak = 0;
  const peaks = {};
  let failure = null;
  let ended = () => {};
  let unknownSaid = false;
  let nextSay = null; // while a unit waits on memory

  const figure = (unit) => ENGINE_MB[engineOf(unit)] * MB;
  const ofEngine = (engine) =>
    [...running.keys()].filter((u) => engineOf(u) === engine).length;
  const hasRoom = (unit) =>
    ofEngine(engineOf(unit)) < (engineCaps[engineOf(unit)] ?? cap);
  const start = (unit) => {
    nextSay = null;
    queue.splice(queue.indexOf(unit), 1);
    running.set(unit, now());
    peak = Math.max(peak, running.size);
    const engine = engineOf(unit);
    peaks[engine] = Math.max(peaks[engine] ?? 0, ofEngine(engine));
    Promise.resolve()
      .then(() => run(unit))
      .catch((error) => {
        failure ??= error;
      })
      .finally(() => {
        running.delete(unit);
        ended();
      });
  };
  // Resolves when a unit ends, or after `ms` when given.
  const nextEnd = (ms) =>
    new Promise((resolve) => {
      ended = resolve;
      if (ms !== undefined) setTimeout(resolve, ms);
    });

  // The head of the queue goes first whenever it can. When only its
  // engine's cap holds it (4 Chrome units running, fewer than 6 in all),
  // the first unit behind it whose engine has room (a WebKit unit) starts
  // in its place: filling those slots is what the second cap is for, and
  // the head could not start anyway until a unit of its own engine ends
  // (it then counts the passer's figure while that settles, 200 MB). When
  // memory holds the head, nothing passes it, so a stream of lighter units
  // cannot keep a heavy one waiting for good.
  const passer = () => queue.find(hasRoom);
  while (queue.length > 0) {
    if (running.size >= cap) {
      await nextEnd();
      continue;
    }
    const unit = queue[0];
    const memory = await read();
    if (queue[0] !== unit) continue; // emptied while reading
    if (memory === null) {
      if (!unknownSaid) say("free memory unknown; only the job cap applies");
      unknownSaid = true;
      const next = passer();
      if (next === undefined) await nextEnd();
      else start(next);
      continue;
    }
    const floor = FREE_FLOOR * memory.total;
    const t = now();
    const starting = [...running].filter(([, at]) => t - at < SETTLE_MS);
    const others = starting.reduce((sum, [u]) => sum + figure(u), 0);
    const fits = (u) =>
      memory.free - others - (running.size === 0 ? 0 : figure(u)) > floor;
    if (fits(unit)) {
      const next = passer();
      if (next === undefined) await nextEnd();
      else if (fits(next)) start(next);
      else await nextEnd(POLL_MS);
      continue;
    }
    // A stalled run (nothing running) says so at once.
    nextSay ??= running.size === 0 ? t : t + SAY_EVERY_MS;
    if (t >= nextSay) {
      nextSay = t + SAY_EVERY_MS;
      const after =
        running.size === 0
          ? "free"
          : `left after its ${ENGINE_MB[engineOf(unit)]} MB${
              starting.length === 0
                ? ""
                : ` and ${gb(others)} for ${starting.length} just started`
            }`;
      say(
        `waiting for memory to start ${nameOf(unit)}: ${pct(memory.free, memory.total)} free (${gb(memory.free)} of ${gb(memory.total)}), needs more than ${pct(floor, memory.total)} (${gb(floor)}) ${after}; ${running.size} running`,
      );
    }
    await nextEnd(POLL_MS);
  }
  while (running.size > 0) await nextEnd();
  if (failure !== null) throw failure;
  return { peak, peaks };
}

/** Whether process `pid` is alive (EPERM: alive, someone else's). */
export function processAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch (error) {
    return error.code === "EPERM";
  }
}

/**
 * Hold the lock file at `path` (pid and start time, JSON), waiting while a
 * live process holds it and saying who every SAY_EVERY_MS; a lock whose
 * process has gone (or that is not a lock) is taken over. Resolves with
 * a function that removes the lock if it is still this process's. Each
 * try writes the lock whole to a file of this process's own and
 * hard-links it into place, which fails if the lock exists, so a reader
 * never sees half a lock.
 */
export async function acquireLock(
  path,
  {
    pid = process.pid,
    alive = processAlive,
    say = console.log,
    now = Date.now,
  } = {},
) {
  const mine = JSON.stringify({ pid, started: new Date(now()).toISOString() });
  const part = `${path}.${pid}`;
  let waitStarted = null;
  let lastSaid = null;
  for (;;) {
    writeFileSync(part, `${mine}\n`);
    try {
      linkSync(part, path);
      break;
    } catch (error) {
      if (error.code !== "EEXIST") throw error;
    } finally {
      unlinkSync(part);
    }
    let text;
    try {
      text = readFileSync(path, "utf8");
    } catch {
      // Gone since the link failed: try again at once.
      continue;
    }
    let holder = null;
    try {
      holder = JSON.parse(text);
    } catch {}
    if (!Number.isInteger(holder?.pid) || !alive(holder.pid)) {
      // Two runs taking over one dead lock in the same instant could both
      // win; a dead lock is rare and such a tie rarer.
      try {
        unlinkSync(path);
      } catch {}
      continue;
    }
    const t = now();
    waitStarted ??= t;
    if (lastSaid === null || t - lastSaid >= SAY_EVERY_MS) {
      lastSaid = t;
      say(
        `waiting for ${path}: held by pid ${holder.pid} since ${holder.started} (${Math.round((t - waitStarted) / 1000)} s so far)`,
      );
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
  return () => {
    try {
      if (readFileSync(path, "utf8").trim() === mine) unlinkSync(path);
    } catch {}
  };
}
