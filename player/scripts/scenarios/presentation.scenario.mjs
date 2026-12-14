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
// and the `b` capture's pixels show a sprite.
//
// Layers on videos and animations (Phase 65 item 2), on folders of
// synthetic media (solid-colour videos made with ffmpeg, PNG frames): a
// looping video with two sprites, the video playing in the stack filling
// the fitted stage and showing through the sprites' transparent corners;
// reading on to another layered video puts in its id and its stack in
// one frame; Space steps that video's segments under its sprite; a reload
// draws the stack again; a video that holds its last frame stays paused
// in its stack on its line, and a reload there shows its `lastFrame`
// under the sprite; an animation's frames change under its sprite; and
// the `b` capture's pixels show the sprites over the video.
//
// Playing on (Phase 65 item 3b), on a folder of its own: a sprite's
// expression changes over a looping video after a line, the new item
// with `continues`: reading on keeps the same video element playing in
// the new stack, its time going on, and a wheel step back and forward
// starts it again on a fresh one; over an animation the frame it was on
// stays under the new sprite.
//
// Text boxes (Phase 64 item 10), on a folder of its own: a chat in a box
// over a phone that is a layer of the room, its lines in bubbles on both
// sides. Reading on grows the run, newest at the bottom, the band hidden;
// the box sits where layerRect puts it, the text scaled with the stage;
// in bubbles hug the left, out bubbles the right, the words inside them;
// the screenshot's pixels show each bubble nine-sliced (its corners round
// and transparent, its edges its colour past them); a run too tall loses
// its oldest line off the top; a boxClear line starts a new run; wheel
// steps back show the run as it was at each line; a reload mid-run draws
// it again; and in German the lines and names are the language file's.
//
// An NVL page (Phase 64 item 11b), on a folder of its own: a box over the
// whole stage, as the converter's `nvl` box, its text inset by `padding`
// and the whole stage shaded (`shadeArea: "stage"`, read from the DOM and
// from the screenshot's pixels at the stage's corners). An ADV line in the
// band hides the page (the room undimmed); the next page line shows the
// page again with its earlier lines (`throughBand`); wheel steps back
// show the band line alone and the page as it was before it.
// Motion (item 6), on a folder of its own over a checkered room: a
// push-in over three lines whose zoom only grows, across a text item and a
// new item with a sprite, and starts again on a wheel step back; the
// push-in waiting behind the first load's help screen and starting once
// it closes (item 7d: WebKit could leave an animation made while the
// stage was hidden frozen once it showed); a Ken
// Burns loop zooming and panning back and forth, opened at its item (a
// load onto a moving picture, which WebKit once left still); a fade-in;
// a white flash layer pulsing then gone; reduced motion showing a
// push-in's end, a loop's start and a fade-in whole, nothing animating;
// and a sprite's
// leave fading out over the next item, shown at once, and again after a
// wheel step back. Values are read
// from getComputedStyle, which gives the compositor's running ones on both
// engines (the WebKit driver's snapshot shows no running animation).
// Shakes (item 10), on a folder of its own: reading on to a line with a
// shake and no picture change moves the stage sideways and back, the
// band still, the stack moved by the stage's translate (a mid-shake
// screenshot held still shows the sprite there), then in place; reading
// on mid-shake ends it; the wheel back plays none; a shake with a
// dissolve moves the incoming and outgoing stacks up and down together;
// a shake with a `delay` after a dissolve (Phase 67 item 10) leaves the
// stage in place while the picture dissolves in, then shakes, and
// reading on during the delay shows none; reduced motion plays none; and the `b` capture mid-shake is unshaken
// (item 10b: a shake that holds one offset, read before and after the
// press, so the stage is off when the press is read whatever the load).
// Transition kinds (item 11), on a folder of its own: bare full-stage
// pictures (a room and a green field) in a window wider than the stage,
// each item bringing its picture in through one kind. Each transition is
// held part way (its animations paused at a time, read from
// getComputedStyle and from a screenshot's pixels): a wipe right, a
// slide left kept out of the bars, a slideaway down over the new
// picture, a push right of a layered room, an iris out and in, a zoom
// in (the old picture gone), out and inout, a fade through white and an
// array of two white fades; each then ends whole. A kind the player
// does not know cuts, and so does a wipe under reduced motion. The mask
// and tile kinds (item 11b), held the same way (the canvases' clock is a
// Web Animation): an imageDissolve through a sweep mask from a file://
// folder (sharp, then soft and reversed, each pixel's colour the shader's
// mix), squares and blinds over 50-pixel tiles, and a pixellation of a
// checker coarsening and the room coming back; reduced motion cuts them.
// Sprites at a join (item 4b): each route's reader sees the join's
// sprite over the picture their own route left, a video under it playing
// on; a dissolve, a reload and wheel steps keep to the reader's path.
// Screenshots go to .tmp/presentation-shots/.

import { execFileSync } from "node:child_process";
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
  HELP_CLOSED,
  item,
  manifest,
  onWebKit,
  pressEscape,
  pressKey,
  pressNavKey,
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
  "presentation: text tags drawn as emphasis, speaker colours, translated names keep them, layered pictures, layers over videos and animations, sprites over the reader's picture at a join, shakes, transition kinds, text boxes";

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
  const onNext = await until(page, ON_ITEM, 4000, "look-layers");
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
 * two bare pictures, so no text band lies over the pixels sampled. One
 * per part (`name`): parts run side by side, and one rewriting a folder
 * another is reading failed the other (2026-12-09).
 */
function layeredFolder(name) {
  const folder = join(scenarioRoot, `presentation-layers-${name}`);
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
  const folder = layeredFolder("placement");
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
  const folder = layeredFolder("dissolve");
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
  const folder = layeredFolder("reload");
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
  const folder = layeredFolder("capture");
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

// --- animated and nested layers (Phase 65 item 8) ------------------------

// An animated layer, red and blue frames at 2 a second, and a layer
// holding a green layer, the holder at half opacity and the green one
// drifting right, its box relative to its holder's corner.
const BLINK_BOX = { x: 60, y: 100, width: 200, height: 400 };
const HOLDER_BOX = { x: 500, y: 50, width: 400, height: 450 };
const HELD_BOX = { x: 100, y: 40, width: 220, height: 420 };
const DRIFT = 20;
const HELD_ON_STAGE = {
  ...HELD_BOX,
  x: HOLDER_BOX.x + HELD_BOX.x,
  y: HOLDER_BOX.y + HELD_BOX.y,
};
// Stage points: inside the blink's opaque part, and the green layer's over
// the wall.
const BLINK_AT = [160, 400];
const HELD_AT = [HELD_ON_STAGE.x + 160, 300];
const HALF_GREEN = WALL.map((c, i) => Math.round((c + GREEN[i]) / 2));

function animatedFolder(name) {
  const folder = join(scenarioRoot, `presentation-animlayers-${name}`);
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
  write("media/blue.png", sprite(100, 240, BLUE));
  write("media/green.png", sprite(110, 210, GREEN));
  const layers = [
    { frames: ["media/red.png", "media/blue.png"], fps: 2, ...BLINK_BOX },
    {
      ...HOLDER_BOX,
      motion: { tracks: { alpha: { from: 0.5 } } },
      layers: [
        {
          file: "media/green.png",
          ...HELD_BOX,
          motion: {
            tracks: {
              xoffset: {
                from: 0,
                steps: [{ to: DRIFT, seconds: 30 }],
                repeat: true,
              },
            },
          },
        },
      ],
    },
  ];
  const story = {
    schemaVersion: 1,
    storyId: `presentation-animlayers-${name}`,
    title: "Animated layers",
    ...STAGE,
    items: [
      { id: "anim-a", type: "image", file: "media/room.png", layers },
      {
        id: "anim-end",
        type: "image",
        file: "media/room.png",
        text: "The room alone.",
      },
    ],
  };
  const json = JSON.stringify(story, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/** The animated and nested layers as drawn. */
const READ_ANIMATED = () => {
  const rect = (el) => {
    if (el === null) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, width: r.width, height: r.height };
  };
  const boxes = [
    ...document.querySelectorAll("#visual-layers .visual-layer-box"),
  ];
  const [blink, holder] = boxes;
  const picture = blink?.querySelector(".visual-layer-picture") ?? null;
  const held = holder?.querySelector("img.visual-layer") ?? null;
  return {
    item: document.getElementById("stage")?.getAttribute("data-item") ?? null,
    boxes: boxes.length,
    frame: picture?.getAttribute("src") ?? null,
    blink: rect(picture),
    held: rect(held),
    heldSrc: held?.getAttribute("src") ?? null,
    holderOpacity:
      holder === undefined ? null : Number(getComputedStyle(holder).opacity),
    heldMoving:
      held === null
        ? false
        : held.getAnimations().some((a) => a.playState === "running"),
  };
};

/** The frames shown over `ms`: each distinct src the blink's picture showed. */
async function framesSeen(page, ms) {
  const seen = new Set();
  const end = Date.now() + ms;
  while (Date.now() < end) {
    const frame = await page.evaluate(
      () =>
        document
          .querySelector("#visual-layers .visual-layer-picture")
          ?.getAttribute("src") ?? null,
    );
    if (frame !== null) seen.add(frame);
    await sleep(60);
  }
  return [...seen].sort();
}

/** Checks of the animated and nested layers on screen, `when` naming the moment. */
async function checkAnimated(page, check, when) {
  const vw = 1280;
  const vh = 720;
  const got = await page.evaluate(READ_ANIMATED);
  const blinkWant = layerRect(BLINK_BOX, STAGE.width, STAGE.height, vw, vh);
  const heldWant = layerRect(HELD_ON_STAGE, STAGE.width, STAGE.height, vw, vh);
  const scale = heldWant.width / HELD_BOX.width;
  const close = (a, b) =>
    a !== null &&
    ["y", "width", "height", "x"].every((k) => Math.abs(a[k] - b[k]) <= 1);
  check(
    `${when}: the animated layer is a box at its place, its frame filling it, and the held layer sits in its holder's box from the holder's corner (layerRect, within 1 px; x up to its ${DRIFT} px drift)`,
    got.item === "anim-a" &&
      got.boxes === 2 &&
      close(got.blink, blinkWant) &&
      got.heldSrc === "media/green.png" &&
      got.held !== null &&
      ["y", "width", "height"].every(
        (k) => Math.abs(got.held[k] - heldWant[k]) <= 1,
      ) &&
      got.held.x >= heldWant.x - 1 &&
      got.held.x <= heldWant.x + DRIFT * scale + 1,
    { got, blinkWant, heldWant },
  );
  const seen = await framesSeen(page, 1400);
  check(
    `${when}: the animated layer plays its frames at 2 a second: red and blue both show within 1.4 s`,
    seen.join() === "media/blue.png,media/red.png",
    { seen },
  );
  check(
    `${when}: the holder's motion and the held layer's compose: the holder at half opacity, the held layer's own drift running`,
    Math.abs(got.holderOpacity - 0.5) < 0.02 && got.heldMoving,
    got,
  );
  const colours = await page.evaluate(
    PIXELS,
    await shot(page, `animlayers-${when.replace(/\W+/g, "-")}`),
    [onScreen(BLINK_AT, vw, vh), onScreen(HELD_AT, vw, vh)],
  );
  check(
    `${when}: the screenshot shows a frame of the blink (red or blue) and the green layer at half opacity over the wall`,
    (near(colours[0], RED) || near(colours[0], BLUE)) &&
      near(colours[1], HALF_GREEN, 24),
    { colours, want: [RED, BLUE, HALF_GREEN] },
  );
}

/** An animated layer and a layer holding a moving layer: drawn, played, and again after a reload. */
async function animatedLayers({ check, open }) {
  const folder = animatedFolder("play");
  const { page, cdp } = await open("animlayers", {
    folder,
    closeHelp: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "anim-a");
  await until(
    page,
    () =>
      document.querySelectorAll("#visual-layers .visual-layer-box").length ===
      2,
  );
  await settle(page);
  await checkAnimated(page, check, "on the item");
  await sleep(400); // the place is saved
  await page.reload();
  await until(page, ON_ITEM, 6000, "anim-a");
  await until(
    page,
    () =>
      document.querySelectorAll("#visual-layers .visual-layer-box").length ===
      2,
  );
  const helpOpen = await page.evaluate(
    () => document.getElementById("help")?.hidden === false,
  );
  if (helpOpen) await pressKey(cdp, "Escape", "Escape", 27, "");
  await settle(page);
  await checkAnimated(page, check, "after a reload");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "anim-end");
  const plain = await page.evaluate(READ_ANIMATED);
  check(
    "reading on to a picture without layers takes the animated and nested layers away",
    plain.item === "anim-end" && plain.boxes === 0,
    plain,
  );
}

/** The `b` capture of the animated and nested layers, over HTTP (layeredCapture says why). */
async function animatedLayersCapture({ check }) {
  const folder = animatedFolder("capture");
  const game = await openGame(folder, { engine, log: null, http: true });
  try {
    const { page } = game;
    await until(
      page,
      () =>
        document.querySelectorAll("#visual-layers .visual-layer-box").length ===
        2,
      6000,
    );
    await settle(page);
    await game.press("b");
    let thumb = null;
    for (let n = 0; n < 30 && thumb === null; n += 1) {
      await sleep(150);
      thumb = await page.evaluate(READ_THUMB, "anim-a");
    }
    // The capture is the stage at 480x270: stage point p lies at p / 2.
    const colours =
      thumb === null
        ? null
        : await page.evaluate(
            PICTURE_PIXELS,
            thumb,
            [BLINK_AT, HELD_AT, [480, 60]].map((p) =>
              p.map((v) => Math.round(v / 2)),
            ),
          );
    check(
      "the b capture paints the animated layer's frame and the held layer inside its holder at the holder's half opacity",
      colours !== null &&
        colours.size.join() === "480,270" &&
        (near(colours.at[0], RED, 30) || near(colours.at[0], BLUE, 30)) &&
        near(colours.at[1], HALF_GREEN, 34) &&
        near(colours.at[2], WALL, 30),
      { url: game.url, colours, want: HALF_GREEN },
    );
  } finally {
    await game.close();
  }
}

// --- layers on videos and animations (Phase 65 item 2) --------------------

// Solid colours the synthetic media show, apart from the sprites' and the
// room's, so a pixel says which picture it is.
const LOOP = [30, 150, 150];
const VIEWS = [
  [200, 120, 40],
  [120, 60, 170],
  [230, 200, 60],
];
const HELD = [150, 150, 150];
const HELD_LAST = [250, 170, 200];
const FRAMES = [
  [20, 20, 120],
  [120, 20, 20],
  [100, 100, 30],
];
const hex = ([r, g, b]) =>
  `0x${[r, g, b].map((c) => c.toString(16).padStart(2, "0")).join("")}`;

/**
 * A folder of synthetic videos and frames with sprites over them, under
 * the scenario root, one per part (`name`) so no two parts write the same
 * folder at once:
 * - `vid-loop`: a 2 s video looping freely (`holdSeconds`), red and blue
 *   over it;
 * - `vid-views`: a 6 s video of three views, one colour each, as
 *   `segments`, red over it;
 * - `held`: a 1 s video that holds its last frame under `held-line`, its
 *   `lastFrame` a still of another colour (so a pixel tells the still
 *   from the video), blue over it;
 * - `anim`: three frames looping, green over them;
 * - `end`: the room alone.
 * Bare items but `held-line` and `end`, so no text band lies over the
 * pixels sampled.
 */
function mediaLayersFolder(name) {
  const folder = join(scenarioRoot, `presentation-media-layers-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (file, bytes) => writeFileSync(join(folder, file), bytes);
  const solid = (colour) =>
    png(STAGE.width, STAGE.height, () => [...colour, 255]);
  const ff = (...args) =>
    execFileSync("ffmpeg", ["-loglevel", "error", "-y", ...args], {
      stdio: "pipe",
    });
  const size = `${STAGE.width}x${STAGE.height}`;
  const h264 = [
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    "-movflags",
    "+faststart",
  ];
  const colour = (c, seconds) => [
    "-f",
    "lavfi",
    "-i",
    `color=c=${hex(c)}:s=${size}:r=25:d=${seconds}`,
  ];
  ff(...colour(LOOP, 2), ...h264, join(folder, "media/loop.mp4"));
  ff(
    ...VIEWS.flatMap((c) => colour(c, 2)),
    "-filter_complex",
    "[0][1][2]concat=n=3:v=1:a=0",
    ...h264,
    join(folder, "media/views.mp4"),
  );
  ff(...colour(HELD, 1), ...h264, join(folder, "media/held.mp4"));
  write("media/loop.poster.png", solid(LOOP));
  write("media/views.poster.png", solid(VIEWS[0]));
  write("media/held.poster.png", solid(HELD));
  write("media/held.last.png", solid(HELD_LAST));
  for (const [i, c] of FRAMES.entries()) {
    write(`media/anim.f00${i}.png`, solid(c));
  }
  write("media/room.png", solid(WALL));
  write("media/red.png", sprite(100, 240, RED));
  write("media/blue.png", sprite(110, 210, BLUE));
  write("media/green.png", sprite(110, 210, GREEN));
  const story = {
    schemaVersion: 1,
    storyId: `presentation-media-layers-${name}`,
    title: "Layers over videos",
    ...STAGE,
    items: [
      {
        id: "vid-loop",
        type: "video",
        file: "media/loop.mp4",
        poster: "media/loop.poster.png",
        durationSeconds: 2,
        holdSeconds: 60,
        layers: [RED_BOX, BLUE_BOX],
      },
      {
        id: "vid-views",
        type: "video",
        file: "media/views.mp4",
        poster: "media/views.poster.png",
        durationSeconds: 6,
        holdSeconds: 60,
        segments: [
          { startSeconds: 0, endSeconds: 2 },
          { startSeconds: 2, endSeconds: 4 },
          { startSeconds: 4, endSeconds: 6 },
        ],
        layers: [RED_BOX],
      },
      {
        id: "held",
        type: "video",
        file: "media/held.mp4",
        poster: "media/held.poster.png",
        durationSeconds: 1,
        holdLastFrame: true,
        lastFrame: "media/held.last.png",
        layers: [BLUE_BOX],
      },
      { id: "held-line", type: "text", text: "The held frame." },
      {
        id: "anim",
        type: "animation",
        frames: FRAMES.map((_c, i) => `media/anim.f00${i}.png`),
        fps: 4,
        loopCount: 100,
        layers: [GREEN_BOX],
      },
      {
        id: "end",
        type: "image",
        file: "media/room.png",
        text: "The end.",
      },
    ],
  };
  const json = JSON.stringify(story, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/** The stage as drawn over a video or an animation: the stack and its media. */
const READ_MEDIA_STACK = () => {
  const stage = document.getElementById("stage");
  const wrap = document.getElementById("visual-layers");
  const video = document.getElementById("visual-video");
  const image = document.getElementById("visual-image");
  const box = (el) => {
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, width: r.width, height: r.height };
  };
  return {
    item: stage?.getAttribute("data-item") ?? null,
    busy: stage?.getAttribute("aria-busy") === "true",
    stacked: wrap !== null,
    videoInStack: video !== null && wrap?.contains(video) === true,
    imageInStack: image !== null && wrap?.contains(image) === true,
    video:
      video === null
        ? null
        : {
            src: video.getAttribute("src"),
            paused: video.paused,
            t: video.currentTime,
            box: box(video),
          },
    image: image?.getAttribute("src") ?? null,
    layers:
      wrap === null
        ? []
        : [...wrap.querySelectorAll("img.visual-layer")].map((img) => ({
            src: img.getAttribute("src"),
            box: box(img),
            decoded: img.complete && img.naturalWidth > 0,
          })),
  };
};

/** Whether the stack shows `layers` where layerRect puts them, within 1 px. */
const placed = (stack, layers, vw, vh) =>
  stack.layers.length === layers.length &&
  stack.layers.every((part, i) => {
    const want = layerRect(layers[i], STAGE.width, STAGE.height, vw, vh);
    return (
      part.decoded &&
      part.src === layers[i].file &&
      ["x", "y", "width", "height"].every(
        (k) => Math.abs(part.box[k] - want[k]) <= 1,
      )
    );
  });

/** Whether `box` fills the fitted stage at `vw` x `vh`, within 1 px. */
const fillsStage = (box, vw, vh) => {
  const fit = containFit(STAGE.width, STAGE.height, vw, vh);
  return ["x", "y", "width", "height"].every(
    (k) => Math.abs(box[k] - fit[k]) <= 1,
  );
};

/** Whether the stage's video is playing: its time moving on, not paused. */
async function videoPlays(page) {
  const a = await page.evaluate(READ_MEDIA_STACK);
  await sleep(400);
  const b = await page.evaluate(READ_MEDIA_STACK);
  return (
    a.video !== null &&
    b.video !== null &&
    !b.video.paused &&
    b.video.t !== a.video.t
  );
}

// Over a video the colour checks read the video's own pixels, on both
// engines: the WebKit driver's snapshot draws the playing video's frames
// (seen 2026-12-09, a view's colour after a step and not its poster's).

/**
 * A sprite over a looping video: the stack goes in with the item's id,
 * the video filling the fitted stage and playing, both sprites where
 * layerRect puts them at two window sizes, the video showing through a
 * sprite's transparent corner.
 */
async function videoLayers({ check, open }) {
  const folder = mediaLayersFolder("loop");
  const { page } = await open("media-layers", { folder, closeHelp: true });
  for (const [vw, vh, label] of [
    [1280, 720, "1280x720"],
    [1000, 900, "1000x900"],
  ]) {
    await resizeTo(page, { width: vw, height: vh });
    await until(
      page,
      () =>
        document.querySelectorAll("#visual-layers img.visual-layer").length ===
        2,
      6000,
    );
    await settle(page);
    const stack = await page.evaluate(READ_MEDIA_STACK);
    check(
      `at ${label} a looping video with layers draws its stack: the video in it filling the fitted stage, both sprites where layerRect puts them`,
      stack.item === "vid-loop" &&
        !stack.busy &&
        stack.videoInStack &&
        stack.video.src === "media/loop.mp4" &&
        fillsStage(stack.video.box, vw, vh) &&
        placed(stack, [RED_BOX, BLUE_BOX], vw, vh),
      stack,
    );
    const colours = await sample(
      page,
      await shot(page, `video-layers-${label}`),
      vw,
      vh,
      {
        wall: { at: [480, 60], colour: LOOP },
        redCorner: { at: [0, 240], colour: LOOP },
        blueCorner: { at: [640, 140], colour: LOOP },
      },
    );
    check(
      `at ${label} the screenshot shows both sprites over the video, the video through their transparent corners`,
      near(colours.red, RED) &&
        near(colours.blue, BLUE) &&
        near(colours.wall, LOOP, 30) &&
        near(colours.redCorner, LOOP, 30) &&
        near(colours.blueCorner, LOOP, 30),
      colours,
    );
  }
  check(
    "the video under the layers plays, looping",
    await videoPlays(page),
    await page.evaluate(READ_MEDIA_STACK),
  );
}

/** Every animation frame's stage: its id, the video it plays, the layers drawn. */
const WATCH_FRAMES = () => {
  window.__mediaFrames = [];
  const tick = () => {
    const wrap = document.getElementById("visual-layers");
    window.__mediaFrames.push({
      item: document.getElementById("stage")?.getAttribute("data-item"),
      video: document.getElementById("visual-video")?.getAttribute("src"),
      layers: wrap
        ? [...wrap.querySelectorAll("img.visual-layer")].map((img) =>
            img.getAttribute("src"),
          )
        : [],
    });
    if (window.__mediaFrames.length < 120) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

/**
 * Reading on to the video of views: no frame pairs its id with the loop's
 * stack; Space steps its segments, the sprite staying over each view; a
 * reload on it draws its stack again, the video playing its own range.
 */
async function videoSegmentLayers({ check, open }) {
  const folder = mediaLayersFolder("views");
  const { page, cdp } = await open("media-layers-views", {
    folder,
    closeHelp: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 6000, "vid-loop");
  await until(
    page,
    () => document.getElementById("visual-layers") !== null,
    6000,
  );
  await settle(page);
  await page.evaluate(WATCH_FRAMES);
  await pressSpace(cdp);
  await until(page, () => (window.__mediaFrames?.length ?? 0) >= 120, 6000);
  const frames = await page.evaluate(() => window.__mediaFrames);
  const wrong = frames.filter(
    (f) =>
      (f.item === "vid-loop" &&
        (f.video !== "media/loop.mp4" || f.layers.length !== 2)) ||
      (f.item === "vid-views" &&
        (f.video !== "media/views.mp4" || f.layers.join() !== RED_BOX.file)),
  );
  check(
    "reading on to a layered video puts in its id, its video and its layers in one frame: no frame pairs one item's id with the other's stack",
    wrong.length === 0 && frames.some((f) => f.item === "vid-views"),
    { wrong: wrong.slice(0, 5), frames: frames.length },
  );
  await sleep(300);
  // Space steps to the first view starting after where the video is, and
  // Left back to the view before it (docs/content-format.md, "Video
  // segments"): each time the video plays that view under the sprite.
  const steps = [];
  const viewOf = (t) => Math.min(2, Math.floor(t / 2));
  // Space then has a later view to step to (the video loops 0 to 6 s).
  await until(
    page,
    () => {
      const v = document.getElementById("visual-video");
      return v !== null && !v.paused && v.currentTime < 3;
    },
    7000,
  );
  const before = await page.evaluate(READ_MEDIA_STACK);
  for (const [key, label] of [
    ["space", "Space steps the layered video to a later view"],
    ["left", "Left steps it back to the view before"],
  ]) {
    const was = steps.at(-1)?.view ?? viewOf(before.video?.t ?? 0);
    if (key === "space") await pressSpace(cdp);
    else await pressNavKey(cdp, "ArrowLeft", 37);
    const want = key === "space" ? null : was - 1;
    await until(
      page,
      (from, target) => {
        const v = document.getElementById("visual-video");
        if (v === null || v.seeking) return false;
        const view = Math.min(2, Math.floor(v.currentTime / 2));
        return target === null ? view > from : view === target;
      },
      4000,
      was,
      want,
    );
    await sleep(400);
    const stack = await page.evaluate(READ_MEDIA_STACK);
    const view = viewOf(stack.video?.t ?? 0);
    const colours = await sample(
      page,
      await shot(page, `video-layers-${key}`),
      1280,
      720,
      // Clear of the sprite and of the "View n of m" pill at the top.
      { wall: { at: [900, 300], colour: VIEWS[view] } },
    );
    steps.push({ key, view, t: stack.video?.t, colours });
    check(
      `${label}, the stack and the sprite staying, the view's colour beside the sprite`,
      stack.item === "vid-views" &&
        stack.videoInStack &&
        (want === null ? view > was : view === want) &&
        placed(stack, [RED_BOX], 1280, 720) &&
        near(colours.red, RED) &&
        near(colours.wall, VIEWS[view], 30),
      { stack, steps },
    );
  }
  await page.reload();
  await until(page, ON_ITEM, 6000, "vid-views");
  const helpOpen = await page.evaluate(
    () => document.getElementById("help")?.hidden === false,
  );
  if (helpOpen) await pressKey(cdp, "Escape", "Escape", 27, "");
  await until(
    page,
    () =>
      document.querySelectorAll("#visual-layers img.visual-layer").length === 1,
    6000,
  );
  await settle(page);
  const back = await page.evaluate(READ_MEDIA_STACK);
  const colours = await sample(
    page,
    await shot(page, "video-layers-reloaded"),
    1280,
    720,
  );
  check(
    "a reload on the layered video draws its stack again, the video playing in it and the sprite over it",
    back.item === "vid-views" &&
      back.videoInStack &&
      back.video.src === "media/views.mp4" &&
      placed(back, [RED_BOX], 1280, 720) &&
      near(colours.red, RED) &&
      (await videoPlays(page)),
    { back, colours },
  );
}

/**
 * A layered video that holds its last frame: read on to its line, it
 * holds paused at its end under the sprite; a reload on the line shows its
 * `lastFrame` under the sprite (a still stack); Space on leaves the stack.
 */
async function heldFrameLayers({ check, open }) {
  const folder = mediaLayersFolder("held");
  const { page, cdp } = await open("media-layers-held", {
    folder,
    closeHelp: true,
    hash: "#start=held",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 6000, "held");
  await until(
    page,
    () => document.getElementById("visual-layers") !== null,
    6000,
  );
  await sleep(300);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "held-line");
  await until(
    page,
    () => document.getElementById("visual-video")?.paused === true,
    4000,
  );
  await settle(page);
  const live = await page.evaluate(READ_MEDIA_STACK);
  const liveColours = await sample(
    page,
    await shot(page, "held-video-layers"),
    1280,
    720,
    { wall: { at: [400, 300], colour: HELD } },
  );
  check(
    "on its line the held video stays in its stack, paused at its end under the sprite",
    live.item === "held-line" &&
      live.videoInStack &&
      live.video.paused &&
      live.video.t > 0.8 &&
      placed(live, [BLUE_BOX], 1280, 720) &&
      near(liveColours.blue, BLUE) &&
      near(liveColours.wall, HELD, 30),
    { live, liveColours },
  );
  await sleep(600); // the place is saved
  await page.reload();
  await until(page, ON_ITEM, 6000, "held-line");
  const helpOpen = await page.evaluate(
    () => document.getElementById("help")?.hidden === false,
  );
  if (helpOpen) await pressKey(cdp, "Escape", "Escape", 27, "");
  await until(
    page,
    () =>
      document.querySelectorAll("#visual-layers img.visual-layer").length === 1,
    6000,
  );
  await settle(page);
  const still = await page.evaluate(READ_MEDIA_STACK);
  const colours = await sample(
    page,
    await shot(page, "held-last-frame-layers"),
    1280,
    720,
    {
      wall: { at: [400, 300], colour: HELD_LAST },
      blueCorner: { at: [640, 140], colour: HELD_LAST },
    },
  );
  check(
    "a reload on the line shows the held last frame under the sprite, no video: the lastFrame's colour beside it and through its transparent corner",
    still.item === "held-line" &&
      still.video === null &&
      still.imageInStack &&
      still.image === "media/held.last.png" &&
      placed(still, [BLUE_BOX], 1280, 720) &&
      near(colours.blue, BLUE) &&
      near(colours.wall, HELD_LAST) &&
      near(colours.blueCorner, HELD_LAST),
    { still, colours },
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "anim");
  await until(
    page,
    () =>
      document.querySelector(
        "#visual-layers img.visual-layer[src='media/green.png']",
      ) !== null,
    6000,
  );
  const next = await page.evaluate(READ_MEDIA_STACK);
  check(
    "Space on goes to the next layered item: the held frame's stack gone",
    next.item === "anim" &&
      next.layers.map((l) => l.src).join() === GREEN_BOX.file,
    next,
  );
}

/**
 * A sprite over an animation: its frames change on the stack's background
 * under the sprite, which stays where layerRect puts it.
 */
async function animationLayers({ check, open }) {
  const folder = mediaLayersFolder("anim");
  const { page } = await open("media-layers-anim", {
    folder,
    closeHelp: true,
    hash: "#start=anim",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 6000, "anim");
  await until(
    page,
    () => document.getElementById("visual-layers") !== null,
    6000,
  );
  await settle(page);
  const seen = new Set();
  const seenShots = [];
  for (let n = 0; n < 6 && seen.size < 2; n += 1) {
    const stack = await page.evaluate(READ_MEDIA_STACK);
    const frame = FRAMES.findIndex(
      (_c, i) => stack.image === `media/anim.f00${i}.png`,
    );
    const colours = await sample(
      page,
      await shot(page, `animation-layers-${n}`),
      1280,
      720,
      {
        wall: { at: [480, 60], colour: FRAMES[Math.max(0, frame)] },
        green: { at: [760, 400], colour: GREEN },
      },
    );
    seenShots.push({ frame, image: stack.image, colours });
    // The frame may change between the read and the snapshot: the wall is
    // one of the frames' colours, the sprite green over it.
    const anyFrame = FRAMES.some((c) => near(colours.wall, c));
    if (
      stack.item === "anim" &&
      stack.imageInStack &&
      placed(stack, [GREEN_BOX], 1280, 720) &&
      near(colours.green, GREEN) &&
      anyFrame
    ) {
      for (const [i, c] of FRAMES.entries()) {
        if (near(colours.wall, c)) seen.add(i);
      }
    }
    await sleep(170);
  }
  check(
    "the animation's frames change on the stack's background, the sprite staying over each",
    seen.size >= 2,
    seenShots,
  );
}

// --- playing on across a sprite change (Phase 65 item 3b) -----------------

/**
 * A folder where a sprite changes over a looping video, and over an
 * animation, after a line, the second item of each with `continues`:
 * - `po-vid-1`, `po-vid-line`, `po-vid-2`: an 8 s video, red over it,
 *   then green in the same box (the expression change); `po-vid-3` red
 *   again, through a dissolve;
 * - `po-anim-1`, `po-anim-line`, `po-anim-2`: three frames, the first
 *   0.3 s and the others 5 s each, blue over them, then green;
 * - `po-end`: the room.
 */
function playOnFolder(name) {
  const folder = join(scenarioRoot, `presentation-play-on-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (file, bytes) => writeFileSync(join(folder, file), bytes);
  const solid = (colour) =>
    png(STAGE.width, STAGE.height, () => [...colour, 255]);
  execFileSync(
    "ffmpeg",
    [
      "-loglevel",
      "error",
      "-y",
      "-f",
      "lavfi",
      "-i",
      `color=c=${hex(LOOP)}:s=${STAGE.width}x${STAGE.height}:r=25:d=8`,
      "-c:v",
      "libx264",
      "-pix_fmt",
      "yuv420p",
      "-movflags",
      "+faststart",
      join(folder, "media/loop.mp4"),
    ],
    { stdio: "pipe" },
  );
  write("media/loop.poster.png", solid(LOOP));
  for (const [i, c] of FRAMES.entries()) {
    write(`media/anim.f00${i}.png`, solid(c));
  }
  write("media/room.png", solid(WALL));
  write("media/red.png", sprite(100, 240, RED));
  write("media/blue.png", sprite(110, 210, BLUE));
  write("media/green.png", sprite(110, 210, GREEN));
  const loop = {
    type: "video",
    file: "media/loop.mp4",
    poster: "media/loop.poster.png",
    durationSeconds: 8,
    holdSeconds: 60,
  };
  const anim = {
    type: "animation",
    frames: FRAMES.map((_c, i) => `media/anim.f00${i}.png`),
    fps: 0.3,
    frameSeconds: [0.3, 5, 5],
    loopCount: 100,
  };
  const story = {
    schemaVersion: 1,
    storyId: `presentation-play-on-${name}`,
    title: "Playing on",
    ...STAGE,
    items: [
      { id: "po-vid-1", ...loop, layers: [RED_BOX] },
      { id: "po-vid-line", type: "text", text: "Red over the loop." },
      {
        id: "po-vid-2",
        ...loop,
        layers: [{ ...RED_BOX, file: "media/green.png" }],
        continues: true,
        text: "Green now.",
      },
      {
        id: "po-vid-3",
        ...loop,
        layers: [RED_BOX],
        continues: true,
        transition: { kind: "dissolve", seconds: 1.5 },
        text: "Red again, dissolving.",
      },
      { id: "po-anim-1", ...anim, layers: [BLUE_BOX] },
      { id: "po-anim-line", type: "text", text: "Blue over the frames." },
      {
        id: "po-anim-2",
        ...anim,
        layers: [GREEN_BOX],
        continues: true,
        text: "Green now.",
      },
      {
        id: "po-end",
        type: "image",
        file: "media/room.png",
        text: "The end.",
      },
    ],
  };
  const json = JSON.stringify(story, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

/**
 * Every animation frame from now on: the item on show, its layers, and
 * the stage's video (marked by the test or not, its time) or frame.
 */
const WATCH_PLAY_ON = () => {
  window.__playOn = [];
  const tick = () => {
    const wrap = document.getElementById("visual-layers");
    const video = document.getElementById("visual-video");
    window.__playOn.push({
      item: document.getElementById("stage")?.getAttribute("data-item"),
      layers: wrap
        ? [...wrap.querySelectorAll("img.visual-layer")].map((img) =>
            img.getAttribute("src"),
          )
        : [],
      marked: video?.dataset.playOn === "marked",
      t: video?.currentTime ?? null,
      frame:
        document.getElementById("visual-image")?.getAttribute("src") ?? null,
    });
    if (window.__playOn.length < 90) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
};

/**
 * A sprite's expression changing over a looping video after a line, the
 * new item with `continues`: reading on keeps the same `<video>` playing
 * in the new stack, its time going on, never back to its start; a wheel
 * step back and forward onto it starts it again on a fresh element; and
 * reading on through a dissolve takes out a still of the frame (a canvas)
 * under the old sprite while the same video plays on in the new stack. Over
 * an animation of a short first frame and long ones after, reading on
 * keeps the frame it was on under the new sprite, never its first.
 */
async function playOnAcrossSprites({ check, open }) {
  const folder = playOnFolder("run");
  const { page, cdp } = await open("play-on", {
    folder,
    closeHelp: true,
    hash: "#start=po-vid-1",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 6000, "po-vid-1");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "po-vid-line");
  await sleep(1500);
  const before = await page.evaluate(() => {
    const video = document.getElementById("visual-video");
    if (video === null) return null;
    video.dataset.playOn = "marked";
    return { t: video.currentTime, paused: video.paused };
  });
  await page.evaluate(WATCH_PLAY_ON);
  await pressSpace(cdp);
  const reached = await until(page, ON_ITEM, 4000, "po-vid-2");
  await sleep(600);
  const seen = await page.evaluate(() => window.__playOn);
  const on = seen.filter((s) => s.item === "po-vid-2");
  const later = await page.evaluate(READ_MEDIA_STACK);
  check(
    "reading on to the sprite's change keeps the same video playing in the new stack, its time going on from where it was, never back to its start",
    before !== null &&
      !before.paused &&
      before.t > 1 &&
      reached &&
      on.length > 0 &&
      on.every(
        (s) =>
          s.marked &&
          s.t >= before.t - 0.05 &&
          s.layers.join() === "media/green.png",
      ) &&
      later.videoInStack &&
      !later.video.paused &&
      later.video.t > on[0].t,
    { before, on: on.slice(0, 6), later: later.video },
  );
  const back = await wheelUntil(page, cdp, true, ON_ITEM, "po-vid-line", 3);
  const forward = await wheelUntil(page, cdp, false, ON_ITEM, "po-vid-2", 3);
  await until(
    page,
    () => document.getElementById("visual-video")?.dataset.playOn === undefined,
    4000,
  );
  await sleep(200);
  const again = await page.evaluate(() => {
    const video = document.getElementById("visual-video");
    return video === null
      ? null
      : { marked: video.dataset.playOn === "marked", t: video.currentTime };
  });
  check(
    "a wheel step back and forward onto it starts it again on a fresh element",
    back && forward && again !== null && !again.marked && again.t < 1,
    { back, forward, again },
  );

  await sleep(800);
  const fresh = await page.evaluate(() => {
    const video = document.getElementById("visual-video");
    if (video === null) return null;
    video.dataset.playOn = "marked";
    return { t: video.currentTime, paused: video.paused };
  });
  await pressSpace(cdp);
  const dissolving = await until(
    page,
    () =>
      document.getElementById("stage")?.getAttribute("data-item") ===
        "po-vid-3" && document.getElementById("visual-outgoing") !== null,
    4000,
  );
  const mid = await page.evaluate(() => {
    const out = document.getElementById("visual-outgoing");
    const wrap = document.getElementById("visual-layers");
    const video = document.getElementById("visual-video");
    return {
      outStill: out?.querySelector("canvas") !== null && out !== null,
      outVideo: out?.querySelector("video") ?? null,
      inStack: video !== null && wrap?.contains(video) === true,
      marked: video?.dataset.playOn === "marked",
      t: video?.currentTime ?? null,
      paused: video?.paused ?? null,
    };
  });
  // Early in the dissolve the room shows the loop's colour: the still
  // going out is the video's frame, not a blank (which would show black).
  const midColours = await sample(
    page,
    await shot(page, "play-on-dissolve"),
    1280,
    720,
    { wall: { at: [480, 60], colour: LOOP } },
  );
  await sleep(600);
  const after = await page.evaluate(
    () => document.getElementById("visual-video")?.currentTime ?? null,
  );
  check(
    "reading on through a dissolve takes out a still of the video's frame under the old sprite, the same video playing on in the new stack",
    fresh !== null &&
      !fresh.paused &&
      dissolving &&
      mid.outStill &&
      mid.outVideo === null &&
      mid.inStack &&
      mid.marked &&
      mid.t >= fresh.t - 0.05 &&
      !mid.paused &&
      after > mid.t &&
      near(midColours.wall, LOOP, 30),
    { fresh, dissolving, mid, after, wall: midColours.wall },
  );

  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "po-anim-1");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "po-anim-line");
  await sleep(800);
  const frameBefore = await page.evaluate(
    () => document.getElementById("visual-image")?.getAttribute("src") ?? null,
  );
  await page.evaluate(WATCH_PLAY_ON);
  await pressSpace(cdp);
  const animReached = await until(page, ON_ITEM, 4000, "po-anim-2");
  await sleep(600);
  const frames = (await page.evaluate(() => window.__playOn)).filter(
    (s) => s.item === "po-anim-2",
  );
  check(
    "reading on to the sprite's change over the animation keeps the frame it was on under the new sprite, never its first",
    frameBefore === "media/anim.f001.png" &&
      animReached &&
      frames.length > 0 &&
      frames.every(
        (s) =>
          s.frame === "media/anim.f001.png" &&
          s.layers.join() === "media/green.png",
      ),
    { frameBefore, frames: frames.slice(0, 6) },
  );
}

/**
 * The `b` capture of the layered video: its pixels show the sprites over
 * the video's frame (or its poster, the same colour). Over HTTP, as the
 * layered pictures' capture.
 */
async function videoLayersCapture({ check }) {
  const folder = mediaLayersFolder("capture");
  const game = await openGame(folder, { engine, log: null, http: true });
  try {
    const { page } = game;
    await until(
      page,
      () =>
        document.querySelectorAll("#visual-layers img.visual-layer").length ===
        2,
      6000,
    );
    await settle(page);
    await sleep(300);
    await game.press("b");
    let thumb = null;
    for (let n = 0; n < 30 && thumb === null; n += 1) {
      await sleep(150);
      thumb = await page.evaluate(READ_THUMB, "vid-loop");
    }
    if (thumb !== null) {
      mkdirSync(shots, { recursive: true });
      writeFileSync(
        join(shots, `${engine}-video-layers-capture.jpg`),
        Buffer.from(thumb.slice(thumb.indexOf(",") + 1), "base64"),
      );
    }
    const points = {
      wall: [480, 60],
      red: [100, 400],
      redCorner: [0, 240],
      blue: [760, 400],
      blueCorner: [640, 140],
    };
    const colours =
      thumb === null
        ? null
        : await page.evaluate(
            PICTURE_PIXELS,
            thumb,
            Object.values(points).map((p) =>
              p.map((v) => Math.max(0, Math.round(v / 2))),
            ),
          );
    check(
      "the b capture of a layered video paints the stack: the video's frame, both sprites, the video through their transparent corners",
      colours !== null &&
        colours.size.join() === "480,270" &&
        near(colours.at[0], LOOP, 30) &&
        near(colours.at[1], RED, 30) &&
        near(colours.at[2], LOOP, 30) &&
        near(colours.at[3], BLUE, 30) &&
        near(colours.at[4], LOOP, 30),
      { url: game.url, colours },
    );
  } finally {
    await game.close();
  }
}

// --- sprites over the reader's picture at a join (Phase 65 item 4b) -------

const HALL = [140, 120, 40];
// Hall's own sprite, apart from where the join's sprites stand.
const HALL_GREEN = { ...GREEN_BOX, x: 330 };

/**
 * A decision after the room whose routes leave different pictures: Room
 * the room (a line), Hall the hall with green over it, Film a looping
 * video. At the join, `j-eve` puts red over each route's own picture in
 * place of its sprites, `j-still` keeps it, `j-blue` dissolves to blue
 * over each picture's own sprites (`keepLayers`), red gone, and `j-end`
 * is the room again. One per part (`name`), as `layeredFolder`.
 */
function joinFolder(name) {
  const folder = join(scenarioRoot, `presentation-join-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (file, bytes) => writeFileSync(join(folder, file), bytes);
  const solid = (colour) =>
    png(STAGE.width, STAGE.height, () => [...colour, 255]);
  execFileSync(
    "ffmpeg",
    [
      "-loglevel",
      "error",
      "-y",
      "-f",
      "lavfi",
      "-i",
      `color=c=${hex(LOOP)}:s=${STAGE.width}x${STAGE.height}:r=25:d=8`,
      "-c:v",
      "libx264",
      "-pix_fmt",
      "yuv420p",
      "-movflags",
      "+faststart",
      join(folder, "media/loop.mp4"),
    ],
    { stdio: "pipe" },
  );
  write("media/loop.poster.png", solid(LOOP));
  write("media/room.png", solid(WALL));
  write("media/hall.png", solid(HALL));
  write("media/red.png", sprite(100, 240, RED));
  write("media/blue.png", sprite(110, 210, BLUE));
  write("media/green.png", sprite(110, 210, GREEN));
  const story = {
    schemaVersion: 1,
    storyId: `presentation-join-${name}`,
    title: "Sprites at a join",
    ...STAGE,
    items: [
      { id: "j-room", type: "image", file: "media/room.png", text: "Pick." },
      { id: "j-stay", type: "text", text: "Stay." },
      {
        id: "j-hall",
        type: "image",
        file: "media/hall.png",
        layers: [HALL_GREEN],
        text: "The hall.",
      },
      {
        id: "j-film",
        type: "video",
        file: "media/loop.mp4",
        poster: "media/loop.poster.png",
        durationSeconds: 8,
        holdSeconds: 60,
        text: "The film.",
      },
      {
        id: "j-eve",
        type: "text",
        text: "Red arrives.",
        layers: [RED_BOX],
      },
      { id: "j-still", type: "text", text: "Red stays." },
      {
        id: "j-blue",
        type: "text",
        text: "Blue instead.",
        layers: [BLUE_BOX],
        keepLayers: true,
        transition: { kind: "dissolve", seconds: 1.5 },
      },
      { id: "j-end", type: "image", file: "media/room.png", text: "The end." },
    ],
    branches: [
      {
        id: "j-way",
        after: "j-room",
        prompt: "Which way?",
        routes: [
          {
            id: "j-r-room",
            label: "Room",
            start: "j-stay",
            end: "j-stay",
            result: "continue",
          },
          {
            id: "j-r-hall",
            label: "Hall",
            start: "j-hall",
            end: "j-hall",
            result: "continue",
          },
          {
            id: "j-r-film",
            label: "Film",
            start: "j-film",
            end: "j-film",
            result: "continue",
          },
        ],
        continuingRoute: "j-r-film",
        continueAt: "j-eve",
      },
    ],
  };
  const json = JSON.stringify(story, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return folder;
}

// Stage points above the text band and clear of the route pill: the
// picture, red, and the picture through red's transparent corner.
const JOIN_SAMPLES = (colour) => ({
  wall: { at: [900, 80], colour },
  red: { at: [100, 260], colour: RED },
  redCorner: { at: [0, 240], colour },
});

// On the hall at `j-blue`: the hall where red stood, its green, blue.
const JOIN_BLUE = {
  wall: { at: [900, 80], colour: HALL },
  red: { at: [100, 260], colour: HALL },
  blue: { at: [760, 300], colour: BLUE },
  green: { at: [430, 300], colour: GREEN },
};

/** Open the join folder at the decision and take route `digit`. */
async function takeRoute(open, folder, session, digit, routeStart) {
  const opened = await open(session, {
    folder,
    closeHelp: true,
    manualChoices: true,
  });
  const { page, cdp } = opened;
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 6000, "j-room");
  for (let i = 0; i < 4 && !(await page.evaluate(CHOICE_OPEN)); i += 1) {
    await pressSpace(cdp);
    await until(page, CHOICE_OPEN, 800);
  }
  await pressKey(cdp, digit, `Digit${digit}`, 48 + Number(digit), digit);
  const took = await until(page, ON_ITEM, 4000, routeStart);
  return { ...opened, took };
}

/**
 * Each route's reader reaches the join's sprite over the picture their
 * own route left: red over the room, over the hall in place of its green,
 * over the film, which plays on under it; the line after keeps it.
 */
async function joinEachRoute({ check, open }) {
  const folder = joinFolder("routes");
  for (const [digit, route, start, picture, colour] of [
    ["1", "Room", "j-stay", "media/room.png", WALL],
    ["2", "Hall", "j-hall", "media/hall.png", HALL],
    ["3", "Film", "j-film", "media/loop.mp4", LOOP],
  ]) {
    const { page, cdp, took, close } = await takeRoute(
      open,
      folder,
      `join-${route.toLowerCase()}`,
      digit,
      start,
    );
    if (route === "Film") {
      await sleep(1200);
      await page.evaluate(() => {
        const video = document.getElementById("visual-video");
        if (video !== null) video.dataset.playOn = "marked";
      });
    }
    await pressSpace(cdp);
    const reached = await until(page, ON_ITEM, 4000, "j-eve");
    await until(
      page,
      () =>
        document.querySelectorAll("#visual-layers img.visual-layer").length ===
        1,
      4000,
    );
    await settle(page);
    const stack = await page.evaluate(READ_MEDIA_STACK);
    const drawn = route === "Film" ? stack.video?.src : (stack.image ?? null);
    const colours = await sample(
      page,
      await shot(page, `join-${route.toLowerCase()}`),
      1280,
      720,
      JOIN_SAMPLES(colour),
    );
    const marked = await page.evaluate(
      () => document.getElementById("visual-video")?.dataset.playOn ?? null,
    );
    check(
      `through ${route}, red at the join stands over the picture that route left (${picture}), in place of its own sprites`,
      took &&
        reached &&
        drawn === picture &&
        placed(stack, [RED_BOX], 1280, 720) &&
        near(colours.red, RED) &&
        near(colours.wall, colour, route === "Film" ? 30 : 14) &&
        near(colours.redCorner, colour, route === "Film" ? 30 : 14),
      { took, reached, drawn, layers: stack.layers, colours },
    );
    if (route === "Film") {
      check(
        "through Film the video plays on under red: the same element, its time going on",
        marked === "marked" && (await videoPlays(page)),
        await page.evaluate(READ_MEDIA_STACK),
      );
    }
    await pressSpace(cdp);
    await until(page, ON_ITEM, 4000, "j-still");
    await settle(page);
    const still = await page.evaluate(READ_MEDIA_STACK);
    check(
      `through ${route}, the line after keeps red over that picture`,
      (route === "Film" ? still.video?.src : still.image) === picture &&
        placed(still, [RED_BOX], 1280, 720),
      still,
    );
    await close();
  }
}

/**
 * Through Hall: `j-blue` dissolves the whole stage to the hall with its
 * own green and blue over it, red gone; a reload on `j-still` draws the
 * hall with red again; a wheel step back onto the hall shows its green.
 */
async function joinHallSteps({ check, open }) {
  const folder = joinFolder("hall");
  const { page, cdp, took } = await takeRoute(
    open,
    folder,
    "join-hall-steps",
    "2",
    "j-hall",
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "j-eve");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "j-still");
  await sleep(600); // the place is saved
  await page.reload();
  const back = await until(page, ON_ITEM, 6000, "j-still");
  await until(
    page,
    () =>
      document.querySelectorAll("#visual-layers img.visual-layer").length === 1,
    4000,
  );
  await settle(page);
  const reloaded = await page.evaluate(READ_MEDIA_STACK);
  check(
    "a reload on the line after the join draws the hall with red over it, as the reader's route left it",
    took &&
      back &&
      reloaded.image === "media/hall.png" &&
      placed(reloaded, [RED_BOX], 1280, 720),
    reloaded,
  );
  const helpOpen = await page.evaluate(
    () => document.getElementById("help")?.hidden === false,
  );
  if (helpOpen) await pressKey(cdp, "Escape", "Escape", 27, "");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "j-blue");
  const dissolving = await until(
    page,
    () => document.getElementById("visual-outgoing") !== null,
    1500,
  );
  const mid = await page.evaluate(READ_STACK);
  await sleep(1800);
  const done = await page.evaluate(READ_MEDIA_STACK);
  const colours = await sample(
    page,
    await shot(page, "join-hall-blue"),
    1280,
    720,
    JOIN_BLUE,
  );
  check(
    "reading on to blue dissolves the stage: the hall and red going out beneath, the hall with its green and blue coming in",
    dissolving &&
      mid.out?.beneath === true &&
      mid.out.srcs.join() === "media/hall.png,media/red.png" &&
      mid.parts.map((p) => p.src).join() ===
        "media/hall.png,media/green.png,media/blue.png",
    mid,
  );
  check(
    "after the dissolve the hall shows its own green and blue over it, red gone (keepLayers)",
    done.image === "media/hall.png" &&
      placed(done, [HALL_GREEN, BLUE_BOX], 1280, 720) &&
      Object.entries(JOIN_BLUE).every(([n, { colour }]) =>
        near(colours[n], colour),
      ),
    { layers: done.layers, colours },
  );
  const stepBack = await wheelUntil(page, cdp, true, ON_ITEM, "j-hall", 4);
  await settle(page);
  const hall = await page.evaluate(READ_MEDIA_STACK);
  check(
    "wheel steps back onto the hall show it with its own green, the join's sprites gone",
    stepBack &&
      hall.image === "media/hall.png" &&
      placed(hall, [HALL_GREEN], 1280, 720),
    hall,
  );
}

// --- text boxes (Phase 64 item 10) ---------------------------------------

// A phone over the room: its body dark, its screen pale, both opaque; the
// chat's box is the screen's area inset a little. Each bubble a 48 x 48
// rounded rectangle of one colour, its 16-pixel corners transparent
// outside their arcs, drawn nine-slice with 16-pixel borders: a bubble
// wider or taller than the picture keeps its corners 16 stage pixels
// round, which a picture stretched whole would not.
const PHONE_BODY = [30, 30, 36];
const SCREEN = [242, 242, 247];
const BUBBLE_GREY = [229, 229, 234];
const BUBBLE_BLUE = [10, 132, 255];
const PHONE_LAYER = {
  file: "media/phone.png",
  x: 600,
  y: 10,
  width: 300,
  height: 520,
};
const PHONE_INSET = { left: 16, top: 50, right: 16, bottom: 50 };
const CHAT_BOX = {
  x: 622,
  y: 66,
  width: 256,
  height: 300,
  size: 16,
  color: "#111111",
  nameColor: "#6e6e73",
  history: true,
  gap: 8,
  bubbles: {
    in: {
      file: "media/bubble-in.png",
      border: { left: 16, top: 16, right: 16, bottom: 16 },
      padding: { left: 14, top: 8, right: 14, bottom: 8 },
    },
    out: {
      file: "media/bubble-out.png",
      border: { left: 16, top: 16, right: 16, bottom: 16 },
      padding: { left: 14, top: 8, right: 14, bottom: 8 },
      color: "#ffffff",
    },
  },
};
const RADIUS = 16;

/** A 48 x 48 bubble picture of `colour` with RADIUS-round corners. */
const bubblePicture = (colour) =>
  png(48, 48, (x, y) => {
    const cx = x < RADIUS ? RADIUS : x >= 48 - RADIUS ? 47 - RADIUS : x;
    const cy = y < RADIUS ? RADIUS : y >= 48 - RADIUS ? 47 - RADIUS : y;
    const inside = (x - cx) ** 2 + (y - cy) ** 2 <= RADIUS ** 2;
    return inside ? [...colour, 255] : [0, 0, 0, 0];
  });

const CHAT_LINES = [
  ["chat-1", "Ana", "in", "Are you still at the station?"],
  ["chat-2", "Ben", "out", "Yes, the train is late again."],
  ["chat-3", "Ana", "in", "Wait for me there, I will be ten minutes."],
  ["chat-4", "Ben", "out", "Fine. Bring an umbrella, it is pouring."],
  ["chat-5", "Ana", "in", "{i}Ten{/i} minutes, I promise."],
];
const CHAT_GERMAN = {
  "chat-1": "Bist du noch am Bahnhof?",
  "chat-2": "Ja, der Zug hat wieder Verspätung.",
  "chat-3": "Warte dort, ich bin in zehn Minuten da.",
  "chat-4": "Gut. Bring einen Schirm mit, es schüttet.",
};

/**
 * The chat folder: the room with the phone as a layer and a band line,
 * five chat lines in the phone's box (bubbles both sides), a line
 * starting a new run, then the room again; a German language file
 * translating four of the chat lines and the names. One per part
 * (`name`), as `layeredFolder`.
 */
function chatFolder(name) {
  const folder = join(scenarioRoot, `presentation-chat-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  mkdirSync(join(folder, "lang"), { recursive: true });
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
  write(
    "media/phone.png",
    png(PHONE_LAYER.width, PHONE_LAYER.height, (x, y) =>
      x >= PHONE_INSET.left &&
      x < PHONE_LAYER.width - PHONE_INSET.right &&
      y >= PHONE_INSET.top &&
      y < PHONE_LAYER.height - PHONE_INSET.bottom
        ? [...SCREEN, 255]
        : [...PHONE_BODY, 255],
    ),
  );
  write("media/bubble-in.png", bubblePicture(BUBBLE_GREY));
  write("media/bubble-out.png", bubblePicture(BUBBLE_BLUE));
  const chat = {
    schemaVersion: 1,
    storyId: "presentation-chat",
    title: "Text boxes",
    ...STAGE,
    languages: ["de"],
    boxes: { phone: CHAT_BOX },
    items: [
      {
        id: "chat-0",
        type: "image",
        file: "media/room.png",
        layers: [PHONE_LAYER],
        text: "The phone buzzes.",
      },
      ...CHAT_LINES.map(([id, speaker, side, text]) => ({
        id,
        type: "text",
        speaker,
        text,
        box: "phone",
        ...(side === "out" ? { side } : {}),
      })),
      {
        id: "chat-6",
        type: "text",
        speaker: "Ben",
        text: "Home safe?",
        box: "phone",
        side: "out",
        boxClear: true,
      },
      {
        id: "chat-end",
        type: "image",
        file: "media/room.png",
        text: "The phone goes dark.",
      },
    ],
  };
  const json = JSON.stringify(chat, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  const german = JSON.stringify(
    {
      language: "de",
      name: "Deutsch",
      speakers: { Ana: "Anna" },
      items: Object.fromEntries(
        Object.entries(CHAT_GERMAN).map(([id, text]) => [id, { text }]),
      ),
    },
    null,
    2,
  );
  writeFileSync(join(folder, "lang", "de.json"), german);
  writeFileSync(
    join(folder, "lang", "de.js"),
    `window.KINETIC_LANGUAGES["de"] = ${german};\n`,
  );
  return folder;
}

/** The text box as drawn: its area, each line's name, bubble and text boxes. */
const READ_CHAT = () => {
  const rect = (el) => {
    if (el === null || el === undefined) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, width: r.width, height: r.height };
  };
  const textRect = (el) => {
    const range = document.createRange();
    range.selectNodeContents(el);
    const rs = [...range.getClientRects()].filter((r) => r.width > 0);
    if (rs.length === 0) return null;
    const x = Math.min(...rs.map((r) => r.left));
    const y = Math.min(...rs.map((r) => r.top));
    return {
      x,
      y,
      width: Math.max(...rs.map((r) => r.right)) - x,
      height: Math.max(...rs.map((r) => r.bottom)) - y,
    };
  };
  const boxes = document.getElementById("boxes");
  const area = document.getElementById("text-box");
  const band = document.getElementById("overlay");
  return {
    item: document.getElementById("stage")?.getAttribute("data-item") ?? null,
    vw: innerWidth,
    vh: innerHeight,
    shown: boxes !== null && !boxes.hidden,
    bandHidden: band?.hidden ?? null,
    bandText: band?.textContent ?? "",
    area: rect(area),
    lines: [...(area?.querySelectorAll(".box-line") ?? [])].map((line) => {
      const text = line.querySelector(".box-text");
      const cs = getComputedStyle(text);
      return {
        side: line.getAttribute("data-side"),
        newest: line.hasAttribute("data-newest"),
        name: line.querySelector(".box-speaker")?.textContent ?? null,
        text: text.textContent,
        lang: text.lang,
        italic: [...text.querySelectorAll("i")].map((el) => el.textContent),
        color: cs.color,
        fontSize: Number.parseFloat(cs.fontSize),
        line: rect(line),
        bubble: rect(line.querySelector(".box-bubble")),
        words: textRect(text),
      };
    }),
  };
};

/** The viewport rectangle of stage rectangle `box` at window `vw` x `vh`. */
const onScreenBox = (box, vw, vh) =>
  layerRect(box, STAGE.width, STAGE.height, vw, vh);

const inside = (inner, outer, slack = 1) =>
  inner !== null &&
  outer !== null &&
  inner.x >= outer.x - slack &&
  inner.y >= outer.y - slack &&
  inner.x + inner.width <= outer.x + outer.width + slack &&
  inner.y + inner.height <= outer.y + outer.height + slack;

/**
 * Viewport points at stage offsets from a bubble's corners, to read its
 * nine-slice from the pixels: just inside each corner (transparent, the
 * screen shows) and 24 stage pixels along the top and bottom edges from
 * each corner (past the 16-pixel corner: the bubble's colour), and its
 * middle.
 */
function bubblePoints(bubble, scale) {
  const d = 2 * scale;
  const along = 24 * scale;
  const { x, y, width: w, height: h } = bubble;
  return {
    cornerTopLeft: [x + d, y + d],
    cornerTopRight: [x + w - d, y + d],
    cornerBottomLeft: [x + d, y + h - d],
    cornerBottomRight: [x + w - d, y + h - d],
    edgeTopLeft: [x + along, y + d],
    edgeTopRight: [x + w - along, y + d],
    edgeBottomLeft: [x + along, y + h - d],
    edgeBottomRight: [x + w - along, y + h - d],
  };
}

/** The checks one drawn chat run must pass: geometry, sides, bubbles, newest last. */
async function checkRun(page, check, chat, b64, ids, label) {
  const want = CHAT_LINES.filter(([id]) => ids.includes(id));
  const area = onScreenBox(CHAT_BOX, chat.vw, chat.vh);
  const scale = area.width / CHAT_BOX.width;
  check(
    `${label}: the band is hidden and the box drawn where the stage puts it (layerRect, within 1 px), its text scaled with the stage`,
    chat.shown &&
      chat.bandHidden === true &&
      chat.area !== null &&
      ["x", "y", "width", "height"].every(
        (k) => Math.abs(chat.area[k] - area[k]) <= 1,
      ) &&
      chat.lines.every((l) => Math.abs(l.fontSize - 16 * scale) < 0.6),
    { area: chat.area, want: area, sizes: chat.lines.map((l) => l.fontSize) },
  );
  const clipped = chat.lines.length > 0 && chat.lines[0].line.y < area.y - 1;
  const last = chat.lines[chat.lines.length - 1];
  check(
    `${label}: the run's lines in order, the newest at the bottom of the box${clipped ? ", the oldest clipped off its top" : ""}`,
    chat.lines.length === want.length &&
      chat.lines.every(
        (l, i) =>
          l.newest === (i === chat.lines.length - 1) && l.side === want[i][2],
      ) &&
      chat.lines.every(
        (l, i) => i === 0 || l.line.y > chat.lines[i - 1].line.y,
      ) &&
      last !== undefined &&
      Math.abs(last.line.y + last.line.height - (area.y + area.height)) <= 1,
    chat.lines.map((l) => [l.side, l.newest, l.text, l.line]),
  );
  check(
    `${label}: in bubbles hug the box's left edge and out bubbles its right; each line's words sit inside its bubble, white on blue out, dark on grey in`,
    chat.lines.every((l) => {
      const b = l.bubble;
      if (b === null) return false;
      const edge =
        l.side === "out"
          ? Math.abs(b.x + b.width - (area.x + area.width)) <= 1
          : Math.abs(b.x - area.x) <= 1;
      const colour =
        l.side === "out"
          ? l.color === "rgb(255, 255, 255)"
          : l.color === "rgb(17, 17, 17)";
      return edge && colour && inside(l.words, b);
    }),
    chat.lines.map((l) => [l.side, l.color, l.bubble, l.words]),
  );
  // Nine-slice, from the screenshot: a fully shown bubble's corners are
  // transparent just inside (the pale screen shows) and its edges past
  // the corners are its colour.
  const whole = chat.lines.filter(
    (l) => l.bubble !== null && l.bubble.y >= area.y + 1,
  );
  const names = Object.keys(bubblePoints(whole[0]?.bubble ?? last.bubble, 1));
  const colours = await Promise.all(
    whole.map((l) =>
      page.evaluate(PIXELS, b64, Object.values(bubblePoints(l.bubble, scale))),
    ),
  );
  const read = whole.map((l, i) => ({
    side: l.side,
    size: [Math.round(l.bubble.width), Math.round(l.bubble.height)],
    ...Object.fromEntries(names.map((n, k) => [n, colours[i][k]])),
  }));
  check(
    `${label}: each bubble is drawn nine-slice: its corners stay ${RADIUS} stage pixels round (transparent just inside each corner), its edges and middle stretched (its colour 24 stage pixels along each edge)`,
    whole.length > 0 &&
      read.every((r) => {
        const fill = r.side === "out" ? BUBBLE_BLUE : BUBBLE_GREY;
        return (
          names
            .filter((n) => n.startsWith("corner"))
            .every((n) => near(r[n], SCREEN, 20)) &&
          names
            .filter((n) => n.startsWith("edge"))
            .every((n) => near(r[n], fill, 20))
        );
      }),
    read,
  );
}

/** Reading the chat on: the run grows in the box over the phone; a new run; the wheel back through it. */
async function chatRun({ check, open }) {
  const folder = chatFolder("run");
  const { page, cdp } = await open("chat", { folder, closeHelp: true });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "chat-0");
  await until(
    page,
    () => document.querySelectorAll("#visual-layers img").length === 2,
  );
  const band = await page.evaluate(READ_CHAT);
  check(
    "a band line over the layered phone shows in the band, the box hidden",
    band.item === "chat-0" &&
      !band.shown &&
      band.bandHidden === false &&
      band.bandText === "The phone buzzes.",
    band,
  );
  for (const [id] of CHAT_LINES) {
    await pressSpace(cdp);
    await until(page, ON_ITEM, 4000, id);
  }
  await settle(page);
  await sleep(300);
  const chat = await page.evaluate(READ_CHAT);
  const b64 = await shot(page, "chat-run");
  await checkRun(
    page,
    check,
    chat,
    b64,
    CHAT_LINES.map(([id]) => id),
    "at chat-5",
  );
  const five = chat.lines[4];
  check(
    "at chat-5 the names show over the in bubbles, the text tags read (Ten in italic), nothing written as a brace",
    chat.lines.map((l) => l.name).join() === "Ana,Ben,Ana,Ben,Ana" &&
      five?.italic.join() === "Ten" &&
      five.text === "Ten minutes, I promise." &&
      chat.lines.every((l) => noBrace(l.text)),
    chat.lines.map((l) => [l.name, l.text, l.italic]),
  );
  check(
    "at chat-5 the run is too tall for the box: the oldest line is clipped off its top, the newest whole at its bottom",
    chat.lines[0].line.y < chat.area.y - 1 &&
      inside(chat.lines[4].line, chat.area),
    { area: chat.area, lines: chat.lines.map((l) => l.line) },
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "chat-6");
  await settle(page);
  const fresh = await page.evaluate(READ_CHAT);
  await shot(page, "chat-new-run");
  check(
    "chat-6 starts a new run (boxClear): its line alone in the box, an out bubble at the bottom right",
    fresh.lines.length === 1 &&
      fresh.lines[0].text === "Home safe?" &&
      fresh.lines[0].side === "out" &&
      fresh.lines[0].newest,
    fresh.lines,
  );
  const back = await wheelUntil(page, cdp, true, ON_ITEM, "chat-5", 3);
  await settle(page);
  const again = await page.evaluate(READ_CHAT);
  check(
    "a wheel step back onto chat-5 shows its whole run again, chat-5 newest",
    back &&
      again.lines.map((l) => l.text).join("|") ===
        chat.lines.map((l) => l.text).join("|") &&
      again.lines[4]?.newest,
    again.lines.map((l) => l.text),
  );
  const back3 = await wheelUntil(page, cdp, true, ON_ITEM, "chat-3", 4);
  await settle(page);
  await sleep(200);
  const three = await page.evaluate(READ_CHAT);
  const b64b = await shot(page, "chat-wheel-back");
  check(
    "two more wheel steps back onto chat-3: the run as it was there, chat-1 to chat-3",
    back3 &&
      three.lines.map((l) => l.text).join("|") ===
        CHAT_LINES.slice(0, 3)
          .map((l) => l[3])
          .join("|"),
    three.lines.map((l) => l.text),
  );
  await checkRun(
    page,
    check,
    three,
    b64b,
    ["chat-1", "chat-2", "chat-3"],
    "back at chat-3",
  );
  const backBand = await wheelUntil(page, cdp, true, ON_ITEM, "chat-0", 5);
  const room = await page.evaluate(READ_CHAT);
  check(
    "back on chat-0 the box hides and the band shows its line again",
    backBand && !room.shown && room.bandText === "The phone buzzes.",
    room,
  );
}

/** A reload mid-run draws the run the reading left. */
async function chatReload({ check, open }) {
  const folder = chatFolder("reload");
  const { page, cdp } = await open("chat-reload", { folder, closeHelp: true });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "chat-0");
  for (const id of ["chat-1", "chat-2", "chat-3"]) {
    await pressSpace(cdp);
    await until(page, ON_ITEM, 4000, id);
  }
  await sleep(600); // the place is saved
  await page.reload();
  const back = await until(page, ON_ITEM, 6000, "chat-3");
  await until(
    page,
    () => document.querySelectorAll("#text-box .box-line").length === 3,
  );
  await settle(page);
  await sleep(200);
  const chat = await page.evaluate(READ_CHAT);
  const b64 = await shot(page, "chat-reloaded");
  check(
    "a reload on chat-3 draws the run chat-1 to chat-3 again",
    back &&
      chat.lines.map((l) => l.text).join("|") ===
        CHAT_LINES.slice(0, 3)
          .map((l) => l[3])
          .join("|"),
    chat.lines.map((l) => l.text),
  );
  await checkRun(
    page,
    check,
    chat,
    b64,
    ["chat-1", "chat-2", "chat-3"],
    "after the reload",
  );
}

/** In German the run's lines and names are the language file's, an untranslated line the base's. */
async function chatTranslated({ check, open }) {
  const folder = chatFolder("de");
  const { page } = await open("chat-de", {
    folder,
    closeHelp: true,
    languages: ["de"],
    hash: "#start=chat-5",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 6000, "chat-5");
  await until(
    page,
    () => document.querySelectorAll("#text-box .box-line").length === 5,
  );
  await settle(page);
  await sleep(200);
  const chat = await page.evaluate(READ_CHAT);
  const b64 = await shot(page, "chat-german");
  check(
    "entering chat-5 in German: the run's four translated lines in German (lang de), the fifth untranslated in English (lang en), Ana named Anna",
    chat.lines.length === 5 &&
      chat.lines
        .slice(0, 4)
        .every(
          (l, i) => l.text === CHAT_GERMAN[CHAT_LINES[i][0]] && l.lang === "de",
        ) &&
      chat.lines[4].text === "Ten minutes, I promise." &&
      chat.lines[4].lang === "en" &&
      chat.lines.map((l) => l.name).join() === "Anna,Ben,Anna,Ben,Anna",
    chat.lines.map((l) => [l.name, l.text, l.lang]),
  );
  await checkRun(
    page,
    check,
    chat,
    b64,
    CHAT_LINES.map(([id]) => id),
    "in German",
  );
}

// --- an NVL page an ADV line interrupts (Phase 64 item 11b) --------------

// A light room, so the page's shade shows plainly in the pixels.
const PAGE_ROOM = [200, 180, 140];
const PAGE_SHADE = 0.6;
const PAGE_BOX = {
  x: 0,
  y: 0,
  width: STAGE.width,
  height: STAGE.height,
  padding: { left: 180, top: 27, right: 180, bottom: 27 },
  valign: "top",
  names: true,
  history: true,
  throughBand: true,
  shade: PAGE_SHADE,
  shadeArea: "stage",
};
const PAGE_TEXT = { x: 180, y: 27, width: 600, height: 486 };
const PAGE_LINES = [
  ["page-1", null, "nvl", "It began at dusk, with the rain."],
  ["page-2", "Nora", "nvl", "Nobody in the house said a word."],
  ["page-adv", "Max", null, "Did you hear that?"],
  ["page-3", "Nora", "nvl", "We listened, and heard nothing more."],
];
// Stage points outside the text area: the top corners and the side
// margins (the band covers the bottom while an ADV line shows).
const PAGE_POINTS = {
  topLeft: [12, 12],
  topRight: [948, 12],
  leftMargin: [90, 300],
  rightMargin: [870, 300],
};

/** The NVL folder: the room with a band line, a page, an ADV line, the page again, the room. */
function pageFolder() {
  const folder = join(scenarioRoot, "presentation-page");
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  writeFileSync(
    join(folder, "media/room.png"),
    png(STAGE.width, STAGE.height, () => [...PAGE_ROOM, 255]),
  );
  const story = {
    schemaVersion: 1,
    storyId: "presentation-page",
    title: "An NVL page",
    ...STAGE,
    boxes: { nvl: PAGE_BOX },
    items: [
      {
        id: "page-0",
        type: "image",
        file: "media/room.png",
        text: "Night fell over the town.",
      },
      ...PAGE_LINES.map(([id, speaker, box, text], k) => ({
        id,
        type: "text",
        text,
        ...(speaker === null ? {} : { speaker }),
        ...(box === null ? {} : { box }),
        ...(k === 0 ? { boxClear: true } : {}),
      })),
      {
        id: "page-end",
        type: "image",
        file: "media/room.png",
        text: "Morning came.",
      },
    ],
  };
  const json = JSON.stringify(story, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};
`,
  );
  return folder;
}

/** The page's shade as drawn: its rectangle, colour and what it covers. */
const READ_SHADE = () => {
  const shade = document.querySelector("#boxes .box-shade");
  if (shade === null) return null;
  const r = shade.getBoundingClientRect();
  return {
    rect: { x: r.x, y: r.y, width: r.width, height: r.height },
    covers: shade.getAttribute("data-area"),
    background: getComputedStyle(shade).backgroundColor,
  };
};

const dimmed = (colour, shade) =>
  colour.map((c) => Math.round(c * (1 - shade)));
const sameRect = (a, b, slack = 1) =>
  a !== null &&
  ["x", "y", "width", "height"].every((k) => Math.abs(a[k] - b[k]) <= slack);

/** The page's pixels outside its text, at PAGE_POINTS. */
async function pagePixels(page, b64, vw, vh) {
  const names = Object.keys(PAGE_POINTS);
  const colours = await page.evaluate(
    PIXELS,
    b64,
    names.map((n) => onScreen(PAGE_POINTS[n], vw, vh)),
  );
  return Object.fromEntries(names.map((n, i) => [n, colours[i]]));
}

/** An NVL page: the whole stage shaded, the text inset; an ADV line hides it; the page comes back with its earlier lines. */
async function nvlPage({ check, open }) {
  const folder = pageFolder();
  const { page, cdp } = await open("nvl-page", { folder, closeHelp: true });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "page-0");
  for (const id of ["page-1", "page-2"]) {
    await pressSpace(cdp);
    await until(page, ON_ITEM, 4000, id);
  }
  await settle(page);
  await sleep(300);
  const two = await page.evaluate(READ_CHAT);
  const shade = await page.evaluate(READ_SHADE);
  const b64 = await shot(page, "nvl-page");
  const stageRect = onScreenBox(
    { x: 0, y: 0, width: STAGE.width, height: STAGE.height },
    two.vw,
    two.vh,
  );
  const textRect = onScreenBox(PAGE_TEXT, two.vw, two.vh);
  check(
    "at page-2 the page shows its two lines, top first, the band hidden",
    two.shown &&
      two.bandHidden === true &&
      two.lines.map((l) => l.text).join("|") ===
        PAGE_LINES.slice(0, 2)
          .map((l) => l[3])
          .join("|") &&
      two.lines[1]?.newest === true &&
      two.lines[1]?.name === "Nora",
    two.lines.map((l) => [l.name, l.text, l.newest]),
  );
  check(
    "the shade covers the whole stage (shadeArea stage), black at the box's shade",
    shade !== null &&
      shade.covers === "stage" &&
      sameRect(shade.rect, stageRect) &&
      shade.background === `rgba(0, 0, 0, ${PAGE_SHADE})`,
    { shade, want: stageRect },
  );
  check(
    "the lines sit in the stage less the padding: the area where layerRect puts the inset box, each line's words inside it, the first at its top-left",
    sameRect(two.area, textRect) &&
      two.lines.every((l) => inside(l.words, textRect)) &&
      Math.abs((two.lines[0]?.words?.x ?? 0) - textRect.x) <= 2 &&
      (two.lines[0]?.line.y ?? 0) - textRect.y <= 2,
    { area: two.area, want: textRect, words: two.lines.map((l) => l.words) },
  );
  const dark = await pagePixels(page, b64, two.vw, two.vh);
  const darkRoom = dimmed(PAGE_ROOM, PAGE_SHADE);
  check(
    `the screenshot shows the whole room dimmed, to the stage's top corners and the side margins (${darkRoom} for ${PAGE_ROOM})`,
    Object.values(dark).every((c) => near(c, darkRoom, 10)),
    dark,
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "page-adv");
  await settle(page);
  await sleep(300);
  const adv = await page.evaluate(READ_CHAT);
  const advB64 = await shot(page, "nvl-adv");
  const light = await pagePixels(page, advB64, adv.vw, adv.vh);
  check(
    "the ADV line shows in the band, the page hidden and the room undimmed",
    !adv.shown &&
      adv.bandHidden === false &&
      adv.bandText.includes("Did you hear that?") &&
      (await page.evaluate(READ_SHADE)) === null &&
      Object.values(light).every((c) => near(c, PAGE_ROOM, 10)),
    { adv, light },
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "page-3");
  await settle(page);
  await sleep(300);
  const back = await page.evaluate(READ_CHAT);
  await shot(page, "nvl-page-back");
  check(
    "page-3 shows the page again with its earlier lines (throughBand): page-1, page-2 and page-3 newest, the ADV line not among them",
    back.shown &&
      back.bandHidden === true &&
      back.lines.map((l) => l.text).join("|") ===
        [PAGE_LINES[0], PAGE_LINES[1], PAGE_LINES[3]]
          .map((l) => l[3])
          .join("|") &&
      back.lines[2]?.newest === true &&
      (await page.evaluate(READ_SHADE))?.covers === "stage",
    back.lines.map((l) => [l.name, l.text, l.newest]),
  );
  const wheelAdv = await wheelUntil(page, cdp, true, ON_ITEM, "page-adv", 3);
  await settle(page);
  const again = await page.evaluate(READ_CHAT);
  check(
    "a wheel step back onto the ADV line hides the page and shows the line in the band",
    wheelAdv && !again.shown && again.bandText.includes("Did you hear that?"),
    again,
  );
  const wheelTwo = await wheelUntil(page, cdp, true, ON_ITEM, "page-2", 3);
  await settle(page);
  const before = await page.evaluate(READ_CHAT);
  check(
    "another wheel step back onto page-2 shows the page as it was there, page-1 and page-2",
    wheelTwo &&
      before.shown &&
      before.lines.map((l) => l.text).join("|") ===
        two.lines.map((l) => l.text).join("|"),
    before.lines.map((l) => l.text),
  );
}

// --- motion (Phase 65 item 6) --------------------------------------------

// A checkered room, so a zoom or a pan shows in a screenshot.
const CHECK_A = [70, 90, 140];
const CHECK_B = [200, 170, 110];
const WHITE = [255, 255, 255];
const PUSH_SECONDS = 6;
const PUSH = {
  tracks: {
    zoom: {
      from: 1,
      steps: [{ to: 1.3, seconds: PUSH_SECONDS, ease: "linear" }],
    },
  },
};
const BURNS = {
  tracks: {
    zoom: {
      from: 1.2,
      steps: [
        { to: 1.3, seconds: 1.5, ease: "ease" },
        { to: 1.2, seconds: 1.5, ease: "ease" },
      ],
      repeat: true,
    },
    xalign: {
      from: 0,
      steps: [
        { to: 1, seconds: 2, ease: "ease" },
        { to: 0, seconds: 2, ease: "ease" },
      ],
      repeat: true,
    },
  },
};
const FADE_IN = {
  tracks: { alpha: { from: 0, steps: [{ to: 1, seconds: 1.5 }] } },
};
const FLASH = {
  tracks: {
    alpha: {
      from: 0,
      steps: [
        { to: 1, seconds: 0.2 },
        { to: 0, seconds: 0.2 },
      ],
      repeat: 4,
    },
  },
};
const LEAVE = {
  leave: {
    tracks: { alpha: { from: 1, steps: [{ to: 0, seconds: 1.5 }] } },
  },
};
const SLIDE_SECONDS = 6;
const SLIDE = {
  tracks: {
    xoffset: {
      from: 0,
      steps: [{ to: 240, seconds: SLIDE_SECONDS, ease: "linear" }],
    },
  },
};

/**
 * A folder of moving pictures over the checkered room (`name`: one per
 * part, as parts run side by side): a push-in over three lines, a Ken
 * Burns loop, a fade-in, a white flash layer, a sprite that fades out as
 * it goes, a plain room after it, and a push-in with a sliding sprite
 * going on across an attribute change (`motionContinues`, Phase 65 item
 * 7b): another room and the sprite's other picture.
 */
function motionFolder(name) {
  const folder = join(scenarioRoot, `presentation-motion-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (file, bytes) => writeFileSync(join(folder, file), bytes);
  write(
    "media/checks.png",
    png(STAGE.width, STAGE.height, (x, y) => [
      ...((Math.floor(x / 80) + Math.floor(y / 80)) % 2 === 0
        ? CHECK_A
        : CHECK_B),
      255,
    ]),
  );
  write(
    "media/white.png",
    png(STAGE.width, STAGE.height, () => [...WHITE, 255]),
  );
  write(
    "media/checks-night.png",
    png(STAGE.width, STAGE.height, (x, y) => [
      ...((Math.floor(x / 80) + Math.floor(y / 80)) % 2 === 0
        ? CHECK_B
        : BLACK),
      255,
    ]),
  );
  write("media/red.png", sprite(100, 240, RED));
  write("media/blue.png", sprite(100, 240, BLUE));
  const items = [
    {
      id: "push-a",
      type: "image",
      file: "media/checks.png",
      motion: PUSH,
      text: "Line one.",
    },
    { id: "push-b", type: "text", text: "Line two." },
    {
      // The same picture and motion, now with a sprite: one clock.
      id: "push-c",
      type: "image",
      file: "media/checks.png",
      motion: PUSH,
      layers: [RED_BOX],
      text: "Line three.",
    },
    {
      id: "burns",
      type: "image",
      file: "media/checks.png",
      motion: BURNS,
      text: "A slow pan.",
    },
    {
      id: "fade-in",
      type: "image",
      file: "media/checks.png",
      motion: FADE_IN,
      text: "It fades in.",
    },
    {
      id: "flash",
      type: "image",
      file: "media/checks.png",
      layers: [
        {
          file: "media/white.png",
          x: 0,
          y: 0,
          ...STAGE,
          motion: FLASH,
        },
      ],
      text: "A flash.",
    },
    {
      id: "leave-a",
      type: "image",
      file: "media/checks.png",
      layers: [{ ...RED_BOX, motion: LEAVE }],
      text: "She is here.",
    },
    {
      id: "leave-b",
      type: "image",
      file: "media/checks.png",
      text: "She has gone.",
    },
    {
      id: "carry-a",
      type: "image",
      file: "media/checks.png",
      motion: PUSH,
      layers: [{ ...BLUE_BOX, file: "media/red.png", motion: SLIDE }],
      text: "Day.",
    },
    {
      // `show bg night` and `show eve sad` under the running transforms:
      // other pictures, in another box, the clocks going on.
      id: "carry-b",
      type: "image",
      file: "media/checks-night.png",
      motion: PUSH,
      motionContinues: true,
      layers: [
        {
          ...BLUE_BOX,
          x: BLUE_BOX.x + 10,
          motion: SLIDE,
          motionContinues: true,
        },
      ],
      text: "Night.",
    },
  ];
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `presentation-motion-${name}`,
      title: "Motion",
      ...STAGE,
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
 * The moving parts as drawn now: the stage's picture and each layer, its
 * computed transform's scale and x move (px) and its opacity, read from
 * getComputedStyle (the compositor's running values, on both engines),
 * and how many animations it runs; the item on screen; and a stack
 * leaving over the stage.
 */
const READ_MOTION = () => {
  const read = (el) => {
    if (el === null || el === undefined) return null;
    const style = getComputedStyle(el);
    const m = new DOMMatrixReadOnly(
      style.transform === "none" ? undefined : style.transform,
    );
    return {
      src: el.getAttribute("src"),
      width: el.offsetWidth,
      scale: Math.hypot(m.a, m.b),
      x: m.e,
      opacity: Number(style.opacity),
      animations: el.getAnimations().length,
    };
  };
  const leaving = document.querySelector(".visual-leaving");
  return {
    t: performance.now(),
    item: document.getElementById("stage")?.getAttribute("data-item") ?? null,
    line: document.getElementById("overlay-text")?.textContent ?? null,
    picture: read(document.getElementById("visual-image")),
    layers: [
      ...document.querySelectorAll("#visual-layers img.visual-layer"),
    ].map(read),
    leaving:
      leaving === null
        ? null
        : [...leaving.querySelectorAll("img")]
            .filter((img) => img.style.visibility !== "hidden")
            .map(read),
    leavingOnTop:
      leaving !== null && leaving.parentElement?.lastElementChild === leaving,
  };
};

/** READ_MOTION every `gapMs` for `ms`. */
async function sampleMotion(page, ms, gapMs = 100) {
  const samples = [];
  const end = Date.now() + ms;
  while (Date.now() < end) {
    samples.push(await page.evaluate(READ_MOTION));
    await sleep(gapMs);
  }
  return samples;
}

const round3 = (n) =>
  n === null || n === undefined ? n : Math.round(n * 1000) / 1000;

/** A push-in over three lines: the zoom grows across them, never reset. */
async function motionPushIn({ check, open }) {
  const folder = motionFolder("push");
  const { page, cdp } = await open("motion-push", {
    folder,
    closeHelp: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "push-a");
  const samples = [await page.evaluate(READ_MOTION)];
  samples.push(...(await sampleMotion(page, 1200)));
  const one = samples[samples.length - 1];
  await shot(page, "motion-push-line1");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "push-b");
  samples.push(...(await sampleMotion(page, 1200)));
  const two = samples[samples.length - 1];
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "push-c");
  samples.push(...(await sampleMotion(page, 1200)));
  const three = samples[samples.length - 1];
  await shot(page, "motion-push-line3");
  const scales = samples
    .filter((s) => s.picture !== null)
    .map((s) => s.picture.scale);
  const drops = scales.filter((v, i) => i > 0 && v < scales[i - 1] - 0.002);
  check(
    "a push-in over three lines: the zoom at line 3 is greater than at line 2, greater than at line 1, the picture animated on the compositor",
    one.item === "push-a" &&
      three.item === "push-c" &&
      one.picture?.animations === 1 &&
      one.picture.scale > 1.01 &&
      two.picture.scale > one.picture.scale + 0.02 &&
      three.picture.scale > two.picture.scale + 0.02 &&
      three.picture.scale < 1.3,
    [one, two, three].map((s) => [s.item, round3(s.picture?.scale)]),
  );
  check(
    "the zoom never goes back across the lines and the new item's stack (one clock, timed from push-a)",
    scales.length > 20 && drops.length === 0,
    { scales: scales.map(round3), drops },
  );
  check(
    "push-c's sprite stands over the moving room",
    three.layers.length === 1 && three.layers[0].src === "media/red.png",
    three.layers,
  );
  const wheel = await wheelUntil(page, cdp, true, ON_ITEM, "push-b", 3);
  await sleep(200);
  const back = await page.evaluate(READ_MOTION);
  check(
    "a wheel step back starts the push-in again from its start",
    wheel && back.picture !== null && back.picture.scale < 1.03,
    round3(back.picture?.scale),
  );
}

/**
 * The first load's help screen over a push-in (Phase 65 item 7d): the
 * motion waits behind it, then plays from its start once it closes.
 */
async function motionHeldByHelp({ check, open }) {
  const folder = motionFolder("help");
  const { page, cdp } = await open("motion-help", { folder });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "push-a");
  await sleep(1500);
  const behind = await page.evaluate(READ_MOTION);
  await pressEscape(cdp);
  await page.waitForFunction(HELP_CLOSED, { timeout: 5000 });
  const closed = await page.evaluate(READ_MOTION);
  await sleep(1000);
  const later = await page.evaluate(READ_MOTION);
  check(
    "a push-in drawn under the first load's help screen waits there: closed after 1.5 s, it starts from its start and plays",
    behind.picture !== null &&
      behind.picture.scale < 1.003 &&
      behind.picture.animations === 0 &&
      closed.picture !== null &&
      closed.picture.scale < 1.01 &&
      later.picture?.animations === 1 &&
      later.picture.scale > closed.picture.scale + 0.03,
    [behind, closed, later].map((s) => [
      round3(s.picture?.scale),
      s.picture?.animations,
    ]),
  );
}

/** A Ken Burns loop: zoom and pan together, back and forth, repeating. */
async function motionKenBurns({ check, open }) {
  const folder = motionFolder("burns");
  const { page } = await open("motion-burns", {
    folder,
    closeHelp: true,
    hash: "#start=burns",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "burns");
  const samples = await sampleMotion(page, 4500, 80);
  await shot(page, "motion-burns");
  const shown = samples.filter((s) => s.picture !== null);
  const scales = shown.map((s) => s.picture.scale);
  const xs = shown.map((s) => s.picture.x);
  const late = shown.filter((s) => s.t - shown[0].t > 4200);
  // At zoom z, xalign 0 puts the picture's left at the stage's left, a
  // move of (z - 1) / 2 of its width right (0.1 of 1280 at 1.2), and
  // xalign 1 as far left.
  check(
    "a Ken Burns loop: the zoom goes up and down between 1.2 and 1.3 while the picture pans right and back, on and on",
    Math.min(...scales) >= 1.19 &&
      Math.max(...scales) <= 1.31 &&
      Math.max(...scales) - Math.min(...scales) > 0.07 &&
      Math.max(...xs) - Math.min(...xs) > 150 &&
      xs.indexOf(Math.min(...xs)) > 0 &&
      xs.indexOf(Math.min(...xs)) < xs.length - 1 &&
      late.length > 0 &&
      late.every((s) => s.picture.animations >= 1),
    {
      scales: [Math.min(...scales), Math.max(...scales)].map(round3),
      xs: [xs[0], Math.min(...xs), xs[xs.length - 1]].map(Math.round),
    },
  );
}

/** A fade-in, and a white flash layer pulsing then gone. */
async function motionFadeAndFlash({ check, open }) {
  const folder = motionFolder("fade");
  const { page, cdp } = await open("motion-fade", {
    folder,
    closeHelp: true,
    hash: "#start=fade-in",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "fade-in");
  const fade = await sampleMotion(page, 2000, 60);
  const opacities = fade
    .filter((s) => s.picture !== null)
    .map((s) => s.picture.opacity);
  check(
    "a fade-in: the picture's opacity climbs from below a half to 1, its line shown at once",
    fade[0].line?.includes("It fades in.") &&
      opacities[0] < 0.5 &&
      opacities[opacities.length - 1] === 1 &&
      opacities.every((o, i) => i === 0 || o >= opacities[i - 1] - 0.001),
    opacities.map(round3),
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "flash");
  const flash = await sampleMotion(page, 2200, 40);
  await shot(page, "motion-flash-after");
  const white = flash
    .filter((s) => s.layers.length === 1)
    .map((s) => s.layers[0].opacity);
  const peaks = white.filter((o) => o > 0.6).length;
  const lows = white.filter((o) => o < 0.4).length;
  check(
    "a white flash layer: its opacity pulses up and down, then rests at 0",
    peaks >= 3 && lows >= 3 && white[white.length - 1] === 0,
    white.map(round3),
  );
}

/** Reduced motion: nothing moves; an ending motion at its end, a loop at its start. */
async function motionReduced({ check, open }) {
  const folder = motionFolder("reduced");
  const { page, cdp } = await open("motion-reduced", {
    folder,
    closeHelp: true,
    reducedMotion: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "push-a");
  await settle(page);
  const push = await page.evaluate(READ_MOTION);
  await shot(page, "motion-reduced-push");
  check(
    "with reduced motion the push-in shows its end at once, nothing animating",
    push.picture !== null &&
      Math.abs(push.picture.scale - 1.3) < 0.002 &&
      push.picture.animations === 0,
    push.picture,
  );
  await page.evaluate(() => {
    location.hash = "#start=burns";
    location.reload();
  });
  await until(page, ON_ITEM, 6000, "burns");
  await settle(page);
  const a = await page.evaluate(READ_MOTION);
  await sleep(700);
  const b = await page.evaluate(READ_MOTION);
  check(
    "with reduced motion the Ken Burns loop holds its start: zoom 1.2 at xalign 0, still",
    a.picture !== null &&
      Math.abs(a.picture.scale - 1.2) < 0.002 &&
      Math.abs(a.picture.x - 0.1 * a.picture.width) < 2 &&
      a.picture.animations === 0 &&
      b.picture.x === a.picture.x,
    [a.picture, b.picture],
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "fade-in");
  await settle(page);
  const fade = await page.evaluate(READ_MOTION);
  check(
    "with reduced motion the fade-in shows the picture whole",
    fade.picture?.opacity === 1 && fade.picture.animations === 0,
    fade.picture,
  );
}

/** A sprite's leave: it fades out over the next picture, never holding it back. */
async function motionLeave({ check, open }) {
  const folder = motionFolder("leave");
  const { page, cdp } = await open("motion-leave", {
    folder,
    closeHelp: true,
    hash: "#start=leave-a",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "leave-a");
  await sleep(300);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "leave-b");
  const first = await page.evaluate(READ_MOTION);
  await sleep(500);
  const mid = await page.evaluate(READ_MOTION);
  await shot(page, "motion-leave-mid");
  check(
    "reading on, the next item and its line show at once while the sprite stays over them, fading out",
    first.item === "leave-b" &&
      first.line?.includes("She has gone.") &&
      first.leavingOnTop &&
      first.leaving?.length === 1 &&
      first.leaving[0].src === "media/red.png" &&
      mid.leaving?.length === 1 &&
      mid.leaving[0].opacity < 0.9 &&
      mid.leaving[0].opacity > 0.1 &&
      mid.leaving[0].opacity < first.leaving[0].opacity,
    { first: first.leaving, mid: mid.leaving },
  );
  await sleep(1400);
  const after = await page.evaluate(READ_MOTION);
  check(
    "after its 1.5 s leave the sprite is gone from the stage",
    after.leaving === null && after.item === "leave-b",
    after,
  );
  const wheeled = await wheelUntil(page, cdp, true, ON_ITEM, "leave-a", 3);
  await sleep(300);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "leave-b");
  const again = await page.evaluate(READ_MOTION);
  check(
    "after a wheel step back, reading on plays the leave again",
    wheeled && again.leaving?.length === 1,
    again.leaving,
  );
}

/**
 * A push-in and a sliding sprite going on across an attribute change: a
 * new picture under each running motion (`motionContinues`).
 */
async function motionCarryOn({ check, open }) {
  const folder = motionFolder("carry");
  const { page, cdp } = await open("motion-carry", {
    folder,
    closeHelp: true,
    // Read on to carry-a from the still room before it, its clock
    // starting fresh, rather than loading onto a moving picture.
    hash: "#start=leave-b",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "leave-b");
  await sleep(300);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "carry-a");
  const samples = await sampleMotion(page, 1800);
  const day = samples[samples.length - 1];
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "carry-b");
  samples.push(...(await sampleMotion(page, 1200)));
  const night = samples[samples.length - 1];
  await shot(page, "motion-carry-night");
  const first = samples.find((s) => s.item === "carry-b");
  const scales = samples
    .filter((s) => s.picture !== null)
    .map((s) => s.picture.scale);
  const drops = scales.filter((v, i) => i > 0 && v < scales[i - 1] - 0.002);
  check(
    "reading on to another picture with motionContinues, the push-in goes on: the night's zoom is past the day's, never going back",
    day.item === "carry-a" &&
      day.picture?.src === "media/checks.png" &&
      day.picture.scale > 1.05 &&
      night.item === "carry-b" &&
      night.picture?.src === "media/checks-night.png" &&
      night.picture.animations === 1 &&
      first.picture.scale > day.picture.scale - 0.01 &&
      night.picture.scale > day.picture.scale + 0.02 &&
      drops.length === 0,
    {
      day: round3(day.picture?.scale),
      first: round3(first?.picture?.scale),
      night: round3(night.picture?.scale),
      drops,
    },
  );
  const dayX = day.layers[0]?.x ?? 0;
  check(
    "the sprite's new picture, in another box, slides on from where the old one was",
    day.layers.length === 1 &&
      day.layers[0].src === "media/red.png" &&
      dayX > 30 &&
      night.layers.length === 1 &&
      night.layers[0].src === "media/blue.png" &&
      night.layers[0].x > dayX + 20,
    { day: day.layers, night: night.layers },
  );
  const wheeled = await wheelUntil(page, cdp, true, ON_ITEM, "carry-a", 3);
  await sleep(200);
  const back = await page.evaluate(READ_MOTION);
  await wheelUntil(page, cdp, false, ON_ITEM, "carry-b", 3);
  await sleep(200);
  const again = await page.evaluate(READ_MOTION);
  check(
    "reached by the wheel, each motion starts again: the zoom near 1 and the sprite near its place",
    wheeled &&
      back.item === "carry-a" &&
      back.picture.scale < 1.03 &&
      again.item === "carry-b" &&
      again.picture.scale < 1.03 &&
      Math.abs(again.layers[0]?.x ?? 99) < 25,
    [back, again].map((s) => [
      s.item,
      round3(s.picture?.scale),
      Math.round(s.layers[0]?.x ?? NaN),
    ]),
  );
}

// --- shakes (Phase 65 item 10) --------------------------------------------

// Slow shakes, so samples catch them: a line with no picture change
// shaking sideways, then a picture dissolving in while it shakes up and
// down. 40 stage pixels at 1280x720 are about 53 screen pixels.
const SHAKE_X = { axis: "x", amplitude: 40, seconds: 3, period: 1 };
const SHAKE_Y = { axis: "y", amplitude: 30, seconds: 3, period: 1 };
// A shake that holds one offset for its whole 10 seconds (a two-point
// path at the same place), so a check reads the stage off whatever the
// moment: a triangle wave passes through 0 every half period.
const SHAKE_HOLD = {
  path: [
    [40, 0],
    [40, 0],
  ],
  seconds: 10,
  period: 1,
};

/**
 * The shakes' folder: one per part, as layeredFolder; `lineShake` is
 * shake-b's, `blowShake` shake-c's (its picture dissolving in over 2 s).
 */
function shakeFolder(name, lineShake = SHAKE_X, blowShake = SHAKE_Y) {
  const folder = join(scenarioRoot, `presentation-shake-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (file, bytes) => writeFileSync(join(folder, file), bytes);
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
  const items = [
    {
      id: "shake-a",
      type: "image",
      file: "media/room.png",
      layers: [RED_BOX, BLUE_BOX],
      text: "Before.",
    },
    { id: "shake-b", type: "text", text: "Ouch!", shake: lineShake },
    {
      id: "shake-c",
      type: "image",
      file: "media/room.png",
      layers: [RED_BOX, GREEN_BOX],
      transition: { kind: "dissolve", seconds: 2 },
      shake: blowShake,
      text: "A blow.",
    },
    {
      id: "shake-d",
      type: "image",
      file: "media/room.png",
      text: "After.",
    },
  ];
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `presentation-shake-${name}`,
      title: "Shakes",
      ...STAGE,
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
 * The stage's shake as drawn now: its computed `translate` (x, y in px),
 * whether its shake animation runs, the band's box, the item and line,
 * the stack's picture boxes and opacity, and what a transition keeps
 * beneath.
 */
const READ_SHAKE = () => {
  const stage = document.getElementById("stage");
  const style = getComputedStyle(stage);
  const parts =
    style.translate === "none" || style.translate === ""
      ? []
      : style.translate.split(" ").map((v) => Number.parseFloat(v));
  const box = (el) => {
    if (el === null) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, width: r.width, height: r.height };
  };
  const wrap = document.getElementById("visual-layers");
  const out = document.getElementById("visual-outgoing");
  return {
    t: performance.now(),
    item: stage.getAttribute("data-item"),
    line: document.getElementById("overlay-text")?.textContent ?? null,
    x: parts[0] ?? 0,
    y: parts[1] ?? 0,
    shaking: stage.getAnimations().some((a) => a.id === "shake"),
    band: box(document.getElementById("overlay")),
    lineBox: box(document.getElementById("overlay-text")),
    stack: wrap === null ? null : box(wrap),
    opacity: wrap === null ? null : Number(getComputedStyle(wrap).opacity),
    out: out === null ? null : { box: box(out), inStage: stage.contains(out) },
  };
};

/** READ_SHAKE every `gapMs` for `ms`. */
async function sampleShake(page, ms, gapMs = 60) {
  const samples = [];
  const end = Date.now() + ms;
  while (Date.now() < end) {
    samples.push(await page.evaluate(READ_SHAKE));
    await sleep(gapMs);
  }
  return samples;
}

const briefShake = (samples) =>
  samples.map((s) => [
    s.item,
    Math.round(s.x),
    Math.round(s.y),
    s.shaking,
    s.opacity === null ? null : round3(s.opacity),
  ]);

/** Whether two boxes are the same, within half a pixel. */
const sameBox = (a, b) =>
  a !== null &&
  b !== null &&
  ["x", "y", "width", "height"].every((k) => Math.abs(a[k] - b[k]) <= 0.5);

/**
 * A line with a shake and no picture change: the stage moves sideways and
 * back, the band and its line still, then stands in place; reading on
 * mid-shake ends it; the wheel back onto it plays none.
 */
async function shakeLine({ check, open }) {
  const folder = shakeFolder("line");
  const { page, cdp } = await open("shake-line", {
    folder,
    closeHelp: true,
    hash: "#start=shake-a",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "shake-a");
  await settle(page);
  const before = await page.evaluate(READ_SHAKE);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-b");
  const samples = [await page.evaluate(READ_SHAKE)];
  samples.push(...(await sampleShake(page, 1300)));
  const on = samples.filter((s) => s.item === "shake-b");
  const xs = on.map((s) => s.x);
  // 40 stage pixels at the 1280-wide fitted stage's 4/3 a pixel.
  const reach = (40 * 1280) / STAGE.width;
  check(
    "the load at shake-a shakes nothing: the stage in place",
    before.item === "shake-a" && before.x === 0 && !before.shaking,
    before,
  );
  check(
    "reading on to a line with a shake and no picture change: its line at once, the stage moving sideways over about 53 px each way, never up or down",
    on.length > 10 &&
      on[0].line === "Ouch!" &&
      on.every((s) => s.shaking && s.y === 0) &&
      Math.max(...xs) > reach * 0.6 &&
      Math.min(...xs) < -reach * 0.6 &&
      xs.every((x) => Math.abs(x) <= reach + 1),
    briefShake(on),
  );
  check(
    "the band and its line stay still while the stage shakes",
    on.every(
      (s) => sameBox(s.band, before.band) && sameBox(s.lineBox, on[0].lineBox),
    ),
    { before: before.band, boxes: on.map((s) => s.lineBox) },
  );
  check(
    "the picture and its sprites move with the stage: the stack's box is moved by the stage's translate",
    on.every(
      (s) =>
        s.stack !== null &&
        Math.abs(s.stack.x - before.stack.x - s.x) <= 1 &&
        Math.abs(s.stack.y - before.stack.y) <= 1,
    ),
    on.map((s) => [Math.round(s.x), Math.round(s.stack?.x - before.stack.x)]),
  );
  // A mid-shake screenshot: the shake held where it stands meanwhile.
  await until(
    page,
    () => {
      const t = getComputedStyle(document.getElementById("stage")).translate;
      return t !== "none" && Math.abs(Number.parseFloat(t)) > 25;
    },
    2000,
  );
  const held = await page.evaluate(() => {
    for (const a of document.getElementById("stage").getAnimations()) {
      if (a.id === "shake") a.pause();
    }
    return Number.parseFloat(
      getComputedStyle(document.getElementById("stage")).translate,
    );
  });
  const b64 = await shot(page, "shake-line-mid");
  const vw = 1280;
  const vh = 720;
  // Stage points inside and just left of blue's left edge, on the floor.
  const [inside, beside] = [
    [606, 400],
    [594, 400],
  ].map((p) => onScreen(p, vw, vh));
  const colours = await page.evaluate(PIXELS, b64, [
    [inside[0] + held, inside[1]],
    [beside[0] + held, beside[1]],
    [inside[0], inside[1]],
  ]);
  await page.evaluate(() => {
    for (const a of document.getElementById("stage").getAnimations()) {
      if (a.id === "shake") a.play();
    }
  });
  check(
    "the mid-shake screenshot shows the room and its sprite moved by the stage's translate: blue's left edge where the translate puts it, not where it stands still",
    Math.abs(held) > 25 &&
      near(colours[0], BLUE) &&
      near(colours[1], FLOOR) &&
      near(colours[2], held > 0 ? FLOOR : BLUE),
    { held: Math.round(held), colours },
  );
  await sleep(2200);
  const after = await page.evaluate(READ_SHAKE);
  check(
    "after its 3 seconds the stage stands in place again, nothing running",
    after.item === "shake-b" &&
      after.x === 0 &&
      after.y === 0 &&
      !after.shaking,
    after,
  );
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-c");
  await sleep(400);
  const mid = await page.evaluate(READ_SHAKE);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-d");
  const ended = await page.evaluate(READ_SHAKE);
  check(
    "an item reached while a shake runs ends it: the stage in place at once",
    mid.item === "shake-c" &&
      mid.shaking &&
      ended.item === "shake-d" &&
      !ended.shaking &&
      ended.x === 0 &&
      ended.y === 0,
    { mid, ended },
  );
  const back = await wheelUntil(page, cdp, true, ON_ITEM, "shake-c", 3);
  const onC = await sampleShake(page, 500);
  const backB = await wheelUntil(page, cdp, true, ON_ITEM, "shake-b", 3);
  const onB = await sampleShake(page, 500);
  check(
    "stepping back with the wheel onto a shaking item plays no shake",
    back &&
      backB &&
      [...onC, ...onB].every((s) => !s.shaking && s.x === 0 && s.y === 0),
    briefShake([...onC, ...onB]),
  );
}

/** A shake with a dissolve: the new picture comes in while the stage shakes up and down. */
async function shakeDissolve({ check, open }) {
  const folder = shakeFolder("dissolve");
  const { page, cdp } = await open("shake-dissolve", {
    folder,
    closeHelp: true,
    hash: "#start=shake-b",
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "shake-b");
  await until(
    page,
    () => document.querySelectorAll("#visual-layers img").length === 3,
  );
  await settle(page);
  const before = await page.evaluate(READ_SHAKE);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-c");
  const samples = [await page.evaluate(READ_SHAKE)];
  let pictured = null;
  const end = Date.now() + 1500;
  while (Date.now() < end) {
    const s = await page.evaluate(READ_SHAKE);
    samples.push(s);
    if (
      pictured === null &&
      s.out !== null &&
      s.opacity !== null &&
      s.opacity > 0.2 &&
      s.opacity < 0.8 &&
      Math.abs(s.y) > 15
    ) {
      pictured = s;
      await shot(page, "shake-dissolve-mid");
    }
    await sleep(50);
  }
  const both = samples.filter(
    (s) =>
      s.item === "shake-c" &&
      s.out !== null &&
      s.opacity !== null &&
      s.opacity < 1 &&
      s.shaking &&
      Math.abs(s.y) > 1,
  );
  check(
    "a shake with a dissolve: the new stack fades in over the old while the stage moves up and down, never sideways",
    before.x === 0 &&
      !before.shaking &&
      both.length >= 3 &&
      samples.every((s) => s.x === 0) &&
      Math.max(...both.map((s) => s.y)) > 10 &&
      Math.min(...both.map((s) => s.y)) < -10 &&
      pictured !== null,
    briefShake(samples),
  );
  check(
    "the picture going out shakes with the stage too: it lies in the stage, moved as the incoming stack is",
    both.every(
      (s) =>
        s.out.inStage &&
        Math.abs(s.out.box.y - s.stack.y) <= 1 &&
        Math.abs(s.stack.y - before.stack.y - s.y) <= 1,
    ),
    both.map((s) => [Math.round(s.y), s.out.box.y, s.stack.y]),
  );
  check(
    "the band and its line stay still under the shake and the dissolve",
    samples.every((s) => sameBox(s.band, before.band)),
    samples.map((s) => s.band),
  );
}

/** The shake animation's own `delay` (ms), or null when none runs. */
const SHAKE_DELAY = () => {
  const shake = document
    .getElementById("stage")
    .getAnimations()
    .find((a) => a.id === "shake");
  return shake === undefined ? null : shake.effect.getTiming().delay;
};

/**
 * A shake after its item's dissolve (Phase 67 item 10): shake-c's
 * picture dissolves in over 2 s and its shake has `delay` 2. Reading on,
 * the picture dissolves in with the stage in place, then the stage moves
 * up and down; reading on during the delay ends it before it moves the
 * stage.
 */
async function shakeAfterDissolve({ check, open }) {
  const folder = shakeFolder("after", SHAKE_X, { ...SHAKE_Y, delay: 2 });
  const opened = async (name) => {
    const { page, cdp } = await open(name, {
      folder,
      closeHelp: true,
      hash: "#start=shake-b",
    });
    await resizeTo(page, { width: 1280, height: 720 });
    await until(page, ON_ITEM, 4000, "shake-b");
    await until(
      page,
      () => document.querySelectorAll("#visual-layers img").length === 3,
    );
    await settle(page);
    return { page, cdp };
  };
  const { page, cdp } = await opened("shake-after");
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-c");
  const delay = await page.evaluate(SHAKE_DELAY);
  const samples = [await page.evaluate(READ_SHAKE)];
  samples.push(...(await sampleShake(page, 6000, 80)));
  const t0 = samples[0].t;
  const on = samples.filter((s) => s.item === "shake-c");
  // The arrival came a little before t0, so the shake starts a little
  // before t0 + 2000: the margins allow for it.
  const waiting = on.filter((s) => s.t - t0 < 1500);
  const shaking = on.filter((s) => s.t - t0 > 2300 && s.t - t0 < 4700);
  const after = on.filter((s) => s.t - t0 > 5300);
  check(
    "the shake animation waits its delay: 2000 ms, as the item's shake says",
    delay === 2000,
    { delay },
  );
  check(
    "reading on to a picture whose shake comes after its dissolve: the picture dissolves in with the stage in place",
    waiting.length > 5 &&
      waiting[0].line === "A blow." &&
      waiting.every((s) => s.x === 0 && s.y === 0) &&
      waiting.some((s) => s.opacity !== null && s.opacity < 0.9),
    briefShake(waiting),
  );
  check(
    "then, the dissolve done, the stage moves up and down, never sideways, and stands in place after its 3 seconds",
    shaking.length > 5 &&
      shaking.every((s) => s.x === 0) &&
      Math.max(...shaking.map((s) => s.y)) > 10 &&
      Math.min(...shaking.map((s) => s.y)) < -10 &&
      after.length > 0 &&
      after.every((s) => s.y === 0 && !s.shaking),
    briefShake(on),
  );
  // Reading on during the delay: the next item comes, the shake never.
  const early = await opened("shake-after-early");
  await pressSpace(early.cdp);
  await until(early.page, ON_ITEM, 4000, "shake-c");
  await sleep(700);
  await pressSpace(early.cdp);
  await until(early.page, ON_ITEM, 4000, "shake-d");
  const gone = await sampleShake(early.page, 2400, 80);
  check(
    "reading on during the delay ends the shake before it moves the stage",
    gone.length > 5 &&
      gone.every(
        (s) => s.item === "shake-d" && !s.shaking && s.x === 0 && s.y === 0,
      ),
    briefShake(gone),
  );
}

/** With reduced motion a shake plays nothing. */
async function shakeReduced({ check, open }) {
  const folder = shakeFolder("reduced");
  const { page, cdp } = await open("shake-reduced", {
    folder,
    closeHelp: true,
    hash: "#start=shake-a",
    reducedMotion: true,
  });
  await resizeTo(page, { width: 1280, height: 720 });
  await until(page, ON_ITEM, 4000, "shake-a");
  await settle(page);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-b");
  const line = await sampleShake(page, 800);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "shake-c");
  const picture = await sampleShake(page, 800);
  check(
    "with prefers-reduced-motion: reduce no shake plays, on a line or on a picture: the stage in place, the lines shown",
    line.length > 3 &&
      picture.length > 3 &&
      line[0].line === "Ouch!" &&
      picture[0].line === "A blow." &&
      [...line, ...picture].every((s) => !s.shaking && s.x === 0 && s.y === 0),
    briefShake([...line, ...picture]),
  );
}

/**
 * The `b` capture mid-shake paints the stage unshaken: blue's left edge
 * where it stands still. Over HTTP, as layeredCapture.
 */
async function shakeCapture({ check }) {
  const folder = shakeFolder("capture", SHAKE_HOLD);
  const game = await openGame(folder, { engine, log: null, http: true });
  try {
    const { page } = game;
    await until(
      page,
      () => document.querySelectorAll("#visual-layers img").length === 3,
      6000,
    );
    await settle(page);
    await game.press("Space");
    await until(page, ON_ITEM, 4000, "shake-b");
    // The shake holds one offset, so the stage off before the press and
    // still off after it was off when the press was read.
    const pressed = await page.evaluate(READ_SHAKE);
    await game.press("b");
    const afterPress = await page.evaluate(READ_SHAKE);
    let thumb = null;
    for (let n = 0; n < 30 && thumb === null; n += 1) {
      await sleep(150);
      thumb = await page.evaluate(READ_THUMB, "shake-b");
    }
    if (thumb !== null) {
      mkdirSync(shots, { recursive: true });
      writeFileSync(
        join(shots, `${engine}-shake-capture.jpg`),
        Buffer.from(thumb.slice(thumb.indexOf(",") + 1), "base64"),
      );
    }
    // The capture is the stage at 480x270: stage point p lies at p / 2.
    const colours =
      thumb === null
        ? null
        : await page.evaluate(PICTURE_PIXELS, thumb, [
            [303, 200],
            [297, 200],
            [3, 30],
          ]);
    check(
      "the b capture taken while the stage shakes is unshaken: blue's left edge and the room's corner where they stand still",
      pressed.shaking &&
        Math.abs(pressed.x) > 10 &&
        afterPress.item === "shake-b" &&
        afterPress.shaking &&
        Math.abs(afterPress.x - pressed.x) <= 1 &&
        colours !== null &&
        colours.size.join() === "480,270" &&
        near(colours.at[0], BLUE, 30) &&
        near(colours.at[1], FLOOR, 30) &&
        near(colours.at[2], WALL, 30),
      {
        pressed: Math.round(pressed.x),
        afterPress: [afterPress.item, Math.round(afterPress.x)],
        colours,
      },
    );
  } finally {
    await game.close();
  }
}

// --- transition kinds (Phase 65 item 11) ----------------------------------

// Bare full-stage pictures, so no band lies over the pixels read: the
// room (A) and a green field (B) take turns, each item bringing its
// picture in through one kind over the one before. The window is wider
// than the stage, so the black bars beside it show whether a moving
// picture is kept inside the stage.
const KIND_SECONDS = 4;
const KIND_VIEW = { width: 1200, height: 540 };
const KIND_ITEMS = [
  { id: "kind-start", file: "media/room.png" },
  {
    id: "kind-wipe",
    file: "media/field.png",
    transition: { kind: "wipe", direction: "right", seconds: KIND_SECONDS },
  },
  {
    id: "kind-slide",
    file: "media/room.png",
    transition: { kind: "slide", direction: "left", seconds: KIND_SECONDS },
  },
  {
    id: "kind-slideaway",
    file: "media/field.png",
    transition: {
      kind: "slideaway",
      direction: "down",
      seconds: KIND_SECONDS,
    },
  },
  {
    id: "kind-push",
    file: "media/room.png",
    layers: [BLUE_BOX],
    transition: { kind: "push", direction: "right", seconds: KIND_SECONDS },
  },
  {
    id: "kind-iris-out",
    file: "media/field.png",
    transition: { kind: "iris", direction: "out", seconds: KIND_SECONDS },
  },
  {
    id: "kind-iris-in",
    file: "media/room.png",
    transition: { kind: "iris", direction: "in", seconds: KIND_SECONDS },
  },
  {
    id: "kind-zoom-in",
    file: "media/field.png",
    transition: { kind: "zoom", direction: "in", seconds: KIND_SECONDS },
  },
  {
    id: "kind-zoom-out",
    file: "media/room.png",
    transition: {
      kind: "zoom",
      direction: "out",
      seconds: KIND_SECONDS,
      origin: [0.5, 0.5],
    },
  },
  {
    id: "kind-zoom-inout",
    file: "media/field.png",
    transition: { kind: "zoom", direction: "inout", seconds: KIND_SECONDS },
  },
  {
    id: "kind-white",
    file: "media/room.png",
    transition: {
      kind: "fade",
      out: 1.5,
      hold: 0.5,
      in: 1.5,
      color: "#ffffff",
    },
  },
  {
    id: "kind-strobe",
    file: "media/field.png",
    transition: [
      { kind: "fade", out: 1, hold: 0, in: 1, color: "#ffffff" },
      { kind: "fade", out: 1, hold: 0, in: 1, color: "#ffffff" },
    ],
  },
  {
    id: "kind-unknown",
    file: "media/room.png",
    transition: { kind: "ripple", seconds: KIND_SECONDS },
    text: "A kind this player does not know.",
  },
  // Mask and tile kinds (item 11b): the sweep mask is white at the
  // stage's left edge and black at its right.
  {
    id: "kind-sweep",
    file: "media/field.png",
    transition: {
      kind: "imageDissolve",
      mask: "media/sweep.png",
      seconds: KIND_SECONDS,
    },
  },
  {
    id: "kind-sweep-soft",
    file: "media/room.png",
    transition: {
      kind: "imageDissolve",
      mask: "media/sweep.png",
      ramp: 256,
      reverse: true,
      seconds: KIND_SECONDS,
    },
  },
  {
    id: "kind-squares",
    file: "media/field.png",
    transition: { kind: "squares", seconds: KIND_SECONDS },
  },
  {
    id: "kind-blinds",
    file: "media/room.png",
    transition: { kind: "blinds", seconds: KIND_SECONDS },
  },
  { id: "kind-checker", file: "media/checker.png" },
  {
    id: "kind-pixellate",
    file: "media/room.png",
    transition: { kind: "pixellate", steps: 4, seconds: KIND_SECONDS },
  },
];

/** The sweep mask's shade (0 to 1) at stage column `x`. */
const sweepShade = (x) =>
  (255 - Math.round((255 * x) / (STAGE.width - 1))) / 255;
/** The checker's colour at stage point (`x`, `y`): 8-pixel squares. */
const checkerAt = (x, y) =>
  (Math.floor(x / 8) + Math.floor(y / 8)) % 2 === 1 ? CHECK_B : CHECK_A;

/** The kinds' folder: one per part, as layeredFolder. */
function kindsFolder(name) {
  const folder = join(scenarioRoot, `presentation-kinds-${name}`);
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(join(folder, "media"), { recursive: true });
  for (const file of ["index.html", "app.js"]) {
    copyFileSync(join(demoDir, file), join(folder, file));
  }
  const write = (file, bytes) => writeFileSync(join(folder, file), bytes);
  write(
    "media/room.png",
    png(STAGE.width, STAGE.height, (_x, y) => [
      ...(y < FLOOR_Y ? WALL : FLOOR),
      255,
    ]),
  );
  write(
    "media/field.png",
    png(STAGE.width, STAGE.height, () => [...GREEN, 255]),
  );
  write("media/blue.png", sprite(110, 210, BLUE));
  write(
    "media/sweep.png",
    png(STAGE.width, STAGE.height, (x) => {
      const v = Math.round(sweepShade(x) * 255);
      return [v, v, v, 255];
    }),
  );
  write(
    "media/checker.png",
    png(STAGE.width, STAGE.height, (x, y) => [...checkerAt(x, y), 255]),
  );
  const json = JSON.stringify(
    {
      schemaVersion: 1,
      storyId: `presentation-kinds-${name}`,
      title: "Transition kinds",
      ...STAGE,
      items: KIND_ITEMS.map((entry) => ({ type: "image", ...entry })),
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
 * Holds every animation of the transition under way at `ms` from its
 * start (paused there, so a screenshot shows that moment on both engines)
 * and reads what is drawn: each picture's computed transform, clip,
 * opacity and stacking, and each veil's colour and opacity.
 */
const HOLD_KIND = (ms) => {
  const incoming =
    document.getElementById("visual-layers") ??
    document.getElementById("visual-image");
  const outgoing = document.getElementById("visual-outgoing");
  const veils = [...document.querySelectorAll("#stage > .visual-veil")];
  const masks = [...document.querySelectorAll("#stage > canvas.visual-mask")];
  const held = [incoming, outgoing, ...veils, ...masks]
    .filter((el) => el !== null)
    .flatMap((el) => el.getAnimations());
  for (const a of held) {
    a.pause();
    a.currentTime = ms;
  }
  const look = (el) => {
    if (el === null) return null;
    const cs = getComputedStyle(el);
    return {
      transform: cs.transform,
      clip: cs.clipPath,
      opacity: Number(cs.opacity),
      z: cs.zIndex,
    };
  };
  return {
    item: document.getElementById("stage")?.getAttribute("data-item"),
    held: held.length,
    in: look(incoming),
    out: look(outgoing),
    veils: veils.map((el) => ({
      colour: getComputedStyle(el).backgroundColor,
      opacity: Number(getComputedStyle(el).opacity),
      box: (({ x, y, width, height }) => ({ x, y, width, height }))(
        el.getBoundingClientRect(),
      ),
    })),
    masks: masks.map((el) => ({
      blend: getComputedStyle(el).mixBlendMode,
      display: getComputedStyle(el).display,
      box: (({ x, y, width, height }) => ({ x, y, width, height }))(
        el.getBoundingClientRect(),
      ),
    })),
  };
};

/** Lets the held animations run on from where they are. */
const RELEASE_KIND = () => {
  const ids = ["visual-layers", "visual-image", "visual-outgoing"];
  const els = [
    ...ids.map((id) => document.getElementById(id)),
    ...document.querySelectorAll("#stage > .visual-veil"),
    ...document.querySelectorAll("#stage > canvas.visual-mask"),
  ].filter((el) => el !== null);
  for (const el of els) for (const a of el.getAnimations()) a.play();
};

/** Whether the transition is over: nothing beneath, no veil, nothing animating. */
const KIND_DONE = () => {
  const incoming =
    document.getElementById("visual-layers") ??
    document.getElementById("visual-image");
  return (
    document.getElementById("visual-outgoing") === null &&
    document.querySelector("#stage > .visual-veil") === null &&
    document.querySelector("#stage > canvas.visual-mask") === null &&
    incoming !== null &&
    incoming.getAnimations().length === 0 &&
    getComputedStyle(incoming).transform === "none" &&
    getComputedStyle(incoming).clipPath === "none" &&
    Number(getComputedStyle(incoming).opacity) === 1
  );
};

/** A computed `matrix(a, b, c, d, e, f)` as numbers; null for `none`. */
const matrixOf = (transform) => {
  const m = /^matrix\(([^)]*)\)$/.exec(transform ?? "");
  return m === null ? null : m[1].split(",").map(Number);
};

/**
 * Opens the kinds' folder at `from`, reads on to `to` and holds its
 * transition at each of `moments` (ms from its start) in turn: the
 * reading, the colours at `points` (each `[name, stage point]`, a stage
 * point past the stage's edge lying in a bar) in a screenshot, then on to
 * the next moment. Then lets it run out. Returns the holds and whether it
 * ended whole.
 */
async function holdKind(open, name, from, to, moments, points, options = {}) {
  const folder = kindsFolder(name);
  const { page, cdp } = await open(`kind-${name}`, {
    folder,
    closeHelp: true,
    hash: `#start=${from}`,
    ...options,
  });
  await resizeTo(page, KIND_VIEW);
  await until(page, ON_ITEM, 4000, from);
  await settle(page);
  await pressSpace(cdp);
  const arrived = await until(page, ON_ITEM, 4000, to);
  // The pictures decoded, so a screenshot has them to paint.
  await page.evaluate(async () => {
    const pictures = document.querySelectorAll(
      "#stage img, #visual-outgoing img",
    );
    await Promise.all([...pictures].map((img) => img.decode().catch(() => {})));
  });
  const holds = [];
  for (const ms of moments) {
    const reading = await page.evaluate(HOLD_KIND, ms);
    // Two frames: a canvas kind draws the held moment on the next one.
    await page.evaluate(
      () =>
        new Promise((done) =>
          requestAnimationFrame(() => requestAnimationFrame(done)),
        ),
    );
    const b64 = await shot(page, `kind-${name}-${ms}`);
    const at = points.map(([, p]) =>
      onScreen(p, KIND_VIEW.width, KIND_VIEW.height),
    );
    const colours = await page.evaluate(PIXELS, b64, at);
    holds.push({
      ms,
      ...reading,
      colours: Object.fromEntries(points.map(([n], i) => [n, colours[i]])),
    });
  }
  await page.evaluate(RELEASE_KIND);
  const ended = await until(page, KIND_DONE, KIND_SECONDS * 1000 + 3000);
  return { page, cdp, arrived, holds, ended };
}

/** What a hold shows, short, for evidence. */
const briefHold = (h) => ({
  ms: h.ms,
  held: h.held,
  in: h.in,
  out: h.out,
  veils: h.veils,
  masks: h.masks,
  colours: h.colours,
});

/** A wipe uncovers the field from the stage's left edge over the room. */
async function kindWipe({ check, open }) {
  const run = await holdKind(
    open,
    "wipe",
    "kind-start",
    "kind-wipe",
    [2000],
    [
      ["left", [240, 450]],
      ["right", [720, 450]],
      ["bar", [-60, 270]],
    ],
  );
  const [h] = run.holds;
  check(
    "a wipe right halfway: the field on the stage's left half, the room still on its right, the bars black; the field's clip at its middle, nothing moved",
    run.arrived &&
      h.held > 0 &&
      near(h.colours.left, GREEN) &&
      near(h.colours.right, FLOOR) &&
      near(h.colours.bar, BLACK) &&
      /inset\(0px 600px 0px 120px\)/.test(h.in?.clip ?? "") &&
      h.in.transform === "none" &&
      h.out?.transform === "none",
    briefHold(h),
  );
  check(
    "after the wipe the field is whole, nothing beneath",
    run.ended,
    run.ended,
  );
}

/** A slide brings the room in from the right over the field, kept inside the stage. */
async function kindSlide({ check, open }) {
  const run = await holdKind(
    open,
    "slide",
    "kind-wipe",
    "kind-slide",
    [2000],
    [
      ["inLeft", [240, 450]],
      ["inWall", [720, 100]],
      ["inFloor", [720, 450]],
      ["bar", [1020, 100]],
    ],
  );
  const [h] = run.holds;
  const m = matrixOf(h.in?.transform);
  check(
    "a slide left halfway: the room moved half a stage width right of its place, its left half on the stage's right half, over the field still on the left",
    run.arrived &&
      m !== null &&
      Math.abs(m[4] - 480) < 2 &&
      m[5] === 0 &&
      near(h.colours.inLeft, GREEN) &&
      near(h.colours.inWall, WALL) &&
      near(h.colours.inFloor, FLOOR),
    briefHold(h),
  );
  check(
    "the sliding room is kept inside the stage: the bar beside it stays black",
    near(h.colours.bar, BLACK),
    h.colours,
  );
  check("after the slide the room is whole and in place", run.ended, run.ended);
}

/** A slideaway moves the room down off the field, over it. */
async function kindSlideaway({ check, open }) {
  const run = await holdKind(
    open,
    "slideaway",
    "kind-slide",
    "kind-slideaway",
    [2000],
    [
      ["top", [480, 100]],
      ["bottom", [480, 400]],
      ["below", [480, 560]],
    ],
  );
  const [h] = run.holds;
  const m = matrixOf(h.out?.transform);
  check(
    "a slideaway down halfway: the room going out lies over the field and has moved half a stage height down, its wall on the stage's lower half, the field above it; the field itself never moves",
    run.arrived &&
      m !== null &&
      Math.abs(m[5] - 270) < 2 &&
      h.out.z === "1" &&
      h.in?.transform === "none" &&
      near(h.colours.top, GREEN) &&
      near(h.colours.bottom, WALL),
    briefHold(h),
  );
  check("after the slideaway the field is whole", run.ended, run.ended);
}

/** A push moves the field out to the right and a layered room in after it. */
async function kindPush({ check, open }) {
  const run = await holdKind(
    open,
    "push",
    "kind-slideaway",
    "kind-push",
    [2000],
    [
      ["inWall", [240, 50]],
      // Blue's box (600..820 wide) moved left half a stage width.
      ["sprite", [230, 400]],
      ["outField", [720, 300]],
      ["bar", [-60, 50]],
    ],
  );
  const [h] = run.holds;
  const mi = matrixOf(h.in?.transform);
  const mo = matrixOf(h.out?.transform);
  check(
    "a push right halfway: the room with its sprite has come in half a stage width from the left and the field gone half a width right, both the same way",
    run.arrived &&
      mi !== null &&
      mo !== null &&
      Math.abs(mi[4] + 480) < 2 &&
      Math.abs(mo[4] - 480) < 2 &&
      near(h.colours.inWall, WALL) &&
      near(h.colours.sprite, BLUE) &&
      near(h.colours.outField, GREEN),
    briefHold(h),
  );
  check(
    "the room's half still off the stage is not drawn in the bar beside it",
    near(h.colours.bar, BLACK),
    h.colours,
  );
  check("after the push the layered room is whole", run.ended, run.ended);
}

/** An iris opens the field from the centre; then the field closes to the centre over the room. */
async function kindIris({ check, open }) {
  const points = [
    ["centre", [480, 200]],
    ["corner", [100, 100]],
  ];
  const out = await holdKind(
    open,
    "iris-out",
    "kind-push",
    "kind-iris-out",
    [2000],
    points,
  );
  const [o] = out.holds;
  check(
    "an iris out halfway: the field shows in a rectangle half the stage's size at its centre, the room around it",
    out.arrived &&
      near(o.colours.centre, GREEN) &&
      near(o.colours.corner, WALL) &&
      /inset\(135px 360px( 135px 360px)?\)/.test(o.in?.clip ?? ""),
    briefHold(o),
  );
  check("after the iris out the field is whole", out.ended, out.ended);
  const into = await holdKind(
    open,
    "iris-in",
    "kind-iris-out",
    "kind-iris-in",
    [2000],
    points,
  );
  const [i] = into.holds;
  check(
    "an iris in halfway: the field going out, over the room, has closed to a rectangle half the stage's size at its centre, the room around it",
    into.arrived &&
      i.out?.z === "1" &&
      near(i.colours.centre, GREEN) &&
      near(i.colours.corner, WALL) &&
      /inset\(135px 360px( 135px 360px)?\)/.test(i.out?.clip ?? ""),
    briefHold(i),
  );
  check("after the iris in the room is whole", into.ended, into.ended);
}

/** Zooms: the field grows from the bottom centre, the room shrinks to the centre, and both. */
async function kindZoom({ check, open }) {
  const zin = await holdKind(
    open,
    "zoom-in",
    "kind-iris-in",
    "kind-zoom-in",
    [2000],
    [
      ["grown", [480, 450]],
      ["corner", [100, 100]],
      ["top", [480, 100]],
    ],
  );
  const [a] = zin.holds;
  const ma = matrixOf(a.in?.transform);
  check(
    "a zoom in halfway: the field at about half its size, grown from the stage's bottom centre, over black: the room went at once",
    zin.arrived &&
      ma !== null &&
      Math.abs(ma[0] - 0.505) < 0.01 &&
      a.out?.opacity === 0 &&
      near(a.colours.grown, GREEN) &&
      near(a.colours.corner, BLACK) &&
      near(a.colours.top, BLACK),
    briefHold(a),
  );
  check("after the zoom in the field is whole", zin.ended, zin.ended);
  const zout = await holdKind(
    open,
    "zoom-out",
    "kind-zoom-in",
    "kind-zoom-out",
    [2000],
    [
      ["wall", [480, 150]],
      ["floor", [480, 380]],
      ["corner", [100, 100]],
    ],
  );
  const [b] = zout.holds;
  const mb = matrixOf(b.out?.transform);
  check(
    "a zoom out halfway: the field going out, over the room, at about half its size about the centre (its origin), the room whole beneath",
    zout.arrived &&
      mb !== null &&
      Math.abs(mb[0] - 0.505) < 0.01 &&
      b.out.z === "1" &&
      b.in?.transform === "none" &&
      near(b.colours.wall, GREEN) &&
      near(b.colours.floor, GREEN) &&
      near(b.colours.corner, WALL),
    briefHold(b),
  );
  check("after the zoom out the room is whole", zout.ended, zout.ended);
  const both = await holdKind(
    open,
    "zoom-inout",
    "kind-zoom-out",
    "kind-zoom-inout",
    [1000],
    [
      ["shrinking", [480, 300]],
      ["growing", [480, 500]],
      ["corner", [100, 100]],
    ],
  );
  const [c] = both.holds;
  check(
    "a zoom inout a quarter through: the field growing from the bottom centre lies over the room shrinking to it, black past the room",
    both.arrived &&
      near(c.colours.shrinking, WALL) &&
      near(c.colours.growing, GREEN) &&
      near(c.colours.corner, BLACK),
    briefHold(c),
  );
  check("after the zoom inout the field is whole", both.ended, both.ended);
}

/** A fade through white: the field to white, white held, white off the room. */
async function kindWhiteFade({ check, open }) {
  const run = await holdKind(
    open,
    "white",
    "kind-zoom-inout",
    "kind-white",
    [750, 1750, 2750],
    [
      ["stage", [480, 100]],
      ["bar", [-60, 100]],
    ],
  );
  const [out, hold, back] = run.holds;
  const mixed = (a, b) => a.map((v, i) => Math.round((v + b[i]) / 2));
  check(
    "a fade through white: halfway out the field shows half white, the room hidden; held, the stage is white; halfway in the room shows half white; the bars stay black",
    run.arrived &&
      out.veils.length === 1 &&
      out.veils[0].colour === "rgb(255, 255, 255)" &&
      Math.abs(out.veils[0].opacity - 0.5) < 0.02 &&
      out.in?.opacity === 0 &&
      near(out.colours.stage, mixed(GREEN, WHITE), 20) &&
      near(hold.colours.stage, WHITE) &&
      Math.abs(back.veils[0]?.opacity - 0.5) < 0.02 &&
      back.in?.opacity === 1 &&
      near(back.colours.stage, mixed(WALL, WHITE), 20) &&
      [out, hold, back].every((h) => near(h.colours.bar, BLACK)),
    run.holds.map(briefHold),
  );
  check(
    "after the fade the room is whole, the veil gone",
    run.ended,
    run.ended,
  );
}

/** An array: two white flashes in turn, the room gone after the first. */
async function kindStrobe({ check, open }) {
  const run = await holdKind(
    open,
    "strobe",
    "kind-white",
    "kind-strobe",
    [1000, 2000, 3000],
    [["stage", [480, 100]]],
  );
  const [first, between, second] = run.holds;
  check(
    "an array of two white fades: white at the first's middle, the field alone between them (the room gone), white again at the second's middle",
    run.arrived &&
      first.veils.length === 2 &&
      near(first.colours.stage, WHITE) &&
      near(between.colours.stage, GREEN) &&
      between.out?.opacity === 0 &&
      near(second.colours.stage, WHITE),
    run.holds.map(briefHold),
  );
  check("after both the field is whole", run.ended, run.ended);
}

/** A kind the player does not know cuts; reduced motion cuts a wipe. */
async function kindCuts({ check, open }) {
  const folder = kindsFolder("cuts");
  const { page, cdp } = await open("kind-cuts", {
    folder,
    closeHelp: true,
    hash: "#start=kind-strobe",
  });
  await until(page, ON_ITEM, 4000, "kind-strobe");
  await settle(page);
  await pressSpace(cdp);
  await until(page, ON_ITEM, 4000, "kind-unknown");
  const unknown = await page.evaluate(() => ({
    line: document.getElementById("overlay-text")?.textContent ?? null,
    out: document.getElementById("visual-outgoing") !== null,
    src: document.getElementById("visual-image")?.getAttribute("src"),
    animations: document.getElementById("visual-image")?.getAnimations().length,
  }));
  check(
    "a kind this player does not know is a cut: the room whole at once, its line shown, nothing beneath",
    unknown.line === "A kind this player does not know." &&
      !unknown.out &&
      unknown.src === "media/room.png" &&
      unknown.animations === 0,
    unknown,
  );
  const reduced = await open("kind-cuts-reduced", {
    folder,
    closeHelp: true,
    hash: "#start=kind-start",
    reducedMotion: true,
  });
  await until(reduced.page, ON_ITEM, 4000, "kind-start");
  await settle(reduced.page);
  await pressSpace(reduced.cdp);
  await until(reduced.page, ON_ITEM, 4000, "kind-wipe");
  const wiped = await reduced.page.evaluate(KIND_DONE);
  check(
    "with reduced motion a wipe is a cut: the field whole at once, nothing beneath",
    wiped,
    wiped,
  );
}

// --- mask and tile transitions (Phase 65 item 11b) ------------------------

/** `a` of the way from colour `from` to colour `to`. */
const mixColour = (from, to, a) =>
  from.map((v, i) => Math.round(v + (to[i] - v) * a));

/** Whether a hold drew a mask kind: two canvases, multiply and plus-lighter, the old picture hidden. */
const maskDrawn = (h) =>
  h.held > 0 &&
  h.masks.length === 2 &&
  h.masks[0].blend === "multiply" &&
  h.masks[1].blend === "plus-lighter" &&
  h.masks.every(
    (m) =>
      m.display !== "none" &&
      Math.abs(m.box.width - KIND_VIEW.width) <= 1 &&
      Math.abs(m.box.height - KIND_VIEW.height) <= 1,
  ) &&
  h.out?.opacity === 0;

/**
 * An imageDissolve through the sweep mask (white at the left): the field
 * comes in from the left over the room, read from a file:// folder on
 * Chrome (a mask picture another origin to the canvas).
 */
async function kindImageDissolve({ check, open }) {
  const run = await holdKind(
    open,
    "sweep",
    "kind-unknown",
    "kind-sweep",
    [1000, 2000],
    [
      ["far-left", [100, 450]],
      ["left", [240, 450]],
      ["middle", [400, 450]],
      ["right", [720, 450]],
      ["bar", [-60, 450]],
    ],
  );
  const [quarter, half] = run.holds;
  check(
    "an imageDissolve a quarter through: the field only where the mask is lightest, the stage's left fifth; the room elsewhere; the bars black; drawn on two canvases, the old picture hidden beneath",
    run.arrived &&
      maskDrawn(quarter) &&
      near(quarter.colours["far-left"], GREEN) &&
      near(quarter.colours.middle, FLOOR) &&
      near(quarter.colours.right, FLOOR) &&
      near(quarter.colours.bar, BLACK),
    briefHold(quarter),
  );
  check(
    "halfway the field covers the stage's left half (the lighter half of the mask), the room its right; the ramp of 8 shades leaves a sharp edge",
    maskDrawn(half) &&
      near(half.colours.left, GREEN) &&
      near(half.colours.middle, GREEN) &&
      near(half.colours.right, FLOOR),
    briefHold(half),
  );
  check(
    "after the imageDissolve the field is whole, the canvases gone",
    run.ended,
    run.ended,
  );
}

/**
 * A reversed imageDissolve with a ramp of 256: black comes in first and
 * halfway every pixel is part old, part new, by its shade.
 */
async function kindImageDissolveSoft({ check, open }) {
  const points = [
    ["left", [240, 450]],
    ["right", [720, 450]],
  ];
  const run = await holdKind(
    open,
    "sweep-soft",
    "kind-sweep",
    "kind-sweep-soft",
    [2000],
    points,
  );
  const [h] = run.holds;
  // Halfway the offset is 0, so the room's share is the reversed shade.
  const want = Object.fromEntries(
    points.map(([n, [x]]) => [n, mixColour(GREEN, FLOOR, 1 - sweepShade(x))]),
  );
  check(
    "a reversed imageDissolve with ramp 256 halfway: the room a quarter in on the left (lighter mask) and three quarters on the right, the field the rest",
    run.arrived &&
      maskDrawn(h) &&
      near(h.colours.left, want.left, 10) &&
      near(h.colours.right, want.right, 10),
    { ...briefHold(h), want },
  );
  check("after it the room is whole", run.ended, run.ended);
}

/** Squares: each 50-pixel square of the field fills in from its bottom-right corner over the room. */
async function kindSquares({ check, open }) {
  const points = [
    ["corner", [55, 405]],
    ["middle", [75, 425]],
    ["far", [95, 445]],
    ["next", [145, 445]],
  ];
  const run = await holdKind(
    open,
    "squares",
    "kind-sweep-soft",
    "kind-squares",
    [2000],
    points,
  );
  const [h] = run.holds;
  // Ren'Py's squares is a ramp of 256 over a tile shaded (x + y) / 98:
  // halfway the field's share is the shade itself.
  const want = Object.fromEntries(
    points.map(([n, [x, y]]) => [
      n,
      mixColour(FLOOR, GREEN, ((x % 50) + (y % 50)) / 98),
    ]),
  );
  check(
    "squares halfway: in each 50-pixel square the field shows most at its bottom-right, least at its top-left, the same in the square beside it",
    run.arrived &&
      maskDrawn(h) &&
      points.every(([n]) => near(h.colours[n], want[n], 12)),
    { ...briefHold(h), want },
  );
  check("after the squares the field is whole", run.ended, run.ended);
}

/** Blinds: 50-pixel strips of the room open rightwards over the field. */
async function kindBlinds({ check, open }) {
  const run = await holdKind(
    open,
    "blinds",
    "kind-squares",
    "kind-blinds",
    [2000],
    [
      ["open", [210, 450]],
      ["shut", [240, 450]],
      ["openNext", [260, 450]],
      ["shutNext", [290, 450]],
    ],
  );
  const [h] = run.holds;
  check(
    "blinds halfway: the left half of each 50-pixel strip shows the room, its right half still the field",
    run.arrived &&
      maskDrawn(h) &&
      near(h.colours.open, FLOOR) &&
      near(h.colours.shut, GREEN) &&
      near(h.colours.openNext, FLOOR) &&
      near(h.colours.shutNext, GREEN),
    briefHold(h),
  );
  check("after the blinds the room is whole", run.ended, run.ended);
}

/**
 * A pixellation in 4 steps: the checker (8-pixel squares) in blocks of 2
 * then 16, then the room in blocks of 16 then 2.
 */
async function kindPixellate({ check, open }) {
  const run = await holdKind(
    open,
    "pixellate",
    "kind-checker",
    "kind-pixellate",
    [250, 1750, 2250, 3750],
    [
      ["a", [4, 4]],
      ["b", [12, 4]],
      ["edge", [480, 355]],
      ["bottom", [4, 535]],
      ["bar", [-60, 100]],
    ],
  );
  const [fine, coarse, coarseNew, fineNew] = run.holds;
  const mid = mixColour(CHECK_A, CHECK_B, 0.5);
  const one = (h) =>
    h.held > 0 &&
    h.masks.length === 1 &&
    h.masks[0].blend === "normal" &&
    h.out?.opacity === 0 &&
    near(h.colours.bar, BLACK);
  check(
    "a pixellation's first step: the checker in blocks of 2, its 8-pixel squares still sharp",
    run.arrived &&
      one(fine) &&
      near(fine.colours.a, checkerAt(4, 4), 20) &&
      near(fine.colours.b, checkerAt(12, 4), 20),
    briefHold(fine),
  );
  check(
    "its fourth step: the checker in blocks of 16, each block one colour halfway between the squares', the last row of blocks too (the picture's edge not darkened)",
    one(coarse) &&
      near(coarse.colours.a, mid, 30) &&
      near(coarse.colours.b, mid, 30) &&
      near(coarse.colours.bottom, mid, 30),
    briefHold(coarse),
  );
  check(
    "then the room in blocks of 16 (the block across the wall's edge one colour between wall and floor), and last in blocks of 2 (the wall sharp again)",
    one(coarseNew) &&
      near(coarseNew.colours.edge, mixColour(WALL, FLOOR, 0.5), 30) &&
      one(fineNew) &&
      near(fineNew.colours.edge, WALL, 14),
    [briefHold(coarseNew), briefHold(fineNew)],
  );
  check("after the pixellation the room is whole", run.ended, run.ended);
}

/** With reduced motion a mask kind and a pixellation cut. */
async function kindMaskCuts({ check, open }) {
  const folder = kindsFolder("mask-cuts");
  const reduced = await open("kind-mask-cuts-reduced", {
    folder,
    closeHelp: true,
    hash: "#start=kind-unknown",
    reducedMotion: true,
  });
  await until(reduced.page, ON_ITEM, 4000, "kind-unknown");
  await settle(reduced.page);
  await pressSpace(reduced.cdp);
  await until(reduced.page, ON_ITEM, 4000, "kind-sweep");
  const swept = await reduced.page.evaluate(KIND_DONE);
  await pressSpace(reduced.cdp);
  await until(reduced.page, ON_ITEM, 4000, "kind-sweep-soft");
  const soft = await reduced.page.evaluate(KIND_DONE);
  check(
    "with reduced motion an imageDissolve is a cut: the new picture whole at once, no canvas over it",
    swept && soft,
    { swept, soft },
  );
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
  animatedLayers,
  animatedLayersCapture,
  videoLayers,
  videoSegmentLayers,
  heldFrameLayers,
  animationLayers,
  playOnAcrossSprites,
  videoLayersCapture,
  joinEachRoute,
  joinHallSteps,
  motionPushIn,
  motionHeldByHelp,
  motionKenBurns,
  motionFadeAndFlash,
  motionReduced,
  motionLeave,
  motionCarryOn,
  shakeLine,
  shakeDissolve,
  shakeAfterDissolve,
  shakeReduced,
  shakeCapture,
  kindWipe,
  kindSlide,
  kindSlideaway,
  kindPush,
  kindIris,
  kindZoom,
  kindWhiteFade,
  kindStrobe,
  kindCuts,
  kindImageDissolve,
  kindImageDissolveSoft,
  kindSquares,
  kindBlinds,
  kindPixellate,
  kindMaskCuts,
  chatRun,
  chatReload,
  chatTranslated,
  nvlPage,
];
