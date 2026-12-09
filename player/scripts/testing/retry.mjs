// A WebKit driver request that times out (webkit/puppet.mjs tags the error
// `timedOut`) is retried once by the testing library (docs/plan.md Phase
// 64 item 6): a long walk under load can stall the page for longer than
// the driver's 30 s limit and then go on. A second timeout in the same
// press or read throws DriverTimeoutError, which check-game.mjs reports
// with the --start-at that resumes the walk.

/** Whether `error` is a driver request that timed out. */
export const isTimeout = (error) => error?.timedOut === true;

/**
 * The second timeout of one press or read: `first` and `second` are the two
 * driver errors. `driverTimeout` is true on it.
 */
export class DriverTimeoutError extends Error {
  constructor(first, second) {
    super(
      `WebKit driver timed out twice (${first.message.replace(/^WebKit driver: /, "")}, then ${second.message.replace(/^WebKit driver: /, "")})`,
    );
    this.name = "DriverTimeoutError";
    this.driverTimeout = true;
  }
}

// Between the two reads that settle a timed-out key (pressRetried).
const SETTLE_GAP_MS = 200;
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/**
 * Runs `read` (a request with no effect on the page, such as reading the
 * screen), once more when it times out, calling `note` with a line saying
 * so; a second timeout throws DriverTimeoutError. Other errors pass
 * through.
 */
export async function readRetried(read, note = () => {}) {
  try {
    return await read();
  } catch (first) {
    if (!isTimeout(first)) throw first;
    note(`${first.message}; reading the page again`);
    try {
      return await read();
    } catch (second) {
      if (!isTimeout(second)) throw second;
      throw new DriverTimeoutError(first, second);
    }
  }
}

/**
 * One key press (its keydown, then its keyup) that survives one driver
 * timeout without pressing twice. `send(type)` sends the key's "keyDown" or
 * "keyUp" event; `keys()` reads how many keydown and keyup events the page
 * has received (`{ keydown, keyup }`, the driver's page shim counts them),
 * or null when it cannot tell.
 *
 * The counts are read before the keydown. When an event times out, the
 * driver may still deliver it late (it waits on the page before sending
 * it), so the page is read twice: the driver answers requests in order, so
 * once the second read answers, an event the timed-out request was going
 * to send has reached the page. If the count went up, the event landed and
 * is not sent again; else it is sent once more. A second timeout anywhere
 * in the press (a read or the resent event) throws DriverTimeoutError. With
 * no counts (null), nothing is retried: the first timeout is thrown.
 * `note` gets a line for each event that timed out, saying what was done.
 */
export async function pressRetried({
  send,
  keys,
  note = () => {},
  settleMs = SETTLE_GAP_MS,
}) {
  let first = null;
  // Records a timeout; the second one stops the press.
  const timedOut = (error) => {
    if (!isTimeout(error)) throw error;
    if (first !== null) throw new DriverTimeoutError(first, error);
    first = error;
  };
  const guarded = async (request) => {
    for (;;) {
      try {
        return await request();
      } catch (error) {
        timedOut(error);
      }
    }
  };
  const start = await guarded(keys);
  for (const [type, counter] of [
    ["keyDown", "keydown"],
    ["keyUp", "keyup"],
  ]) {
    try {
      await send(type);
      continue;
    } catch (error) {
      if (start === null) throw error;
      timedOut(error);
    }
    await guarded(keys);
    await sleep(settleMs);
    const now = await guarded(keys);
    if (now !== null && now[counter] > start[counter]) {
      note(
        `${first.message}; the page received its ${counter} late, so it was not sent again`,
      );
      continue;
    }
    note(
      `${first.message}; the page never received its ${counter}, so it was sent again`,
    );
    try {
      await send(type);
    } catch (error) {
      timedOut(error);
    }
  }
}
