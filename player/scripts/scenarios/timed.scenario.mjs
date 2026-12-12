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

import { copyFileSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import {
  demoDir,
  engine,
  pressA,
  pressB,
  pressSpace,
  pressTab,
  READ_BOOKMARKS,
  repoRoot,
  scenarioRoot,
  sleep,
  wheelUntil,
} from "./harness.mjs";

export const title =
  "timed items: moveOn plays by itself, Space ends one, the wheel, bookmarks, reloads and #start land on the stop before, auto-forward and skip";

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

export const parts = [readOn, spaceEnds, bookmark, landings, autoForward];
