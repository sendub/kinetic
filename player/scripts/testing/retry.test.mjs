// A WebKit driver request that times out, retried once (retry.mjs;
// docs/plan.md Phase 64 item 6), against a stubbed driver: a page whose
// keydown and keyup counts the stub keeps, and whose requests time out as
// each test says.
import { describe, expect, it } from "vitest";
import { testDriverTimeout } from "../webkit/puppet.mjs";
import { drainTrace, traceReader } from "./kinetic.mjs";
import {
  DriverTimeoutError,
  isTimeout,
  pressRetried,
  readRetried,
} from "./retry.mjs";
import { traceSummaryLine } from "./walk.mjs";

const timeout = (cmd) => {
  const error = new Error(`WebKit driver: ${cmd} timed out`);
  error.timedOut = true;
  error.command = cmd;
  return error;
};

/**
 * A stubbed driver's page: `counts` are the key events it has received;
 * `plan` lists, in order, what each request does: "ok", "timeout" (the
 * request times out and the page never gets it), "late" (it times out, but
 * the page gets the key before the next request is answered, as the
 * driver acts on a request in order after its caller gave up). `log`
 * records each request.
 */
function stubDriver(plan) {
  const counts = { keydown: 0, keyup: 0 };
  const log = [];
  let at = 0;
  const next = () => plan[at++] ?? "ok";
  const send = async (type) => {
    const fate = next();
    log.push(`${type}:${fate}`);
    const counter = type === "keyDown" ? "keydown" : "keyup";
    if (fate === "timeout") throw timeout("key");
    if (fate === "late") {
      // Landed after the caller's timeout: counted before the next read.
      queueMicrotask(() => {
        counts[counter] += 1;
      });
      throw timeout("key");
    }
    counts[counter] += 1;
  };
  const keys = async () => {
    const fate = next();
    log.push(`keys:${fate}`);
    if (fate !== "ok") throw timeout("eval");
    return { ...counts };
  };
  return { send, keys, counts, log };
}

describe("pressRetried (one key press over the WebKit driver)", () => {
  it("presses once, reading the counts first, when nothing times out", async () => {
    const driver = stubDriver([]);
    await pressRetried({ ...driver, settleMs: 0 });
    expect(driver.counts).toEqual({ keydown: 1, keyup: 1 });
    expect(driver.log).toEqual(["keys:ok", "keyDown:ok", "keyUp:ok"]);
  });

  it("sends a timed-out keydown the page never got once more, and the press goes on", async () => {
    const driver = stubDriver(["ok", "timeout"]);
    const notes = [];
    await pressRetried({
      ...driver,
      note: (line) => notes.push(line),
      settleMs: 0,
    });
    expect(notes).toEqual([
      "WebKit driver: key timed out; the page never received its keydown, so it was sent again",
    ]);
    expect(driver.counts).toEqual({ keydown: 1, keyup: 1 });
    expect(driver.log).toEqual([
      "keys:ok",
      "keyDown:timeout",
      "keys:ok",
      "keys:ok",
      "keyDown:ok",
      "keyUp:ok",
    ]);
  });

  it("does not send again a timed-out keydown that landed late: one step, not two", async () => {
    const driver = stubDriver(["ok", "late"]);
    const notes = [];
    await pressRetried({
      ...driver,
      note: (line) => notes.push(line),
      settleMs: 0,
    });
    expect(notes).toEqual([
      "WebKit driver: key timed out; the page received its keydown late, so it was not sent again",
    ]);
    expect(driver.counts).toEqual({ keydown: 1, keyup: 1 });
    expect(driver.log).toEqual([
      "keys:ok",
      "keyDown:late",
      "keys:ok",
      "keys:ok",
      "keyUp:ok",
    ]);
  });

  it("settles a timed-out keyup the same way", async () => {
    const lost = stubDriver(["ok", "ok", "timeout"]);
    await pressRetried({ ...lost, settleMs: 0 });
    expect(lost.counts).toEqual({ keydown: 1, keyup: 1 });
    const late = stubDriver(["ok", "ok", "late"]);
    await pressRetried({ ...late, settleMs: 0 });
    expect(late.counts).toEqual({ keydown: 1, keyup: 1 });
    expect(late.log.filter((r) => r.startsWith("key"))).toHaveLength(5);
  });

  it("throws DriverTimeoutError when the resent key times out too", async () => {
    const driver = stubDriver(["ok", "timeout", "ok", "ok", "timeout"]);
    const thrown = await pressRetried({ ...driver, settleMs: 0 }).catch(
      (error) => error,
    );
    expect(thrown).toBeInstanceOf(DriverTimeoutError);
    expect(thrown.driverTimeout).toBe(true);
    expect(thrown.message).toBe(
      "WebKit driver timed out twice (key timed out, then key timed out)",
    );
    expect(driver.counts).toEqual({ keydown: 0, keyup: 0 });
  });

  it("throws DriverTimeoutError when the page does not answer after a timed-out key, sending nothing more", async () => {
    const driver = stubDriver(["ok", "timeout", "timeout"]);
    const thrown = await pressRetried({ ...driver, settleMs: 0 }).catch(
      (error) => error,
    );
    expect(thrown.driverTimeout).toBe(true);
    expect(thrown.message).toBe(
      "WebKit driver timed out twice (key timed out, then eval timed out)",
    );
    expect(driver.log).toEqual(["keys:ok", "keyDown:timeout", "keys:timeout"]);
  });

  it("allows one timeout per press: a timed-out first read, then a timed-out key, stops", async () => {
    const driver = stubDriver(["timeout", "ok", "timeout"]);
    const thrown = await pressRetried({ ...driver, settleMs: 0 }).catch(
      (error) => error,
    );
    expect(thrown.driverTimeout).toBe(true);
    expect(driver.log).toEqual(["keys:timeout", "keys:ok", "keyDown:timeout"]);
  });

  it("passes other errors through, and retries nothing on a page with no counts", async () => {
    const gone = new Error("WebKit driver is gone");
    await expect(
      pressRetried({
        send: async () => {
          throw gone;
        },
        keys: async () => ({ keydown: 0, keyup: 0 }),
        settleMs: 0,
      }),
    ).rejects.toBe(gone);
    let sent = 0;
    const thrown = await pressRetried({
      send: async () => {
        sent += 1;
        throw timeout("key");
      },
      keys: async () => null,
      settleMs: 0,
    }).catch((error) => error);
    expect(isTimeout(thrown)).toBe(true);
    expect(thrown.driverTimeout).toBeUndefined();
    expect(sent).toBe(1);
  });
});

describe("readRetried (a read of the page over the WebKit driver)", () => {
  it("reads once more after a timeout", async () => {
    let calls = 0;
    const notes = [];
    const value = await readRetried(
      async () => {
        calls += 1;
        if (calls === 1) throw timeout("eval");
        return "screen";
      },
      (line) => notes.push(line),
    );
    expect(value).toBe("screen");
    expect(notes).toEqual([
      "WebKit driver: eval timed out; reading the page again",
    ]);
    expect(calls).toBe(2);
  });

  it("throws DriverTimeoutError on a second timeout, and other errors at once", async () => {
    const thrown = await readRetried(async () => {
      throw timeout("eval");
    }).catch((error) => error);
    expect(thrown.driverTimeout).toBe(true);
    expect(thrown.message).toBe(
      "WebKit driver timed out twice (eval timed out, then eval timed out)",
    );
    let calls = 0;
    const other = new Error("boom");
    await expect(
      readRetried(async () => {
        calls += 1;
        throw other;
      }),
    ).rejects.toBe(other);
    expect(calls).toBe(1);
  });
});

/**
 * A stubbed driver's traced page (docs/plan.md Phase 64 item 6b): a window
 * whose player appends numbered records (`play(k)`), and the trace drain
 * as trace() sends it, read again once on a timeout (readRetried). `plan`
 * lists what each drain request does: "ok"; "timeout" (it times out and
 * never runs); "late" (it times out, and runs in the page before the next
 * request, as the driver acts on a request after its caller gave up; the
 * player may append in between, `between`). `load()` reloads the page: a
 * new window with a new array, `n` from 0, a new time origin. `drift()`
 * moves the time origin by 1 ms within the load, as WebKit's can.
 */
function tracedPage(plan, { between = 0 } = {}) {
  let n = 0;
  let origin = 100;
  const newWindow = () => ({
    __kineticTrace: [],
    __kineticTraceDropped: 0,
    performance: { timeOrigin: origin },
  });
  let win = newWindow();
  const play = (k) => {
    for (let i = 0; i < k; i += 1) {
      win.__kineticTrace.push(Object.freeze({ n, kind: "item" }));
      n += 1;
    }
  };
  const load = () => {
    n = 0;
    origin += 1;
    win = newWindow();
  };
  const drift = () => {
    origin += 1;
    win.performance.timeOrigin = origin;
  };
  let at = 0;
  const notes = [];
  const read = traceReader((ack) =>
    readRetried(
      async () => {
        const fate = plan[at++] ?? "ok";
        // The page runs the drain from its source, as page.evaluate does.
        const run = () =>
          new Function(
            "window",
            `return (${drainTrace})(window, ${JSON.stringify(ack)});`,
          )(win);
        if (fate === "timeout") throw timeout("eval");
        if (fate === "late") {
          run();
          play(between);
          throw timeout("eval");
        }
        return run();
      },
      (line) => notes.push(line),
    ),
  );
  return {
    get win() {
      return win;
    },
    play,
    load,
    drift,
    read,
    notes,
  };
}

const numbers = (records) => records.map((record) => record.n);
const upTo = (k) => Array.from({ length: k }, (_, i) => i);

describe("trace drains over the WebKit driver (drainTrace, traceReader)", () => {
  it("a drain that times out and is read again loses nothing and repeats nothing", async () => {
    const page = tracedPage(["ok", "timeout"]);
    page.play(3);
    const first = await page.read();
    page.play(4);
    const second = await page.read();
    expect(numbers(first.records)).toEqual([0, 1, 2]);
    expect(numbers(second.records)).toEqual([3, 4, 5, 6]);
    expect(page.notes).toEqual([
      "WebKit driver: eval timed out; reading the page again",
    ]);
  });

  it("a drain that runs late, after its request timed out, and its retry give contiguous n", async () => {
    const page = tracedPage(["ok", "late", "ok", "late"], { between: 2 });
    const got = [];
    for (let k = 0; k < 3; k += 1) {
      page.play(5);
      got.push(...(await page.read()).records);
    }
    expect(numbers(got)).toEqual(upTo(19));
    // The page keeps no more than the last drain's records.
    expect(numbers(page.win.__kineticTrace)).toEqual(upTo(19).slice(12));
  });

  it("two timeouts reject with DriverTimeoutError, the partial line names it, and the next drain still gets every record", async () => {
    const page = tracedPage(["ok", "late", "timeout"]);
    page.play(2);
    const first = await page.read();
    page.play(3);
    const thrown = await page.read().catch((error) => error);
    expect(thrown).toBeInstanceOf(DriverTimeoutError);
    expect(
      traceSummaryLine({
        written: first.records.length,
        dropped: 0,
        file: "/w/walk.jsonl",
        partial: { after: "step 101", why: thrown.message },
      }),
    ).toBe(
      "trace: 2 records written to /w/walk.jsonl, 0 dropped; partial: the records after step 101 were not read (WebKit driver timed out twice (eval timed out, then eval timed out))",
    );
    page.play(1);
    expect(numbers((await page.read()).records)).toEqual([2, 3, 4, 5]);
  });

  it("counts drops since the last answer from the page's own counter, and starts again on a new page load", async () => {
    const page = tracedPage(["ok", "late"]);
    page.play(2);
    page.win.__kineticTraceDropped = 3;
    expect((await page.read()).dropped).toBe(3);
    page.win.__kineticTraceDropped = 5;
    expect(await page.read()).toEqual({ records: [], dropped: 2 });
    expect(page.win.__kineticTraceDropped).toBe(5);
    page.load();
    page.play(2);
    page.win.__kineticTraceDropped = 1;
    const reloaded = await page.read();
    expect(numbers(reloaded.records)).toEqual([0, 1]);
    expect(reloaded.dropped).toBe(1);
  });

  it("repeats and loses nothing when the page's time origin moves by 1 ms within one load", async () => {
    const page = tracedPage([]);
    page.play(3);
    page.win.__kineticTraceDropped = 2;
    const first = await page.read();
    page.drift();
    page.play(2);
    const second = await page.read();
    expect(numbers(first.records)).toEqual([0, 1, 2]);
    expect(numbers(second.records)).toEqual([3, 4]);
    expect([first.dropped, second.dropped]).toEqual([2, 0]);
    // The page let go of the records the first drain delivered.
    expect(numbers(page.win.__kineticTrace)).toEqual([3, 4]);
  });

  it("resolves null from a page whose player keeps no trace", async () => {
    const read = traceReader(async (ack) =>
      new Function(
        "window",
        `return (${drainTrace})(window, ${JSON.stringify(ack)});`,
      )({}),
    );
    expect(await read()).toBeNull();
  });
});

describe("testDriverTimeout (the test-only KINETIC_TEST_DRIVER_TIMEOUT)", () => {
  it("reads key:N, key:N+, drain:N and drain:N+, and nothing else", () => {
    expect(testDriverTimeout("key:7")).toEqual({
      kind: "key",
      at: 7,
      onward: false,
    });
    expect(testDriverTimeout("key:12+")).toEqual({
      kind: "key",
      at: 12,
      onward: true,
    });
    expect(testDriverTimeout("drain:2")).toEqual({
      kind: "drain",
      at: 2,
      onward: false,
    });
    expect(testDriverTimeout("drain:3+")).toEqual({
      kind: "drain",
      at: 3,
      onward: true,
    });
    for (const value of [
      undefined,
      "",
      "key:0",
      "eval:3",
      "key:3-",
      "7",
      "drain:",
    ]) {
      expect(testDriverTimeout(value)).toBeNull();
    }
  });
});
