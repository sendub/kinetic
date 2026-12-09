// A WebKit driver request that times out, retried once (retry.mjs;
// docs/plan.md Phase 64 item 6), against a stubbed driver: a page whose
// keydown and keyup counts the stub keeps, and whose requests time out as
// each test says.
import { describe, expect, it } from "vitest";
import { testDriverTimeout } from "../webkit/puppet.mjs";
import {
  DriverTimeoutError,
  isTimeout,
  pressRetried,
  readRetried,
} from "./retry.mjs";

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

describe("testDriverTimeout (the test-only KINETIC_TEST_DRIVER_TIMEOUT)", () => {
  it("reads key:N and key:N+, and nothing else", () => {
    expect(testDriverTimeout("key:7")).toEqual({ at: 7, onward: false });
    expect(testDriverTimeout("key:12+")).toEqual({ at: 12, onward: true });
    for (const value of [undefined, "", "key:0", "eval:3", "key:3-", "7"]) {
      expect(testDriverTimeout(value)).toBeNull();
    }
  });
});
