// browsers.mjs: sessions sharing a unit's Chrome, with fake browsers.
import { EventEmitter } from "node:events";
import { describe, expect, it } from "vitest";
import { browserPool } from "./browsers.mjs";

/**
 * A fake Browser: its default context, the contexts it made, and a
 * disconnect like a crash. A context is `open` until closed, or for the
 * default context until its pages are.
 */
function fakeBrowser(name) {
  const browser = new EventEmitter();
  const context = () => {
    const made = {
      open: true,
      hang: false,
      close() {
        if (made.hang) return new Promise(() => {});
        if (!browser.connected) {
          return Promise.reject(new Error("Connection closed"));
        }
        made.open = false;
        return Promise.resolve();
      },
    };
    return made;
  };
  const main = context();
  main.close = () => Promise.reject(new Error("the default context"));
  main.pages = async () => [
    {
      close: async () => {
        main.open = false;
      },
    },
  ];
  Object.assign(browser, {
    name,
    connected: true,
    contexts: [],
    closed: false,
    defaultBrowserContext: () => main,
    async createBrowserContext() {
      if (!browser.connected) throw new Error("Connection closed");
      const made = context();
      browser.contexts.push(made);
      return made;
    },
    crash() {
      browser.connected = false;
      browser.emit("disconnected");
    },
  });
  return browser;
}

function pool(options = {}) {
  const launched = [];
  const closed = [];
  const shared = browserPool({
    launch: async (key) => {
      const browser = fakeBrowser(`${key}#${launched.length}`);
      launched.push(browser);
      return browser;
    },
    closeBrowser: async (browser) => {
      browser.closed = true;
      closed.push(browser.name);
    },
    ...options,
  });
  return { ...shared, launched, closed };
}

describe("browserPool", () => {
  it("opens a context per session in one browser per key, the first in its default context", async () => {
    const p = pool();
    const a = await p.open("en");
    const b = await p.open("en");
    const c = await p.open("de");
    expect(p.launched.map((x) => x.name)).toEqual(["en#0", "de#1"]);
    expect(a.browser).toBe(b.browser);
    expect(a.context).toBe(a.browser.defaultBrowserContext());
    expect(b.context).toBe(a.browser.contexts[0]);
    expect(c.context).toBe(c.browser.defaultBrowserContext());
    expect(c.browser).not.toBe(a.browser);
  });

  it("never gives the default context to a second session, even after the first closed", async () => {
    const p = pool();
    const a = await p.open("en");
    const b = await p.open("en");
    await a.close();
    expect(a.context.open).toBe(false);
    const c = await p.open("en");
    expect(c.browser).toBe(a.browser);
    expect(c.context).not.toBe(a.context);
    expect(b.context.open).toBe(true);
  });

  it("launches once for sessions opened side by side", async () => {
    const p = pool();
    const [a, b] = await Promise.all([p.open("en"), p.open("en")]);
    expect(p.launched).toHaveLength(1);
    expect(a.browser).toBe(b.browser);
  });

  it("closes a session's context, and the browser with its last session", async () => {
    const p = pool();
    const first = await p.open("en");
    const a = await p.open("en");
    const b = await p.open("en");
    await a.close();
    expect(a.context.open).toBe(false);
    expect(b.context.open).toBe(true);
    await first.close();
    expect(first.context.open).toBe(false);
    expect(p.closed).toEqual([]);
    await b.close();
    await b.close();
    // The last session ends the browser without closing its context first.
    expect(p.closed).toEqual(["en#0"]);
    expect(b.context.open).toBe(true);
    // The next session starts a fresh browser.
    await p.open("en");
    expect(p.launched).toHaveLength(2);
  });

  it("a crashed browser fails only the sessions in it: the next session launches a fresh one", async () => {
    const p = pool();
    const a = await p.open("en");
    a.browser.crash();
    const b = await p.open("en");
    expect(b.browser).not.toBe(a.browser);
    expect(b.browser.connected).toBe(true);
    // Closing the crashed session closes (kills) its browser, not the new one.
    await a.close();
    expect(p.closed).toEqual(["en#0"]);
    expect(b.context.open).toBe(true);
  });

  it("a browser that died without saying so is replaced when a context will not open", async () => {
    const p = pool();
    const a = await p.open("en");
    a.browser.connected = false; // no "disconnected" event
    const b = await p.open("en");
    expect(p.launched).toHaveLength(2);
    expect(b.browser.connected).toBe(true);
  });

  it("a hung context close gives up in time and its browser takes no new session", async () => {
    const p = pool({ closeMs: 20 });
    const b = await p.open("en");
    const a = await p.open("en");
    a.context.hang = true;
    await a.close();
    const c = await p.open("en");
    expect(c.browser).not.toBe(a.browser);
    expect(b.context.open).toBe(true);
    await b.close();
    expect(p.closed).toEqual(["en#0"]);
  });

  it("passes a launch failure on and tries again at the next session", async () => {
    let fail = true;
    const shared = browserPool({
      launch: async () => {
        if (fail) throw new Error("Failed to launch");
        return fakeBrowser("ok");
      },
      closeBrowser: async () => {},
    });
    await expect(shared.open("en")).rejects.toThrow("Failed to launch");
    fail = false;
    expect((await shared.open("en")).browser.name).toBe("ok");
  });
});
