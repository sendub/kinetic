// A game's presentation (docs/plan.md Phase 57): text tags and speaker
// colours (item 2). On the demo, `look-tags` draws {i} and {b} as italic
// and bold elements with no brace on the page, and `look-speaker` draws
// Ines's name and line in her `characters` colours while a speaker with
// none keeps the stylesheet's look; in fixtures/lang-demo the Japanese
// name the language file gives her keeps her colours. A copy of the demo
// makes her line a thought (her colour, still italic, dimmed), and
// another puts tags in a decision's prompt and label: the choice screen
// draws them as elements, the route pill as plain text.
//
// Transitions (item 3): Space from `range-b` brings `look-dissolve` in
// over the video, whose element stays painted beneath at full opacity
// while the new picture's computed opacity climbs to 1, with the line
// shown at once; Space from `look-tags` fades `look-dissolve`'s picture to
// black, holds, and brings `look-fade` in; a wheel step back onto
// `look-fade` shows it whole at once; Space mid-dissolve lands on the next
// item at once with the picture whole; and with reduced motion the
// dissolve is a cut.
//
// Layered pictures (Phase 64 item 8), on a folder of its own: a room with
// two sprites (PNGs with transparent corners, one partly past the stage's
// edge) drawn where render/fit.ts `layerRect` puts them at two window
// sizes, read from the DOM and from the screenshot's pixels; reading on
// to an item where one sprite changes dissolves the whole stage while the
// room's pixels never change; a reload on a layered item draws its stack;
// and the `b` capture's pixels show a sprite. Screenshots go to
// .tmp/presentation-shots/.

import {
  copyFileSync,
  cpSync,
  mkdirSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { join } from "node:path";
import { crc32, deflateSync } from "node:zlib";
import { containFit, layerRect } from "../../src/render/fit.ts";
import { openGame } from "../testing/kinetic.mjs";
import {
  branch,
  CHOICE_OPEN,
  demoDir,
  engine,
  item,
  manifest,
  onWebKit,
  pressKey,
  pressSpace,
  repoRoot,
  resizeTo,
  scenarioRoot,
  settle,
  sleep,
  wheelUntil,
} from "./harness.mjs";
import {
  HINT as LANG_DEMO_HINT,
  built as langDemoBuilt,
  langFolder,
} from "./languages.scenario.mjs";

export const title =
  "presentation: text tags drawn as emphasis, speaker colours, translated names keep them, layered pictures";

/** `#rrggbb` as getComputedStyle gives a colour. */
const rgb = (hex) => {
  const n = Number.parseInt(hex.slice(1), 16);
  return `rgb(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255})`;
};
const INES = manifest.characters.Ines;

/** A copy of the demo under the scenario root, its manifest edited. */
function demoCopy(name, edit) {
  const folder = join(scenarioRoot, `presentation-${name}`);
  rmSync(folder, { recursive: true, force: true });
  cpSync(demoDir, folder, { recursive: true });
  const copy = structuredClone(manifest);
  copy.storyId = `presentation-${name}`;
  edit(copy);
  const json = JSON.stringify(copy, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/** Polls `predicate` in the page; whether it held within `ms`. */
async function until(page, predicate, ms = 4000, ...args) {
  try {
    await page.waitForFunction(predicate, { timeout: ms }, ...args);
    return true;
  } catch {
    return false;
  }
}

const ON_ITEM = (id) =>
  document.getElementById("stage")?.getAttribute("data-item") === id;

/** The band as drawn: its words, emphasis elements and computed look. */
const READ_BAND = () => {
  const band = document.getElementById("overlay");
  const name = document.getElementById("overlay-speaker");
  const line = document.getElementById("overlay-text");
  const look = (el) => {
    const cs = getComputedStyle(el);
    return {
      text: el.textContent,
      color: cs.color,
      fontStyle: cs.fontStyle,
      fontWeight: Number(cs.fontWeight),
      opacity: cs.opacity,
    };
  };
  return {
    item: document.getElementById("stage")?.getAttribute("data-item"),
    bandText: band?.textContent ?? "",
    name: name?.isConnected ? look(name) : null,
    nameInline: name?.style.color ?? "",
    line: line === null ? null : look(line),
    lineInline: line?.style.color ?? "",
    lineLang: line?.lang ?? "",
    italic: [...(line?.querySelectorAll("i") ?? [])].map(look),
    bold: [...(line?.querySelectorAll("b") ?? [])].map(look),
    elements: [...(line?.querySelectorAll("*") ?? [])].map((el) =>
      el.tagName.toLowerCase(),
    ),
  };
};

const noBrace = (text) => !text.includes("{") && !text.includes("}");

/** The demo's look items: emphasis and Ines's colours. */
async function tagsAndColours({ check, open }) {
  const { page, cdp } = await open("tags", {
    closeHelp: true,
    hash: "#start=look-speaker",
  });
  await until(page, ON_ITEM, 4000, "look-speaker");
  const speaker = await page.evaluate(READ_BAND);
  check(
    "Ines's name and line are drawn in her characters colours",
    speaker.item === "look-speaker" &&
      speaker.name?.color === rgb(INES.nameColor) &&
      speaker.line?.color === rgb(INES.textColor) &&
      speaker.line?.fontStyle === "normal",
    { speaker, want: [rgb(INES.nameColor), rgb(INES.textColor)] },
  );

  await pressSpace(cdp);
  const onTags = await until(page, ON_ITEM, 4000, "look-tags");
  const tags = await page.evaluate(READ_BAND);
  check(
    "look-tags draws {i} as an italic element and {b} as a bold one, the rest upright",
    onTags &&
      tags.italic.length === 1 &&
      tags.italic[0].text === "italic" &&
      tags.italic[0].fontStyle === "italic" &&
      tags.bold.length === 1 &&
      tags.bold[0].text === "bold" &&
      tags.bold[0].fontWeight >= 600 &&
      tags.bold[0].fontStyle === "normal" &&
      tags.line?.fontStyle === "normal" &&
      tags.line.fontWeight < 600,
    tags,
  );
  check(
    "no brace of a tag is drawn: the line reads as the shown text",
    noBrace(tags.bandText) &&
      tags.line?.text === "Ren'Py text tags work too: italic and bold." &&
      tags.elements.join(",") === "i,b" &&
      tags.line.color === rgb(INES.textColor),
    tags,
  );

  // A speaker with no colours keeps the stylesheet's look exactly.
  const plain = await open("plain", {
    closeHelp: true,
    hash: "#start=text-speech",
  });
  await until(plain.page, ON_ITEM, 4000, "text-speech");
  const mei = await plain.page.evaluate(READ_BAND);
  check(
    "a speaker with no characters entry is drawn as before: no colour of its own",
    mei.item === "text-speech" &&
      item("text-speech").speaker !== undefined &&
      manifest.characters[item("text-speech").speaker] === undefined &&
      mei.nameInline === "" &&
      mei.lineInline === "" &&
      mei.name?.color !== rgb(INES.nameColor) &&
      mei.line?.color !== rgb(INES.textColor),
    mei,
  );
}

/** A coloured thought: her colour, still italic, dimmed. */
async function colouredThought({ check, open }) {
  const folder = demoCopy("thought", (copy) => {
    copy.items.find((it) => it.id === "look-speaker").thought = true;
  });
  const { page } = await open("thought", {
    folder,
    closeHelp: true,
    hash: "#start=look-speaker",
  });
  await until(page, ON_ITEM, 4000, "look-speaker");
  const thought = await page.evaluate(READ_BAND);
  check(
    "a coloured speaker's thought takes her colour, stays italic and is drawn dimmer",
    thought.item === "look-speaker" &&
      thought.line?.color === rgb(INES.textColor) &&
      thought.line.fontStyle === "italic" &&
      Number(thought.line.opacity) < 1 &&
      thought.name?.color === rgb(INES.nameColor),
    thought,
  );
}

/** A translated name keeps the speaker's colours; tags read in Japanese. */
async function translated({ check, open }) {
  if (!langDemoBuilt) {
    check("the language demo is built", false, LANG_DEMO_HINT);
    return;
  }
  const { page, cdp } = await open("japanese", {
    folder: langFolder("presentation-ja"),
    closeHelp: true,
    languages: ["ja"],
    hash: "#start=look-speaker",
  });
  await until(page, ON_ITEM, 4000, "look-speaker");
  const ja = await page.evaluate(READ_BAND);
  check(
    "in Japanese, Ines's translated name and line keep her colours",
    ja.item === "look-speaker" &&
      ja.name?.text === "イネス" &&
      ja.lineLang === "ja" &&
      ja.name.color === rgb(INES.nameColor) &&
      ja.line?.color === rgb(INES.textColor),
    ja,
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "look-tags");
  const tags = await page.evaluate(READ_BAND);
  check(
    "the Japanese look-tags line reads its tags: emphasis elements, no brace",
    tags.item === "look-tags" &&
      noBrace(tags.bandText) &&
      tags.italic.map((el) => el.text).join() === "斜体" &&
      tags.bold.map((el) => el.text).join() === "太字",
    tags,
  );
}

/** Tags in a decision's prompt and label: the choice screen and the pill. */
async function choiceText({ check, open }) {
  const outer = branch("outer");
  const label = outer.routes[0].label;
  const folder = demoCopy("choice", (copy) => {
    const decision = copy.branches.find((b) => b.id === "outer");
    decision.prompt = "Which {i}way{/i}?{w}";
    decision.routes[0].label = `{b}${label}{/b}`;
  });
  const { page, cdp } = await open("choice", {
    folder,
    closeHelp: true,
    manualChoices: true,
    hash: `#start=${outer.after}`,
  });
  for (let i = 0; i < 4 && !(await page.evaluate(CHOICE_OPEN)); i += 1) {
    await pressSpace(cdp);
    await until(page, CHOICE_OPEN, 800);
  }
  const drawn = await page.evaluate(() => {
    const title = document.querySelector(".choice-title");
    const first = document.querySelector(
      '.choice-row[data-choice-idx="0"] .choice-label',
    );
    return {
      prompt: title?.textContent ?? null,
      promptItalic: [...(title?.querySelectorAll("i") ?? [])].map((el) => ({
        text: el.textContent,
        fontStyle: getComputedStyle(el).fontStyle,
      })),
      label: first?.textContent ?? null,
      labelBold: [...(first?.querySelectorAll("b") ?? [])].map((el) => ({
        text: el.textContent,
        fontWeight: Number(getComputedStyle(el).fontWeight),
      })),
      panel: document.getElementById("choice")?.textContent ?? "",
    };
  });
  check(
    "the choice screen draws a prompt's and a label's tags as emphasis, with no brace",
    drawn.prompt === "Which way?" &&
      drawn.promptItalic.length === 1 &&
      drawn.promptItalic[0].text === "way" &&
      drawn.promptItalic[0].fontStyle === "italic" &&
      drawn.label === label &&
      drawn.labelBold.length === 1 &&
      drawn.labelBold[0].text === label &&
      noBrace(drawn.panel),
    drawn,
  );
  await page.evaluate(() => {
    window.__pills = [];
    new MutationObserver(() => {
      const pill = document.getElementById("flash");
      if (pill !== null) window.__pills.push(pill.textContent);
    }).observe(document.body, { childList: true, subtree: true });
  });
  await pressKey(cdp, "1", "Digit1", 49, "1");
  await until(page, ON_ITEM, 3000, outer.routes[0].start);
  await sleep(300);
  const pills = await page.evaluate(() => window.__pills);
  check(
    "the route pill names the route in plain text, its tags read",
    pills.some((p) => p.includes(label)) && pills.every(noBrace),
    pills,
  );
}

/**
 * The stage's pictures as drawn now: the incoming `<img>`, the outgoing
 * element a transition keeps beneath it, their computed opacity, and the
 * band's line, timed by the page's clock.
 */
const PICTURES = () => {
  const stage = document.getElementById("stage");
  const incoming = document.getElementById("visual-image");
  const outgoing = document.getElementById("visual-outgoing");
  const opacity = (el) => Number(getComputedStyle(el).opacity);
  const top = document.elementFromPoint(innerWidth / 2, innerHeight / 3);
  return {
    t: performance.now(),
    item: stage?.getAttribute("data-item") ?? null,
    line: document.getElementById("overlay-text")?.textContent ?? "",
    in:
      incoming === null
        ? null
        : {
            src: incoming.getAttribute("src"),
            opacity: opacity(incoming),
            onTop: top === incoming,
          },
    out:
      outgoing === null
        ? null
        : {
            tag: outgoing.tagName.toLowerCase(),
            opacity: opacity(outgoing),
            position: getComputedStyle(outgoing).position,
            beneath:
              incoming !== null &&
              (outgoing.compareDocumentPosition(incoming) &
                Node.DOCUMENT_POSITION_FOLLOWING) !==
                0,
          },
  };
};

/** Polls PICTURES from the driver for `ms` (each poll a fresh read). */
async function samplePictures(page, ms, gapMs = 30) {
  const samples = [];
  const end = Date.now() + ms;
  while (Date.now() < end) {
    samples.push(await page.evaluate(PICTURES));
    await sleep(gapMs);
  }
  return samples;
}

/** The samples from the first on `id` on, timed from that first one. */
function onItem(samples, id) {
  const first = samples.findIndex((sample) => sample.item === id);
  if (first < 0) return [];
  const t0 = samples[first].t;
  return samples
    .slice(first)
    .map((sample) => ({ ...sample, t: sample.t - t0 }));
}

/** A short form of samples for evidence. */
const brief = (samples) =>
  samples.map((s) => [
    Math.round(s.t),
    s.item,
    s.in?.opacity ?? null,
    s.out === null ? null : `${s.out.tag}:${s.out.opacity}`,
  ]);

/** Space from range-b: look-dissolve dissolves in over the video. */
async function dissolve({ check, open }) {
  const { page, cdp } = await open("dissolve", {
    closeHelp: true,
    hash: "#start=range-b",
  });
  await until(page, ON_ITEM, 4000, "range-b");
  await sleep(300);
  await pressSpace(cdp);
  const samples = onItem(await samplePictures(page, 1700), "look-dissolve");
  const want = item("look-dissolve");
  const ramping = samples.filter((s) => s.out !== null);
  const first = samples[0];
  check(
    "the dissolve's line and speaker show at once: the first frame on the item has its line",
    first !== undefined && first.line === want.text,
    first ?? "never on look-dissolve",
  );
  check(
    "the new picture's opacity climbs from below 1 to 1 over about a second",
    ramping.length >= 3 &&
      ramping.some((s) => s.in !== null && s.in.opacity < 0.6) &&
      ramping.every(
        (s, i) => i === 0 || s.in.opacity >= ramping[i - 1].in.opacity - 1e-6,
      ) &&
      samples.at(-1)?.in?.opacity === 1 &&
      samples.at(-1)?.in?.src === want.file,
    brief(samples),
  );
  check(
    "under the dissolve the old video stays painted beneath at full opacity, the new picture on top",
    ramping.length >= 3 &&
      ramping.every(
        (s) =>
          s.out.tag === "video" &&
          s.out.opacity === 1 &&
          s.out.position === "absolute" &&
          s.out.beneath &&
          s.in.onTop,
      ),
    ramping.slice(0, 3),
  );
  const done = samples.filter((s) => s.t > 1150);
  check(
    "after its second the dissolve is over: the old video is gone, the new picture whole",
    done.length > 0 &&
      done.every((s) => s.out === null && s.in?.opacity === 1) &&
      ramping.every((s) => s.t < 1150),
    brief(samples),
  );
}

/** Space from look-tags: out to black, hold, then look-fade comes in. */
async function fade({ check, open }) {
  const { page, cdp } = await open("fade", {
    closeHelp: true,
    hash: "#start=look-tags",
  });
  await until(page, ON_ITEM, 4000, "look-tags");
  await sleep(300);
  await pressSpace(cdp);
  const samples = onItem(await samplePictures(page, 1800, 25), "look-fade");
  const want = item("look-fade");
  const ramping = samples.filter((s) => s.out !== null);
  const black = ramping.filter(
    (s) => s.out.opacity < 0.02 && s.in !== null && s.in.opacity < 0.02,
  );
  check(
    "the fade's line shows at once",
    samples[0]?.line === want.text,
    samples[0] ?? "never on look-fade",
  );
  check(
    "the old picture goes to black first: its opacity falls while the new one stays at 0",
    ramping.some((s) => s.out.opacity > 0.05 && s.out.opacity < 0.95) &&
      ramping.every(
        (s) => s.out.opacity < 0.02 || (s.in !== null && s.in.opacity < 0.02),
      ) &&
      ramping.every((s) => s.out.tag === "img"),
    brief(samples),
  );
  check(
    "black holds between them: both pictures at 0 for a while",
    black.length >= 2 && black.at(-1).t - black[0].t >= 100,
    brief(black),
  );
  check(
    "then the new picture comes in to full opacity and the old one goes",
    ramping.some((s) => s.in.opacity > 0.05 && s.in.opacity < 0.95) &&
      samples.at(-1)?.out === null &&
      samples.at(-1)?.in?.opacity === 1 &&
      samples.at(-1)?.in?.src === want.file,
    brief(samples),
  );
}

/** A wheel step back onto a transition's item cuts: whole at once. */
async function wheelBack({ check, open }) {
  const { page, cdp } = await open("wheel", {
    closeHelp: true,
    hash: "#start=look-tags",
  });
  await until(page, ON_ITEM, 4000, "look-tags");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "look-fade");
  await sleep(1600); // the fade has run
  await pressSpace(cdp);
  const onNext = await until(page, ON_ITEM, 4000, "floor-title");
  await sleep(200);
  const back = await wheelUntil(page, cdp, true, ON_ITEM, "look-fade", 3);
  const first = await page.evaluate(PICTURES);
  const later = onItem(await samplePictures(page, 400), "look-fade");
  check(
    "a wheel step back onto look-fade shows its picture at full opacity at once, nothing beneath",
    onNext &&
      back &&
      first.item === "look-fade" &&
      first.in?.src === item("look-fade").file &&
      first.in.opacity === 1 &&
      first.out === null &&
      later.every((s) => s.in?.opacity === 1 && s.out === null),
    { first, later: brief(later) },
  );
}

/** Space mid-dissolve lands on the next item at once, the picture whole. */
async function spaceMidway({ check, open }) {
  const { page, cdp } = await open("midway", {
    closeHelp: true,
    hash: "#start=range-b",
  });
  await until(page, ON_ITEM, 4000, "range-b");
  await sleep(300);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "look-dissolve");
  await sleep(250);
  const mid = await page.evaluate(PICTURES);
  const pressed = await page.evaluate(() => performance.now());
  await pressSpace(cdp);
  const landed = await until(page, ON_ITEM, 1000, "look-speaker");
  const after = await page.evaluate(PICTURES);
  check(
    "Space during the dissolve lands on the next item at once and ends the dissolve: the picture whole, nothing beneath",
    mid.item === "look-dissolve" &&
      mid.out !== null &&
      mid.in !== null &&
      mid.in.opacity < 1 &&
      landed &&
      after.item === "look-speaker" &&
      after.line === item("look-speaker").text &&
      after.t - pressed < 300 &&
      after.in?.opacity === 1 &&
      after.out === null,
    { mid, after, ms: Math.round(after.t - pressed) },
  );
}

/** With the reader's reduced-motion setting the dissolve cuts. */
async function reducedMotion({ check, open }) {
  const { page, cdp } = await open("reduced", {
    closeHelp: true,
    hash: "#start=range-b",
    reducedMotion: true,
  });
  await until(page, ON_ITEM, 4000, "range-b");
  await sleep(300);
  await pressSpace(cdp);
  const samples = onItem(await samplePictures(page, 500), "look-dissolve");
  check(
    "with prefers-reduced-motion: reduce the dissolve is a cut: whole at once, nothing beneath",
    samples.length > 0 &&
      samples.every(
        (s) =>
          s.in?.opacity === 1 &&
          s.out === null &&
          s.in.src === item("look-dissolve").file,
      ),
    brief(samples),
  );
}

// --- layered pictures (Phase 64 item 8) ----------------------------------

const shots = join(repoRoot, ".tmp", "presentation-shots");

/** An RGBA PNG of `width` x `height`, each pixel `[r, g, b, a]` from `pixel(x, y)`. */
function png(width, height, pixel) {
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
  ihdr[9] = 6; // RGBA
  const rows = Buffer.alloc((width * 4 + 1) * height);
  for (let y = 0; y < height; y += 1) {
    const row = y * (width * 4 + 1);
    for (let x = 0; x < width; x += 1) {
      const at = row + 1 + x * 4;
      const [r, g, b, a] = pixel(x, y);
      rows[at] = r;
      rows[at + 1] = g;
      rows[at + 2] = b;
      rows[at + 3] = a;
    }
  }
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(rows)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

// The room: a wall above a floor. Each sprite a solid colour with its
// top-left corner (two fifths of its width, a quarter of its height)
// transparent, so the room shows through there.
const WALL = [40, 60, 90];
const FLOOR = [90, 75, 60];
const RED = [220, 40, 40];
const BLUE = [40, 60, 230];
const GREEN = [40, 200, 60];
const BLACK = [0, 0, 0];
const STAGE = { width: 960, height: 540 };
const FLOOR_Y = 360;
// Red reaches past the stage's left and bottom edges; blue is inside it.
const RED_BOX = {
  file: "media/red.png",
  x: -40,
  y: 200,
  width: 200,
  height: 480,
};
const BLUE_BOX = {
  file: "media/blue.png",
  x: 600,
  y: 100,
  width: 220,
  height: 420,
};
const GREEN_BOX = { ...BLUE_BOX, file: "media/green.png" };

const sprite = (width, height, colour) =>
  png(width, height, (x, y) =>
    x < width * 0.4 && y < height * 0.25 ? [0, 0, 0, 0] : [...colour, 255],
  );

/**
 * The layered pictures' folder: three items over one room, the layered
 * two bare pictures, so no text band lies over the pixels sampled.
 */
function layeredFolder() {
  const folder = join(scenarioRoot, "presentation-layers");
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (name, bytes) => writeFileSync(join(folder, name), bytes);
  write(
    "media/room.png",
    png(STAGE.width, STAGE.height, (_x, y) => [
      ...(y < FLOOR_Y ? WALL : FLOOR),
      255,
    ]),
  );
  write("media/red.png", sprite(100, 240, RED));
  write("media/blue.png", sprite(110, 210, BLUE));
  write("media/green.png", sprite(110, 210, GREEN));
  const layered = {
    schemaVersion: 1,
    storyId: "presentation-layers",
    title: "Layered pictures",
    ...STAGE,
    items: [
      {
        id: "layer-a",
        type: "image",
        file: "media/room.png",
        layers: [RED_BOX, BLUE_BOX],
      },
      {
        id: "layer-b",
        type: "image",
        file: "media/room.png",
        layers: [RED_BOX, GREEN_BOX],
        transition: { kind: "dissolve", seconds: 2 },
      },
      {
        id: "layer-end",
        type: "image",
        file: "media/room.png",
        text: "The room alone.",
      },
    ],
  };
  const json = JSON.stringify(layered, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/** The stack as drawn: its pictures' boxes, and what a transition keeps beneath. */
const READ_STACK = () => {
  const wrap = document.getElementById("visual-layers");
  const out = document.getElementById("visual-outgoing");
  const box = (el) => {
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, width: r.width, height: r.height };
  };
  const srcs = (el) =>
    [...el.querySelectorAll("img")].map((img) => img.getAttribute("src"));
  return {
    t: performance.now(),
    item: document.getElementById("stage")?.getAttribute("data-item") ?? null,
    vw: innerWidth,
    vh: innerHeight,
    background: document.getElementById("visual-image")?.getAttribute("src"),
    parts:
      wrap === null
        ? []
        : [...wrap.querySelectorAll("img")].map((img) => ({
            src: img.getAttribute("src"),
            box: box(img),
            decoded: img.complete && img.naturalWidth > 0,
          })),
    opacity: wrap === null ? null : Number(getComputedStyle(wrap).opacity),
    out:
      out === null
        ? null
        : {
            srcs: srcs(out),
            opacity: Number(getComputedStyle(out).opacity),
            beneath:
              wrap !== null &&
              (out.compareDocumentPosition(wrap) &
                Node.DOCUMENT_POSITION_FOLLOWING) !==
                0,
          },
  };
};

/** The colours at viewport points `points` of the PNG `b64`, scaled to the page. */
const PIXELS = async (b64, points, type = "image/png") => {
  const img = new Image();
  img.src = `data:${type};base64,${b64}`;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0);
  const scale = img.naturalWidth / innerWidth;
  return points.map(([x, y]) => [
    ...ctx
      .getImageData(Math.round(x * scale), Math.round(y * scale), 1, 1)
      .data.slice(0, 3),
  ]);
};

/** A screenshot, saved as `name` under the shots folder; its base64. */
async function shot(page, name) {
  const b64 = await page.screenshot({ encoding: "base64" });
  mkdirSync(shots, { recursive: true });
  writeFileSync(
    join(shots, `${engine}-${name}.png`),
    Buffer.from(b64, "base64"),
  );
  return b64;
}

/** The viewport point of stage point `[x, y]` at window `vw` x `vh`. */
function onScreen([x, y], vw, vh) {
  const fit = containFit(STAGE.width, STAGE.height, vw, vh);
  const scale = fit.width / STAGE.width;
  return [fit.x + x * scale, fit.y + y * scale];
}

const near = (got, want, tolerance = 14) =>
  Array.isArray(got) && got.every((c, i) => Math.abs(c - want[i]) <= tolerance);

// Stage points and the colour each shows on layer-a.
const SAMPLES = {
  wall: { at: [480, 60], colour: WALL },
  floor: { at: [480, 500], colour: FLOOR },
  red: { at: [100, 400], colour: RED },
  // Inside red's box, in its transparent corner: the wall shows.
  redCorner: { at: [0, 240], colour: WALL },
  blue: { at: [760, 400], colour: BLUE },
  blueCorner: { at: [640, 140], colour: WALL },
};

/** The sampled colours of `b64` at window `vw` x `vh`, by SAMPLES name (plus `extra`). */
async function sample(page, b64, vw, vh, extra = {}) {
  const named = { ...SAMPLES, ...extra };
  const names = Object.keys(named);
  const colours = await page.evaluate(
    PIXELS,
    b64,
    names.map((name) => onScreen(named[name].at, vw, vh)),
  );
  return Object.fromEntries(names.map((name, i) => [name, colours[i]]));
}

const roundBox = (b) =>
  Object.fromEntries(
    Object.entries(b).map(([k, v]) => [k, Math.round(v * 10) / 10]),
  );

/** A background and two sprites, where layerRect puts them, at two window sizes. */
async function layeredPlacement({ check, open }) {
  const folder = layeredFolder();
  const { page } = await open("layers", { folder, closeHelp: true });
  for (const [vw, vh, name] of [
    [1280, 720, "1280x720"],
    [1000, 900, "1000x900"],
  ]) {
    await resizeTo(page, { width: vw, height: vh });
    await until(page, ON_ITEM, 4000, "layer-a");
    await until(
      page,
      () => document.querySelectorAll("#visual-layers img").length === 3,
    );
    await settle(page);
    const stack = await page.evaluate(READ_STACK);
    const want = [
      { src: "media/room.png", ...STAGE, x: 0, y: 0 },
      RED_BOX,
      BLUE_BOX,
    ].map((layer) => ({
      src: layer.file ?? layer.src,
      box: layerRect(layer, STAGE.width, STAGE.height, vw, vh),
    }));
    check(
      `at ${name} the room fills the fitted stage and each sprite sits in its box scaled with it (layerRect, within 1 px)`,
      stack.item === "layer-a" &&
        stack.background === "media/room.png" &&
        stack.parts.length === 3 &&
        stack.parts.every(
          (part, i) =>
            part.decoded &&
            part.src === want[i].src &&
            ["x", "y", "width", "height"].every(
              (k) => Math.abs(part.box[k] - want[i].box[k]) <= 1,
            ),
        ),
      {
        got: stack.parts.map((p) => [p.src, roundBox(p.box)]),
        want: want.map((w) => [w.src, roundBox(w.box)]),
      },
    );
    const b64 = await shot(page, `layers-${name}`);
    // Past the stage's bottom edge, under red's box: clipped there.
    const extra =
      vh / vw > STAGE.height / STAGE.width
        ? { clipped: { at: [60, 600], colour: BLACK } }
        : {};
    const colours = await sample(page, b64, vw, vh, extra);
    const wanted = { ...SAMPLES, ...extra };
    check(
      `at ${name} the screenshot shows the room, both sprites, the room through their transparent corners${extra.clipped ? " and black where red reaches past the stage" : ""}`,
      Object.entries(wanted).every(([n, s]) => near(colours[n], s.colour)),
      {
        colours,
        want: Object.fromEntries(
          Object.entries(wanted).map(([n, s]) => [n, s.colour]),
        ),
      },
    );
  }
}

/** Reading on to layer-b, where blue becomes green: the whole stage dissolves, the room unchanged. */
async function layeredDissolve({ check, open }) {
  const folder = layeredFolder();
  const { page, cdp } = await open("layers-dissolve", {
    folder,
    closeHelp: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "layer-a");
  await until(
    page,
    () => document.querySelectorAll("#visual-layers img").length === 3,
  );
  await sleep(300);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "layer-b");
  // Halfway into the 2 s dissolve, so the screenshot is of a blend.
  await until(
    page,
    () => {
      const wrap = document.getElementById("visual-layers");
      return (
        document.getElementById("visual-outgoing") !== null &&
        wrap !== null &&
        Number(getComputedStyle(wrap).opacity) > 0.3
      );
    },
    2000,
  );
  const before = await page.evaluate(READ_STACK);
  const b64 = await shot(page, "layers-dissolving");
  const after = await page.evaluate(READ_STACK);
  const colours = await sample(page, b64, 1280, 720);
  check(
    "reading on to layer-b dissolves the whole stage: the old stack beneath at full opacity, the new one on top climbing",
    before.out?.beneath &&
      before.out.opacity === 1 &&
      before.out.srcs.join() ===
        "media/room.png,media/red.png,media/blue.png" &&
      before.parts.map((p) => p.src).join() ===
        "media/room.png,media/red.png,media/green.png" &&
      before.opacity > 0.3 &&
      after.opacity < 0.9 &&
      after.opacity >= before.opacity,
    { before, after: { opacity: after.opacity } },
  );
  // The WebKit driver's snapshot draws the page without the compositor's
  // running opacity ramp (the new stack shows at its starting opacity), so
  // there the blend is read from the computed opacity above alone, and the
  // pixels prove only that the room and the unchanged sprite never change.
  const blend = colours.blue;
  const blended =
    blend[1] > BLUE[1] + 10 &&
    blend[1] < GREEN[1] - 10 &&
    blend[2] > GREEN[2] + 10 &&
    blend[2] < BLUE[2] - 10;
  check(
    onWebKit
      ? "mid-dissolve the room and the unchanged sprite keep their pixels (the snapshot shows no running ramp on WebKit)"
      : "mid-dissolve the room and the unchanged sprite keep their pixels; only the changed sprite blends blue into green",
    near(colours.wall, WALL) &&
      near(colours.floor, FLOOR) &&
      near(colours.red, RED) &&
      near(colours.redCorner, WALL) &&
      near(colours.blueCorner, WALL) &&
      (onWebKit || blended),
    { colours, opacity: [before.opacity, after.opacity] },
  );
  await sleep(2300);
  const done = await page.evaluate(READ_STACK);
  const end = await sample(
    page,
    await shot(page, "layers-after-dissolve"),
    1280,
    720,
  );
  check(
    "after the dissolve the old stack is gone and the new one shows whole: green where blue was",
    done.out === null &&
      done.opacity === 1 &&
      near(end.blue, GREEN) &&
      near(end.red, RED) &&
      near(end.wall, WALL),
    { done, end },
  );
}

/** A reload on layer-b draws its stack again; Space on cuts to the plain room. */
async function layeredReload({ check, open }) {
  const folder = layeredFolder();
  const { page, cdp } = await open("layers-reload", {
    folder,
    closeHelp: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "layer-a");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "layer-b");
  await sleep(2400); // the dissolve has run and the place is saved
  await page.reload();
  const back = await until(page, ON_ITEM, 6000, "layer-b");
  await until(
    page,
    () => document.querySelectorAll("#visual-layers img").length === 3,
  );
  await settle(page);
  const stack = await page.evaluate(READ_STACK);
  const colours = await sample(
    page,
    await shot(page, "layers-reloaded"),
    1280,
    720,
  );
  check(
    "a reload on layer-b draws its whole stack at once, nothing beneath: the room, red and green",
    back &&
      stack.out === null &&
      stack.parts.map((p) => p.src).join() ===
        "media/room.png,media/red.png,media/green.png" &&
      stack.parts.every((p) => p.decoded) &&
      near(colours.blue, GREEN) &&
      near(colours.red, RED) &&
      near(colours.wall, WALL),
    { stack: stack.parts.map((p) => p.src), colours },
  );
  // The help sheet may have reopened on the reload: close it first.
  const helpOpen = await page.evaluate(
    () => document.getElementById("help")?.hidden === false,
  );
  if (helpOpen) await pressKey(cdp, "Escape", "Escape", 27, "");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "layer-end");
  const plain = await page.evaluate(READ_STACK);
  check(
    "reading on to a picture without layers draws it alone: the stack is gone",
    plain.item === "layer-end" &&
      plain.parts.length === 0 &&
      plain.background === "media/room.png",
    plain,
  );
}

/** The bookmark of `itemId` with a capture: its data URL, null while there is none. */
const READ_THUMB = async (itemId) => {
  const db = await new Promise((resolve, reject) => {
    const req = indexedDB.open("kinetic", 1);
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  try {
    const rows = await new Promise((resolve, reject) => {
      const req = db
        .transaction("bookmarks", "readonly")
        .objectStore("bookmarks")
        .getAll();
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    const row = rows.find(
      (r) => r.itemId === itemId && typeof r.thumbDataUrl === "string",
    );
    return row?.thumbDataUrl ?? null;
  } finally {
    db.close();
  }
};

/** The colours of the picture at data URL `url` at its own pixels `points`. */
const PICTURE_PIXELS = async (url, points) => {
  const img = new Image();
  img.src = url;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0);
  return {
    size: [img.naturalWidth, img.naturalHeight],
    at: points.map(([x, y]) => [
      ...ctx.getImageData(x, y, 1, 1).data.slice(0, 3),
    ]),
  };
};

/**
 * The `b` capture of layer-a: its pixels show the sprites over the room.
 * Over HTTP, as a web host serves the game: a page from disk may not read
 * its own pictures' pixels in Chrome (the canvas is tainted), so `b` keeps
 * no capture there for any picture (the http scenario's progress part).
 */
async function layeredCapture({ check }) {
  const folder = layeredFolder();
  const game = await openGame(folder, { engine, log: null, http: true });
  try {
    const { page } = game;
    await until(
      page,
      () => document.querySelectorAll("#visual-layers img").length === 3,
      6000,
    );
    await settle(page);
    await game.press("b");
    let thumb = null;
    for (let n = 0; n < 30 && thumb === null; n += 1) {
      await sleep(150);
      thumb = await page.evaluate(READ_THUMB, "layer-a");
    }
    if (thumb !== null) {
      mkdirSync(shots, { recursive: true });
      writeFileSync(
        join(shots, `${engine}-layers-capture.jpg`),
        Buffer.from(thumb.slice(thumb.indexOf(",") + 1), "base64"),
      );
    }
    // The capture is the stage at 480x270: stage point p lies at p / 2.
    const colours =
      thumb === null
        ? null
        : await page.evaluate(
            PICTURE_PIXELS,
            thumb,
            ["wall", "red", "redCorner", "blue", "blueCorner"].map((n) =>
              SAMPLES[n].at.map((v) => Math.max(0, Math.round(v / 2))),
            ),
          );
    check(
      "the b capture of a layered picture paints the stack: the room, both sprites, the room through their transparent corners",
      colours !== null &&
        colours.size.join() === "480,270" &&
        near(colours.at[0], WALL, 30) &&
        near(colours.at[1], RED, 30) &&
        near(colours.at[2], WALL, 30) &&
        near(colours.at[3], BLUE, 30) &&
        near(colours.at[4], WALL, 30),
      { url: game.url, colours },
    );
  } finally {
    await game.close();
  }
}

export const parts = [
  tagsAndColours,
  colouredThought,
  translated,
  choiceText,
  dissolve,
  fade,
  wheelBack,
  spaceMidway,
  reducedMotion,
  layeredPlacement,
  layeredDissolve,
  layeredReload,
  layeredCapture,
];
