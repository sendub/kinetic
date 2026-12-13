// Text that pauses (docs/plan.md Phase 66 item 6; docs/content-format.md,
// "Text tags" and "Timing"), on a folder of its own: a room, a line in
// three parts (`{w}`), a line with a timed part (`{w=1}`), a `{nw}` line,
// two lines after it, and a French file whose three-part line has its own
// four parts. Reading on shows the first line one part per Space, laid out
// whole from its first part (the box keeps its height, the rest of the
// line hidden after the part shown); the timed part shows its rest after
// its second by itself, or at once on Space; the `{nw}` line moves on by
// itself after its text hold and the line after it waits; the wheel back
// onto a line shown in parts, and forward onto the timed one, show each
// whole, waiting, and the wheel onto the `{nw}` line stops there;
// auto-forward holds each part for its own hold, the timed part for its
// second; and the French line shows in its own parts. Every time is read
// from the page (a MutationObserver's log of the stage's `data-item` and
// `data-part`, with `performance.now()`), not from sleeps.

import { copyFileSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import {
  demoDir,
  pressA,
  pressSpace,
  scenarioRoot,
  sleep,
  wheelUntil,
} from "./harness.mjs";

export const title =
  "text that pauses: {w} and {p} parts one Space each, a {w=N} part by itself, a {nw} line moving on, the wheel landing on whole lines, auto-forward holding each part, a translation's own parts";

const MIN_HOLD_MS = 1500;
const TIMED_MS = 1000;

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

// The last part is long enough to wrap: drawn whole from the first part,
// the line keeps one height throughout.
const THREE =
  "One,{w} two,{w} three: a line in three parts, the last of them long enough to wrap onto a second line of the box and a third, so the box takes the whole line's height from its first part on.";
const WHOLE = THREE.replaceAll("{w}", "");
/** The last part's hold: 60 ms for each code point it adds. */
const LAST_PART_MS = 60 * Array.from(WHOLE.slice("One, two,".length)).length;
const THREE_FR = "Un,{w} deux,{w} trois,{w} quatre.";

/** The folder, one per part (parts run side by side). */
function pausesFolder(name) {
  const folder = join(scenarioRoot, `textpauses-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  mkdirSync(join(folder, "lang"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  writeFileSync(
    join(folder, "media", "room.png"),
    solidPng(320, 180, [60, 80, 110]),
  );
  const items = [
    { id: "p-room", type: "image", file: "media/room.png", text: "A room." },
    { id: "p-three", type: "text", text: THREE },
    { id: "p-timed", type: "text", text: "Wait...{w=1} now." },
    { id: "p-gone", type: "text", text: "Gone.{nw}" },
    { id: "p-after", type: "text", text: "After." },
    { id: "p-end", type: "text", text: "The end." },
  ];
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `textpauses-${name}`,
      title: "Text that pauses",
      language: "en",
      languages: ["fr"],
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
  const fr = JSON.stringify(
    {
      language: "fr",
      name: "Français",
      items: { "p-three": { text: THREE_FR } },
    },
    null,
    2,
  );
  writeFileSync(join(folder, "lang", "fr.json"), fr);
  writeFileSync(
    join(folder, "lang", "fr.js"),
    `window.KINETIC_LANGUAGES["fr"] = ${fr};\n`,
  );
  return folder;
}

const ON_ITEM = (id) =>
  document.getElementById("stage")?.getAttribute("data-item") === id;

/** Whether the stage shows part `part` ("n/m") of item `id`. */
const ON_PART = ([id, part]) => {
  const stage = document.getElementById("stage");
  return (
    stage?.getAttribute("data-item") === id &&
    stage.getAttribute("data-part") === part
  );
};

/** Polls `predicate` in the page; whether it held within `ms`. */
async function until(page, predicate, ms = 4000, ...args) {
  try {
    await page.waitForFunction(predicate, { timeout: ms }, ...args);
    return true;
  } catch {
    return false;
  }
}

/**
 * The line on screen: its item, part, the text seen (the hidden rest left
 * out), the whole drawn text and the line's height.
 */
const READ_LINE = () => {
  const stage = document.getElementById("stage");
  const text = document.getElementById("overlay-text");
  const rest = text?.querySelector("[data-unshown]") ?? null;
  return {
    item: stage?.getAttribute("data-item") ?? null,
    part: stage?.getAttribute("data-part") ?? null,
    seen:
      text === null
        ? null
        : Array.from(text.childNodes, (node) =>
            node === rest ? "" : (node.textContent ?? ""),
          ).join(""),
    whole: text?.textContent ?? null,
    restHidden: rest === null ? null : getComputedStyle(rest).visibility,
    height: text === null ? 0 : Math.round(text.getBoundingClientRect().height),
    lineHeight:
      text === null ? 0 : Number.parseFloat(getComputedStyle(text).lineHeight),
  };
};

/** Starts logging every item and part the stage shows, with its time. */
const START_LOG = () => {
  const stage = document.getElementById("stage");
  const now = () => [
    stage.getAttribute("data-item"),
    stage.getAttribute("data-part"),
    performance.now(),
  ];
  const log = [now()];
  window.__partLog = log;
  new MutationObserver(() => {
    const [id, part] = now();
    const last = log[log.length - 1];
    if (last[0] !== id || last[1] !== part) log.push(now());
  }).observe(stage, {
    attributes: true,
    attributeFilter: ["data-item", "data-part"],
  });
};

/** The log so far; it keeps only its last entry, the screen on now. */
const READ_LOG = () => {
  const log = window.__partLog ?? [];
  const read = log.slice();
  log.splice(0, log.length - 1);
  return read;
};

/** Each logged screen as `id part` with how long it stayed (ms; last null). */
const stays = (log) =>
  log.map(([id, part, t], k) => [
    part === null ? id : `${id} ${part}`,
    k + 1 < log.length ? Math.round(log[k + 1][2] - t) : null,
  ]);

async function openAt(open, name, hash, options = {}) {
  const game = await open(name, {
    folder: pausesFolder(name),
    closeHelp: true,
    hash,
    ...options,
  });
  await until(game.page, ON_ITEM, 4000, hash.slice("#start=".length));
  await game.page.evaluate(START_LOG);
  return game;
}

/** A line in three parts, one Space each, laid out whole from the first. */
async function threeParts({ check, open }) {
  const { page, cdp } = await openAt(open, "three", "#start=p-room");
  const reads = [];
  for (const part of ["1/3", "2/3", "3/3"]) {
    await pressSpace(cdp);
    await until(page, ON_PART, 4000, ["p-three", part]);
    reads.push(await page.evaluate(READ_LINE));
  }
  check(
    "reading on shows the line one part per Space: `One,`, then `One, two,`, then the whole line",
    reads.map((r) => `${r.item} ${r.part} ${r.seen}`).join(" | ") ===
      [
        "p-three 1/3 One,",
        "p-three 2/3 One, two,",
        `p-three 3/3 ${WHOLE}`,
      ].join(" | "),
    reads,
  );
  check(
    "the line is laid out whole from its first part: the rest drawn hidden, the box the same height throughout",
    reads.every((r) => r.whole === WHOLE) &&
      reads[0].restHidden === "hidden" &&
      reads[2].restHidden === null &&
      reads.every((r) => r.height > 0 && r.height === reads[0].height) &&
      reads[0].height >= 2 * reads[0].lineHeight,
    reads,
  );
  await pressSpace(cdp);
  const next = await until(page, ON_PART, 4000, ["p-timed", "1/2"]);
  check(
    "a Space on the last part moves on to the next line, which shows in parts too",
    next,
    await page.evaluate(READ_LINE),
  );
}

/** A timed part shows its rest after its second, or at once on Space. */
async function timedPart({ check, open }) {
  const { page, cdp } = await openAt(open, "timed", "#start=p-three");
  const landed = await page.evaluate(READ_LINE);
  check(
    "a landing (#start) shows the line whole, with no part",
    landed.part === null && landed.seen === WHOLE,
    landed,
  );
  await page.evaluate(READ_LOG);
  await pressSpace(cdp);
  const rest = await until(page, ON_PART, 6000, ["p-timed", "2/2"]);
  const log = stays(await page.evaluate(READ_LOG));
  const first = log.find(([screen]) => screen === "p-timed 1/2")?.[1] ?? 0;
  check(
    "the timed part shows `Wait...` for its second, then the rest by itself",
    rest && first >= TIMED_MS - 100 && first < TIMED_MS + 1500,
    log,
  );
  await sleep(MIN_HOLD_MS + 300); // its last part waits for the reader
  check(
    "the timed line's last part waits for a key",
    await page.evaluate(ON_PART, ["p-timed", "2/2"]),
    await page.evaluate(READ_LINE),
  );

  await wheelUntil(page, cdp, true, ON_ITEM, "p-three", 3);
  await page.evaluate(READ_LOG);
  await pressSpace(cdp);
  await until(page, ON_PART, 4000, ["p-timed", "1/2"]);
  await sleep(200);
  const pressed = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const sooner = await until(page, ON_PART, 2000, ["p-timed", "2/2"]);
  const at =
    (await page.evaluate(READ_LOG)).find(
      ([id, part]) => id === "p-timed" && part === "2/2",
    )?.[2] ?? Infinity;
  check(
    "reading on again from a landing shows the parts again, and Space during the timed part shows the rest at once",
    sooner && at - pressed < 600,
    { ms: Math.round(at - pressed) },
  );
}

/** A {nw} line moves on by itself after its hold; the next line waits. */
async function noWait({ check, open }) {
  const { page, cdp } = await openAt(open, "nw", "#start=p-timed");
  await pressSpace(cdp);
  const after = await until(page, ON_ITEM, 6000, "p-after");
  const log = stays(await page.evaluate(READ_LOG));
  const gone = log.find(([screen]) => screen === "p-gone")?.[1] ?? 0;
  check(
    "the {nw} line shows whole, holds for its text hold and moves on by itself",
    after && gone >= MIN_HOLD_MS - 100 && gone < MIN_HOLD_MS + 1500,
    log,
  );
  await sleep(MIN_HOLD_MS + 500);
  check(
    "the line after it waits for the reader",
    await page.evaluate(ON_ITEM, "p-after"),
    await page.evaluate(READ_LINE),
  );
}

/** The wheel lands on whole lines, and stops on the {nw} line. */
async function wheel({ check, open }) {
  const { page, cdp } = await openAt(open, "wheel", "#start=p-room");
  await pressSpace(cdp);
  await pressSpace(cdp);
  await until(page, ON_PART, 4000, ["p-three", "2/3"]);
  await pressSpace(cdp);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "p-timed");
  const back = await wheelUntil(page, cdp, true, ON_ITEM, "p-three", 3);
  const onThree = await page.evaluate(READ_LINE);
  check(
    "the wheel back onto a line shown in parts shows it whole",
    back &&
      onThree.part === null &&
      onThree.seen === WHOLE &&
      onThree.restHidden === null,
    onThree,
  );
  const forward = await wheelUntil(page, cdp, false, ON_ITEM, "p-timed", 3);
  await sleep(TIMED_MS + 400); // a whole line's timed part times nothing
  const onTimed = await page.evaluate(READ_LINE);
  check(
    "the wheel forward onto the timed line shows it whole, and it waits",
    forward &&
      onTimed.item === "p-timed" &&
      onTimed.part === null &&
      onTimed.seen === "Wait... now.",
    onTimed,
  );
  await pressSpace(cdp); // reading on: the {nw} line moves on by itself
  await until(page, ON_ITEM, 6000, "p-after");
  const onGone = await wheelUntil(page, cdp, true, ON_ITEM, "p-gone", 3);
  await sleep(MIN_HOLD_MS + 500);
  check(
    "the wheel back onto the {nw} line stops there: a landing waits",
    onGone && (await page.evaluate(ON_ITEM, "p-gone")),
    await page.evaluate(READ_LINE),
  );
}

/** Auto-forward holds each part for its own hold, a timed part its time. */
async function autoForward({ check, open }) {
  const { page, cdp } = await openAt(open, "auto", "#start=p-room");
  await pressA(cdp);
  const reached = await until(page, ON_ITEM, 20000, "p-after");
  const log = stays(await page.evaluate(READ_LOG));
  const held = (screen) => log.find(([s]) => s === screen)?.[1] ?? 0;
  const near = (ms, want) => ms >= want - 100 && ms < want + 1500;
  check(
    "auto-forward shows every part, each for its own hold, the timed part for its second",
    reached &&
      log.map(([s]) => s).join(",") ===
        [
          "p-room",
          "p-three 1/3",
          "p-three 2/3",
          "p-three 3/3",
          "p-timed 1/2",
          "p-timed 2/2",
          "p-gone",
          "p-after",
        ].join(",") &&
      ["p-three 1/3", "p-three 2/3", "p-timed 2/2"].every((s) =>
        near(held(s), MIN_HOLD_MS),
      ) &&
      near(held("p-three 3/3"), LAST_PART_MS) &&
      near(held("p-timed 1/2"), TIMED_MS) &&
      near(held("p-gone"), MIN_HOLD_MS),
    log,
  );
}

/** A translated line with its own tags shows in its own parts. */
async function translated({ check, open }) {
  const { page, cdp } = await openAt(open, "fr", "#start=p-room", {
    languages: ["fr-FR", "fr"],
  });
  const reads = [];
  for (const part of ["1/4", "2/4", "3/4", "4/4"]) {
    await pressSpace(cdp);
    await until(page, ON_PART, 4000, ["p-three", part]);
    reads.push(await page.evaluate(READ_LINE));
  }
  check(
    "the French line shows in its own four parts",
    reads.map((r) => `${r.part} ${r.seen}`).join(" | ") ===
      "1/4 Un, | 2/4 Un, deux, | 3/4 Un, deux, trois, | 4/4 Un, deux, trois, quatre.",
    reads,
  );
}

export const parts = [
  threeParts,
  timedPart,
  noWait,
  wheel,
  autoForward,
  translated,
];
