// Chrome browsers shared by one unit's scenario sessions (docs/plan.md
// Phase 62 item 9d). A session opens in a Chrome the unit already launched
// with the same launch settings, its `key`, instead of starting a Chrome of
// its own: the first session in the browser's default context (a fresh
// profile's), each later one in a new isolated browser context (its own
// storage, as empty). A context costs about 180 MB and no launch, a Chrome
// about 700 MB and 0.35-0.86 s. Sessions with another key (other
// languages, a time scale) get another browser.
//
// A session's close closes its context (in the default context, its pages);
// the last one's ends the browser at once (`closeBrowser`, which may kill
// it: a Chrome that has had a second context takes about 0.65 s to close
// gracefully, against 0.04 s). A browser that has disconnected (crashed or
// killed) is dropped, so the unit's later sessions launch a fresh one; only
// the sessions open in it fail. A context whose close does not finish in
// time is left to its browser, which takes no more sessions.

/** How long closing one context may take before it is given up on. */
export const CONTEXT_CLOSE_MS = 5000;

/** Closes a session's context, or its pages in the default context. */
async function closeContext(browser, context) {
  if (context !== browser.defaultBrowserContext()) return context.close();
  await Promise.all((await context.pages()).map((page) => page.close()));
}

/**
 * A pool of shared browsers. `launch(key, how)` starts one (resolving with
 * a puppeteer Browser; `how` is what the session that needed it passed),
 * `closeBrowser(browser)` ends one. `open(key, how)` resolves with
 * `{ browser, context, close }`; `close()` closes the context, or the
 * browser with its last session (once; later calls do nothing).
 */
export function browserPool({
  launch,
  closeBrowser,
  closeMs = CONTEXT_CLOSE_MS,
}) {
  // key -> { ready: Promise<Browser>, open: sessions not yet closed,
  //          used: whether a session has had the default context }
  const entries = new Map();

  const drop = (key, entry) => {
    if (entries.get(key) === entry) entries.delete(key);
  };

  const entryFor = (key, how) => {
    let entry = entries.get(key);
    if (entry !== undefined) return entry;
    entry = { ready: null, open: 0, used: false };
    entry.ready = launch(key, how).then(
      (browser) => {
        browser.once?.("disconnected", () => drop(key, entry));
        return browser;
      },
      (error) => {
        drop(key, entry);
        throw error;
      },
    );
    entries.set(key, entry);
    return entry;
  };

  /** One session fewer in `entry`; its browser ends with the last. */
  const release = async (key, entry, browser) => {
    entry.open -= 1;
    if (entry.open > 0) return;
    drop(key, entry);
    await closeBrowser(browser);
  };

  async function open(key, how, retried = false) {
    const entry = entryFor(key, how);
    entry.open += 1;
    let browser;
    let context;
    try {
      browser = await entry.ready;
      if (browser.connected === false) throw new Error("browser disconnected");
      if (entry.used) {
        context = await browser.createBrowserContext();
      } else {
        entry.used = true;
        context = browser.defaultBrowserContext();
      }
    } catch (error) {
      const dead = browser !== undefined && browser.connected === false;
      if (dead) drop(key, entry);
      if (browser !== undefined) await release(key, entry, browser);
      else entry.open -= 1;
      // A browser that died between sessions: one fresh launch.
      if (dead && !retried) return open(key, how, true);
      throw error;
    }
    let closed = false;
    const close = async () => {
      if (closed) return;
      closed = true;
      if (entry.open === 1) {
        await release(key, entry, browser);
        return;
      }
      let timer;
      const finished = await Promise.race([
        closeContext(browser, context).then(
          () => true,
          () => true,
        ),
        new Promise((resolve) => {
          timer = setTimeout(() => resolve(false), closeMs);
        }),
      ]);
      clearTimeout(timer);
      // A hung context: no new session goes into its browser.
      if (!finished) drop(key, entry);
      await release(key, entry, browser);
    };
    return { browser, context, close };
  }

  return { open };
}
