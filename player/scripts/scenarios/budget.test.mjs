// budget.mjs: the scenario runner's memory budget and lock, with a fake
// memory reading, fake timers and fake units (no browser).
import { spawnSync } from "node:child_process";
import {
  existsSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  acquireLock,
  jobCaps,
  POLL_MS,
  processAlive,
  readMemory,
  runQueue,
  SAY_EVERY_MS,
  SETTLE_MS,
} from "./budget.mjs";

const MB = 1024 * 1024;
const TOTAL = 16384 * MB;
const FLOOR = 0.2 * TOTAL;

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

/**
 * A queue of fake units with the given engines (or the units themselves),
 * a memory reading the test sets, and the scheduler running over them. `started` lists the keys in
 * start order; `finish(key)` ends a unit.
 */
function harness(
  engines,
  { cap = 4, engineCaps = {}, free = 12000 * MB } = {},
) {
  const memory = { free, total: TOTAL };
  const queue = engines.map((engine, i) =>
    typeof engine === "string" ? { engine, key: `u${i}` } : engine,
  );
  const started = [];
  const ends = new Map();
  const said = [];
  const done = runQueue(queue, {
    cap,
    engineCaps,
    run: (unit) =>
      new Promise((resolve) => {
        started.push(unit.key);
        ends.set(unit.key, resolve);
      }),
    read: async () => (memory.free === null ? null : { ...memory }),
    say: (line) => said.push(line),
  });
  const finish = (key) => ends.get(key)();
  const finishAll = async () => {
    while (ends.size > 0 || queue.length > 0) {
      for (const [key, end] of ends) {
        ends.delete(key);
        end();
      }
      await vi.advanceTimersByTimeAsync(POLL_MS);
    }
  };
  return { memory, queue, started, said, done, finish, finishAll, ends };
}

const tick = (ms = 0) => vi.advanceTimersByTimeAsync(ms);

describe("runQueue", () => {
  it("never runs more than the cap", async () => {
    const h = harness(Array(6).fill("webkit"), { cap: 2 });
    await tick();
    expect(h.started).toEqual(["u0", "u1"]);
    await tick(60000);
    expect(h.started).toEqual(["u0", "u1"]);
    h.finish("u1");
    await tick();
    expect(h.started).toEqual(["u0", "u1", "u2"]);
    await h.finishAll();
    expect((await h.done).peak).toBe(2);
  });

  it("holds a unit while starting it would leave 20% or less free", async () => {
    const h = harness(["chrome", "chrome"], { free: FLOOR + 500 * MB });
    await tick();
    expect(h.started).toEqual(["u0"]);
    // Past the settle time u0 is in the reading, but 500 MB less u1's
    // 800 MB still crosses the floor.
    await tick(SETTLE_MS * 2);
    expect(h.started).toEqual(["u0"]);
    h.memory.free = FLOOR + 801 * MB;
    await tick(POLL_MS);
    expect(h.started).toEqual(["u0", "u1"]);
    await h.finishAll();
    expect((await h.done).peak).toBe(2);
  });

  it("counts each unit at its engine's figure", async () => {
    // 1000 MB above the floor: one Chrome unit just started (800 MB)
    // leaves no room for another, but four WebKit units (200 MB each) fit.
    const chrome = harness(Array(5).fill("chrome"), {
      cap: 8,
      free: FLOOR + 1000 * MB,
    });
    await tick();
    expect(chrome.started).toEqual(["u0"]);
    await chrome.finishAll();

    const webkit = harness(Array(6).fill("webkit"), {
      cap: 8,
      free: FLOOR + 1000 * MB,
    });
    await tick();
    expect(webkit.started).toEqual(["u0", "u1", "u2", "u3"]);
    await webkit.finishAll();
    expect((await webkit.done).peak).toBe(4);
  });

  it("counts a started unit on top of the reading only until it settles", async () => {
    const h = harness(["chrome", "chrome"], { free: FLOOR + 1000 * MB });
    await tick();
    expect(h.started).toEqual(["u0"]);
    await tick(SETTLE_MS - 2 * POLL_MS);
    expect(h.started).toEqual(["u0"]);
    await tick(2 * POLL_MS);
    expect(h.started).toEqual(["u0", "u1"]);
    await h.finishAll();
  });

  it("starts four Chrome units together with 55% of 16 GB free", async () => {
    const h = harness(Array(4).fill("chrome"), { free: 0.55 * TOTAL });
    await tick();
    expect(h.started).toHaveLength(4);
    await h.finishAll();
    expect((await h.done).peak).toBe(4);
  });

  it("keeps the queue's order: a lighter unit does not pass a waiting one", async () => {
    const h = harness(["chrome", "chrome", "webkit"], {
      free: FLOOR + 900 * MB,
    });
    await tick();
    expect(h.started).toEqual(["u0"]);
    await h.finishAll();
    expect(h.started).toEqual(["u0", "u1", "u2"]);
  });

  it("says every 10 s that a unit waits on memory", async () => {
    const h = harness(["chrome", "chrome"], { free: FLOOR + 100 * MB });
    await tick();
    expect(h.said).toEqual([]);
    await tick(SAY_EVERY_MS);
    expect(h.said).toHaveLength(1);
    expect(h.said[0]).toBe(
      "waiting for memory to start u1: 21% free (3.3 GB of 16.0 GB), needs more than 20% (3.2 GB) left after its 800 MB and 0.8 GB for 1 just started; 1 running",
    );
    await tick(SAY_EVERY_MS);
    expect(h.said).toHaveLength(2);
    expect(h.said[1]).toMatch(/left after its 800 MB; 1 running$/);
    h.memory.free = TOTAL;
    await h.finishAll();
  });

  it("with nothing running, waits for more than 20% free and then starts one", async () => {
    const h = harness(["chrome"], { free: 0.18 * TOTAL });
    await tick();
    expect(h.started).toEqual([]);
    expect(h.said).toHaveLength(1);
    expect(h.said[0]).toMatch(/needs more than 20% .* free; 0 running$/);
    await tick(10 * 60000);
    expect(h.started).toEqual([]);
    expect(h.said.length).toBeGreaterThanOrEqual(60);
    // Only the floor: the lone unit's own figure does not count, so a run
    // always goes on once the machine is back above 20%.
    h.memory.free = FLOOR + 1 * MB;
    await tick(POLL_MS);
    expect(h.started).toEqual(["u0"]);
    await h.finishAll();
    expect((await h.done).peak).toBe(1);
  });

  it("applies only the cap when memory cannot be read", async () => {
    const h = harness(Array(5).fill("chrome"), { cap: 3, free: null });
    await tick();
    expect(h.started).toEqual(["u0", "u1", "u2"]);
    expect(h.said).toEqual(["free memory unknown; only the job cap applies"]);
    await h.finishAll();
    expect((await h.done).peak).toBe(3);
  });

  it("starts nothing more once the queue is emptied", async () => {
    const h = harness(Array(4).fill("webkit"), { cap: 1 });
    await tick();
    h.queue.length = 0;
    h.finish("u0");
    await tick();
    expect(h.started).toEqual(["u0"]);
    expect((await h.done).peak).toBe(1);
  });

  it("rejects with a unit's error once the others have finished", async () => {
    let endSecond;
    const done = runQueue(
      [
        { engine: "webkit", key: "a" },
        { engine: "webkit", key: "b" },
      ],
      {
        cap: 2,
        run: (unit) =>
          unit.key === "a"
            ? Promise.reject(new Error("boom"))
            : new Promise((resolve) => {
                endSecond = resolve;
              }),
        read: async () => ({ free: TOTAL, total: TOTAL }),
        say: () => {},
      },
    );
    const settled = vi.fn();
    done.catch(settled);
    await tick();
    expect(settled).not.toHaveBeenCalled();
    endSecond();
    await tick();
    expect(settled).toHaveBeenCalledWith(new Error("boom"));
  });
});

describe("the two caps", () => {
  const caps = jobCaps(); // 4 Chrome units, 6 in all
  // n units of `engine`, keyed c0.. or w0.. from `from`.
  const ofEach = (n, engine, from = 0) =>
    Array.from({ length: n }, (_, i) => ({
      engine,
      key: `${engine[0]}${i + from}`,
    }));

  it("are 4 Chrome units and 6 in all by default; --jobs=1 alone is serial", () => {
    expect(caps).toEqual({ cap: 6, engineCaps: { chrome: 4 } });
    expect(jobCaps(1)).toEqual({ cap: 1, engineCaps: { chrome: 1 } });
    expect(jobCaps(1, 6)).toEqual({ cap: 6, engineCaps: { chrome: 1 } });
    expect(jobCaps(2, 3)).toEqual({ cap: 3, engineCaps: { chrome: 2 } });
    // The cap on all units is never below the Chrome cap.
    expect(jobCaps(8)).toEqual({ cap: 8, engineCaps: { chrome: 8 } });
  });

  it("run at most 4 Chrome units, and WebKit units up to 6 in all", async () => {
    const h = harness([...ofEach(6, "chrome"), ...ofEach(3, "webkit")], caps);
    await tick();
    // c4 is held by the Chrome cap alone, so w0 and w1 pass it.
    expect(h.started).toEqual(["c0", "c1", "c2", "c3", "w0", "w1"]);
    h.finish("w0");
    await tick();
    // A WebKit slot: c4 still cannot start, w2 takes it.
    expect(h.started.slice(6)).toEqual(["w2"]);
    h.finish("c0");
    await tick();
    expect(h.started.slice(7)).toEqual(["c4"]);
    await h.finishAll();
    const { peak, peaks } = await h.done;
    expect(peak).toBe(6);
    expect(peaks).toEqual({ chrome: 4, webkit: 2 });
  });

  it("hold a Chrome unit while 6 run in all, though fewer than 4 are Chrome", async () => {
    const h = harness([...ofEach(6, "webkit"), ...ofEach(2, "chrome")], caps);
    await tick();
    expect(h.started).toEqual(["w0", "w1", "w2", "w3", "w4", "w5"]);
    await tick(60000);
    expect(h.started).toHaveLength(6);
    h.finish("w0");
    await tick();
    expect(h.started.slice(6)).toEqual(["c0"]);
    await h.finishAll();
    const { peak, peaks } = await h.done;
    expect(peak).toBe(6);
    expect(peaks.webkit).toBe(6);
  });

  it("run up to 6 WebKit units in a WebKit-only run", async () => {
    const h = harness(ofEach(8, "webkit"), caps);
    await tick();
    expect(h.started).toHaveLength(6);
    await h.finishAll();
    expect((await h.done).peak).toBe(6);
  });

  it("keep --jobs=1 serial across both engines", async () => {
    const h = harness(
      [...ofEach(2, "chrome"), ...ofEach(2, "webkit")],
      jobCaps(1),
    );
    await tick();
    expect(h.started).toEqual(["c0"]);
    await h.finishAll();
    expect(h.started).toEqual(["c0", "c1", "w0", "w1"]);
    expect((await h.done).peak).toBe(1);
  });

  it("let no unit pass a Chrome unit that memory holds", async () => {
    const h = harness([...ofEach(5, "chrome"), ...ofEach(2, "webkit")], caps);
    await tick();
    expect(h.started).toEqual(["c0", "c1", "c2", "c3", "w0", "w1"]);
    h.finish("w0");
    h.finish("w1");
    h.queue.push(...ofEach(1, "webkit", 2));
    // Settled, and only 500 MB above the floor: c4 (800 MB) does not fit,
    // though w2 (200 MB) would; c4 is held by memory as well as the cap.
    h.memory.free = FLOOR + 500 * MB;
    await tick(SETTLE_MS);
    expect(h.started).toHaveLength(6);
    // A Chrome slot frees, but memory still holds c4, and w2 stays behind.
    h.finish("c0");
    await tick(SAY_EVERY_MS);
    expect(h.started).toHaveLength(6);
    expect(h.said.at(-1)).toMatch(/^waiting for memory to start c4: /);
    h.memory.free = TOTAL;
    await tick(POLL_MS);
    expect(h.started.slice(6)).toEqual(["c4", "w2"]);
    await h.finishAll();
  });

  it("let a WebKit unit pass a Chrome unit held by its cap when memory cannot be read", async () => {
    const h = harness([...ofEach(5, "chrome"), ...ofEach(1, "webkit")], {
      ...caps,
      free: null,
    });
    await tick();
    expect(h.started).toEqual(["c0", "c1", "c2", "c3", "w0"]);
    await h.finishAll();
  });
});

describe("readMemory", () => {
  it("reads free memory within the total", async () => {
    vi.useRealTimers();
    const memory = await readMemory();
    expect(memory).not.toBeNull();
    expect(memory.free).toBeGreaterThan(0);
    expect(memory.free).toBeLessThanOrEqual(memory.total);
  });
});

describe("acquireLock", () => {
  const scratch = resolve(
    dirname(fileURLToPath(import.meta.url)),
    "../../../.tmp",
  );
  let dir;
  let lock;
  beforeEach(() => {
    dir = mkdtempSync(join(scratch, "budget-test-"));
    lock = join(dir, "scenario-run.lock");
  });
  afterEach(() => {
    rmSync(dir, { recursive: true, force: true });
  });
  const holder = () => JSON.parse(readFileSync(lock, "utf8"));

  it("writes its pid and start time, and release removes it", async () => {
    const release = await acquireLock(lock, { pid: 111, say: () => {} });
    expect(holder()).toEqual({
      pid: 111,
      started: new Date(Date.now()).toISOString(),
    });
    expect(existsSync(`${lock}.111`)).toBe(false);
    release();
    expect(existsSync(lock)).toBe(false);
  });

  it("waits while a live process holds it, saying who every 10 s", async () => {
    writeFileSync(lock, JSON.stringify({ pid: 222, started: "then" }));
    const said = [];
    const got = vi.fn();
    acquireLock(lock, {
      pid: 111,
      alive: (pid) => pid === 222,
      say: (line) => said.push(line),
    }).then(got);
    await tick();
    expect(got).not.toHaveBeenCalled();
    expect(said).toEqual([
      `waiting for ${lock}: held by pid 222 since then (0 s so far)`,
    ]);
    await tick(SAY_EVERY_MS);
    expect(said).toHaveLength(2);
    expect(said[1]).toMatch(/\(10 s so far\)$/);
    expect(got).not.toHaveBeenCalled();
    rmSync(lock);
    await tick(POLL_MS);
    expect(got).toHaveBeenCalledOnce();
    expect(holder().pid).toBe(111);
    got.mock.calls[0][0]();
    expect(existsSync(lock)).toBe(false);
  });

  it("takes over a lock whose process has gone", async () => {
    writeFileSync(lock, JSON.stringify({ pid: 333, started: "then" }));
    const said = [];
    const release = await acquireLock(lock, {
      pid: 111,
      alive: () => false,
      say: (line) => said.push(line),
    });
    expect(said).toEqual([]);
    expect(holder().pid).toBe(111);
    release();
  });

  it("takes over a lock that is not one", async () => {
    writeFileSync(lock, "not json");
    await acquireLock(lock, { pid: 111, alive: () => true, say: () => {} });
    expect(holder().pid).toBe(111);
  });

  it("leaves a lock another process has since taken", async () => {
    const release = await acquireLock(lock, { pid: 111, say: () => {} });
    writeFileSync(lock, JSON.stringify({ pid: 444, started: "later" }));
    release();
    expect(holder().pid).toBe(444);
  });
});

describe("processAlive", () => {
  it("is true for this process and false for one that has exited", () => {
    expect(processAlive(process.pid)).toBe(true);
    const { pid } = spawnSync(process.execPath, ["-e", ""]);
    expect(processAlive(pid)).toBe(false);
  });
});
