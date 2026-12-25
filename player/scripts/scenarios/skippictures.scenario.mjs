// What the reader sees of each picture in a skip (docs/plan.md Phase 69 item
// 4), on a folder of its own: pictures of one colour each, large enough that
// a browser takes longer to decode one than a skip stays on it, brought in
// every way that once showed them black or not at all: a plain cut, a
// dissolve, a fade through black, a fade-in and a rise out of black as
// `motion`, a loop that starts unseen, a picture under a layer that fades
// in, a video (its poster), a layer that fades in on a line; and what a skip
// passes: a black picture with no line, a picture of no time (`moveOn: 0`)
// and the rest of a flip-book, whose first picture shows.
//
// The screen is watched as painted (screenwatch.mjs), not the page's
// elements: a skip over it shows each of those pictures whole, in order,
// with nothing dark or half drawn between two of them; the picture it stops
// on, a fade-in, stands whole from the first frame; and Space from there
// plays the next picture's dissolve as ever. The parts are the kinds of
// skip: `unseen` ("Skip unseen content too"), `seen` (Tab over what was
// read, after a reload, so nothing is decoded), `armed` (Tab on a choice,
// then a route).
//
// `space` is no skip (Phase 69 item 4c): Space pressed quickly, then the
// wheel both ways on a fresh page, through a story of its own of such
// pictures, faster than they decode. No frame is black, no press is lost,
// and a Space at an ordinary pace waits for nothing. Then two flip-books of
// such pictures (item 4d), an animation and an animated layer, opened afresh,
// where their later frames are not decoded yet, and read at an ordinary
// pace: no frame is black, and they show in order.

import { copyFileSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import { serveFolder } from "../testing/serve.mjs";
import {
  CHOICE_OPEN,
  CHROME_SCREEN,
  clickCenter,
  demoDir,
  HELP_CLOSED,
  HELP_OPEN,
  onWebKit,
  pressDigit,
  pressEscape,
  pressSpace,
  pressTab,
  scenarioRoot,
  sleep,
  wheel,
} from "./harness.mjs";
import { watchScreen } from "./screenwatch.mjs";

export const title =
  "each picture is painted whole, nothing black or half drawn: in every kind of skip, and under Space and the wheel";

// 4K: a decode takes either browser longer than a skip's 25 ms.
const WIDTH = 3840;
const HEIGHT = 2160;

/** Far apart from each other, from black and from each other's mixes. */
const COLOURS = {
  start: [90, 90, 90],
  cut: [220, 40, 40],
  dissolve: [40, 200, 60],
  fade: [50, 70, 230],
  fadeIn: [230, 210, 40],
  fromBlack: [220, 50, 210],
  sway: [40, 210, 210],
  flip1: [240, 130, 40],
  flip2: [130, 40, 90],
  flip3: [60, 110, 60],
  under: [140, 80, 230],
  poster: [160, 220, 130],
  noTime: [110, 60, 30],
  over: [250, 170, 190],
  stop: [235, 235, 235],
  next: [30, 120, 150],
  route1: [180, 180, 60],
  route2: [100, 160, 250],
  route3: [200, 90, 120],
  after: [120, 200, 180],
  black: [0, 0, 0],
};

/** A grainy PNG of `colour`: one noisy row repeated, so the file is small. */
function grainyPng([r, g, b]) {
  const chunk = (type, data) => {
    const head = Buffer.alloc(8);
    head.writeUInt32BE(data.length, 0);
    head.write(type, 4, "latin1");
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])), 0);
    return Buffer.concat([head, data, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(WIDTH, 0);
  ihdr.writeUInt32BE(HEIGHT, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  const row = Buffer.alloc(WIDTH * 3 + 1);
  for (let x = 0; x < WIDTH; x += 1) {
    const grain = r + g + b === 0 ? 0 : ((x * 7919) % 11) - 5;
    row.set([r + grain, g + grain, b + grain], 1 + x * 3);
  }
  const rows = Buffer.concat(Array.from({ length: HEIGHT }, () => row));
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(rows, { level: 1 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

const picture = (id, more = {}) => ({
  id,
  type: "image",
  file: `media/${id}.png`,
  ...more,
});
const line = (id, more = {}) => ({ id, type: "text", text: "Rain.", ...more });
const alphaIn = (seconds) => ({ from: 0, steps: [{ to: 1, seconds }] });
const tint = (n) => [
  n,
  0,
  0,
  0,
  0,
  0,
  n,
  0,
  0,
  0,
  0,
  0,
  n,
  0,
  0,
  0,
  0,
  0,
  1,
  0,
];
/** A picture filling the stage over the item's own. */
const still = (id) => ({
  file: `media/${id}.png`,
  x: 0,
  y: 0,
  width: 1920,
  height: 1080,
});
/** The same, fading in. */
const cover = (id) => ({
  ...still(id),
  motion: { tracks: { alpha: alphaIn(1) } },
});
const clip = (id, poster) => ({
  id,
  type: "video",
  file: "media/clip.mp4",
  poster: `media/${poster}.png`,
  durationSeconds: 3,
});

const ITEMS = [
  picture("start", { text: "The boats come in." }),
  line("start-1"),
  picture("cut"),
  line("cut-1"),
  picture("dissolve", { transition: { kind: "dissolve", seconds: 0.5 } }),
  line("dissolve-1"),
  picture("fade", { transition: { kind: "fade", out: 0.5, hold: 0.5, in: 1 } }),
  line("fade-1"),
  picture("fadeIn", { motion: { tracks: { alpha: alphaIn(2) } } }),
  line("fadeIn-1"),
  picture("fromBlack", {
    motion: {
      tracks: {
        color: { from: tint(0), steps: [{ to: tint(1), seconds: 2 }] },
      },
    },
  }),
  line("fromBlack-1"),
  picture("black"),
  picture("sway", {
    motion: {
      tracks: {
        alpha: {
          from: 0,
          steps: [
            { to: 1, seconds: 1 },
            { to: 0, seconds: 1 },
          ],
          repeat: true,
        },
      },
    },
  }),
  line("sway-1"),
  picture("flip1", { moveOn: 0.1 }),
  picture("flip2", { moveOn: 0.1 }),
  picture("flip3", { moveOn: 0.1 }),
  picture("base", { file: "media/start.png", layers: [cover("under")] }),
  line("under-1"),
  clip("clip", "poster"),
  line("clip-1"),
  picture("noTime", { moveOn: 0 }),
  picture("cut2", { file: "media/cut.png" }),
  line("over", { layers: [cover("over")] }),
  picture("stop", { motion: { tracks: { alpha: alphaIn(2) } } }),
  line("stop-1"),
  picture("next", { transition: { kind: "dissolve", seconds: 0.8 } }),
  picture("route1", { text: "The left bank." }),
  picture("route2", { motion: { tracks: { alpha: alphaIn(2) } } }),
  line("route2-1"),
  picture("route3"),
  picture("other", { file: "media/cut.png", text: "The right bank." }),
  picture("after", { text: "The bridge." }),
  line("after-1"),
];

const BRANCHES = [
  {
    id: "banks",
    after: "next",
    prompt: "Which bank?",
    routes: [
      {
        id: "left",
        label: "Left",
        start: "route1",
        end: "route3",
        result: "continue",
      },
      { id: "right", label: "Right", start: "other", end: "other" },
    ],
    continuingRoute: "right",
    continueAt: "after",
  },
];

/** What a skip from the start shows, in order: colours, as the screen has them. */
const SHOWN = [
  "start",
  "cut",
  "dissolve",
  "fade",
  "fadeIn",
  "fromBlack",
  "sway",
  "flip1",
  "under",
  "poster",
  "cut",
  "over",
  "stop",
];

function writeFolder(name) {
  const folder = join(scenarioRoot, `skippictures-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  copyFileSync(
    join(demoDir, "floor-clip.mp4"),
    join(folder, "media", "clip.mp4"),
  );
  for (const [file, colour] of Object.entries(COLOURS)) {
    writeFileSync(join(folder, "media", `${file}.png`), grainyPng(colour));
  }
  // Chrome asks a server for it; without one its console has a 404.
  writeFileSync(join(folder, "favicon.ico"), "");
  return folder;
}

/** Its manifest; `last`: the story ends at that item, before the choice. */
function writeManifest(folder, name, last) {
  if (last === undefined) writeStory(folder, name, ITEMS, BRANCHES);
  else {
    const end = ITEMS.findIndex(({ id }) => id === last) + 1;
    writeStory(folder, name, ITEMS.slice(0, end));
  }
}

function writeStory(folder, name, items, branches) {
  const json = JSON.stringify({
    schemaVersion: 1,
    storyId: `skippictures-${name}`,
    title: "Pictures in a skip",
    width: 1920,
    height: 1080,
    items,
    ...(branches === undefined ? {} : { branches }),
  });
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

/**
 * What a frame shows: a colour's name when every pixel of the picture away
 * from its edges, the pills and the text band is that colour, "dark" when all of them
 * are near black, else "mixed".
 */
function nameOf({ width, height, pixels }) {
  const near = (colour, by) => {
    for (let y = Math.round(height * 0.25); y < height * 0.55; y += 1) {
      for (let x = Math.round(width * 0.1); x < width * 0.9; x += 1) {
        const at = (y * width + x) * 4;
        for (let k = 0; k < 3; k += 1) {
          if (Math.abs(pixels[at + k] - colour[k]) > by) return false;
        }
      }
    }
    return true;
  };
  for (const [name, colour] of Object.entries(COLOURS)) {
    if (name !== "black" && near(colour, 18)) return name;
  }
  return near([0, 0, 0], 25) ? "dark" : "mixed";
}

/** The frames as runs of one name: `{ name, at, ms }`, `at` from `from`. */
function runsOf(frames, from, to) {
  const runs = [];
  for (const frame of frames) {
    const name = nameOf(frame);
    if (runs.at(-1)?.name !== name) runs.push({ name, at: frame.at - from });
  }
  return runs
    .map((run, i) => ({
      name: run.name,
      at: Math.round(run.at),
      ms: Math.round((runs[i + 1]?.at ?? to - from) - run.at),
    }))
    .filter((run) => run.at + run.ms > 0 && run.at <= to - from);
}

const inWords = (runs) =>
  runs.map((run) => `${run.name}@${run.at}+${run.ms}`).join(" ");

/** Logs when a skip starts and ends (the stage's `data-skip`), epoch ms. */
const LOG_SKIP = () => {
  const stage = document.getElementById("stage");
  window.__skip = {};
  new MutationObserver(() => {
    const value = stage.getAttribute("data-skip");
    const now = performance.timeOrigin + performance.now();
    if (value === "on") window.__skip.start ??= now;
    else if (window.__skip.start !== undefined) window.__skip.end ??= now;
  }).observe(stage, { attributes: true, attributeFilter: ["data-skip"] });
};

/**
 * `go` starts a skip; what the screen showed from then until `after` ms past
 * its end.
 */
async function watchSkip({ page, cdp }, go, after = 700) {
  await page.evaluate(LOG_SKIP);
  const stop = await watchScreen(page, cdp);
  await sleep(150);
  await go();
  await page.waitForFunction(() => window.__skip.end !== undefined, {
    timeout: 20_000,
  });
  await sleep(after);
  const frames = await stop();
  const { start, end } = await page.evaluate(() => window.__skip);
  return { runs: runsOf(frames, start, end + after), ms: end - start };
}

async function openFolder(open, name, last) {
  const folder = writeFolder(name);
  writeManifest(folder, name, last);
  const game = await open(name, {
    folder,
    closeHelp: true,
    manualChoices: true,
  });
  await game.page.setViewport(
    onWebKit ? { width: 1280, height: 720 } : CHROME_SCREEN,
  );
  return { ...game, folder };
}

/** Turns "Skip unseen content too" over. */
async function turnUnseen(cdp) {
  await pressEscape(cdp);
  await sleep(200);
  await clickCenter(cdp, ".config-skip-all");
  await sleep(100);
  await pressEscape(cdp);
  await sleep(500);
}

const ITEM_NOW = () =>
  document.getElementById("stage")?.getAttribute("data-item");

function checkShown(check, kind, { runs, ms }, want) {
  const whole = runs
    .map((run) => run.name)
    .filter((name) => name !== "dark" && name !== "mixed")
    .filter((name, i, all) => name !== all[i - 1]);
  check(
    `${kind}: each picture is painted whole, in order, and no other`,
    whole.join(",") === want.join(","),
    { ms: Math.round(ms), shown: inWords(runs), want: want.join(",") },
  );
  // The first run is the screen the skip started from (a choice, dimmed).
  const spoiled = runs
    .slice(1)
    .filter(({ name }) => name === "dark" || name === "mixed");
  check(`${kind}: no frame is black or half drawn`, spoiled.length === 0, {
    spoiled: inWords(spoiled),
    shown: inWords(runs),
  });
}

/**
 * The first reading, with "Skip unseen content too", as far as the choice,
 * which opens over the picture after `stop`; then Tab there (skip armed) and
 * the left bank, a route of its own pictures. Opened from disk, where Chrome
 * lets no page read a picture: there `black` shows as a picture does.
 */
async function unseen({ check, open }) {
  const game = await openFolder(open, "unseen");
  const { page, cdp } = game;
  await turnUnseen(cdp);
  const { runs, ms } = await watchSkip(game, () => pressTab(cdp), 150);
  const toStop = runs
    .slice(0, runs.findLastIndex(({ name }) => name === "stop") + 1)
    .filter(
      ({ name }, i, all) =>
        onWebKit || name !== "dark" || all[i - 1]?.name !== "fromBlack",
    );
  checkShown(check, "unseen", { runs: toStop, ms }, SHOWN);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 5000 });
  await sleep(300);
  await pressTab(cdp);
  const armed = await watchSkip(game, () => pressDigit(cdp, 1), 300);
  checkShown(check, "armed", armed, ["route1", "route2", "route3", "after"]);
}

/**
 * Tab over what was read, up to where a reading ended (the story was that
 * long then), on a fresh page with nothing decoded. It stops on a line over
 * a fade-in, whole at once; Space there plays the next picture's dissolve.
 * Served over HTTP, so Chrome too may read that `black` is black (from disk
 * it lets no page read a picture) and pass it.
 */
async function seen({ check, open }) {
  const game = await openFolder(open, "seen", "stop-1");
  const { page, cdp, folder } = game;
  const server = await serveFolder(folder);
  try {
    await page.goto(server.url);
    await page.waitForFunction(HELP_OPEN, { timeout: 5000 });
    await pressEscape(cdp);
    await page.waitForFunction(HELP_CLOSED, { timeout: 5000 });
    await turnUnseen(cdp);
    await watchSkip(game, () => pressTab(cdp), 0);
    await turnUnseen(cdp); // off again
    writeManifest(folder, "seen");
    await page.goto(`${server.url}?grown#start=start`);
    await page.waitForFunction(
      (now) => document.getElementById("stage")?.dataset.item === now,
      { timeout: 5000 },
      "start",
    );
    await sleep(500);
    const skip = await watchSkip(game, () => pressTab(cdp));
    checkShown(check, "seen", skip, SHOWN);
    await spaceAfter(check, page, cdp);
  } finally {
    await server.close();
  }
}

/** Space where the skip stopped. */
async function spaceAfter(check, page, cdp) {
  const landed = await page.evaluate(ITEM_NOW);
  const stop = await watchScreen(page, cdp);
  const pressed = Date.now();
  await pressSpace(cdp);
  await sleep(1300);
  const runs = runsOf(await stop(), pressed, pressed + 1300);
  check(
    "it stops on the last line read, and Space plays the next picture's dissolve",
    landed === "stop-1" &&
      (await page.evaluate(ITEM_NOW)) === "next" &&
      runs.some((run) => run.name === "mixed" && run.ms > 400) &&
      runs.at(-1).name === "next",
    { landed, runs: inWords(runs) },
  );
}

/** Pictures brought in every way but a skip's, none the story has black. */
const QUICK = [
  picture("start", { text: "The boats come in." }),
  picture("cut"),
  picture("dissolve", { transition: { kind: "dissolve", seconds: 0.5 } }),
  picture("fade"),
  picture("fadeIn", { layers: [still("under")] }),
  picture("sway", { layers: [still("fromBlack")] }),
  picture("flip1", { transition: { kind: "dissolve", seconds: 0.5 } }),
  {
    id: "flips",
    type: "animation",
    frames: ["media/flip2.png", "media/flip2.png"],
    fps: 4,
    loopCount: 1,
  },
  picture("over", { text: "The tide turns." }),
  picture("stop"),
  clip("clip", "poster"),
  picture("next"),
  clip("clip2", "route1"),
  picture("route2"),
  picture("route3"),
  picture("after", { text: "The bridge." }),
];

/**
 * One Space at an ordinary pace, then one every 120 ms to the last picture;
 * then the wheel back to the first and on again on a page loaded afresh.
 */
async function space({ check, open }) {
  const folder = writeFolder("space");
  writeStory(folder, "space", QUICK);
  const { page, cdp } = await open("space", { folder, closeHelp: true });
  await page.setViewport(
    onWebKit ? { width: 1280, height: 720 } : CHROME_SCREEN,
  );
  await sleep(500);
  const walk = async (name, everyMs, steps, step) => {
    const stop = await watchScreen(page, cdp);
    await sleep(150);
    const from = Date.now();
    const sent = [];
    for (let i = 0; i < steps; i += 1) {
      await sleep(Math.max(0, from + i * everyMs - Date.now()));
      sent.push(step());
    }
    await Promise.all(sent);
    await sleep(1200);
    const landed = await page.evaluate(ITEM_NOW);
    const to = Date.now();
    return { name, landed, runs: runsOf(await stop(), from, to) };
  };
  const whole = ({ name, runs }) => {
    const shown = inWords(runs);
    const dark = runs.filter((run) => run.name === "dark");
    check(`${name}: no frame is black`, dark.length === 0, {
      dark: inWords(dark),
      shown,
    });
  };

  // At an ordinary pace the next picture has decoded ahead, though the
  // line's own hold is not over: its line goes in with the key press.
  await pressSpace(cdp);
  const pressed = await page.evaluate(ITEM_NOW);
  check("an ordinary Space waits for nothing", pressed === "cut", { pressed });

  const steps = QUICK.length - 1;
  const forward = await walk("Space", 120, steps - 1, () => pressSpace(cdp));
  whole(forward);
  check(
    "Space: no press is lost, and the last picture stands whole",
    forward.landed === "after" && forward.runs.at(-1).name === "after",
    { landed: forward.landed, shown: inWords(forward.runs) },
  );

  await page.reload();
  await page.waitForFunction(
    (now) => document.getElementById("stage")?.dataset.item === now,
    { timeout: 5000 },
    "after",
  );
  // The opening picture has none before it: the walk starts once it stands.
  await page.evaluate(() =>
    Promise.all(
      [...document.querySelectorAll("#stage img")]
        .filter((img) => img.getAttribute("src"))
        .map((img) => img.decode().catch(() => {})),
    ).then(() => undefined),
  );
  await sleep(500);
  // A browser can swallow a notch; past either end one more does nothing.
  const notches = steps + 5;
  const back = await walk("the wheel back", 100, notches, () =>
    wheel(cdp, true),
  );
  whole(back);
  const on = await walk("the wheel on", 100, notches, () => wheel(cdp, false));
  whole(on);
  check(
    "the wheel reaches each end, its picture whole",
    back.landed === "start" &&
      back.runs.at(-1).name === "start" &&
      on.landed === "after" &&
      on.runs.at(-1).name === "after",
    { back: inWords(back.runs), on: inWords(on.runs) },
  );
  await flipBooks({ check, open });
}

/** The frames of a flip-book: more than are decoded ahead of a picture. */
const FRAMES = [
  "cut",
  "dissolve",
  "fade",
  "fadeIn",
  "fromBlack",
  "sway",
  "flip1",
  "under",
  "poster",
  "over",
  "stop",
  "route2",
];
const flipBook = {
  frames: FRAMES.map((name) => `media/${name}.png`),
  fps: 5,
  loopCount: 1,
};
// Three pictures between the two, as far as is decoded ahead: the second's
// frames, the same files, are not kept decoded for the first.
const FLIP_BOOKS = [
  picture("start", { text: "The boats come in." }),
  { id: "flips", type: "animation", ...flipBook },
  picture("route1"),
  picture("route3"),
  picture("before", { file: "media/start.png" }),
  picture("layer", {
    file: "media/next.png",
    layers: [{ ...flipBook, x: 0, y: 0, width: 1920, height: 1080 }],
  }),
  picture("after", { text: "The bridge." }),
];

/**
 * Each flip-book opened on a fresh page, where a frame not decoded in time
 * comes late, or is passed, the one before staying; then each read on to with
 * Space once what is ahead has decoded.
 */
async function flipBooks({ check, open }) {
  const folder = writeFolder("flipbooks");
  writeStory(folder, "flipbooks", FLIP_BOOKS);
  const { page, cdp } = await open("flipbooks", { folder, closeHelp: true });
  await page.setViewport(
    onWebKit ? { width: 1280, height: 720 } : CHROME_SCREEN,
  );
  const url = await page.evaluate(() => location.href);
  const loopMs = (FRAMES.length * 1000) / flipBook.fps;
  /** What the screen showed of the flip-book `go` brings, from its first frame. */
  const watch = async (go) => {
    const stop = await watchScreen(page, cdp);
    const from = Date.now();
    await go();
    await sleep(loopMs + 1000);
    const runs = runsOf(await stop(), from, Date.now());
    return runs.slice(runs.findIndex(({ name }) => name === FRAMES[0]));
  };
  const openAt = (id) => page.goto(`${url}?at-${id}#start=${id}`);
  const seen = [
    ["an animation, opened afresh", await watch(() => openAt("flips"))],
    ["a layer, opened afresh", await watch(() => openAt("layer"))],
  ];
  for (const [kind, before] of [
    ["an animation", "start"],
    ["a layer", "before"],
  ]) {
    await openAt(before);
    await sleep(2500);
    const runs = await watch(() => pressSpace(cdp));
    seen.push([`${kind}, at an ordinary pace`, runs]);
  }
  for (const [name, runs] of seen) {
    const shown = runs.map((run) => run.name);
    // Every frame where all were decoded ahead; else none out of its place.
    const want = name.endsWith("pace")
      ? FRAMES
      : FRAMES.filter((frame) => shown.includes(frame));
    check(
      `a flip-book of large frames (${name}): no frame is black, and they show in order to the last`,
      shown.join() === want.join() && shown.at(-1) === FRAMES.at(-1),
      { shown: inWords(runs) },
    );
  }
}

export const parts = [unseen, seen, space];
