// Long choice lists (docs/progress.md, "long choice lists"): a decision
// with 13 routes at the default 800x600 viewport. The panel fits the
// window (title, hint and play-all status visible, the rows scrolling
// inside the list), the 13th row can be scrolled into view by the wheel
// over the list and clicked, the keyboard reaches it with ArrowDown and
// picks it with Enter, and a wheel walk back onto the screen scrolls its
// highlighted route into view. The wheel over the overflowing list scrolls
// it and walks nothing; elsewhere on the screen it walks as before.
//
// The content is its own small folder, built here from the demo's images:
// the demo fixture keeps its two-route decisions, which every other
// scenario counts on. Screenshots land in .tmp/choice-overflow/.
//
// Pictures on choice rows (docs/plan.md Phase 61 item 7), the parts
// `pictured` and `picturedLanguages`, on a folder of their own built from
// the demo's images: a three-route decision whose rows each draw a
// picture between the number and the label, and a later decision mixing
// pictured and plain rows. Each row shows its picture, loaded, in a frame
// of one size with the labels lined up; a digit and the arrows with Enter
// pick a pictured row; Play all routes marks and picks one; the seen
// marker shows beside a picture; at 600 wide the label keeps its room; a
// German language file swaps one route's picture; right to left (an
// Arabic system) the number, picture and label run from the right; a plain
// row in a pictured choice keeps the column, its label in line. Their
// screenshots land in .tmp/choice-pictures/.
//
// The route pill never covers a choice screen (docs/progress.md): route 13
// is one item long, so the decision re-opens while its "Route: …" pill
// still shows; the pill goes as the choice opens. Its screenshot lands in
// .tmp/flash-choice/. The pill's first message is queued on a 0 ms timer
// and holds only until the next key, so a sampled read can land before it
// shows (and a Space sent then re-opens the choice, which rightly drops it
// unshown): a page-side recorder (PILL_RECORDER) logs every pill and choice
// change instead, and the check waits for the pill before the Space.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import {
  CHOICE_OPEN,
  clickCenter,
  demoDir,
  pressDigit,
  pressEnter,
  pressKey,
  pressSpace,
  repoRoot,
  sleep,
  WHEEL_GAP_MS,
  WHEEL_PX,
} from "./harness.mjs";

export const title =
  "a 13-route decision at 800x600: fits, scrolls, clicks and keys reach every row; pictures on choice rows";

const ROUTES = 13;
const folder = join(dirname(demoDir), "demo-choicelist");
const shots = join(repoRoot, ".tmp", "choice-overflow");
const flashShots = join(repoRoot, ".tmp", "flash-choice");

const LEAD_TEXT =
  "A long decision comes next: thirteen routes in a small window.";
const DECIDE_TEXT = "Thirteen routes: more than the digits 1-9 reach.";
const routeText = (n) => `Route ${n} ran: the reader picked it.`;
const PROMPT = "Which of the thirteen routes?";

/** The 13-route manifest, on the demo's own images. */
function buildFolder() {
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(folder, { recursive: true });
  cpSync(demoDir, folder, { recursive: true });
  const routes = Array.from({ length: ROUTES }, (_, i) => i + 1);
  const manifest = {
    schemaVersion: 1,
    storyId: "kinetic-choicelist",
    title: "Kinetic long choice",
    width: 960,
    height: 540,
    items: [
      { id: "lead", type: "image", file: "intro-title.jpg", text: LEAD_TEXT },
      {
        id: "decide",
        type: "image",
        file: "branch-decide.jpg",
        text: DECIDE_TEXT,
      },
      ...routes.map((n) => ({
        id: `r${n}`,
        type: "image",
        file: "route1-start.jpg",
        text: routeText(n),
      })),
    ],
    branches: [
      {
        id: "wide",
        after: "decide",
        prompt: PROMPT,
        routes: routes.map((n) => ({
          id: `route${n}`,
          label: `Route ${n}: a label as long as a real game's menu line`,
          start: `r${n}`,
          end: `r${n}`,
        })),
      },
    ],
  };
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
}

// The panel as laid out: boxes of the title, status, hint, list and rows.
const READ_LAYOUT = () => {
  const box = (el) => {
    if (el === null || el.hidden) return null;
    const r = el.getBoundingClientRect();
    return { top: r.top, bottom: r.bottom, left: r.left, right: r.right };
  };
  const list = document.querySelector(".choice-list");
  const panel = document.getElementById("choice");
  return {
    open: panel !== null && !panel.hidden,
    vw: window.innerWidth,
    vh: window.innerHeight,
    title: box(document.querySelector(".choice-title")),
    auto: box(document.querySelector(".choice-auto")),
    hint: box(document.querySelector(".choice-hint")),
    hintText: document.querySelector(".choice-hint")?.textContent ?? null,
    list: box(list),
    scrollTop: list?.scrollTop ?? 0,
    overflows: list !== null && list.scrollHeight > list.clientHeight,
    rows: Array.from(document.querySelectorAll(".choice-row")).map((el) => ({
      idx: el.getAttribute("data-choice-idx"),
      cursor: el.classList.contains("choice-cursor"),
      next: el.classList.contains("choice-next"),
      rect: box(el),
    })),
    text: document.getElementById("overlay-text")?.textContent ?? "",
    // the #flash pill while it is on screen (not yet faded out)
    flash: (() => {
      const pill = document.getElementById("flash");
      return pill === null || pill.style.opacity === "0" ? null : box(pill);
    })(),
  };
};

const inViewport = (r, l) =>
  r !== null &&
  r.top >= 0 &&
  r.left >= 0 &&
  r.bottom <= l.vh &&
  r.right <= l.vw;
const inside = (r, outer) =>
  r !== null &&
  outer !== null &&
  r.top >= outer.top - 0.5 &&
  r.bottom <= outer.bottom + 0.5;
/** A row is reachable: inside the list's visible box and the viewport. */
const rowShown = (l, idx) => {
  const row = l.rows.find((r) => r.idx === String(idx));
  return (
    row !== undefined && inside(row.rect, l.list) && inViewport(row.rect, l)
  );
};
const overlaps = (a, b) =>
  a !== null &&
  b !== null &&
  a.left < b.right &&
  b.left < a.right &&
  a.top < b.bottom &&
  b.top < a.bottom;
/** The panel's boxes the #flash pill overlaps: title, hint, shown rows. */
const pillCovers = (l) =>
  [
    ["title", l.title],
    ["hint", l.hint],
    ["auto", l.auto],
    ...l.rows
      .filter((r) => inside(r.rect, l.list))
      .map((r) => [`row ${r.idx}`, r.rect]),
  ]
    .filter(([, r]) => overlaps(l.flash, r))
    .map(([name]) => name);

/** The fixed parts sit in the window, apart from the list, in order. */
const panelFits = (l) =>
  inViewport(l.title, l) &&
  inViewport(l.hint, l) &&
  inViewport(l.list, l) &&
  (l.auto === null || inViewport(l.auto, l)) &&
  l.title.bottom <= l.hint.top &&
  l.hint.bottom <= l.list.top;

const layout = (page) => page.evaluate(READ_LAYOUT);

// Page-side log of the #flash pill and the choice panel: each mutation
// batch (run before the next paint) records what changed, with
// performance.now(), and flags a batch that ends with the choice open and
// a pill still on it. `window.__pillLog` is read back by the check.
const PILL_RECORDER = () => {
  const log = { events: [], covered: [] };
  window.__pillLog = log;
  const now = () => Math.round(performance.now());
  const pill = () => {
    const el = document.getElementById("flash");
    return el === null || el.style.opacity === "0" ? null : el;
  };
  const choiceOpen = () => document.getElementById("choice")?.hidden === false;
  let wasPill = pill() !== null;
  let wasOpen = choiceOpen();
  new MutationObserver(() => {
    const isPill = pill() !== null;
    const isOpen = choiceOpen();
    if (isPill !== wasPill)
      log.events.push([now(), isPill ? "pill" : "no-pill"]);
    if (isOpen !== wasOpen)
      log.events.push([now(), isOpen ? "open" : "closed"]);
    if (isPill && isOpen) log.covered.push(now());
    wasPill = isPill;
    wasOpen = isOpen;
  }).observe(document.body, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ["style", "hidden"],
  });
};
const PILL_SHOWN = () => document.getElementById("flash") !== null;
const pressDown = (cdp) => pressKey(cdp, "ArrowDown", "ArrowDown", 40, "");

const wheelAt = async (cdp, x, y, up) => {
  await cdp.send("Input.dispatchMouseEvent", {
    type: "mouseWheel",
    x: Math.round(x),
    y: Math.round(y),
    deltaX: 0,
    deltaY: up ? -WHEEL_PX : WHEEL_PX,
  });
  await sleep(WHEEL_GAP_MS + 80); // the smooth scroll settles too
};

async function waitFor(page, fn, arg, timeout = 3000) {
  try {
    await page.waitForFunction(fn, { timeout }, arg);
    return true;
  } catch {
    return false;
  }
}
const ON_TEXT = (t) =>
  (document.getElementById("overlay-text")?.textContent ?? "") === t;

/** From the lead, Space onto `decide` and Space again fires the decision. */
async function fireDecision(page, cdp) {
  await pressSpace(cdp);
  const onDecide = await waitFor(page, ON_TEXT, DECIDE_TEXT);
  await pressSpace(cdp);
  const opened = await waitFor(page, CHOICE_OPEN);
  await sleep(150);
  return onDecide && opened;
}

async function longList({ check, open }) {
  buildFolder();
  mkdirSync(shots, { recursive: true });
  mkdirSync(flashShots, { recursive: true });
  const last = ROUTES - 1;

  // ------------------------------------------------------------------
  // Session "manual": play-all off; mouse, keyboard and wheel.
  // ------------------------------------------------------------------
  {
    const { page, cdp } = await open("manual", {
      closeHelp: true,
      manualChoices: true,
      folder,
    });
    const fired = await fireDecision(page, cdp);
    const l0 = await layout(page);
    await page.screenshot({ path: join(shots, "choice-800x600.png") });
    check(
      "at 800x600 the 13-route panel fits the window: title and hint shown above a list that scrolls its rows",
      fired &&
        l0.vw === 800 &&
        l0.vh === 600 &&
        l0.rows.length === ROUTES &&
        panelFits(l0) &&
        l0.overflows &&
        l0.hintText === "1-9, arrows and Enter, or click picks a route" &&
        rowShown(l0, 0) &&
        !rowShown(l0, last),
      { fired, l0: { ...l0, rows: l0.rows.length } },
    );

    // Mouse: the wheel over the list scrolls it (no walk) until the 13th
    // row shows; a click on it picks it.
    const center = (r) => [(r.left + r.right) / 2, (r.top + r.bottom) / 2];
    let l = l0;
    for (let i = 0; i < 12 && !rowShown(l, last); i += 1) {
      await wheelAt(cdp, ...center(l.list), false);
      l = await layout(page);
    }
    check(
      "the wheel over the overflowing list scrolls it to the 13th row and walks nothing",
      l.open && l.scrollTop > 0 && rowShown(l, last) && l.text === DECIDE_TEXT,
      { scrollTop: l.scrollTop, text: l.text, open: l.open },
    );
    const row13 = l.rows.find((r) => r.idx === String(last));
    await page.evaluate(PILL_RECORDER);
    await clickCenter(cdp, row13.rect);
    const clicked = await waitFor(page, ON_TEXT, routeText(ROUTES));
    // The route pill is queued as the route starts: wait for it (it holds
    // for ROUTE_PILL_MS) so the Space below lands while it shows.
    const pillShown = await waitFor(page, PILL_SHOWN);
    const afterClick = await layout(page);
    check(
      "a click on the 13th row picks route 13",
      clicked && !afterClick.open,
      { text: afterClick.text, open: afterClick.open },
    );

    // Keyboard: the route ends, the decision re-opens at the top; 13
    // ArrowDowns move the cursor to the 13th row, scrolled into view, and
    // Enter picks it.
    await pressSpace(cdp);
    const reopened = await waitFor(page, CHOICE_OPEN);
    await sleep(150);
    const r0 = await layout(page);
    const pillLog = await page.evaluate(() => window.__pillLog);
    await page.screenshot({ path: join(flashShots, "reopen-800x600.png") });
    const seq = pillLog.events.map(([, e]) => e).join(",");
    check(
      "the route pill showing as a short route re-opens the decision goes with it: nothing covers the title, hint or rows",
      pillShown &&
        afterClick.flash !== null &&
        reopened &&
        // shown after the pick closed the choice, gone by its re-open
        seq === "closed,pill,no-pill,open" &&
        pillLog.covered.length === 0 &&
        r0.flash === null &&
        pillCovers(r0).length === 0,
      {
        pillShown,
        pillBefore: afterClick.flash,
        pillAfter: r0.flash,
        covers: pillCovers(r0),
        pillLog,
      },
    );
    for (let i = 0; i < ROUTES; i += 1) await pressDown(cdp);
    await sleep(150);
    const k = await layout(page);
    await page.screenshot({ path: join(shots, "cursor-800x600.png") });
    const cursorRows = k.rows.filter((r) => r.cursor).map((r) => r.idx);
    check(
      "a re-opened decision starts at the top; 13 ArrowDowns put the cursor on the 13th row, in view",
      reopened &&
        r0.scrollTop === 0 &&
        r0.rows.every((r) => !r.cursor) &&
        JSON.stringify(cursorRows) === JSON.stringify([String(last)]) &&
        rowShown(k, last),
      { reopened, top: r0.scrollTop, cursorRows, scrollTop: k.scrollTop },
    );
    await pressEnter(cdp);
    const keyed = await waitFor(page, ON_TEXT, routeText(ROUTES));
    const afterEnter = await layout(page);
    check("Enter picks the cursor's row: route 13", keyed && !afterEnter.open, {
      text: afterEnter.text,
      open: afterEnter.open,
    });

    // The wheel walks back onto the choice screen (no list under the
    // pointer while route 13 shows): its highlighted route, row 13, is
    // scrolled into view.
    await wheelAt(cdp, 400, 300, true);
    const walked = await waitFor(page, CHOICE_OPEN);
    await sleep(150);
    const w = await layout(page);
    await page.screenshot({ path: join(shots, "walk-800x600.png") });
    const nextRows = w.rows.filter((r) => r.next).map((r) => r.idx);
    check(
      "a wheel walk back onto the screen highlights route 13 and scrolls it into view",
      walked &&
        JSON.stringify(nextRows) === JSON.stringify([String(last)]) &&
        w.scrollTop > 0 &&
        rowShown(w, last),
      { walked, nextRows, scrollTop: w.scrollTop },
    );

    // Over the list the wheel scrolls; over the title it walks on back.
    await wheelAt(cdp, ...center(w.list), true);
    const s = await layout(page);
    await wheelAt(cdp, ...center(s.title), true);
    const backed = await waitFor(page, ON_TEXT, DECIDE_TEXT);
    const b = await layout(page);
    check(
      "on the walked screen the wheel over the list scrolls it; over the title it walks back to the decision's item",
      s.open &&
        s.scrollTop < w.scrollTop &&
        s.text === w.text &&
        backed &&
        !b.open,
      { listScroll: [w.scrollTop, s.scrollTop], text: b.text, open: b.open },
    );
  }

  // ------------------------------------------------------------------
  // Session "playall": the countdown's status line and bar stay shown
  // with the long list, and the next pick is in view.
  // ------------------------------------------------------------------
  {
    const { page, cdp } = await open("playall", { closeHelp: true, folder });
    const fired = await fireDecision(page, cdp);
    const l = await layout(page);
    await page.screenshot({ path: join(shots, "playall-800x600.png") });
    const next = l.rows.find((r) => r.next);
    check(
      "under play-all the status line and bar show with the 13 rows, the panel fits, and the next pick is in view",
      fired &&
        l.auto !== null &&
        panelFits(l) &&
        l.overflows &&
        next !== undefined &&
        rowShown(l, Number(next.idx)),
      { fired, auto: l.auto, next: next?.idx, hint: l.hintText },
    );
  }
}

// ----------------------------------------------------------------------
// Pictures on choice rows (docs/plan.md Phase 61 item 7)
// ----------------------------------------------------------------------

const picturesFolder = join(dirname(demoDir), "demo-choicepictures");
const pictureShots = join(repoRoot, ".tmp", "choice-pictures");
const P_LEAD = "A walk begins at the edge of the village.";
const P_DECIDE = "Three paths leave the square.";
const P_PROMPT = "Where does the walk lead?";
const P_AFTER = "The paths meet again at the well.";
const P_ROUTES = [
  ["forest", "Into the forest", "route1-start.jpg", "Pines close in overhead."],
  [
    "harbour",
    "Down to the harbour",
    "route2-start.jpg",
    "Boats knock at the pier.",
  ],
  ["tower", "Up the old tower", "branch-title.jpg", "The stairs wind upwards."],
];
const GERMAN_HARBOUR = "lang/de/media/harbour-de.jpg";
const MIXED_PROMPT = "What do you take home?";
const MIXED = [
  ["shell", "A shell", "route1-start.jpg"],
  ["nothing", "Nothing at all", null],
  ["stone", "A smooth stone", "branch-title.jpg"],
];

/** The pictured folder: `path` (three pictured routes), then `mixed`. */
function buildPicturesFolder() {
  rmSync(picturesFolder, { recursive: true, force: true });
  mkdirSync(picturesFolder, { recursive: true });
  cpSync(demoDir, picturesFolder, { recursive: true });
  const image = (id, file, text) => ({ id, type: "image", file, text });
  const manifest = {
    schemaVersion: 1,
    storyId: "kinetic-choice-pictures",
    title: "Kinetic choice pictures",
    width: 960,
    height: 540,
    languages: ["de"],
    items: [
      image("lead", "intro-title.jpg", P_LEAD),
      image("decide", "branch-decide.jpg", P_DECIDE),
      ...P_ROUTES.map(([id, , file, text]) => image(`r-${id}`, file, text)),
      image("after", "after-start.jpg", P_AFTER),
      ...MIXED.map(([id, label]) =>
        image(`m-${id}`, "text-bare.jpg", `You chose: ${label}.`),
      ),
    ],
    branches: [
      {
        id: "path",
        after: "decide",
        prompt: P_PROMPT,
        routes: P_ROUTES.map(([id, label, picture]) => ({
          id,
          label,
          picture,
          start: `r-${id}`,
          end: `r-${id}`,
          ...(id === "tower" ? {} : { result: "return" }),
        })),
        continuingRoute: "tower",
        continueAt: "after",
      },
      {
        id: "mixed",
        after: "after",
        prompt: MIXED_PROMPT,
        routes: MIXED.map(([id, label, picture]) => ({
          id,
          label,
          ...(picture === null ? {} : { picture }),
          start: `m-${id}`,
          end: `m-${id}`,
        })),
      },
    ],
  };
  const json = JSON.stringify(manifest, null, 2);
  writeFileSync(join(picturesFolder, "manifest.json"), json);
  writeFileSync(
    join(picturesFolder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  // German draws its own harbour picture (Phase 61 item 6's `files`).
  mkdirSync(join(picturesFolder, "lang", "de", "media"), { recursive: true });
  cpSync(
    join(picturesFolder, "chain-still.jpg"),
    join(picturesFolder, GERMAN_HARBOUR),
  );
  const german = JSON.stringify(
    {
      language: "de",
      name: "Deutsch",
      decisions: {
        path: {
          prompt: { text: "Wohin führt der Weg?" },
          routes: {
            forest: { text: "In den Wald" },
            harbour: { text: "Hinunter zum Hafen" },
            tower: { text: "Auf den alten Turm" },
          },
        },
      },
      files: { "route2-start.jpg": GERMAN_HARBOUR },
    },
    null,
    2,
  );
  writeFileSync(join(picturesFolder, "lang", "de.json"), german);
  writeFileSync(
    join(picturesFolder, "lang", "de.js"),
    `window.KINETIC_LANGUAGES["de"] = ${german};\n`,
  );
}

// Each row as laid out: its boxes (row, number, picture frame, label), its
// picture's src and whether it has loaded, and its marks.
const READ_PICTURED = () => {
  const box = (el) => {
    if (el === null) return null;
    const r = el.getBoundingClientRect();
    return { top: r.top, bottom: r.bottom, left: r.left, right: r.right };
  };
  const panel = document.getElementById("choice");
  const list = document.querySelector(".choice-list");
  return {
    open: panel !== null && !panel.hidden,
    pictured: panel?.classList.contains("choice-pictured") ?? false,
    dir: document.documentElement.dir || "ltr",
    vw: window.innerWidth,
    vh: window.innerHeight,
    overflows: list !== null && list.scrollHeight > list.clientHeight,
    list: box(list),
    title: box(document.querySelector(".choice-title")),
    auto: (() => {
      const el = document.querySelector(".choice-auto");
      return el === null || el.hidden ? null : box(el);
    })(),
    rows: [...document.querySelectorAll(".choice-row")].map((row) => {
      const img = row.querySelector(".choice-picture img");
      return {
        idx: row.getAttribute("data-choice-idx"),
        label: row.querySelector(".choice-label")?.textContent ?? "",
        seen: row.querySelector(".choice-seen") !== null,
        next: row.classList.contains("choice-next"),
        picked: row.classList.contains("choice-picked"),
        cursor: row.classList.contains("choice-cursor"),
        empty: row.querySelector(".choice-picture-none") !== null,
        src: img?.getAttribute("src") ?? null,
        loaded: img?.complete === true && img.naturalWidth > 0,
        row: box(row),
        num: box(row.querySelector(".choice-num")),
        frame: box(row.querySelector(".choice-picture")),
        labelBox: box(row.querySelector(".choice-label")),
      };
    }),
    text: document.getElementById("overlay-text")?.textContent ?? "",
  };
};
const readPictured = (page) => page.evaluate(READ_PICTURED);

/** Polls until every pictured row's picture has loaded; the last read. */
async function loadedRows(page, count) {
  await waitFor(
    page,
    (n) => {
      const imgs = [...document.querySelectorAll(".choice-picture img")];
      return (
        imgs.length === n &&
        imgs.every((img) => img.complete && img.naturalWidth > 0)
      );
    },
    count,
    5000,
  );
  return readPictured(page);
}

const near = (a, b, slack = 1) => Math.abs(a - b) <= slack;
const width = (r) => r.right - r.left;
const height = (r) => r.bottom - r.top;
const insideBox = (r, outer) =>
  r !== null &&
  outer !== null &&
  r.left >= outer.left - 0.5 &&
  r.right <= outer.right + 0.5 &&
  r.top >= outer.top - 0.5 &&
  r.bottom <= outer.bottom + 0.5;

/**
 * Left to right: number, then picture frame, then label, each inside its
 * row; right to left the same from the right.
 */
const rowOrder = (row, rtl) =>
  row.frame !== null &&
  insideBox(row.frame, row.row) &&
  insideBox(row.num, row.row) &&
  (rtl
    ? row.frame.right <= row.num.left && row.labelBox.right <= row.frame.left
    : row.num.right <= row.frame.left && row.frame.right <= row.labelBox.left);

/** Every frame one size and every label starting at one edge. */
const linedUp = (rows, rtl) =>
  rows.every(
    (r) =>
      near(width(r.frame), width(rows[0].frame)) &&
      (rtl
        ? near(r.labelBox.right, rows[0].labelBox.right)
        : near(r.labelBox.left, rows[0].labelBox.left)),
  );

/** From the lead, Space onto `decide` and Space again fires `path`. */
async function firePath(page, cdp) {
  await pressSpace(cdp);
  const onDecide = await waitFor(page, ON_TEXT, P_DECIDE);
  await pressSpace(cdp);
  const opened = await waitFor(page, CHOICE_OPEN);
  return onDecide && opened;
}

async function pictured({ check, open }) {
  buildPicturesFolder();
  mkdirSync(pictureShots, { recursive: true });
  const files = P_ROUTES.map(([, , file]) => file);

  // Play all routes off: the rows, a digit, the seen marker, the arrows.
  {
    const { page, cdp } = await open("pictures-manual", {
      closeHelp: true,
      manualChoices: true,
      folder: picturesFolder,
    });
    const fired = await firePath(page, cdp);
    const l = await loadedRows(page, 3);
    await page.screenshot({ path: join(pictureShots, "manual-800x600.png") });
    check(
      "a three-route choice draws each route's picture on its row, loaded, between the number and the label",
      fired &&
        l.pictured &&
        l.rows.length === 3 &&
        JSON.stringify(l.rows.map((r) => r.src)) === JSON.stringify(files) &&
        l.rows.every((r) => r.loaded && rowOrder(r, false)) &&
        JSON.stringify(l.rows.map((r) => r.label)) ===
          JSON.stringify(P_ROUTES.map(([, label]) => label)),
      { fired, rows: l.rows },
    );
    const frame = l.rows[0].frame;
    check(
      "the frames are one 16:9 size, the labels line up, and the panel fits 800x600 with no scrolling",
      linedUp(l.rows, false) &&
        near(width(frame) / height(frame), 16 / 9, 0.03) &&
        height(frame) >= 40 &&
        !l.overflows &&
        l.rows.every((r) => insideBox(r.row, l.list)) &&
        l.title.top >= 0 &&
        l.list.bottom <= l.vh,
      { frame, overflows: l.overflows, list: l.list, vh: l.vh },
    );

    await pressDigit(cdp, 2);
    const picked = await waitFor(page, ON_TEXT, P_ROUTES[1][3]);
    await pressSpace(cdp); // the route returns: the choice is offered again
    const reopened = await waitFor(page, CHOICE_OPEN);
    const again = await loadedRows(page, 3);
    check(
      "2 picks the pictured row's route; offered again, that row keeps its picture beside its seen marker",
      picked &&
        reopened &&
        again.rows[1].seen &&
        again.rows[1].loaded &&
        again.rows[1].src === files[1] &&
        !again.rows[0].seen,
      { picked, reopened, rows: again.rows },
    );
    await pressDown(cdp);
    await sleep(150);
    const k = await readPictured(page);
    await page.screenshot({ path: join(pictureShots, "cursor-800x600.png") });
    const cursorRows = k.rows.filter((r) => r.cursor).map((r) => r.idx);
    const ring = await page.evaluate(() => {
      const row = document.querySelector(".choice-cursor");
      return row === null ? null : getComputedStyle(row).outlineStyle;
    });
    await pressEnter(cdp);
    const entered = await waitFor(page, ON_TEXT, P_ROUTES[0][3]);
    check(
      "ArrowDown puts the cursor ring on the first pictured row and Enter picks it",
      JSON.stringify(cursorRows) === JSON.stringify(["0"]) &&
        ring !== null &&
        ring !== "none" &&
        entered,
      { cursorRows, ring, entered },
    );

    // 600 wide: the picture gives way, the label keeps its room.
    await page.setViewport({ width: 600, height: 800, deviceScaleFactor: 1 });
    await pressSpace(cdp); // forest returns: offered again
    await waitFor(page, CHOICE_OPEN);
    const n = await loadedRows(page, 3);
    await page.screenshot({ path: join(pictureShots, "narrow-600x800.png") });
    check(
      "at 600 wide each frame takes at most 40% of its row, the label keeps at least 150 px, and every row fits the window",
      n.vw === 600 &&
        n.rows.length === 3 &&
        n.rows.every(
          (r) =>
            r.loaded &&
            rowOrder(r, false) &&
            width(r.frame) <= 0.4 * width(r.row) + 1 &&
            width(r.labelBox) >= 150 &&
            r.row.left >= 0 &&
            r.row.right <= n.vw,
        ) &&
        linedUp(n.rows, false),
      { vw: n.vw, rows: n.rows },
    );
  }

  // Play all routes on: the next pick is marked on a pictured row, then
  // picked there.
  {
    const { page, cdp } = await open("pictures-playall", {
      closeHelp: true,
      folder: picturesFolder,
    });
    const fired = await firePath(page, cdp);
    const l = await loadedRows(page, 3);
    await page.screenshot({ path: join(pictureShots, "playall-800x600.png") });
    const next = l.rows.find((r) => r.next);
    const pickedRow = await waitFor(
      page,
      () => document.querySelector(".choice-row.choice-picked") !== null,
      undefined,
      15000,
    );
    const p = await readPictured(page);
    await page.screenshot({ path: join(pictureShots, "picked-800x600.png") });
    const picked = p.rows.find((r) => r.picked);
    check(
      "under Play all routes the status line shows, the next pick is marked on a pictured row, and the pick lights that row with its picture",
      fired &&
        l.auto !== null &&
        next?.loaded === true &&
        pickedRow &&
        picked !== undefined &&
        picked.idx === next.idx &&
        picked.src === next.src,
      { fired, auto: l.auto, next, picked },
    );
  }
}

async function picturedLanguages({ check, open }) {
  buildPicturesFolder();
  mkdirSync(pictureShots, { recursive: true });

  // German: its file swaps the harbour's picture, the others stay.
  {
    const { page, cdp } = await open("pictures-german", {
      closeHelp: true,
      manualChoices: true,
      languages: ["de-DE", "de"],
      folder: picturesFolder,
    });
    const fired = await firePath(page, cdp);
    const l = await loadedRows(page, 3);
    check(
      "in German the language file's picture replaces the harbour row's, the other rows keep the manifest's",
      fired &&
        JSON.stringify(l.rows.map((r) => r.src)) ===
          JSON.stringify([P_ROUTES[0][2], GERMAN_HARBOUR, P_ROUTES[2][2]]) &&
        l.rows.every((r) => r.loaded) &&
        l.rows[1].label === "Hinunter zum Hafen",
      { fired, rows: l.rows },
    );
  }

  // Right to left: an Arabic system mirrors the row.
  {
    const { page, cdp } = await open("pictures-rtl", {
      closeHelp: true,
      manualChoices: true,
      languages: ["ar"],
      folder: picturesFolder,
    });
    const fired = await firePath(page, cdp);
    const l = await loadedRows(page, 3);
    await page.screenshot({ path: join(pictureShots, "rtl-800x600.png") });
    check(
      "right to left the number, the picture and the label run from the right, the labels lined up at their right edge",
      fired &&
        l.dir === "rtl" &&
        l.rows.length === 3 &&
        l.rows.every((r) => r.loaded && rowOrder(r, true)) &&
        linedUp(l.rows, true),
      { fired, dir: l.dir, rows: l.rows },
    );
  }

  // A pictured choice with a plain row: the plain row keeps the column.
  {
    const { page, cdp } = await open("pictures-mixed", {
      closeHelp: true,
      manualChoices: true,
      folder: picturesFolder,
      hash: "#start=after",
    });
    await waitFor(page, ON_TEXT, P_AFTER);
    await pressSpace(cdp);
    const opened = await waitFor(page, CHOICE_OPEN);
    const l = await loadedRows(page, 2);
    await page.screenshot({ path: join(pictureShots, "mixed-800x600.png") });
    const [shell, nothing, stone] = l.rows;
    check(
      "a plain row among pictured ones draws no picture, keeps the column so its label lines up, and is no taller than it needs",
      opened &&
        l.pictured &&
        l.rows.length === 3 &&
        shell.loaded &&
        stone.loaded &&
        nothing.src === null &&
        nothing.empty &&
        near(nothing.labelBox.left, shell.labelBox.left) &&
        near(nothing.labelBox.left, stone.labelBox.left) &&
        height(nothing.row) < height(shell.row),
      { opened, rows: l.rows },
    );
    await pressDigit(cdp, 2);
    check(
      "2 picks the plain row's route",
      await waitFor(page, ON_TEXT, "You chose: Nothing at all."),
    );
  }
}

export const parts = [longList, pictured, picturedLanguages];
