// Timed items (docs/plan.md Phase 66 item 1; docs/content-format.md,
// "Timing"), on a folder of its own: a room, a line, a black screen held
// 2 s (`moveOn: 2`), three pictures held 0.3 s each, then a hall and its
// line. Reading on from the line shows the black and the three pictures by
// themselves, each for its time and each its own picture, loaded, and
// stops on the hall; Space during the black ends it at once; one wheel
// notch back from the hall lands on the line, never showing a timed
// item, and one forward lands on the hall; a
// skip from the room passes them in no time; a bookmark taken during the
// black names the line; a reload during the black, and `#start=` naming
// a timed picture, open on the line; and auto-forward gives the timed
// items their own time, the 0.3 s pictures no text hold. Screenshots go
// to .tmp/timed-shots/, named by engine.
//
// A shake on a timed picture (Phase 66 item 5; docs/content-format.md,
// Motion, "One clock across items"), on a folder of its own: Ren'Py's
// `show hall at shake`, `pause N`, `show hall`, a line keeps the
// transform running, so the line's item, the same picture with the same
// `motion`, plays on the timed item's clock: the shake plays once, on
// reading on and when Space ends the pause early; so does a sprite's
// shake when another sprite joins it on the line (a new stack, its layer
// taking the clock). A wheel landing on either line starts its shake
// again, as a Ren'Py rollback does. Each motion's clock is read from the
// page every frame (its animation's time), not timed by sleeps.
//
// A decision's timed `after` picture (Phase 67 item 1; docs/content-
// format.md, Timing, "Timed items"), on a folder of its own: two doors,
// rejoining at a line, then a hall picture with no line and `moveOn: 0`
// that a second decision hangs off. With Play all routes off, the
// following decision's route comes after one Space on the line before the
// picture, with no choice screen and no second key, its first line said
// over the hall; the wheel back from that line lands on the line before
// the picture, and forward again on the route's line; a bookmark taken
// there names it and a reload resumes there; with Play all routes on, the
// same Space shows the choice screen at once. An ordinary decision off
// the picture shows its choice screen at once, which then waits for a
// pick.

import { copyFileSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import {
  CHOICE_OPEN,
  demoDir,
  engine,
  INSTALL_BRANCH_LOG,
  ON_TEXT,
  pressA,
  pressB,
  pressDigit,
  pressSpace,
  pressTab,
  READ_BOOKMARKS,
  readBranchLog,
  repoRoot,
  scenarioRoot,
  setPlayAll,
  sleep,
  wheelUntil,
} from "./harness.mjs";

export const title =
  "timed items: moveOn plays by itself, Space ends one, the wheel, bookmarks, reloads and #start land on the stop before, auto-forward and skip; a shake over a timed item plays once; a decision off a timed picture settles at once";

const TIMED = ["t-black", "t-f1", "t-f2", "t-f3"];
const BLACK_MS = 2000;
const FRAME_MS = 300;

/** A solid `width` x `height` RGB PNG of `colour`. */
function solidPng(width, height, [r, g, b]) {
  const chunk = (type, data) => {
    const head = Buffer.alloc(8);
    head.writeUInt32BE(data.length, 0);
    head.write(type, 4, "latin1");
    const crc = Buffer.alloc(4);
    crc.writeUInt32BE(crc32(Buffer.concat([head.subarray(4), data])), 0);
    return Buffer.concat([head, data, crc]);
  };
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 2; // RGB
  const row = Buffer.alloc(width * 3 + 1);
  for (let x = 0; x < width; x += 1) row.set([r, g, b], 1 + x * 3);
  const rows = Buffer.concat(Array.from({ length: height }, () => row));
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(rows)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

/** The folder, one per part (parts run side by side). */
function timedFolder(name) {
  const folder = join(scenarioRoot, `timed-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const pictures = {
    room: [60, 80, 110],
    black: [0, 0, 0],
    f1: [200, 40, 40],
    f2: [40, 180, 60],
    f3: [40, 60, 220],
    hall: [150, 130, 90],
  };
  for (const [file, colour] of Object.entries(pictures)) {
    writeFileSync(
      join(folder, "media", `${file}.png`),
      solidPng(320, 180, colour),
    );
  }
  const picture = (id, file, more) => ({
    id,
    type: "image",
    file: `media/${file}.png`,
    ...more,
  });
  const items = [
    picture("t-room", "room", { text: "A quiet room." }),
    { id: "t-line", type: "text", text: "The lamp goes out." },
    picture("t-black", "black", { moveOn: BLACK_MS / 1000 }),
    picture("t-f1", "f1", { moveOn: FRAME_MS / 1000 }),
    picture("t-f2", "f2", { moveOn: FRAME_MS / 1000 }),
    picture("t-f3", "f3", { moveOn: FRAME_MS / 1000 }),
    picture("t-hall", "hall", { text: "A long hall." }),
    { id: "t-end", type: "text", text: "The hall ends here." },
  ];
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `timed-${name}`,
      title: "Timed items",
      width: 320,
      height: 180,
      items,
    },
    null,
    2,
  );
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

const ON_ITEM = (id) =>
  document.getElementById("stage")?.getAttribute("data-item") === id;

/** Polls `predicate` in the page; whether it held within `ms`. */
async function until(page, predicate, ms = 4000, ...args) {
  try {
    await page.waitForFunction(predicate, { timeout: ms }, ...args);
    return true;
  } catch {
    return false;
  }
}

/** Starts logging every item the stage shows, with its time. */
const START_LOG = () => {
  const stage = document.getElementById("stage");
  const log = [[stage.getAttribute("data-item"), performance.now()]];
  window.__timedLog = log;
  new MutationObserver(() => {
    const id = stage.getAttribute("data-item");
    if (log[log.length - 1][0] !== id) log.push([id, performance.now()]);
  }).observe(stage, { attributes: true, attributeFilter: ["data-item"] });
};

/** The log so far; it keeps only its last entry, the item on screen. */
const READ_LOG = () => {
  const log = window.__timedLog ?? [];
  const read = log.slice();
  log.splice(0, log.length - 1);
  return read;
};

/** Each shown id with how long it stayed (ms; the last open, null). */
const stays = (log) =>
  log.map(([id, t], k) => [
    id,
    k + 1 < log.length ? Math.round(log[k + 1][1] - t) : null,
  ]);

const ids = (log) => log.map(([id]) => id);

const shots = join(repoRoot, ".tmp", "timed-shots");

/** The picture on screen: its file and whether it has loaded. */
const READ_PICTURE = () => {
  const img = document.getElementById("visual-image");
  return {
    item: document.getElementById("stage")?.getAttribute("data-item"),
    src: img?.getAttribute("src") ?? null,
    loaded: img?.complete === true && img.naturalWidth > 0,
  };
};

/** A screenshot, and the picture the page says it shows then. */
async function shot(page, name) {
  mkdirSync(shots, { recursive: true });
  const picture = await page.evaluate(READ_PICTURE);
  await page.screenshot({ path: join(shots, `${name}-${engine}.png`) });
  return picture;
}

async function openAt(open, name, hash = "#start=t-line") {
  const game = await open(name, {
    folder: timedFolder(name),
    closeHelp: true,
    hash,
  });
  await until(game.page, ON_ITEM, 4000, hash.slice("#start=".length));
  await game.page.evaluate(START_LOG);
  return game;
}

/**
 * Reading on plays the timed items by themselves, each for its time, and
 * stops on the hall; the wheel passes over them both ways; a skip passes
 * them in no time.
 */
async function readOn({ check, open }) {
  const { page, cdp } = await openAt(open, "read", "#start=t-room");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "t-line");
  await page.evaluate(READ_LOG);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "t-f2");
  const frame2 = await shot(page, "frame-2");
  const reached = await until(page, ON_ITEM, 8000, "t-hall");
  await sleep(800); // the hall stays: it is a stop
  const log = await page.evaluate(READ_LOG);
  const shown = stays(log);
  const timed = shown.filter(([id]) => TIMED.includes(id));
  const black = timed.find(([id]) => id === "t-black")?.[1] ?? 0;
  const frames = timed.filter(([id]) => id !== "t-black").map(([, ms]) => ms);
  const hall = await shot(page, "hall");
  check(
    "the timed picture on screen is its own, loaded, and the hall's after it",
    frame2.item === "t-f2" &&
      frame2.src === "media/f2.png" &&
      frame2.loaded &&
      hall.src === "media/hall.png" &&
      hall.loaded,
    { frame2, hall },
  );
  check(
    "one Space from the line plays the black for its 2 s and each picture for its 0.3 s, then stops on the hall",
    reached &&
      ids(log).join(",") === "t-line,t-black,t-f1,t-f2,t-f3,t-hall" &&
      black >= BLACK_MS - 100 &&
      black < BLACK_MS + 800 &&
      frames.every((ms) => ms >= FRAME_MS - 60 && ms < FRAME_MS + 600) &&
      (await page.evaluate(ON_ITEM, "t-hall")),
    shown,
  );

  const back = await wheelUntil(page, cdp, true, ON_ITEM, "t-line", 3);
  const backLog = ids(await page.evaluate(READ_LOG));
  const forward = await wheelUntil(page, cdp, false, ON_ITEM, "t-hall", 3);
  const forwardLog = ids(await page.evaluate(READ_LOG));
  check(
    "the wheel passes over the timed items: back from the hall lands on the line, forward on the hall",
    back &&
      forward &&
      !backLog.some((id) => TIMED.includes(id)) &&
      !forwardLog.some((id) => TIMED.includes(id)),
    { backLog, forwardLog },
  );

  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "t-end");
  await wheelUntil(page, cdp, true, ON_ITEM, "t-room", 6);
  await page.evaluate(READ_LOG);
  const pressed = await page.evaluate(() => performance.now());
  await pressTab(cdp);
  const skipped = await until(page, ON_ITEM, 4000, "t-end");
  const skipLog = await page.evaluate(READ_LOG);
  const atEnd = skipLog.find(([id]) => id === "t-end")?.[1] ?? Infinity;
  check(
    "a skip from the room passes the timed items in no time and stops on the last seen line",
    skipped && atEnd - pressed < 1500,
    { ms: Math.round(atEnd - pressed), shown: stays(skipLog) },
  );
}

/** Space during the black ends it at once and shows the next picture. */
async function spaceEnds({ check, open }) {
  const { page, cdp } = await openAt(open, "space");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 1500, "t-black");
  await shot(page, "black");
  await sleep(300);
  const pressed = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const next = await until(page, ON_ITEM, 1000, "t-f1");
  const log = await page.evaluate(READ_LOG);
  const atF1 = log.find(([id]) => id === "t-f1")?.[1] ?? Infinity;
  const reached = await until(page, ON_ITEM, 4000, "t-hall");
  check(
    "Space during the 2 s black ends it at once: the first picture shows, and the rest play on to the hall",
    next && atF1 - pressed < 400 && reached,
    { ms: Math.round(atF1 - pressed), shown: stays(log) },
  );
}

/** A bookmark taken during the black names the line before it. */
async function bookmark({ check, open }) {
  const { page, cdp } = await openAt(open, "bookmark");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 1500, "t-black");
  await pressB(cdp);
  await until(page, ON_ITEM, 6000, "t-hall");
  await sleep(300); // the bookmark write commits
  const rows = await page.evaluate(READ_BOOKMARKS);
  check(
    "b during the black bookmarks the line before it",
    rows.length === 1 && rows[0].itemId === "t-line",
    rows,
  );
}

/** A reload during the black, and #start naming a picture, open on the line. */
async function landings({ check, open }) {
  const { page, cdp } = await openAt(open, "reload");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 1500, "t-black");
  await sleep(500); // the place is saved
  await page.reload();
  const onLine = await until(page, ON_ITEM, 6000, "t-line");
  await sleep(BLACK_MS + 400); // nothing moves on from a stop
  const stayed = await page.evaluate(ON_ITEM, "t-line");
  check(
    "a reload during the black opens on the line before it, which waits",
    onLine && stayed,
    await page.evaluate(() =>
      document.getElementById("stage")?.getAttribute("data-item"),
    ),
  );

  const started = await open("start", {
    folder: timedFolder("start"),
    closeHelp: true,
    hash: "#start=t-f2",
  });
  const landed = await until(started.page, ON_ITEM, 4000, "t-line");
  check(
    "#start naming a timed picture opens on the line before it",
    landed,
    await started.page.evaluate(() =>
      document.getElementById("stage")?.getAttribute("data-item"),
    ),
  );
}

/** Auto-forward gives the timed items their own time, no text hold. */
async function autoForward({ check, open }) {
  const { page, cdp } = await openAt(open, "auto");
  await pressA(cdp);
  const reached = await until(page, ON_ITEM, 12000, "t-hall");
  const log = await page.evaluate(READ_LOG);
  const shown = stays(log);
  const timed = shown.filter(([id]) => TIMED.includes(id));
  const black = timed.find(([id]) => id === "t-black")?.[1] ?? 0;
  const frames = timed.filter(([id]) => id !== "t-black").map(([, ms]) => ms);
  check(
    "auto-forward holds the black its 2 s and each picture its 0.3 s, under the minimum line hold",
    reached &&
      timed.map(([id]) => id).join(",") === TIMED.join(",") &&
      black >= BLACK_MS - 100 &&
      black < BLACK_MS + 800 &&
      frames.every((ms) => ms >= FRAME_MS - 60 && ms < 1000),
    shown,
  );
}

// --- a shake over a timed item (Phase 66 item 5) ---------------------------

const SHAKE_HOLD_MS = 2000;
/** A side-to-side shake for 4 s, so it still runs on the line. */
const LONG_SHAKE_MS = 4000;
const LONG_SHAKE = {
  tracks: {
    xoffset: {
      from: 0,
      steps: [
        { to: 8, seconds: 0.05 },
        { to: -8, seconds: 0.05 },
      ],
      repeat: 40,
    },
  },
};
/** A sprite's shake for 3 s, still running as its line comes in. */
const SPRITE_SHAKE_MS = 3000;
const SPRITE_SHAKE = {
  tracks: {
    xoffset: {
      from: 0,
      steps: [
        { to: 8, seconds: 0.05 },
        { to: -8, seconds: 0.05 },
      ],
      repeat: 30,
    },
  },
};

/**
 * The folder, one per part: what the converter makes of `show hall at
 * shake`, `pause 2`, `show hall`, a line (the timed picture and the
 * line's item, the same picture and motion), then of `show eve at
 * shake`, `pause 2`, `show eve`, `show ann`, a line (the line's item
 * drawing Eve again, the same picture and motion, with Ann beside her).
 */
function shakeFolder(name) {
  const folder = join(scenarioRoot, `timed-shake-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const pictures = {
    room: [60, 80, 110],
    hall: [150, 130, 90],
    eve: [220, 60, 160],
    ann: [60, 200, 220],
  };
  for (const [file, colour] of Object.entries(pictures)) {
    const [w, h] = file === "eve" || file === "ann" ? [40, 80] : [320, 180];
    writeFileSync(join(folder, "media", `${file}.png`), solidPng(w, h, colour));
  }
  const eve = {
    file: "media/eve.png",
    x: 140,
    y: 100,
    width: 40,
    height: 80,
    motion: SPRITE_SHAKE,
  };
  const ann = { file: "media/ann.png", x: 40, y: 100, width: 40, height: 80 };
  const hold = SHAKE_HOLD_MS / 1000;
  const items = [
    { id: "k-room", type: "image", file: "media/room.png", text: "A room." },
    {
      id: "k-hit",
      type: "image",
      file: "media/hall.png",
      motion: LONG_SHAKE,
      moveOn: hold,
    },
    {
      id: "k-line",
      type: "image",
      file: "media/hall.png",
      motion: LONG_SHAKE,
      text: "The hall shakes.",
    },
    { id: "k-next", type: "image", file: "media/room.png", text: "Later." },
    {
      id: "k-hit2",
      type: "image",
      file: "media/room.png",
      layers: [eve],
      moveOn: hold,
    },
    {
      id: "k-line2",
      type: "image",
      file: "media/room.png",
      layers: [eve, ann],
      text: "She flinches.",
    },
    { id: "k-end", type: "image", file: "media/hall.png", text: "The end." },
  ];
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `timed-shake-${name}`,
      title: "A shake over a timed item",
      width: 320,
      height: 180,
      items,
    },
    null,
    2,
  );
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/**
 * Starts reading, every frame, the item on screen and the clock of each
 * moving part: the stage's picture and the first layer, each the moment
 * its motion's clock started (performance.now() ms), or null when it
 * runs no animation. `ends` gives each part's motion length (ms): a
 * motion shorter than a window is one animation from the clock's time
 * to the motion's end (render/motionrun.ts), so the clock stood at the
 * end less the animation's duration when it began, and started that long
 * before its own start.
 */
const START_CLOCKS = (ends) => {
  const stage = document.getElementById("stage");
  const out = [];
  window.__clocks = out;
  // An ended motion's animation stays, holding its last frame
  // (`fill: "forwards"`): it runs nothing.
  const originOf = (el, now, end) => {
    const animation = el
      ?.getAnimations?.()
      .find((a) => a.playState === "running" || a.playState === "paused");
    const time = animation?.currentTime;
    const duration = animation?.effect?.getTiming().duration;
    if (typeof time !== "number" || typeof duration !== "number") return null;
    return Math.round(now - time - (end - duration));
  };
  const step = () => {
    const now = performance.now();
    out.push({
      item: stage.getAttribute("data-item"),
      t: Math.round(now),
      picture: originOf(
        document.getElementById("visual-image"),
        now,
        ends.picture,
      ),
      layer: originOf(
        document.querySelector("#visual-layers img.visual-layer"),
        now,
        ends.layer,
      ),
    });
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
};

/** The clock samples so far, emptied. */
const READ_CLOCKS = () => (window.__clocks ?? []).splice(0);

/** The origins one part's samples on `id` read (non-null). */
const originsOn = (samples, id, part) =>
  samples.filter((s) => s.item === id && s[part] !== null).map((s) => s[part]);

/** When the log first shows `id` (performance.now() ms), or null. */
const arrivalOf = (log, id) => log.find(([shown]) => shown === id)?.[1] ?? null;

/** [min, max] of `values`, or null for none. */
const span = (values) =>
  values.length === 0 ? null : [Math.min(...values), Math.max(...values)];

/**
 * Whether the line's shake plays on the timed item's clock: every origin
 * `part` reads on `line` is the one read on `hit`, well before the line
 * came in (a clock started again would read the line's arrival or later).
 */
function oneClock(samples, log, hit, line, part = "picture") {
  const hitOrigins = originsOn(samples, hit, part);
  const lineOrigins = originsOn(samples, line, part);
  const lineAt = arrivalOf(log, line);
  const first = hitOrigins.length === 0 ? null : Math.min(...hitOrigins);
  return {
    ok:
      lineAt !== null &&
      first !== null &&
      lineOrigins.length > 0 &&
      lineOrigins.every((o) => o < lineAt - 200 && Math.abs(o - first) < 150),
    hit: span(hitOrigins),
    line: span(lineOrigins),
    lineAt: lineAt === null ? null : Math.round(lineAt),
  };
}

async function openShake(open, name) {
  const game = await open(`shake-${name}`, {
    folder: shakeFolder(name),
    closeHelp: true,
    hash: "#start=k-room",
  });
  await until(game.page, ON_ITEM, 4000, "k-room");
  await game.page.evaluate(START_LOG);
  await game.page.evaluate(START_CLOCKS, {
    picture: LONG_SHAKE_MS,
    layer: SPRITE_SHAKE_MS,
  });
  return game;
}

/**
 * Reading on: the hall's shake plays once across the timed item and the
 * line, and so does the sprite's when another sprite joins it; a wheel
 * landing on each line starts its shake again.
 */
async function shakeOnce({ check, open }) {
  const { page, cdp } = await openShake(open, "read");
  await pressSpace(cdp);
  const onLine = await until(page, ON_ITEM, 4000 + SHAKE_HOLD_MS, "k-line");
  await sleep(400); // samples of the line
  const log = await page.evaluate(READ_LOG);
  const samples = await page.evaluate(READ_CLOCKS);
  const hall = oneClock(samples, log, "k-hit", "k-line");
  check(
    "reading on from the room shows the timed hall by itself, then its line, the shake playing on one clock across both (not started again on the line)",
    onLine &&
      ids(log).join(",") === "k-room,k-hit,k-line" &&
      arrivalOf(log, "k-line") - arrivalOf(log, "k-hit") >=
        SHAKE_HOLD_MS - 100 &&
      hall.ok,
    { shown: stays(log), ...hall },
  );

  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "k-next");
  await page.evaluate(READ_LOG);
  await page.evaluate(READ_CLOCKS);
  const back = await wheelUntil(page, cdp, true, ON_ITEM, "k-line", 3);
  await sleep(400);
  const backLog = await page.evaluate(READ_LOG);
  const backSamples = await page.evaluate(READ_CLOCKS);
  const landedAt = arrivalOf(backLog, "k-line");
  const restarted = originsOn(backSamples, "k-line", "picture");
  check(
    "a wheel step back onto the line starts its shake again from the landing",
    back &&
      landedAt !== null &&
      restarted.length > 0 &&
      restarted.every((o) => o >= landedAt - 50),
    { landedAt: Math.round(landedAt ?? 0), origins: span(restarted) },
  );

  await wheelUntil(page, cdp, false, ON_ITEM, "k-next", 3);
  await pressSpace(cdp);
  const onLine2 = await until(page, ON_ITEM, 4000 + SHAKE_HOLD_MS, "k-line2");
  await sleep(400); // samples of the line
  const log2 = await page.evaluate(READ_LOG);
  const samples2 = await page.evaluate(READ_CLOCKS);
  const eve = oneClock(samples2, log2, "k-hit2", "k-line2", "layer");
  check(
    "the sprite's shake plays on one clock from its timed item into the line where another sprite joins it (a new stack), not started again",
    onLine2 && ids(log2).join(",").endsWith("k-next,k-hit2,k-line2") && eve.ok,
    { shown: stays(log2), ...eve },
  );

  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "k-end");
  await page.evaluate(READ_LOG);
  await page.evaluate(READ_CLOCKS);
  const back2 = await wheelUntil(page, cdp, true, ON_ITEM, "k-line2", 3);
  await sleep(300);
  const back2Log = await page.evaluate(READ_LOG);
  const back2Samples = await page.evaluate(READ_CLOCKS);
  const landed2At = arrivalOf(back2Log, "k-line2");
  const replayed = originsOn(back2Samples, "k-line2", "layer");
  check(
    "a wheel step back onto the sprite's line starts its shake again from the landing",
    back2 &&
      landed2At !== null &&
      replayed.length > 0 &&
      replayed.every((o) => o >= landed2At - 50),
    { landedAt: Math.round(landed2At ?? 0), origins: span(replayed) },
  );
}

/** Space during the timed hall ends it early; the shake plays on. */
async function shakeSpace({ check, open }) {
  const { page, cdp } = await openShake(open, "space");
  await pressSpace(cdp);
  // Space once the hall's shake has run 0.6 s, its clock read in the page.
  const running = await until(
    page,
    () =>
      (window.__clocks ?? []).some(
        (s) =>
          s.item === "k-hit" &&
          s.picture !== null &&
          performance.now() - s.picture >= 600,
      ),
    4000,
  );
  const pressed = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const onLine = await until(page, ON_ITEM, 1500, "k-line");
  await sleep(400);
  const log = await page.evaluate(READ_LOG);
  const samples = await page.evaluate(READ_CLOCKS);
  const hall = oneClock(samples, log, "k-hit", "k-line");
  const lineAt = arrivalOf(log, "k-line");
  check(
    "Space during the timed hall ends it at once, and the line's shake plays on the same clock",
    running &&
      onLine &&
      lineAt !== null &&
      lineAt - pressed < 400 &&
      lineAt - arrivalOf(log, "k-hit") < SHAKE_HOLD_MS - 200 &&
      hall.ok,
    { shown: stays(log), pressed: Math.round(pressed), ...hall },
  );
}

// --- a decision's timed `after` picture (Phase 67 item 1) ------------------

const AFTER = {
  lead: "Two doors stand open.",
  a1: "Door A: a quiet library.",
  b1: "Door B: a busy kitchen.",
  mid: "Later, the doors close.",
  x1: "You smell of old books.",
  y1: "Flour still dusts your sleeves.",
  join: "Everyone meets in the hall.",
  end: "The day goes on.",
};

/**
 * The folder, one per part: `doors` off the lead, both rejoining at
 * `a-mid`; `a-pic`, a hall with no line and `moveOn: 0`, then `after`,
 * following `doors` (`follows`) or an ordinary decision, its routes
 * rejoining at `a-join`.
 */
function afterFolder(name, follows) {
  const folder = join(scenarioRoot, `timed-after-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const pictures = { room: [60, 80, 110], hall: [150, 130, 90] };
  for (const [file, colour] of Object.entries(pictures)) {
    writeFileSync(
      join(folder, "media", `${file}.png`),
      solidPng(320, 180, colour),
    );
  }
  const line = (id, text) => ({ id, type: "text", text });
  const route = (id, label, start, extra = {}) => ({
    id,
    label,
    start,
    end: start,
    ...extra,
  });
  const items = [
    { id: "a-lead", type: "image", file: "media/room.png", text: AFTER.lead },
    line("a-a1", AFTER.a1),
    line("a-b1", AFTER.b1),
    line("a-mid", AFTER.mid),
    { id: "a-pic", type: "image", file: "media/hall.png", moveOn: 0 },
    line("a-x1", AFTER.x1),
    line("a-y1", AFTER.y1),
    { id: "a-join", type: "image", file: "media/room.png", text: AFTER.join },
    line("a-end", AFTER.end),
  ];
  const branches = [
    {
      id: "doors",
      after: "a-lead",
      prompt: "Which door?",
      routes: [
        route("a", "Door A", "a-a1", { result: "continue" }),
        route("b", "Door B", "a-b1"),
      ],
      continuingRoute: "b",
      continueAt: "a-mid",
    },
    {
      id: "after",
      after: "a-pic",
      prompt: follows ? "Which fits your story so far?" : "What next?",
      ...(follows ? { follows: "doors" } : {}),
      routes: [
        route("x", "After door A", "a-x1", {
          result: "continue",
          ...(follows ? { when: ["a"] } : {}),
        }),
        route("y", "After door B", "a-y1", follows ? { when: ["b"] } : {}),
      ],
      continuingRoute: "y",
      continueAt: "a-join",
    },
  ];
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `timed-after-${name}`,
      title: "Timed after",
      width: 320,
      height: 180,
      items,
      branches,
    },
    null,
    2,
  );
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/** Opens the after folder with Play all routes off, at the lead. */
async function openAfter(open, name, follows) {
  const game = await open(name, {
    folder: afterFolder(name, follows),
    closeHelp: true,
    manualChoices: true,
  });
  await until(game.page, ON_ITEM, 4000, "a-lead");
  return game;
}

/** From the lead: the doors' choice, door `digit`, then on to `a-mid`. */
async function toMid(page, cdp, digit, text) {
  await pressSpace(cdp);
  const opened = await until(page, CHOICE_OPEN, 3000);
  await sleep(150);
  await pressDigit(cdp, digit);
  const onDoor = await until(page, ON_ITEM, 3000, text);
  await pressSpace(cdp);
  const onMid = await until(page, ON_ITEM, 3000, "a-mid");
  return opened && onDoor && onMid;
}

/**
 * A following decision off the timed picture: one Space on the line
 * before it enters the route, the line over the hall; the wheel back
 * lands on the line before the picture; a bookmark and a reload keep the
 * route's line; with Play all routes on, the choice shows at once.
 */
async function afterPicture({ check, open }) {
  const { page, cdp } = await openAfter(open, "follows", true);
  const reachedMid = await toMid(page, cdp, "2", "a-b1");
  await page.evaluate(START_LOG);
  await page.evaluate(INSTALL_BRANCH_LOG);
  const pressed = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const entered = await until(page, ON_ITEM, 2000, "a-y1");
  const log = await page.evaluate(READ_LOG);
  const atY1 = log.find(([id]) => id === "a-y1")?.[1] ?? Infinity;
  await sleep(400); // a choice screen would have shown by now
  const branchLog = await readBranchLog(page);
  const picture = await shot(page, "after-route");
  check(
    "play all routes off: one Space on the line before the timed picture enters the following decision's route, no choice screen and no second key, its line over the hall",
    reachedMid &&
      entered &&
      atY1 - pressed < 1000 &&
      !(await page.evaluate(CHOICE_OPEN)) &&
      branchLog.every((entry) => entry.endsWith("|choice-shut")) &&
      (await page.evaluate(ON_TEXT, AFTER.y1)) &&
      picture.src === "media/hall.png" &&
      picture.loaded,
    {
      reachedMid,
      ms: Math.round(atY1 - pressed),
      shown: stays(log),
      branchLog,
      picture,
    },
  );

  const back = await wheelUntil(page, cdp, true, ON_ITEM, "a-mid", 3);
  const backChoice = await page.evaluate(CHOICE_OPEN);
  await sleep(1000); // a wheel landing is no reading on
  const stayed = await page.evaluate(ON_ITEM, "a-mid");
  const forward = await wheelUntil(page, cdp, false, ON_ITEM, "a-y1", 3);
  const forwardChoice = await page.evaluate(CHOICE_OPEN);
  check(
    "the wheel back from the route's line lands on the line before the timed picture, which waits, and forward again on the route's line",
    back && !backChoice && stayed && forward && !forwardChoice,
    { back, backChoice, stayed, forward, forwardChoice },
  );

  await pressB(cdp);
  await sleep(300); // the bookmark write commits
  const rows = await page.evaluate(READ_BOOKMARKS);
  await page.reload();
  const resumed = await until(page, ON_ITEM, 6000, "a-y1");
  await sleep(300);
  const resumedChoice = await page.evaluate(CHOICE_OPEN);
  check(
    "a bookmark on the route's line names it, and a reload resumes there with no choice screen",
    rows.length === 1 && rows[0].itemId === "a-y1" && resumed && !resumedChoice,
    { rows, resumed, resumedChoice },
  );

  const { after, closed } = await setPlayAll(page, cdp, true);
  const backAgain = await wheelUntil(page, cdp, true, ON_ITEM, "a-mid", 3);
  const again = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const opened = await until(page, CHOICE_OPEN, 2000);
  const openedAt = await page.evaluate(() => performance.now());
  const choiceOver = await page.evaluate(ON_ITEM, "a-pic");
  check(
    "play all routes on: the same Space shows the decision's choice screen at once, over the timed picture",
    after.playPressed === "true" &&
      closed &&
      backAgain &&
      opened &&
      choiceOver &&
      openedAt - again < 1500,
    {
      after,
      closed,
      backAgain,
      opened,
      choiceOver,
      ms: Math.round(openedAt - again),
    },
  );
}

/**
 * An ordinary decision off the timed picture: one Space on the line
 * before it shows the choice screen at once, which waits for a pick; the
 * pick enters the route.
 */
async function afterChoice({ check, open }) {
  const { page, cdp } = await openAfter(open, "choice", false);
  const reachedMid = await toMid(page, cdp, "1", "a-a1");
  const pressed = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const opened = await until(page, CHOICE_OPEN, 2000);
  const openedAt = await page.evaluate(() => performance.now());
  const choiceOver = await page.evaluate(ON_ITEM, "a-pic");
  await shot(page, "after-choice");
  await sleep(1500);
  const waited =
    (await page.evaluate(CHOICE_OPEN)) &&
    (await page.evaluate(ON_ITEM, "a-pic"));
  await pressDigit(cdp, "1");
  const entered = await until(page, ON_ITEM, 3000, "a-x1");
  check(
    "an ordinary decision off the timed picture shows its choice at once over it, which waits for a pick, and the pick enters the route",
    reachedMid &&
      opened &&
      openedAt - pressed < 1500 &&
      choiceOver &&
      waited &&
      entered,
    {
      reachedMid,
      opened,
      ms: Math.round(openedAt - pressed),
      choiceOver,
      waited,
      entered,
    },
  );
}

export const parts = [
  readOn,
  spaceEnds,
  bookmark,
  landings,
  autoForward,
  shakeOnce,
  shakeSpace,
  afterPicture,
  afterChoice,
];
