// queue.mjs: the scenario runner's queue across engines, with plain units,
// checks and a fake memory reading (no browser).
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { runQueue } from "./budget.mjs";
import {
  blockHeading,
  engineRoot,
  headerLine,
  idleHeading,
  orderUnits,
  parseEngines,
  prunedTimes,
  readTimes,
  timesFile,
  totalsLines,
  writeTimes,
} from "./queue.mjs";

const MB = 1024 * 1024;

describe("parseEngines", () => {
  it("takes --engine all, either spelling, leaving the filters", () => {
    for (const args of [
      ["--engine", "all", "smoke", "branches"],
      ["smoke", "--engine=all", "branches"],
    ]) {
      expect(parseEngines(args)).toEqual({
        engines: ["chrome", "webkit"],
        rest: ["smoke", "branches"],
      });
    }
  });

  it("keeps --webkit, and falls back to the caller's engine, else Chrome", () => {
    expect(parseEngines(["--webkit", "--jobs=2", "x"])).toEqual({
      engines: ["webkit"],
      rest: ["--jobs=2", "x"],
    });
    expect(parseEngines(["x"], "webkit").engines).toEqual(["webkit"]);
    expect(parseEngines(["x"], undefined).engines).toEqual(["chrome"]);
    expect(parseEngines(["--engine=all", "--webkit"]).engines).toEqual([
      "webkit",
    ]);
  });

  it("refuses an unknown or missing engine", () => {
    expect(() => parseEngines(["--engine=firefox"])).toThrow(/firefox/);
    expect(() => parseEngines(["--engine"])).toThrow(/got ""/);
  });
});

describe("engineRoot", () => {
  it("gives WebKit its own root only when both engines run", () => {
    expect(engineRoot("/r/scenarios", "chrome", true)).toBe("/r/scenarios");
    expect(engineRoot("/r/scenarios", "webkit", true)).toBe(
      "/r/scenarios-webkit",
    );
    expect(engineRoot("/r/scenarios", "webkit", false)).toBe("/r/scenarios");
  });
});

describe("orderUnits", () => {
  it("starts the longest first across both engines, untimed units first", () => {
    const units = [
      { engine: "chrome", key: "a" },
      { engine: "webkit", key: "a" },
      { engine: "chrome", key: "b" },
      { engine: "webkit", key: "new" },
      { engine: "webkit", key: "b" },
    ];
    const times = {
      chrome: { a: 10, b: 40 },
      webkit: { a: 30, b: 5 },
    };
    expect(orderUnits(units, times).map((u) => `${u.engine}:${u.key}`)).toEqual(
      ["webkit:new", "chrome:b", "webkit:a", "chrome:a", "webkit:b"],
    );
  });

  it("reads each unit's time from its own engine only", () => {
    const units = [
      { engine: "chrome", key: "a" },
      { engine: "webkit", key: "a" },
    ];
    // No WebKit times yet: the WebKit unit counts as untimed.
    const order = orderUnits(units, { chrome: { a: 99 } });
    expect(order.map((u) => u.engine)).toEqual(["webkit", "chrome"]);
  });

  it("feeds the budget a mixed queue it counts at each unit's engine's figure", async () => {
    vi.useFakeTimers();
    try {
      const queue = orderUnits(
        [
          { engine: "webkit", key: "w" },
          { engine: "chrome", key: "c1" },
          { engine: "chrome", key: "c2" },
        ],
        { chrome: { c1: 50, c2: 40 }, webkit: { w: 30 } },
      );
      expect(queue.map((u) => u.key)).toEqual(["c1", "c2", "w"]);
      const started = [];
      const ends = [];
      const done = runQueue(queue, {
        cap: 4,
        run: (unit) =>
          new Promise((end) => {
            started.push(unit.key);
            ends.push(end);
          }),
        // The floor is 2000 MB of 10000; every started unit is still
        // settling (now stays 0), so it counts at its figure.
        read: async () => ({ free: 3500 * MB, total: 10000 * MB }),
        say: () => {},
        now: () => 0,
      });
      await vi.advanceTimersByTimeAsync(0);
      // c2 would leave 3500 - 800 (c1) - 800 = 1900 MB: it waits, and w
      // behind it waits too.
      expect(started).toEqual(["c1"]);
      ends[0]();
      await vi.advanceTimersByTimeAsync(0);
      // c1 gone: c2 starts alone, and w leaves 3500 - 800 - 200 = 2500 MB.
      expect(started).toEqual(["c1", "c2", "w"]);
      for (const end of ends) end();
      await done;
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("the times files", () => {
  const scratch = resolve(
    dirname(fileURLToPath(import.meta.url)),
    "../../../.tmp",
  );
  let dir;
  beforeEach(() => {
    dir = mkdtempSync(join(scratch, "queue-test-"));
  });
  afterEach(() => {
    rmSync(dir, { recursive: true, force: true });
  });

  it("names one file per engine, Chrome's as before", () => {
    expect(timesFile(dir, "chrome")).toBe(join(dir, "scenario-times.json"));
    expect(timesFile(dir, "webkit")).toBe(
      join(dir, "scenario-times-webkit.json"),
    );
  });

  it("writes each engine's times, rounded, to its own file", () => {
    const times = { chrome: { a: 1.234 }, webkit: { a: 9.87, b: 2 } };
    for (const engine of ["chrome", "webkit"]) {
      writeTimes(timesFile(dir, engine), times[engine]);
    }
    expect(readTimes(timesFile(dir, "chrome"))).toEqual({ a: 1.2 });
    expect(readTimes(timesFile(dir, "webkit"))).toEqual({ a: 9.9, b: 2 });
    expect(readFileSync(timesFile(dir, "webkit"), "utf8").endsWith("}\n")).toBe(
      true,
    );
    expect(readTimes(join(dir, "missing.json"))).toEqual({});
  });

  it("drops deleted files' keys and a run file's keys no longer its units", () => {
    const times = { "a/x": 1, "a/y": 2, b: 3, gone: 4, c: 5 };
    expect(
      prunedTimes(times, {
        exists: new Set(["a", "b", "c"]),
        ran: new Set(["a", "b"]),
        current: new Set(["a/x", "b"]),
      }),
    ).toEqual({ "a/x": 1, b: 3, c: 5 });
  });
});

const checks = (pass, partial, fail) => [
  ...Array(pass).fill({ status: "PASS" }),
  ...Array(partial).fill({ status: "PARTIAL" }),
  ...Array(fail).fill({ status: "FAIL" }),
];

describe("output", () => {
  const block = {
    name: "branches",
    title: "Branches",
    secs: 12.34,
    parts: 1,
    skipped: 3,
  };

  it("tags each block with its engine only when both engines run", () => {
    expect(blockHeading({ ...block, engine: "webkit" }, true)).toBe(
      "== branches [webkit]: Branches (12.3 s in 1 part, 3 skipped on WebKit)",
    );
    expect(blockHeading({ ...block, engine: "chrome", skipped: 0 }, true)).toBe(
      "== branches [chrome]: Branches (12.3 s)",
    );
    expect(blockHeading({ ...block, engine: "webkit", parts: 2 }, false)).toBe(
      "== branches: Branches (12.3 s in 2 parts, 3 skipped on WebKit)",
    );
    const host = { name: "machost", title: "Host", engine: "chrome" };
    expect(idleHeading(host, true)).toBe(
      "== machost [chrome]: Host (skipped on Chrome)",
    );
    expect(idleHeading(host, false)).toBe(
      "== machost: Host (skipped on Chrome)",
    );
  });

  it("heads and totals a one-engine run as before", () => {
    const plans = [
      {
        engine: "webkit",
        units: 5,
        skipped: 2,
        idle: 1,
        checks: checks(7, 1, 0),
      },
    ];
    expect(
      headerLine(plans, {
        files: 3,
        cap: 6,
        engineCaps: { chrome: 4 },
        free: "60% free",
      }),
    ).toBe(
      "WebKit: 3 scenario files, 5 units (2 skipped on WebKit), up to 6 at a time while 20% of memory stays free (200 MB a unit; 60% free)",
    );
    // A Chrome-only run names the Chrome cap.
    expect(
      headerLine([{ engine: "chrome", units: 2, skipped: 0 }], {
        files: 1,
        cap: 6,
        engineCaps: { chrome: 4 },
        free: "60% free",
      }),
    ).toBe(
      "Chrome: 1 scenario files, 2 units, up to 4 at a time while 20% of memory stays free (800 MB a unit; 60% free)",
    );
    expect(totalsLines(plans, { files: 3, peak: 4, wall: 61.25 })).toEqual([
      "(5 units, 2 skipped on WebKit, up to 4 at a time, 61.3 s)",
      "WebKit: 3 scenarios (1 skipped), 8 checks: 7 pass, 1 partial, 0 fail",
    ]);
  });

  it("heads and totals a run of both engines per engine and overall", () => {
    const plans = [
      {
        engine: "chrome",
        units: 4,
        skipped: 0,
        idle: 0,
        checks: checks(9, 0, 1),
      },
      {
        engine: "webkit",
        units: 2,
        skipped: 3,
        idle: 1,
        checks: checks(5, 1, 0),
      },
    ];
    expect(
      headerLine(plans, {
        files: 2,
        cap: 6,
        engineCaps: { chrome: 4 },
        free: "55% free",
      }),
    ).toBe(
      "Chrome and WebKit: 2 scenario files, 6 units (Chrome 4; WebKit 2, 3 skipped), up to 4 Chrome units and 6 in all at a time while 20% of memory stays free (800 MB a Chrome unit, 200 MB a WebKit unit; 55% free)",
    );
    expect(
      totalsLines(plans, {
        files: 2,
        peak: 3,
        peaks: { chrome: 2, webkit: 3 },
        wall: 100,
      }),
    ).toEqual([
      "(6 units, 3 skipped, up to 3 at a time (Chrome 2, WebKit 3), 100.0 s)",
      "Chrome: 2 scenarios, 4 units, 10 checks: 9 pass, 0 partial, 1 fail",
      "WebKit: 2 scenarios (1 skipped), 2 units (3 skipped), 6 checks: 5 pass, 1 partial, 0 fail",
      "Chrome and WebKit: 16 checks: 14 pass, 1 partial, 1 fail",
    ]);
  });
});
