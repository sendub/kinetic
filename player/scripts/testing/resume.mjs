// The resume matrix (docs/plan.md Phase 61, item 1): what comes back after
// a reload, and after closing the game and opening it again with the state
// it saved, for every kind of screen a reader can leave, with Play all
// routes on and off. The scenario file scripts/scenarios/resume.scenario.mjs
// runs it (one part per row) on a small folder built here from the demo's
// pictures and one of its videos.
//
// Each row of RESUME_ROWS, for each Play all routes setting:
//
// 1. opens the folder with openGame (Play all routes off, a kept profile,
//    the item trace on, `startAt` when the row gives one) and calls the
//    row's `reach`, which reads to the state and calls `ctx.playAll()`
//    once, where the column's setting should take effect;
// 2. records what is on screen (screenOf) and the state record the player
//    saved there (savedState());
// 3. reloads the page, waits for the item, records the screen again and
//    compares it with what is expected (sameScreen);
// 4. closes the game and opens it again with the same profile and the
//    recorded state record as `savedState`, and compares again.
//
// What is expected is what was recorded, unless the row's `instead` says
// the state is not kept: then `instead.why` names the rule and
// `instead.expect(before)` gives the screen that comes back. A row's
// `verify` adds checks the screen record cannot hold (a countdown that
// started again, a video playing from its start, auto-forward off).
//
// To add a row: give the folder what the state needs in resumeManifest()
// (new items go where the story order wants them; new pictures in
// MEDIA), then append an object to RESUME_ROWS with
// - `name`: a short camelCase name (the scenario part's name);
// - `state`: the state in words, as the checks print it;
// - `startAt` (optional): an item id to open at (`#start=<id>`);
// - `reach(game, ctx)`: reads to the state from there, with Play all
//   routes off, calling `await ctx.playAll()` once (`ctx.on` is the
//   column's setting);
// - `timeScale` (optional): the test time scale every open of the row
//   gets (openGame's `timeScale`), for a row that waits out the player's
//   timers; its waits scale with it;
// - `instead` (optional): `{ why, expect(before) }` for a state that is
//   not kept;
// - `verify` (optional): `async (game, before, after, ctx)` resolving
//   null when the comeback is right, else what is wrong, in words;
// - `savedAt` (optional): the item id the state record's place names
//   where it is not the item on screen (a choice offered again at a
//   `"return"` route's end is drawn over its decision's `after` item but
//   saved at the route's last item, where the wheel stands).
// Every check names the row, the column and the comeback (reload or
// reopen), and each run checks that the game logged no error.

import { copyFileSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { setPlayAll, sleep } from "./core.mjs";
import { openGame } from "./kinetic.mjs";

// The demo's files the folder uses (fixtures/demo).
const MEDIA = [
  "intro-title.jpg",
  "text-speech.jpg",
  "floor-clip.mp4",
  "floor-clip.poster.jpg",
  "branch-decide.jpg",
  "route1-start.jpg",
  "route2-start.jpg",
  "text-bare.jpg",
  "look-fade.jpg",
  "after-start.jpg",
  "chain-still.jpg",
  "branch-title.jpg",
];

// The text hold settings' defaults (docs/content-format.md, "Timing").
const MIN_HOLD_MS = 1500;
const MS_PER_CHAR = 60;
// The autoForward row's test time scale (docs/plan.md Phase 62 item 7):
// its holds at a quarter, still long enough on `plain-2` to record the
// screen and its state record before auto-forward moves on.
const AUTO_SCALE = 0.25;

/**
 * The folder's manifest: a short train journey. The main line (`open` to
 * `clip`, a video) reaches `decide`, where `fork` offers three lines:
 * North and South go on to the shared span `halt` (a red signal), East
 * is the continuing route; all meet at `station`. Inside `halt`, `signal`
 * offers Step down (an ending: the choice again), Stay aboard (its
 * continuing route, joining at the signal's change, h-2), Pick another
 * line, going back to `fork` (`returnTo`, Phase 63 item 8), a decision a
 * shared span holds (Phase 61 item 12), and Look back once more, going
 * back to `fork` too but marked filler (Phase 64 item 3). `later` follows `fork`:
 * After North for North, After South for South (its continuing route);
 * East passes it, all joining at `tour`, where `visit`, a pure choice,
 * offers two calls (the baker, the smith), each going on to `pause`, a
 * between-only span (Phase 63 item 3): played after the first call, not
 * after the second. Then `night` and `final`, the story's end. Three
 * chapters (docs/plan.md Phase 61 item 3) start at `open`, `decide` and
 * `night`, and a fourth inside South, at `s-2` (Phase 63 item 1). North and South draw pictures on their choice rows, East none
 * (Phase 61 item 7).
 */
export function resumeManifest() {
  const image = (id, file, text, extra = {}) => ({
    id,
    type: "image",
    file,
    text,
    ...extra,
  });
  const line = (id, text) => ({ id, type: "text", text });
  const route = (id, label, start, end, extra = {}) => ({
    id,
    label,
    start,
    end,
    ...extra,
  });
  return {
    schemaVersion: 1,
    storyId: "kinetic-resume-matrix",
    title: "Kinetic resume matrix",
    width: 960,
    height: 540,
    items: [
      image("open", "intro-title.jpg", "The night train leaves at dawn."),
      image("plain", "text-speech.jpg", "Tickets ready, please.", {
        speaker: "Guard",
      }),
      line(
        "plain-2",
        "Rain runs along the window while the carriage rocks from side to side, and the lamps hum softly overhead.",
      ),
      line("plain-3", "A tunnel opens ahead."),
      {
        id: "clip",
        type: "video",
        file: "floor-clip.mp4",
        poster: "floor-clip.poster.jpg",
        durationSeconds: 6.0,
      },
      image("decide", "branch-decide.jpg", "The line splits at the signal."),
      image("n-1", "route1-start.jpg", "The northern line climbs."),
      line("n-2", "Snow gathers on the tracks."),
      image("s-1", "route2-start.jpg", "The southern line runs by the sea."),
      line("s-2", "Gulls follow the train for a while."),
      image("e-1", "text-bare.jpg", "The eastern line crosses a plain."),
      line("e-2", "Wheat fields roll past for an hour."),
      image("h-1", "look-fade.jpg", "A red signal holds the train."),
      line("hd-1", "You step down onto the gravel to stretch your legs."),
      line("hs-1", "You stay in your seat and read."),
      line("hb-1", "You walk back along the platform to pick another line."),
      line("hf-1", "Look back once more."),
      line("h-2", "At last the signal turns green."),
      image("station", "after-start.jpg", "Every line meets at the junction."),
      image("nl-1", "chain-still.jpg", "Your coat still smells of snow."),
      image("sl-1", "route2-start.jpg", "Salt dries on your sleeves."),
      image(
        "tour",
        "text-speech.jpg",
        "Two old friends live near the junction.",
      ),
      line("v-1", "You call on the baker."),
      line("w-1", "You call on the smith."),
      line("p-1", "An hour passes over tea."),
      line("night", "Night falls over the junction."),
      image("final", "branch-title.jpg", "The last stop. Everyone steps down."),
    ],
    branches: [
      {
        id: "fork",
        after: "decide",
        prompt: "Which way does the train go?",
        routes: [
          route("north", "The northern line", "n-1", "n-2", {
            result: "continue",
            then: "halt",
            picture: "route1-start.jpg",
          }),
          route("south", "The southern line", "s-1", "s-2", {
            result: "continue",
            then: "halt",
            picture: "route2-start.jpg",
          }),
          route("east", "The eastern line", "e-1", "e-2"),
        ],
        // `halt` holds `signal`, so it is a `sharedHolding` span.
        sharedHolding: [
          { id: "halt", start: "h-1", end: "h-2", result: "continue" },
        ],
        continuingRoute: "east",
        continueAt: "station",
      },
      {
        id: "signal",
        after: "h-1",
        prompt: "The train waits at the signal.",
        routes: [
          route("step-down", "Step down", "hd-1", "hd-1"),
          route("stay", "Stay aboard", "hs-1", "hs-1"),
          // Goes back to `fork`, whose span holds this decision (Phase 63
          // item 8): its end offers the lines again.
          route("back", "Pick another line", "hb-1", "hb-1", {
            result: "return",
            returnTo: "fork",
          }),
          // Goes back to `fork` too, holding only its choice's text, so
          // marked filler (Phase 64 item 3): Play all routes passes it by.
          route("look", "Look back once more", "hf-1", "hf-1", {
            result: "return",
            returnTo: "fork",
            filler: true,
          }),
        ],
        continuingRoute: "stay",
        continueAt: "h-2",
      },
      {
        id: "later",
        after: "station",
        prompt: "What did the journey leave you with?",
        follows: "fork",
        routes: [
          route("n-later", "After the north", "nl-1", "nl-1", {
            result: "continue",
            when: ["north"],
          }),
          route("s-later", "After the south", "sl-1", "sl-1", {
            when: ["south"],
          }),
        ],
        continuingRoute: "s-later",
        continueAt: "tour",
      },
      {
        id: "visit",
        after: "tour",
        prompt: "Whom do you call on first?",
        routes: [
          route("baker", "The baker", "v-1", "v-1", { then: "pause" }),
          route("smith", "The smith", "w-1", "w-1", { then: "pause" }),
        ],
        shared: [{ id: "pause", start: "p-1", end: "p-1", between: true }],
      },
    ],
    chapters: [
      { id: "ch-dawn", label: "Chapter 1: Dawn", start: "open" },
      { id: "ch-signal", label: "Chapter 2: The signal", start: "decide" },
      { id: "ch-night", label: "Chapter 3: Night", start: "night" },
      { id: "ch-shore", label: "Interlude: The southern shore", start: "s-2" },
    ],
  };
}

/**
 * Writes the matrix folder at `dest` (emptied first) from `source`, a
 * built demo folder (its index.html, app.js and the pictures in MEDIA),
 * with resumeManifest() as manifest.json and manifest.js. Returns `dest`.
 */
export function buildResumeFolder(source, dest) {
  rmSync(dest, { recursive: true, force: true });
  mkdirSync(dest, { recursive: true });
  for (const file of ["index.html", "app.js", ...MEDIA]) {
    copyFileSync(join(source, file), join(dest, file));
  }
  const json = JSON.stringify(resumeManifest(), null, 2);
  writeFileSync(join(dest, "manifest.json"), json);
  writeFileSync(
    join(dest, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return dest;
}

/** An item's text hold at the default settings (docs/content-format.md, "Timing"). */
function holdMsOf(id) {
  const text = resumeManifest().items.find((it) => it.id === id)?.text ?? "";
  return Math.max(MIN_HOLD_MS, [...text].length * MS_PER_CHAR);
}

// Read in the page: what current() does not report. `routes`, the open
// routes as the player has them (the item trace's last record, its
// `routeStack`, src/render/trace.ts), `decision/route` outermost first;
// `countdown`, the seconds Play all routes' status line shows on an open
// choice, null with none; `video`, the stage's video when it shows
// (`{ src, paused, time }`), else null; `playAll`, the Esc screen's
// switch.
const READ_MORE = () => {
  const trace = window.__kineticTrace;
  const last = Array.isArray(trace) ? trace.at(-1) : undefined;
  const panel = document.getElementById("choice");
  const auto = panel?.querySelector(".choice-auto") ?? null;
  const counting =
    panel !== null && !panel.hidden && auto !== null && !auto.hidden;
  const digits = counting
    ? (auto.querySelector(".choice-auto-text")?.textContent ?? "").match(/\d+/g)
    : null;
  const video = document.getElementById("visual-video");
  const shown = video !== null && getComputedStyle(video).display !== "none";
  return {
    routes:
      last === undefined
        ? null
        : last.routeStack.map((frame) => `${frame.decision}/${frame.route}`),
    countdown:
      digits === null || digits === undefined ? null : Number(digits.at(-1)),
    video: shown
      ? {
          src: video.getAttribute("src") ?? "",
          paused: video.paused,
          time: Math.round(video.currentTime * 100) / 100,
        }
      : null,
    playAll:
      document
        .querySelector(".config-play-all")
        ?.getAttribute("aria-pressed") === "true",
  };
};

// Read in the page: each picture drawn on the open choice's rows, its src
// and whether it has loaded and decoded (a picture with a size).
const READ_ROW_PICTURES = () =>
  [...document.querySelectorAll("#choice .choice-picture img")].map((img) => ({
    src: img.getAttribute("src"),
    loaded: img.complete && img.naturalWidth > 0,
  }));

/**
 * What the game `game` (an openGame handle opened with `trace: true`)
 * shows: `item` (the stage's item id), `routes` (the open routes,
 * `decision/route`), `choice` (null, or its prompt and each row as
 * `<number> <label>` with ` [<picture>]` for a row's picture as drawn,
 * ` (seen)` and ` (next)`, the row Play all routes will take), `countdown` (the seconds Play all routes' status
 * line shows, null for none), `endCard` (its words, or null), `screen`
 * ("esc", "map" or null), `playAll` (the setting) and `video` (the
 * stage's video file, or null). `videoTime` and `videoPaused` say where
 * that video is; sameScreen() compares neither, nor the countdown's
 * seconds (only whether one runs).
 */
export async function screenOf(game) {
  const now = await game.current();
  const more = await game.page.evaluate(READ_MORE);
  return {
    item: now.id,
    routes: more.routes,
    choice:
      now.choice === null
        ? null
        : {
            prompt: now.choice.prompt,
            rows: now.choice.rows.map(
              (row) =>
                `${row.continue ? "0" : row.number} ${row.label}${row.picture ? ` [${row.picture}]` : ""}${row.seen ? " (seen)" : ""}${row.next ? " (next)" : ""}`,
            ),
          },
    countdown: more.countdown,
    endCard: now.endCard,
    screen: now.screen,
    playAll: more.playAll,
    video: more.video?.src ?? null,
    videoTime: more.video?.time ?? null,
    videoPaused: more.video?.paused ?? null,
  };
}

/**
 * The fields where `after` differs from `expected` (two screenOf()
 * records), as `field: expected -> got` lines; empty when they agree.
 * A countdown counts as running or not, its seconds left out.
 */
export function sameScreen(expected, after) {
  const view = (screen) => ({
    item: screen.item,
    routes: screen.routes,
    choice: screen.choice,
    countdown: screen.countdown === null ? "none" : "running",
    endCard: screen.endCard,
    screen: screen.screen,
    playAll: screen.playAll,
    video: screen.video,
  });
  const want = view(expected);
  const got = view(after);
  return Object.keys(want)
    .filter((key) => JSON.stringify(want[key]) !== JSON.stringify(got[key]))
    .map(
      (key) =>
        `${key}: ${JSON.stringify(want[key])} -> ${JSON.stringify(got[key])}`,
    );
}

/**
 * With Play all routes on (`on`), null when the open choice's row Play
 * all routes takes next (`(next)`) is `label`, else what is wrong: a
 * route going back with content leaves the line it came in by unplayed
 * this pass, so the countdown comes back to it; a filler one does not
 * (docs/plan.md Phase 64 item 3). Null with it off.
 */
function nextRow(after, on, label) {
  if (!on) return null;
  const next = after.choice?.rows.find((row) => row.endsWith("(next)"));
  return next?.includes(label)
    ? null
    : `Play all routes takes ${JSON.stringify(next)} next, not ${label}`;
}

/** Space, then waits for the item `id` (an openGame handle). */
async function spaceTo(game, id) {
  await game.press("Space");
  return game.waitForItem(id, { timeout: 5000 });
}

/** Fires the open item's decision with Space, picks row `number`, waits for `id`. */
async function pickTo(game, number, id) {
  await game.press("Space");
  await game.waitForChoice({ timeout: 5000 });
  await game.pickRoute(number);
  return game.waitForItem(id, { timeout: 5000 });
}

/**
 * Polls `read()` until `ready(value)`, for up to `ms`; resolves with the
 * last value.
 */
async function until(read, ready, ms = 5000) {
  const end = Date.now() + ms;
  for (;;) {
    const value = await read();
    if (ready(value) || Date.now() >= end) return value;
    await sleep(50);
  }
}

/** Waits until the stage's video plays at `seconds` or later; throws if it does not. */
async function playedTo(game, seconds) {
  const at = await until(
    () => game.page.evaluate(READ_MORE),
    (more) =>
      more.video !== null && !more.video.paused && more.video.time >= seconds,
    8000,
  );
  if (at.video === null || at.video.paused || at.video.time < seconds) {
    throw new Error(
      `the video did not play to ${seconds} s: ${JSON.stringify(at.video)}`,
    );
  }
}

/**
 * The chapter the Esc screen names (its `.help-chapter` line), read with
 * the screen opened by Escape and closed again; null when it names none.
 */
async function escChapter(game) {
  await game.press("Escape");
  await game.waitForItem((now) => now.screen === "esc", { timeout: 5000 });
  const line = await game.page.evaluate(() => {
    const el = document.querySelector("#help .help-chapter");
    return el === null || el.hidden ? null : el.textContent;
  });
  await game.press("Escape");
  await game.waitForItem((now) => now.screen === null, { timeout: 5000 });
  return line;
}

/** Wheel notches back (one step each, render/wheel.ts) until the item `id` shows. */
async function wheelBackTo(game, id) {
  const cdp = await game.page.createCDPSession();
  for (let notch = 0; notch < 8; notch += 1) {
    if ((await game.current()).id === id) return;
    await cdp.send("Input.dispatchMouseEvent", {
      type: "mouseWheel",
      x: 400,
      y: 300,
      deltaX: 0,
      deltaY: -100,
    });
    await sleep(150); // past the wheel's rate cap
  }
  await game.waitForItem(id, { timeout: 1000 });
}

/** The rows: one state each (the file's header says how to add one). */
export const RESUME_ROWS = [
  {
    name: "plainItem",
    state: "the stage on a plain main-line item",
    async reach(game, ctx) {
      await ctx.playAll();
      await spaceTo(game, "plain");
    },
  },
  {
    name: "inRoute",
    state: "the stage on an item inside a route",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await pickTo(game, 2, "s-1");
      await spaceTo(game, "s-2");
    },
  },
  {
    name: "openChoice",
    state:
      "an open choice (Play all routes off: waiting; on: its countdown running)",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await game.press("Space");
      await game.waitForChoice({ timeout: 5000 });
      if (!ctx.on) return;
      // Let the countdown run down a little, so a comeback shows whether
      // it started again or went on.
      const read = () => game.page.evaluate(READ_MORE);
      const first = await until(read, (more) => more.countdown !== null);
      await until(
        read,
        (more) =>
          more.countdown !== null && more.countdown <= first.countdown - 2,
        5000,
      );
    },
    async verify(_game, before, after, ctx) {
      if (!ctx.on) return null;
      return after.countdown !== null && after.countdown > before.countdown
        ? null
        : `the countdown did not start again: ${before.countdown} s left before, ${after.countdown} s after`;
    },
  },
  {
    name: "picturedChoice",
    state:
      "an open choice whose rows draw pictures, two pictured and one plain",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await game.press("Space");
      await game.waitForChoice({ timeout: 5000 });
      const pictures = (await game.current()).choice.rows.map(
        (row) => row.picture,
      );
      if (
        JSON.stringify(pictures) !==
        JSON.stringify(["route1-start.jpg", "route2-start.jpg", null])
      ) {
        throw new Error(
          `the rows drew ${JSON.stringify(pictures)} before the comeback`,
        );
      }
    },
    async verify(game) {
      const drawn = await until(
        () => game.page.evaluate(READ_ROW_PICTURES),
        (rows) => rows.length === 2 && rows.every((row) => row.loaded),
      );
      return drawn.length === 2 && drawn.every((row) => row.loaded)
        ? null
        : `the row pictures are not drawn: ${JSON.stringify(drawn)}`;
    },
  },
  {
    name: "endCard",
    state: "the end card at the story's end",
    startAt: "night",
    async reach(game, ctx) {
      await ctx.playAll();
      await game.press("Space");
      await game.waitForItem(
        (now) => now.id === "final" && now.endCard !== null,
        {
          timeout: 5000,
        },
      );
    },
  },
  {
    name: "escScreen",
    state: "the Esc screen open over a main-line item",
    async reach(game, ctx) {
      await ctx.playAll();
      await spaceTo(game, "plain");
      await game.press("Escape");
      await game.waitForItem((now) => now.screen === "esc", { timeout: 5000 });
    },
    instead: {
      why: "an open Esc screen is not saved (main.ts saves the place, the settings, helpSeen and the map's view): the game comes back on the item beneath it, the Esc screen closed",
      expect: (before) => ({ ...before, screen: null }),
    },
  },
  {
    name: "branchMap",
    state: "the branch map open over a main-line item",
    async reach(game, ctx) {
      await ctx.playAll();
      await spaceTo(game, "plain");
      await game.press("m");
      await game.waitForItem((now) => now.screen === "map", { timeout: 5000 });
    },
    instead: {
      why: "an open branch map is not saved (only the view it would open with, mapView): the game comes back on the item beneath it, the map closed",
      expect: (before) => ({ ...before, screen: null }),
    },
  },
  {
    name: "videoPartway",
    state: "a video item playing, partway through its clip",
    startAt: "plain-3",
    async reach(game, ctx) {
      await ctx.playAll();
      await spaceTo(game, "clip");
      await playedTo(game, 1.5);
    },
    instead: {
      why: "a video's place in its clip is not saved (the state record holds the item, not the clip's time): the video item comes back and plays again from its start, as a fresh entry does (render/visual.ts)",
      expect: (before) => before,
    },
    async verify(game, before) {
      const more = await until(
        () => game.page.evaluate(READ_MORE),
        (m) => m.video !== null && !m.video.paused && m.video.time > 0,
        8000,
      );
      if (more.video === null || more.video.paused) {
        return `the video is not playing: ${JSON.stringify(more.video)}`;
      }
      return more.video.time < before.videoTime
        ? null
        : `the video went on at ${more.video.time} s, not from its start (it was at ${before.videoTime} s)`;
    },
  },
  {
    name: "videoReadBefore",
    state:
      "a video read past before, played again by Space and partway through its clip",
    startAt: "plain-3",
    async reach(game, ctx) {
      await ctx.playAll();
      await spaceTo(game, "clip");
      await spaceTo(game, "decide");
      await wheelBackTo(game, "plain-3");
      await spaceTo(game, "clip");
      await playedTo(game, 1.5);
    },
    instead: {
      why: "a load is a jump (machine/types.ts, ArrivalKind), and a jump onto a video read before shows it still (docs/player.md, Moving through the story; render/visual.ts playbackModeFor): the video item comes back on its poster, paused, until Space reads on",
      expect: (before) => before,
    },
    async verify(game) {
      await sleep(1000); // a video that plays would have started by now
      const more = await game.page.evaluate(READ_MORE);
      return more.video?.paused && more.video.time === 0
        ? null
        : `the video is not held at its start: ${JSON.stringify(more.video)}`;
    },
  },
  {
    name: "autoForward",
    state: "auto-forward running, its hold counting on a line",
    timeScale: AUTO_SCALE,
    async reach(game, ctx) {
      await ctx.playAll();
      await spaceTo(game, "plain");
      await game.press("a");
      // Auto-forward moves on by itself: on at `plain`, already shown long
      // enough or nearly, it goes on to `plain-2` and holds there.
      await game.waitForItem("plain-2", {
        timeout: MIN_HOLD_MS * AUTO_SCALE + 3000,
      });
    },
    instead: {
      why: "auto-forward is not saved: every load starts manual (docs/player.md, Reading; main.ts creates the machine without autoAdvance), so the line comes back and waits for Space",
      expect: (before) => before,
    },
    async verify(game) {
      const wait = (holdMsOf("plain-2") + 1500) * AUTO_SCALE;
      await sleep(wait);
      const now = await game.current();
      return now.id === "plain-2"
        ? null
        : `the game moved on to ${now.id} within ${wait} ms: auto-forward came back`;
    },
  },
  {
    name: "sharedSpan",
    state: "a route inside a shared span (North gone on to the halt)",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await pickTo(game, 1, "n-1");
      await spaceTo(game, "n-2");
      await spaceTo(game, "h-1");
    },
  },
  {
    name: "heldRoute",
    state:
      "a route of a decision inside a shared span (North gone on to the halt, then Step down at the signal)",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await pickTo(game, 1, "n-1");
      await spaceTo(game, "n-2");
      await spaceTo(game, "h-1");
      await pickTo(game, 1, "hd-1");
    },
  },
  {
    name: "goneBack",
    state:
      "a choice offered again by a route going back with content (North, then Pick another line at the signal: the lines again)",
    startAt: "decide",
    // Drawn over `decide`, saved where the wheel stands (item 12b).
    savedAt: "hb-1",
    async reach(game, ctx) {
      await pickTo(game, 1, "n-1");
      await spaceTo(game, "n-2");
      await spaceTo(game, "h-1");
      await pickTo(game, 3, "hb-1");
      await ctx.playAll();
      await game.press("Space");
      await game.waitForChoice({ timeout: 5000 });
    },
    async verify(_game, _before, after, ctx) {
      // Drawn as first offered, over the lines' own item (docs/plan.md
      // Phase 63 item 12b), not over Pick another line's hb-1.
      if (after.item !== "decide") {
        return `the choice is over ${after.item}, not decide`;
      }
      if (after.choice?.prompt !== "Which way does the train go?") {
        return `the open choice is ${JSON.stringify(after.choice?.prompt)}, not the lines`;
      }
      if (JSON.stringify(after.routes) !== "[]") {
        return `the open routes are ${JSON.stringify(after.routes)}, not none`;
      }
      return nextRow(after, ctx.on, "The northern line");
    },
  },
  {
    name: "goneBackFiller",
    state:
      "a choice offered again by a filler route going back (North, then Look back once more at the signal: the lines again)",
    startAt: "decide",
    savedAt: "hf-1",
    async reach(game, ctx) {
      await pickTo(game, 1, "n-1");
      await spaceTo(game, "n-2");
      await spaceTo(game, "h-1");
      await pickTo(game, 4, "hf-1");
      await ctx.playAll();
      await game.press("Space");
      await game.waitForChoice({ timeout: 5000 });
    },
    async verify(_game, _before, after, ctx) {
      if (after.item !== "decide") {
        return `the choice is over ${after.item}, not decide`;
      }
      return nextRow(after, ctx.on, "The southern line");
    },
  },
  {
    name: "chapterLine",
    state:
      "inside a route in the second chapter, the Esc screen naming that chapter",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await pickTo(game, 2, "s-1");
      const line = await escChapter(game);
      if (line !== "Chapter 2: The signal") {
        throw new Error(`the Esc screen named ${JSON.stringify(line)} before`);
      }
    },
    async verify(game) {
      const line = await escChapter(game);
      return line === "Chapter 2: The signal"
        ? null
        : `the Esc screen names ${JSON.stringify(line)}, not "Chapter 2: The signal"`;
    },
  },
  {
    name: "chapterInRoute",
    state:
      "landed by the branch map on a chapter inside a route (South read through to the halt, then the chapter at its second line clicked)",
    startAt: "decide",
    async reach(game, ctx) {
      await ctx.playAll();
      await pickTo(game, 2, "s-1");
      await spaceTo(game, "s-2");
      await spaceTo(game, "h-1");
      await game.press("m");
      await game.waitForItem((now) => now.screen === "map", { timeout: 5000 });
      // Focus the heading as assistive tech does, then Enter (a node's
      // keyboard path, the same jump as a click).
      // The map draws its nodes on the next frame: wait for the heading.
      const focused = await until(
        () =>
          game.page.evaluate(() => {
            const heading = [
              ...document.querySelectorAll("#branchmap [data-c]"),
            ].find((el) =>
              (el.getAttribute("aria-label") ?? "").includes("southern shore"),
            );
            heading?.focus();
            return heading !== undefined && document.activeElement === heading;
          }),
        (ok) => ok,
        3000,
      );
      if (!focused) throw new Error("the chapter's heading took no focus");
      await game.press("Enter");
      await game.waitForItem((now) => now.id === "s-2" && now.screen === null, {
        timeout: 5000,
      });
      const line = await escChapter(game);
      if (line !== "Interlude: The southern shore") {
        throw new Error(`the Esc screen named ${JSON.stringify(line)} before`);
      }
    },
    async verify(game, _before, after) {
      if (JSON.stringify(after.routes) !== JSON.stringify(["fork/south"])) {
        return `the open routes are ${JSON.stringify(after.routes)}, not South`;
      }
      const line = await escChapter(game);
      return line === "Interlude: The southern shore"
        ? null
        : `the Esc screen names ${JSON.stringify(line)}, not the route's chapter`;
    },
  },
  {
    name: "betweenSpan",
    state:
      "inside a between-only span (the baker called on first, the hour passing)",
    startAt: "tour",
    async reach(game, ctx) {
      await ctx.playAll();
      await pickTo(game, 1, "v-1");
      await spaceTo(game, "p-1");
    },
    async verify(game, _before, after, ctx) {
      if (JSON.stringify(after.routes) !== JSON.stringify(["visit/baker"])) {
        return `the open routes are ${JSON.stringify(after.routes)}, not the baker`;
      }
      // Reading on after the last comeback only (it saves what it reads):
      // the span's end offers the choice again, the smith unplayed, and
      // the smith's end skips the span for the night.
      if (ctx.how === "after a reload") return null;
      await game.press("Space");
      const { choice } = await game.waitForChoice({ timeout: 5000 });
      if (choice.prompt !== "Whom do you call on first?") {
        return `the span's end offered ${JSON.stringify(choice.prompt)}`;
      }
      await game.pickRoute(2);
      await game.waitForItem("w-1", { timeout: 5000 });
      await game.press("Space");
      const next = await until(
        () => game.current(),
        (now) => now.id !== "w-1",
      );
      return next.id === "night"
        ? null
        : `the smith's end went on to ${next.id}, not night`;
    },
  },
  {
    name: "followsPick",
    state:
      "a following decision's route entered by the earlier pick (North, then After the north with no choice)",
    startAt: "decide",
    async reach(game, ctx) {
      await pickTo(game, 1, "n-1");
      await spaceTo(game, "n-2");
      await spaceTo(game, "h-1");
      await pickTo(game, 2, "hs-1");
      for (const id of ["h-2", "station"]) {
        await spaceTo(game, id);
      }
      await spaceTo(game, "nl-1");
      // With Play all routes on the following decision is an ordinary one
      // (docs/content-format.md, "Branches"), so the column's setting is
      // turned on once inside the route.
      await ctx.playAll();
    },
  },
];

/**
 * Runs one row of RESUME_ROWS with Play all routes `on` (true or false) on
 * the matrix folder `folder` (buildResumeFolder), on `engine`, keeping the
 * reader's storage in the folder `profile` (emptied first), and records
 * each result with `check(name, ok, evidence)` (a scenario's check).
 */
export async function runResumeRow(
  row,
  { folder, on, engine, profile, check },
) {
  const label = `${row.name}, Play all routes ${on ? "on" : "off"}`;
  const kept = row.instead === undefined ? "" : " (not kept)";
  rmSync(profile, { recursive: true, force: true });
  const base = {
    engine,
    log: null,
    language: "en",
    profile,
    trace: true,
    ...(row.timeScale === undefined ? {} : { timeScale: row.timeScale }),
  };
  let game = await openGame(folder, {
    ...base,
    playAll: false,
    ...(row.startAt === undefined ? {} : { startAt: row.startAt }),
  });
  try {
    let applied = 0;
    const ctx = {
      on,
      async playAll() {
        applied += 1;
        if (!on) return;
        const cdp = await game.page.createCDPSession();
        const { after, closed } = await setPlayAll(game.page, cdp, true);
        if (after.playPressed !== "true" || !closed) {
          throw new Error(
            `Play all routes did not turn on (${after.playLabel}, closed ${closed})`,
          );
        }
      },
    };
    await row.reach(game, ctx);
    if (applied !== 1) {
      throw new Error(
        `${row.name}: reach called ctx.playAll() ${applied} times, not once`,
      );
    }
    const before = await screenOf(game);
    // The record the player saved there: its place and the setting.
    const record = await until(
      () => game.savedState(),
      (saved) =>
        saved?.ctx?.lastShown === before.item &&
        saved?.settings?.playAllRoutes === on,
    );
    const expected =
      row.instead === undefined ? before : row.instead.expect(before);
    const comeback = async (how) => {
      await until(
        () => game.current(),
        (now) => now.id === expected.item,
      );
      await sleep(400); // a choice, its countdown or the end card drawn
      const after = await screenOf(game);
      const wrong = sameScreen(expected, after);
      const extra =
        row.verify === undefined
          ? null
          : await row.verify(game, before, after, { on, how });
      check(
        `${label}: ${row.state}${kept}; ${how}`,
        wrong.length === 0 && extra === null,
        {
          ...(row.instead === undefined ? {} : { instead: row.instead.why }),
          wrong,
          ...(extra === null ? {} : { verify: extra }),
          before,
          after,
        },
      );
    };
    const savedOk =
      record?.ctx?.lastShown === (row.savedAt ?? before.item) &&
      record?.settings?.playAllRoutes === on;
    check(
      `${label}: the state record saved at the state names its item and the setting`,
      savedOk,
      { before, lastShown: record?.ctx?.lastShown, settings: record?.settings },
    );
    await game.reload();
    await comeback("after a reload");
    const errors = game.errors();
    await game.close();
    game = await openGame(folder, { ...base, savedState: record });
    await comeback("closed and opened again with the saved state");
    errors.push(...game.errors());
    check(
      `${label}: the console stayed clean`,
      errors.length === 0,
      errors.join(" | "),
    );
  } finally {
    await game.close();
  }
}
