// Loops at a file's end (docs/plan.md Phase 50): a pass that ends at its
// file's end loops back at every end, on every engine and container. WebKit
// sends `pause` and `ended` only at a Matroska or WebM file's first end and
// then holds on its last frame, so the player takes the file's end from
// whichever comes first of the frame callback presenting the last frame
// (plus one frame interval), a `timeupdate` at the duration and the native
// `ended`, each end handled once.
//
// Synthetic clips made by PATH ffmpeg (25 fps, no sound, the last frame
// one frame before the duration): VP9 in `.mkv`, VP9 in `.webm` and H.264
// in `.mp4`. The `.mkv` clip is 6 s, the canary at full length; the
// others are 3 s, their cases' times scaled to fit (docs/plan.md Phase 62
// item 5: the same checks, waited out in half the time). Each part copies
// the demo folder under the scenario root, adds its clip and its case
// after the demo's items, opens it on a fresh browser and reads the stage
// video's time every 30 ms in the page. A wrap is the time going back more
// than 0.5 s; a good one leaves from the file's end (0.2 s before the
// duration or later) and lands on the case's loop start.
//
// Cases, per container, with the 6 s clip's times (SHAPES has the 3 s
// clip's):
// - chain: a range from 1.5 s to the file's end, looping from 4 s, under a
//   line: 3 wraps to 4 s;
// - counted: the same range played standalone with `loopCount` 3, auto on
//   and a text hold longer than its passes: 2 wraps to 4 s, then it holds
//   paused at the end and the machine moves on once the hold runs out (a
//   pass reported twice for one end would hold after 1 wrap, a pass never
//   reported would never move on);
// - segment: a standalone item playing 0-1.5 s whose one segment runs
//   from 3 s to the file's end looping from 4 s, stepped by Space from its
//   held end: 3 wraps to 4 s;
// - free: no range under a line (the element looped natively before
//   Phase 50): 3 wraps to 0;
// - nextdown: a chain range whose `endSeconds` is one float step below the
//   duration (no frame reaches it): 3 wraps to 4 s at the file's end;
// - startat: the counted item opened at page load by `#start=` on a fresh
//   profile (as `openGame({startAt})` and check-game's `--start-at` open
//   it), so the first load's Esc screen opens as it starts and its close
//   resumes it (Phase 50 item 3): the same 2 wraps, held end and move on
//   as counted (one pass then a hold was the bug: the menu's pause aborted
//   the pending play(), which was read as autoplay refused);
// - back: a standalone counted item whose own range runs from 4.5 s to the
//   file's end, `loopCount` 1, with segments at 1-2.5 s and 3-4.5 s
//   (looping from 3.5 s), reached by Space with auto off; once its one
//   pass holds paused at the file's end, Left steps to the last segment
//   (Space and Right have none after the file's end). The frame callback
//   can pause it just before the engine's end, `ended` false, where the
//   bug cannot show: the part then seeks it to its duration in the page,
//   so it holds ended as WebKit's own end leaves it, and fails if it does
//   not. Read every 20 ms:
//   from the step's seek on, the time never drops below the segment's
//   start (3 s) for at least 1.5 s, and the segment then wraps from its
//   end to 3.5 s (Phase 50 item 4: playing the ended element before the
//   step's seek landed played it on from 0 in WebKit, about 1 run in 10,
//   so this part can pass without the fix; the unit test in
//   src/render/visual.test.ts shows the order);
// - menu: the `back` item held ended at its file's end the same way, then
//   the Esc screen opened and closed, then the branch map opened and
//   closed (both hold and resume the video). Read every 20 ms for 2 s
//   after each close: the time never leaves the end, the element stays
//   paused and the stage keeps the item, no segment active (Phase 50 item
//   5: the Esc screen's resume played the ended element at once, which in
//   WebKit replayed the whole file from 0, the footage before the item's
//   4.5 s start included, and on `.mkv` then played on at its last frame;
//   Chrome stayed held). An extra pass reported once the counted pass is
//   done changes nothing the page shows; the unit tests count the reports.

import { execFileSync } from "node:child_process";
import { cpSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
  demoDir,
  HELP_CLOSED,
  HELP_OPEN,
  MAP_CLOSED,
  MAP_OPEN,
  pressA,
  pressEscape,
  pressM,
  pressNavKey,
  pressSpace,
  scenarioRoot,
  sleep,
} from "./harness.mjs";

export const title =
  "a pass ending at its file's end loops back at every end (.mkv, .webm, .mp4)";

// Each clip's times, by its length. A wrap leaves from the file's end
// (`fromEnd`, 0.2 s before the duration: the last frame is 0.04 s before
// it), and a good one landing up to 0.6 s late still drops by more than
// 0.5 s (`loop` under `fromEnd` less 1.1 s). `own` is where the `segment`
// case's own pass ends; `back` the `back` case's own start (its range runs
// on to the file's end) and its two segments, the last looping from
// `backLoop` to the own start, as far as at 6 s. `held` is the time a pass
// held at the end has passed.
const SHAPES = {
  6: {
    start: 1.5,
    loop: 4,
    fromEnd: 5.8,
    held: 5.9,
    own: 1.5,
    segment: 3,
    back: 4.5,
    backFirst: [1, 2.5],
    backStart: 3,
    backLoop: 3.5,
  },
  3: {
    start: 0.75,
    loop: 1.5,
    fromEnd: 2.8,
    held: 2.9,
    own: 0.5,
    segment: 1,
    back: 2,
    backFirst: [0.1, 0.6],
    backStart: 0.8,
    backLoop: 1,
  },
};

// canary: real demo media, full length, Phase 62 item 5 (the `.mkv` clip
// keeps the 6 s it had; these clips are synthetic, not the demo's)
const CONTAINERS = {
  mkv: {
    seconds: 6,
    codec: ["-c:v", "libvpx-vp9", "-b:v", "200k", "-deadline", "realtime"],
  },
  webm: {
    seconds: 3,
    codec: ["-c:v", "libvpx-vp9", "-b:v", "200k", "-deadline", "realtime"],
  },
  mp4: { seconds: 3, codec: ["-c:v", "libx264", "-movflags", "+faststart"] },
};

// The largest double below `x` (Math.nextDown).
function nextDown(x) {
  const f = new Float64Array([x]);
  const u = new BigInt64Array(f.buffer);
  u[0] -= 1n;
  return f[0];
}

// A counted item's text: its hold, at 60 ms a character (the default
// speed), outlasts its passes (on the 6 s clip 4.5 + 2 + 2 s, 180
// characters) by about 2.3 s.
const longText = (d, shape) =>
  "A counted clip: three passes, each loop from its loop start.".padEnd(
    Math.round((d - shape.start + 2 * (d - shape.loop) + 2.3) / 0.06),
    " It holds at its end until this line has been read.",
  );

// Each case's items, given `video` and `line` (makers of its items) and
// its clip's length `d` and `shape`.
const CASES = {
  chain: {
    wraps: 3,
    budgetMs: 20000,
    items: ({ video, line, shape }) => [
      video(
        { startSeconds: shape.start, loopStartSeconds: shape.loop },
        "A chain range.",
      ),
      line(),
    ],
  },
  counted: {
    wraps: 2,
    budgetMs: 20000,
    items: ({ video, d, shape }) => [
      video(
        {
          startSeconds: shape.start,
          loopStartSeconds: shape.loop,
          loopCount: 3,
        },
        longText(d, shape),
      ),
    ],
  },
  startat: {
    wraps: 2,
    budgetMs: 20000,
    items: (on) => CASES.counted.items(on),
  },
  segment: {
    wraps: 3,
    budgetMs: 16000,
    items: ({ video, d, shape }) => [
      video(
        {
          startSeconds: 0,
          endSeconds: shape.own,
          segments: [
            {
              startSeconds: shape.segment,
              loopStartSeconds: shape.loop,
              endSeconds: d,
            },
          ],
        },
        "A clip with one view to its file's end.",
      ),
    ],
  },
  back: {
    items: ({ video, shape }) => [
      video(
        {
          startSeconds: shape.back,
          loopCount: 1,
          segments: [
            {
              startSeconds: shape.backFirst[0],
              endSeconds: shape.backFirst[1],
            },
            {
              startSeconds: shape.backStart,
              loopStartSeconds: shape.backLoop,
              endSeconds: shape.back,
            },
          ],
        },
        "A counted clip held at its file's end, with two views inside it.",
      ),
    ],
  },
  menu: {
    items: (on) => CASES.back.items(on),
  },
  free: {
    loopsFromZero: true,
    wraps: 3,
    budgetMs: 30000,
    items: ({ video, line }) => [video({}, "A clip with no range."), line()],
  },
  nextdown: {
    wraps: 3,
    budgetMs: 20000,
    items: ({ video, line, d, shape }) => [
      video(
        {
          startSeconds: shape.start,
          loopStartSeconds: shape.loop,
          endSeconds: nextDown(d),
        },
        "A range ending a float step below the duration.",
      ),
      line(),
    ],
  },
};

/** The demo copy for `ext` and `kind`: its clip, poster and case items. */
function buildFolder(ext, kind) {
  const dir = join(scenarioRoot, `fileend-${ext}-${kind}`);
  rmSync(dir, { recursive: true, force: true });
  cpSync(demoDir, dir, { recursive: true });
  const clip = `fe-clip.${ext}`;
  const d = CONTAINERS[ext].seconds;
  const ff = (...args) =>
    execFileSync("ffmpeg", ["-loglevel", "error", "-y", ...args], {
      stdio: "pipe",
    });
  ff(
    "-f",
    "lavfi",
    "-i",
    `testsrc2=s=320x180:r=25:d=${d}`,
    ...CONTAINERS[ext].codec,
    "-pix_fmt",
    "yuv420p",
    "-an",
    join(dir, clip),
  );
  ff("-i", join(dir, clip), "-frames:v", "1", join(dir, "fe-poster.jpg"));
  const video = (extra, text) => ({
    id: "fe-video",
    type: "video",
    file: clip,
    poster: "fe-poster.jpg",
    durationSeconds: d,
    ...extra,
    text,
  });
  const line = () => ({ id: "fe-line", type: "text", text: "A line over it." });
  const manifest = JSON.parse(readFileSync(join(dir, "manifest.json"), "utf8"));
  manifest.items.push(
    { id: "fe-pre", type: "image", file: "after-start.jpg", text: "Before." },
    ...CASES[kind].items({ video, line, d, shape: SHAPES[d] }),
    { id: "fe-after", type: "image", file: "after-start.jpg", text: "After." },
  );
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return dir;
}

// In the page: every `ms` (30 by default) the item on screen and the stage
// video's time, paused and seeking state; restarted by each call.
const START_LOG = (ms = 30) => {
  if (window.__feLog) clearInterval(window.__feLog.timer);
  const log = { reads: [] };
  window.__feLog = log;
  log.timer = setInterval(() => {
    const v = document.getElementById("visual-video");
    const shown = v?.isConnected === true && v.style.display !== "none";
    log.reads.push({
      at: performance.now(),
      item: document.getElementById("stage")?.getAttribute("data-item"),
      v: shown ? v.currentTime : null,
      paused: shown ? v.paused : null,
      seeking: shown ? v.seeking : null,
      segment: document.getElementById("stage")?.getAttribute("data-segment"),
    });
  }, ms);
};
const READ_LOG = () => window.__feLog.reads;
const ON_ITEM = (id) =>
  document.getElementById("stage")?.getAttribute("data-item") === id;

/**
 * The wraps of the video in `reads` (on the case's item): `good` those
 * leaving from the file's end (`fromEnd` or later) and landing on
 * `loopStart`, `bad` any other.
 */
function wrapsOf(reads, loopStart, fromEnd) {
  const on = reads.filter((r) => r.item === "fe-video" && r.v !== null);
  const good = [];
  const bad = [];
  for (let i = 1; i < on.length; i += 1) {
    const [from, to] = [on[i - 1].v, on[i].v];
    if (to >= from - 0.5) continue;
    const wrap = { at: Math.round(on[i].at), from, to };
    if (from >= fromEnd && to >= loopStart - 0.05 && to <= loopStart + 0.6) {
      good.push(wrap);
    } else {
      bad.push(wrap);
    }
  }
  return { good, bad };
}

/** How long (ms) the video's time has stood still at the end of `reads`. */
function stillFor(reads) {
  const on = reads.filter((r) => r.v !== null);
  const last = on.at(-1);
  if (last === undefined) return 0;
  let since = last.at;
  for (let i = on.length - 1; i >= 0 && on[i].v === last.v; i -= 1) {
    since = on[i].at;
  }
  return last.at - since;
}

const r3 = (x) => (x === null ? null : Math.round(x * 1000) / 1000);

/**
 * From `fe-pre`, Space to the `back` / `menu` item and wait out its one
 * pass, held paused at the file's end (past `held`). The frame callback can
 * pause it a moment before the engine reaches its end (about 0.01 s before
 * it, `ended` false), where play() plays on without a restart from 0: then
 * sought to its duration, paused there, it is ended, the state WebKit's
 * own end leaves it in. Returns its time, `paused`, `ended` and whether it
 * was sought.
 */
async function holdAtEnd(page, cdp, held) {
  await page.waitForFunction(ON_ITEM, { timeout: 5000 }, "fe-pre");
  await pressSpace(cdp);
  await page.waitForFunction(ON_ITEM, { timeout: 3000 }, "fe-video");
  return page.evaluate(async (heldAt) => {
    const until = (test, ms) =>
      new Promise((resolve) => {
        const begin = performance.now();
        const look = () => {
          if (test()) resolve(true);
          else if (performance.now() - begin > ms) resolve(false);
          else setTimeout(look, 20);
        };
        look();
      });
    const el = () => document.getElementById("visual-video");
    await until(() => el()?.paused && el().currentTime >= heldAt, 8000);
    await new Promise((r) => setTimeout(r, 400));
    const v = el();
    if (v === null) return null;
    const sought = v.paused && !v.ended;
    if (sought) {
      v.currentTime = v.duration;
      await until(() => !v.seeking && v.ended, 3000);
    }
    return { v: v.currentTime, paused: v.paused, ended: v.ended, sought };
  }, held);
}

/**
 * The `back` case: held at the file's end after its one pass, Left steps to
 * the last segment, which plays from its start and loops (Phase 50 item 4).
 */
async function runBack({ check, open }, ext, folder) {
  const shape = SHAPES[CONTAINERS[ext].seconds];
  const { page, cdp } = await open(`${ext}-back`, {
    folder,
    closeHelp: true,
    hash: "#start=fe-pre",
  });
  const heldAt = await holdAtEnd(page, cdp, shape.held);
  const held = heldAt?.paused === true && heldAt.ended === true;
  await page.evaluate(START_LOG, 20);
  await sleep(100);
  await pressNavKey(cdp, "ArrowLeft", 37);
  // From the step's seek on (the first read off the file's end): the reads
  // of the segment, and its wraps.
  const afterStep = (reads) => {
    const on = reads.filter((r) => r.item === "fe-video" && r.v !== null);
    const i = on.findIndex((r) => r.v < shape.fromEnd);
    return i < 0 ? [] : on.slice(i);
  };
  const wrapsIn = (on) => {
    const wraps = [];
    for (let i = 1; i < on.length; i += 1) {
      if (on[i].v < on[i - 1].v - 0.5) {
        wraps.push([Math.round(on[i].at), r3(on[i - 1].v), r3(on[i].v)]);
      }
    }
    return wraps;
  };
  const begin = Date.now();
  let on = [];
  for (;;) {
    await sleep(300);
    on = afterStep(await page.evaluate(READ_LOG));
    const span = on.length > 0 ? on.at(-1).at - on[0].at : 0;
    if (span >= 1500 && wrapsIn(on).length > 0) break;
    if (Date.now() - begin > 6000) break;
  }
  const span = on.length > 0 ? on.at(-1).at - on[0].at : 0;
  const low = on.filter((r) => r.v < shape.backStart - 0.05);
  const wraps = wrapsIn(on);
  const loops = wraps.filter(
    ([, from, to]) =>
      from >= shape.back - 0.2 &&
      to >= shape.backLoop - 0.05 &&
      to <= shape.backLoop + 0.6,
  );
  check(
    `${ext}, Left from a counted video held at its file's end: the last segment plays from its start (${shape.backStart} s), never lower, then loops from ${shape.backLoop} s`,
    held &&
      span >= 1500 &&
      low.length === 0 &&
      loops.length > 0 &&
      loops.length === wraps.length &&
      on.at(-1)?.segment === "2/2",
    {
      held: heldAt && { ...heldAt, v: r3(heldAt.v) },
      spanMs: Math.round(span),
      first: on.slice(0, 3).map((r) => [r3(r.v), r.paused, r.seeking]),
      min: on.length > 0 ? r3(Math.min(...on.map((r) => r.v))) : null,
      low: low.slice(0, 4).map((r) => [Math.round(r.at), r3(r.v)]),
      wraps: wraps.slice(0, 4),
      segment: on.at(-1)?.segment ?? null,
    },
  );
}

/**
 * The `menu` case: held ended at the file's end after its one pass, the
 * Esc screen and then the branch map each open and close over it; after
 * each close it stays held there (Phase 50 item 5).
 */
async function runMenu({ check, open }, ext, folder) {
  const shape = SHAPES[CONTAINERS[ext].seconds];
  const { page, cdp } = await open(`${ext}-menu`, {
    folder,
    closeHelp: true,
    hash: "#start=fe-pre",
  });
  const heldAt = await holdAtEnd(page, cdp, shape.held);
  const held = heldAt?.paused === true && heldAt.ended === true;
  const screens = [
    ["the Esc screen", pressEscape, HELP_OPEN, pressEscape, HELP_CLOSED],
    ["the branch map", pressM, MAP_OPEN, pressEscape, MAP_CLOSED],
  ];
  for (const [what, openKey, isOpen, closeKey, isClosed] of screens) {
    await openKey(cdp);
    const opened = await page.waitForFunction(isOpen, { timeout: 3000 }).then(
      () => true,
      () => false,
    );
    await sleep(300);
    await closeKey(cdp);
    const closed = await page.waitForFunction(isClosed, { timeout: 3000 }).then(
      () => true,
      () => false,
    );
    await page.evaluate(START_LOG, 20);
    await sleep(2000);
    const reads = await page.evaluate(READ_LOG);
    const off = reads.filter(
      (r) =>
        r.v === null ||
        r.paused !== true ||
        Math.abs(r.v - (heldAt?.v ?? Number.NaN)) > 0.01,
    );
    const moved = reads.filter(
      (r) => r.item !== "fe-video" || r.segment !== null,
    );
    check(
      `${ext}, a counted video held at its file's end: ${what} opened and closed over it, it stays paused at the end and the item stays on screen`,
      held &&
        opened &&
        closed &&
        reads.length >= 50 &&
        off.length === 0 &&
        moved.length === 0,
      {
        held: heldAt && { ...heldAt, v: r3(heldAt.v) },
        opened,
        closed,
        reads: reads.length,
        off: off.slice(0, 4).map((r) => [r3(r.v), r.paused, r.seeking]),
        min: reads.length > 0 ? r3(Math.min(...reads.map((r) => r.v))) : null,
        moved: moved.slice(0, 2).map((r) => [r.item, r.segment]),
      },
    );
  }
}

async function runCase({ check, open }, ext, kind) {
  const spec = CASES[kind];
  const shape = SHAPES[CONTAINERS[ext].seconds];
  const loopStart = spec.loopsFromZero ? 0 : shape.loop;
  const folder = buildFolder(ext, kind);
  if (kind === "back") return runBack({ check, open }, ext, folder);
  if (kind === "menu") return runMenu({ check, open }, ext, folder);
  const counted = kind === "counted" || kind === "startat";
  const { page, cdp } = await open(`${ext}-${kind}`, {
    folder,
    closeHelp: true,
    hash: kind === "startat" ? "#start=fe-video" : "#start=fe-pre",
  });
  if (kind === "startat") {
    await page.waitForFunction(ON_ITEM, { timeout: 5000 }, "fe-video");
    await page.evaluate(START_LOG);
  } else {
    await page.waitForFunction(ON_ITEM, { timeout: 5000 }, "fe-pre");
    await page.evaluate(START_LOG);
    await pressSpace(cdp);
    await page.waitForFunction(ON_ITEM, { timeout: 3000 }, "fe-video");
  }
  if (counted) await pressA(cdp);
  let stepped = true;
  if (kind === "segment") {
    // Its own pass (0 to `own`) holds at its end; Space steps to the view.
    stepped = await page
      .waitForFunction(
        (own) => {
          const v = document.getElementById("visual-video");
          return v?.paused && v.currentTime >= own - 0.1;
        },
        { timeout: 6000, polling: 30 },
        shape.own,
      )
      .then(
        () => true,
        () => false,
      );
    await page.evaluate(START_LOG);
    await pressSpace(cdp);
  }
  const begin = Date.now();
  let reads = [];
  for (;;) {
    await sleep(300);
    reads = await page.evaluate(READ_LOG);
    const { good, bad } = wrapsOf(reads, loopStart, shape.fromEnd);
    if (bad.length > 0) break;
    if (counted) {
      if (reads.at(-1)?.item === "fe-after") break;
    } else if (good.length >= spec.wraps) {
      // Landed and playing on after the last wrap.
      const last = reads.at(-1);
      if (last.v !== null && last.v > loopStart + 0.3) break;
    }
    // Stuck on a frame (not a counted hold) for 3 s: it will not wrap.
    if (!counted && stillFor(reads) > 3000) break;
    if (Date.now() - begin > spec.budgetMs) break;
  }
  const { good, bad } = wrapsOf(reads, loopStart, shape.fromEnd);
  const last = reads.filter((r) => r.v !== null).at(-1) ?? null;
  const evidence = {
    stepped,
    good: good.map((w) => [w.at, r3(w.from), r3(w.to)]),
    bad: bad.slice(0, 4).map((w) => [w.at, r3(w.from), r3(w.to)]),
    last: last && { item: last.item, v: r3(last.v), paused: last.paused },
    stillMs: Math.round(stillFor(reads)),
  };
  if (counted) {
    // Its last read on the item: held paused at the end, for a while.
    const onItem = reads.filter((r) => r.item === "fe-video" && r.v !== null);
    const held = onItem.at(-1) ?? null;
    let heldMs = 0;
    for (let i = onItem.length - 1; i >= 0; i -= 1) {
      if (!onItem[i].paused || onItem[i].v < shape.fromEnd) break;
      heldMs = held.at - onItem[i].at;
    }
    const movedOn = reads.at(-1)?.item === "fe-after";
    const how = kind === "startat" ? ", opened by #start= on a first load" : "";
    check(
      `${ext}, counted loopCount 3 to the file's end${how}: 2 wraps to its loop start, then held paused at the end, then the machine moves on`,
      good.length === 2 &&
        bad.length === 0 &&
        held !== null &&
        held.paused === true &&
        held.v >= shape.fromEnd &&
        heldMs >= 500 &&
        movedOn,
      {
        ...evidence,
        held: held && r3(held.v),
        heldMs: Math.round(heldMs),
        movedOn,
      },
    );
    return;
  }
  const what = {
    chain: "a chain range to the file's end",
    segment: "a last segment to the file's end, stepped by Space",
    free: "a chain with no range",
    nextdown: "a chain range ending a float step below the duration",
  }[kind];
  check(
    `${ext}, ${what}: ${spec.wraps} wraps from the file's end to its loop start (${loopStart} s)`,
    stepped && good.length >= spec.wraps && bad.length === 0,
    evidence,
  );
}

export const parts = Object.keys(CONTAINERS).flatMap((ext) =>
  Object.keys(CASES).map((kind) => {
    const part = (ctx) => runCase(ctx, ext, kind);
    Object.defineProperty(part, "name", { value: `${ext}-${kind}` });
    return part;
  }),
);
