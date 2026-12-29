// Every Chrome the tools start is silent (docs/plan.md Phase 47 items 12
// and 18): what core.mjs hands puppeteer, recorded by a stand-in for its
// launch, and the test sound flag on every page it opens. The WebKit driver
// mutes its own page; puppet.test.mjs pins that the adapter refuses a
// driver that could not, and gives its page the flag too.
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it, vi } from "vitest";

const launched = vi.hoisted(() => []);
vi.mock("puppeteer-core", () => {
  // A browser context whose pages record the scripts added for new documents.
  const context = () => ({
    async newPage() {
      return {
        scripts: [],
        async evaluateOnNewDocument(script) {
          this.scripts.push(script);
        },
      };
    },
  });
  return {
    default: {
      launch: async (options) => {
        launched.push(options);
        const main = context();
        return {
          process: () => null,
          disconnect: async () => {},
          close: async () => {},
          defaultBrowserContext: () => main,
          // As puppeteer's: a page of the default context.
          newPage: () => main.newPage(),
          createBrowserContext: async () => context(),
        };
      },
    },
  };
});

const { chromePath, killBrowser, launchBrowser, launchChrome } = await import(
  "./core.mjs"
);
const { TEST_AUDIO_SCRIPT } = await import("./testaudio.mjs");
const { testTimeScaleScript } = await import("./testtime.mjs");

// Never created: launchBrowser empties a fresh profile, a no-op here.
const nowhere = join(
  fileURLToPath(new URL(".", import.meta.url)),
  "no-such-profile",
);

describe("launchChrome", () => {
  it("adds --disable-audio-output to the caller's switches, so Chrome opens no audio output", async () => {
    launched.length = 0;
    await launchChrome({
      userDataDir: nowhere,
      protocolTimeout: 30000,
      args: ["--no-sandbox", "--disable-gpu"],
    });
    expect(launched).toEqual([
      {
        executablePath: chromePath,
        headless: true,
        userDataDir: nowhere,
        protocolTimeout: 30000,
        args: [
          "--no-sandbox",
          "--disable-gpu",
          "--disable-audio-output",
          "--disable-features=MacAppCodeSignClone",
        ],
      },
    ]);
  });

  it("is silent with no options at all", async () => {
    launched.length = 0;
    await launchChrome();
    expect(launched[0].args).toEqual([
      "--disable-audio-output",
      "--disable-features=MacAppCodeSignClone",
    ]);
  });

  it("turns off MacAppCodeSignClone, so a killed Chrome leaves no copy of its app behind", async () => {
    launched.length = 0;
    await launchChrome();
    await launchChrome({ args: ["--no-sandbox", "--disable-features=Foo"] });
    for (const { args } of launched) {
      expect(args).toContain("--disable-features=MacAppCodeSignClone");
    }
    // puppeteer merges every --disable-features into one switch.
    expect(launched[1].args).toContain("--disable-features=Foo");
  });

  it("gives every page it opens the test sound flag before its first document, so the player's master gain stays 0", async () => {
    const browser = await launchChrome();
    const page = await browser.newPage();
    const context = await browser.createBrowserContext();
    const other = await context.newPage();
    const tab = await browser.defaultBrowserContext().newPage();
    expect(TEST_AUDIO_SCRIPT).toContain("flag.mute = true");
    for (const opened of [page, other, tab]) {
      expect(opened.scripts).toEqual([TEST_AUDIO_SCRIPT]);
    }
  });
});

describe("the test time scale", () => {
  it("is a page script setting the player's flag to the scale", () => {
    expect(testTimeScaleScript(0.25)).toBe(
      "window.KINETIC_TEST_TIME_SCALE = 0.25;",
    );
  });

  it("gives every page launchChrome opens the scale after the sound flag, only when asked", async () => {
    const browser = await launchChrome({}, { timeScale: 0.1 });
    const page = await browser.newPage();
    const context = await browser.createBrowserContext();
    const other = await context.newPage();
    for (const opened of [page, other]) {
      expect(opened.scripts).toEqual([
        TEST_AUDIO_SCRIPT,
        testTimeScaleScript(0.1),
      ]);
    }
  });

  it("reaches the pages of launchBrowser's Chrome", async () => {
    const browser = await launchBrowser("chrome", {
      profile: nowhere,
      crashDumpsDir: nowhere,
      timeScale: 0.5,
    });
    const page = await browser.newPage();
    killBrowser(browser);
    expect(page.scripts).toEqual([TEST_AUDIO_SCRIPT, testTimeScaleScript(0.5)]);
  });

  it("refuses a scale the player would not take, before any browser starts", async () => {
    launched.length = 0;
    for (const timeScale of [0, -0.5, 1.5, Number.NaN, "0.5", null]) {
      await expect(
        launchBrowser("chrome", {
          profile: nowhere,
          crashDumpsDir: nowhere,
          timeScale,
        }),
      ).rejects.toThrow("timeScale must be a number above 0 and at most 1");
      expect(() => testTimeScaleScript(timeScale)).toThrow();
    }
    expect(launched).toEqual([]);
  });
});

describe("launchBrowser", () => {
  it("starts the scenarios' and openGame's Chrome silent", async () => {
    launched.length = 0;
    const browser = await launchBrowser("chrome", {
      profile: nowhere,
      fresh: true,
      crashDumpsDir: nowhere,
    });
    killBrowser(browser);
    expect(launched).toHaveLength(1);
    expect(launched[0].args).toContain("--disable-audio-output");
    expect(launched[0].userDataDir).toBe(nowhere);
  });
});
