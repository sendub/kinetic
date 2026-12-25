// The branch map (docs/plan.md Phase 31) on the demo: `m` opens it with a
// "you are here" marker, F switches to Fit, which shows the whole tree, an
// unreached decision is inert, a click on a reached route jumps into it
// (closing the map), a click on a reached decision opens its choice screen
// with the walk's route highlighted, Escape returns to the game, the wheel
// never walks the story behind the map, and `m` over the Esc screen replaces
// it so the next Escape goes back to the game. At an ending's last screen
// (and the end state after it) the marker sits on that ending's end mark;
// Fit fills the view (less a small margin) at any window size, and again
// after a resize while the map is open (as entering or leaving fullscreen
// does); a drag or a double click selects no text. The marker's ring and
// "you are here" label stay inside the view at Full size and at Fit, at the
// story's start and at its end, at 800x600 and 1920x1080. Spoilers (off by
// default): the question and route labels of a decision not reached are
// not in the DOM at all (placeholders instead), a reached decision's routes
// show their labels, S or the header button shows everything without moving
// the tree, and the setting survives a reload. The header is the title and
// its buttons (Spoilers, Newest bookmark, Centre, and the two halves of
// "Full size | Fit", the pressed half the view on show, both hinting F),
// each hinting its key, on one line. Each header button's key hint (no
// native title) shows within a frame of a hover or keyboard focus, below
// the button and inside the window (a bookmark card's delete x's:
// bookmarkmap.scenario.mjs). Phase 35: the nodes are compact (their full
// text in the label and tooltip), and the view's transform is the stage's
// (lines, cards and marker share it). Phase 40: decisions are 52 x 28 and
// route pills 32 x 24 world units, their 13 px figures' digits centred in
// them (ink measured in the page); a read stretch's line paints at its 5
// screen pixels at Fit, Full size and Fit at 3x (measured from screenshot
// pixels, within half a step of --line-px), and a change of scale's restyle
// skips the counts and pill numbers.
//
// Phase 41, two views: Full size is scale exactly 1 with the bands as wide
// as the view (nothing off its sides), and a map taller than the view
// scrolls up and down by the wheel, the scroll bar (its thumb dragged, a
// press on its track paging), a drag of the map (a click still opens a
// card), the up and down arrows, Page Up / Page Down, Home and End, while
// sideways wheel, a pinch, + and -, the left and right arrows, 0 and 1 move
// nothing; Fit does not move at all; the header's halves and F switch
// between them; C and N switch to Full size centred on "you are here" or
// the newest card. The view is remembered: the first open is Full size
// centred on "you are here"; a scrolled place reopens after a close and a
// reload; after C (and after C, a scroll, C again) the next open centres on
// "you are here" wherever the reader has got to; a Fit reopens as a Fit for
// the window now; a bookmark added since makes a Full size open centre on
// "you are here"; a resize keeps what was in the middle of Full size there
// and fits Fit again; after Reset progress the map opens at Full size with
// the marker's ring on the start dot. One look at every scale (Phase 41,
// item 1): on a 220-node tree, where Fit draws node groups from 0.6x and
// merged capsules below, a node at Fit just above and just below 0.6x is the
// same capsule with its figure. Screenshots land in .tmp/branchmap-shots/:
// fit-*.png, spoil-*.png, mark-*.png, simp-*.png, hint-*.png, lines-*.png,
// views-*.png and look-*.png.
//
// Chapters (Phase 61 item 3), on a folder built at run time (three
// chapters, one decision; invented text): a heading on the main line at
// each start, in story order; a click on a reached one lands on its start
// and closes the map, one not reached is inert and reads "Chapter not
// reached" with Spoilers off and its label with them on; hover shows the
// whole of a label the box cuts; a reached heading takes focus and Enter
// continues from it; the Esc screen names the chapter the reader is in
// (inside a route, the one holding its decision), and again after a reload.
// With Spoilers on a chapter not reached shows its label and is a button.
//
// chapterRoutes (Phase 63 item 1, a folder built at run time; invented
// text): chapters as bookmarks. A heading inside the second route sits on
// that route's line and, once its start is seen, a click lands there with
// the route open, Space reading on to the join; a chapter past the old end
// (its previous line read, its own not) is a button and a click lands on
// it; one not reached is inert and reads "Chapter not reached" with
// Spoilers off, and with Spoilers on a click lands on it, and on one inside
// the unread first route with that route opened, Space reading on to the
// join. The Esc screen inside the second route, before its own chapter,
// names the first route's chapter (the last at or before the line in array
// order), and its own once past its start. Phase 63 item 1b: a Spoilers
// jump onto a chapter inside a later decision's route, its `after` line
// unread, leaves that decision reached on the map ("0/2", a button, its
// route partly seen), with Spoilers off too, and a click on it opens its
// choice screen.
//
// heldSpan (Phase 61 item 12, the folder of heldspan.mjs): a decision a
// shared span holds is drawn inside the span's box, right of it on its
// row with its routes below, and the span its `then` names after all of
// that, its box right of the first span's line; the inner decision's
// routes carry their own marks, and a click on one lands in it with the
// route that led into the span still open.
//
// returnLanes (Phase 63 item 12e, the folder of returnlanes.mjs): each way
// back to a choice ends in an arrowhead on the top of its choice's node,
// the nested choice's lane under its enclosing choice's; a hover on a
// route pill lights its whole path (the north road: its nested choice's
// way back, not the south road's) and dims the rest, a hover on a choice
// node lights all its routes, keyboard focus on a pill does the same, and
// moving off or blurring clears it. Screenshots lanes-*.png.
//
// joinDots (Phase 63 item 12g, the demo at its last screen): a join's dot
// only where lines meet (none after "Go on" or 1a, whose sibling routes go
// back), the stretches either side of one with no dot counted as one
// ("Go on" reads 2); a hover on route 1's pill lights on through the
// joins and "Aftermath" to the story's end mark (where the marker sits),
// across a band cut, at 1280x720 and wrapped at 800x600. Screenshots
// joins-*.png.
//
// litShapes (Phase 63 item 12h, the demo played into the red door's "Go
// on"): the line after "Go on" has no break where its join's dot went,
// every stretch on its row meeting the next end to end in its own look up
// to the one join line into the doors' dot, all unseen at the start and
// read then unread after "Go on"; a hover on "Go on", Route 1, the doors'
// choice node and the interlude box, at Full size and Fit, draws every lit
// line, dot, end mark, pill, node and box with its unlit original's
// computed dash pattern, width, caps, fill and box, the hovered node's own
// outline included: only colours and opacity change. Screenshots
// shapes-*.png.
//
// lineHover (Phase 63 item 12i, the demo at its start, Spoilers on): at
// 1280x720, at Full size and Fit, a hover on a line lights the routes
// whose own highlight takes it in, as their pills hovered together (a
// route holding the line's own route inside it giving way to the routes
// inside it), and its tip names them in story order with their choices'
// prompts, cut short: the doors' lone second-route line the blue door,
// the blue lane "Choose again" shares with the interlude the red door, Go
// on, Choose again and the blue door, the line into "Aftermath" Route 1
// with 1a; the main line before any choice nothing, with no tip; every
// lit element keeping its unlit shape (as litShapes); the hit area 5 px
// off a line but not 8; a pill over a line and a heading on one keeping
// their own hover and tip. Screenshots linehover-*.png.
//
// routeLines (Phase 69 item 3, the folder of routelines.mjs: two choices
// that overlap, tested four times): only the three real choices have a node
// and only their seven routes a numbered pill, the nine later parts a plain
// mark; the five routes later scenes depend on have a colour each, no two
// of a choice alike, all side by side where they share the story, 7 px
// apart at Full size, and the ordinary line after the last part; a part is
// inert until its choice is reached, by a click too; a hover on a route's
// pill lights its line alone, first part to last, its tip listing where it
// differs (nothing of a part not reached with Spoilers off); a part's tip
// says whose it is; a line's own hover names its route; the stock question
// is nowhere. partClick: a click on a part another route reads lands on it,
// and the later tests go on by that route. Screenshots routes-*.png.
//
// routeFolds (Phase 69 item 3b, the folder of routelines.mjs with six
// choices made one after another and tested in that order later): where all
// twelve routes would run side by side, the lines of the three choices
// tested next are out and the other three's are one strand under them, in
// no line's colour, at Full size's own scale; the strand's tip says how many
// choices it holds and their questions (hidden with Spoilers off while not
// reached); a hover on the pill of the choice tested last lights one line in
// its colour from its choice to its part, along the strand's place between.
// Screenshots folds-*.png.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
  branch,
  CHOICE_OPEN,
  CONFIG_CONTROL,
  CONFIRM_CONTROL,
  clickCenter,
  currentItemId,
  demoDir,
  HELP_CLOSED,
  HELP_OPEN,
  helpOpen,
  onWebKit,
  openSettings,
  pressB,
  pressDigit,
  pressEnter,
  pressEscape,
  pressKey,
  pressNavKey,
  pressSpace,
  READ_CHOICE,
  READ_MAP_CARDS,
  READ_MAP_VIEW,
  readBookmarks,
  repoRoot,
  showMapView,
  sleep,
  spaceTo,
  wheel,
} from "./harness.mjs";
import {
  buildHeldFolder,
  HELD_FIRE,
  HELD_LABELS,
  HELD_TEXT,
} from "./heldspan.mjs";
import { buildLanesFolder, LANES_LABELS, LANES_TEXT } from "./returnlanes.mjs";
import {
  buildLinesFolder,
  FOLD_CHOICES,
  foldsManifest,
  LINE_LABELS,
  LINES_TEXT,
  SCARF_PROMPT,
  STOCK_PROMPT,
} from "./routelines.mjs";

export const title =
  "branch map: open, here-marker (endings too), Full size scrolling (wheel, scroll bar, drag, keys) and nothing else moving, Fit still, the Full size | Fit button and F, C and N, fit fills and refits on resize, no text selection, jumps, Esc, M over Esc, spoilers, header, instant key hints, remembered view (C rule, reload, resize, layout change), marker on the start after reset, line widths in both views, one look either side of 0.6x, ways back over the top and the hover's lit path, join dots only where lines meet and the hover lit to the next turn, no break where a dot went and a lit path keeping every shape, hover over lines, a line for every route later scenes depend on, a click on a part, and too many of those lines folded into one";

const shots = join(repoRoot, ".tmp", "branchmap-shots");
mkdirSync(shots, { recursive: true });

const pressM = (cdp) => pressKey(cdp, "m", "KeyM", 77, "m");
const pressF = (cdp) => pressKey(cdp, "f", "KeyF", 70, "f");
const pressS = (cdp) => pressKey(cdp, "s", "KeyS", 83, "s");
const pressC = (cdp) => pressKey(cdp, "c", "KeyC", 67, "c");
const pressN = (cdp) => pressKey(cdp, "n", "KeyN", 78, "n");
const pressPlus = (cdp) => pressKey(cdp, "+", "Equal", 187, "+");
const pressMinus = (cdp) => pressKey(cdp, "-", "Minus", 189, "-");

const MAP_OPEN = () => {
  const p = document.getElementById("branchmap");
  return p !== null && !p.hidden;
};
const MAP_CLOSED = () => {
  const p = document.getElementById("branchmap");
  return p === null || p.hidden;
};

// What the map shows, read from the DOM it drew.
const READ_MAP = () => {
  const panel = document.getElementById("branchmap");
  const svg = panel?.querySelector(".map-svg");
  const view = panel?.querySelector(".map-view")?.getBoundingClientRect();
  const world = panel?.querySelector(".map-world");
  const here = panel?.querySelector(".map-here");
  const box = (el) => {
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  };
  // The view's transform: the stage carries it (one transform for the
  // lines, cards and marker; Phase 35), as "x y scale".
  const sv = panel?.querySelector(".map-stage")?.dataset.view;
  const t = sv ? [null, ...sv.split(" ")] : null;
  // The end marks' centres on screen, from the drawn layer's squares.
  const layer = ".map-detail";
  const vr = panel?.querySelector(".map-view")?.getBoundingClientRect();
  const sc = Number(svg?.getAttribute("data-scale") ?? "NaN");
  const ends = [];
  const d = panel?.querySelector(`${layer} .map-end`)?.getAttribute("d") ?? "";
  for (const m of d.matchAll(/M([-\d.e]+) ([-\d.e]+)h14/g))
    if (t && vr)
      ends.push({
        x: vr.x + Number(t[1]) + (Number(m[1]) + 7) * sc,
        y: vr.y + Number(t[2]) + (Number(m[2]) + 7) * sc,
      });
  return {
    open: panel !== null && !panel.hidden,
    scale: sc,
    world: world ? box(world) : null,
    ends,
    tx: t ? Number(t[1]) : Number.NaN,
    ty: t ? Number(t[2]) : Number.NaN,
    view: view ? { x: view.x, y: view.y, w: view.width, h: view.height } : null,
    here: here ? box(here.querySelector(".map-here-dot")) : null,
    decisions: Array.from(panel?.querySelectorAll("[data-d]") ?? []).map(
      (el) => ({
        d: el.getAttribute("data-d"),
        inert: el.classList.contains("map-inert"),
        // A compact node (Phase 35): its full text is in its label.
        text: el.getAttribute("aria-label") ?? "",
        box: box(el),
      }),
    ),
    routes: Array.from(panel?.querySelectorAll("[data-r]") ?? []).map((el) => ({
      r: el.getAttribute("data-r"),
      state: el.getAttribute("data-state"),
      inert: el.classList.contains("map-inert"),
      last: el.classList.contains("map-last"),
      text: el.getAttribute("aria-label") ?? "",
      box: box(el),
    })),
  };
};

const centre = (b) => ({ x: b.x + b.w / 2, y: b.y + b.h / 2 });

// The marker sits on route 2's end mark: the one on route 2's row, or,
// where route 2's line wraps onto the next row (the demo's chapter
// headings lengthen its main line), the end mark that is not the
// story's (the demo has those two).
const onEnding = (m) => {
  const r2 = m.routes.find((r) => r.text.includes("Route 2"));
  const story = m.ends.reduce(
    (a, e) => (a === null || e.x > a.x ? e : a),
    null,
  );
  const mark =
    m.ends.find((e) => Math.abs(e.y - centre(r2.box).y) < 2) ??
    (m.ends.length === 2 ? m.ends.find((e) => e !== story) : undefined);
  return (
    mark !== undefined &&
    m.here !== null &&
    Math.hypot(centre(m.here).x - mark.x, centre(m.here).y - mark.y) < 2
  );
};
// The marker sits on the story's end mark: the last one drawn, as the
// layout (render/mapmodel.ts layOutStrip) lays the main line's end after
// every route's; the demo's main line wraps, so it need not be rightmost.
const onStoryEnd = (m) => {
  const mark = m.ends.at(-1) ?? null;
  return (
    mark !== null &&
    m.here !== null &&
    Math.hypot(centre(m.here).x - mark.x, centre(m.here).y - mark.y) < 2
  );
};
const inside = (b, v) =>
  b.x >= v.x - 1 &&
  b.y >= v.y - 1 &&
  b.x + b.w <= v.x + v.w + 1 &&
  b.y + b.h <= v.y + v.h + 1;

async function mouse(cdp, type, x, y, buttons) {
  await cdp.send("Input.dispatchMouseEvent", {
    type,
    x,
    y,
    button: type === "mouseMoved" && buttons === 0 ? "none" : "left",
    buttons,
    clickCount: type === "mouseMoved" ? 0 : 1,
  });
}

async function click(cdp, x, y) {
  await mouse(cdp, "mouseMoved", x, y, 0);
  await mouse(cdp, "mousePressed", x, y, 1);
  await mouse(cdp, "mouseReleased", x, y, 0);
}

// Each drawn node's box in world units (its rect's bounding box) and its
// figure: type size, horizontal anchor, and how far its digits' ink centre
// sits from the node's centre line (canvas measureText in the node's own
// font; the slash of "1/2" left out, it straddles the digits). A route
// pill's number is in the labels layer, in world units (Phase 40, map
// lines): it is read relative to its pill's place.
const READ_NODE_FIGURES = () =>
  Array.from(
    document.querySelectorAll(
      "#branchmap .map-detail .map-node:not(.map-chapter):not(.map-span)",
    ),
  ).map((node) => {
    const rect = node.querySelector("rect");
    const r = node.getAttribute("data-r");
    const label =
      r === null
        ? null
        : document.querySelector(`#branchmap .map-labels [data-pill="${r}"]`);
    const text = label ?? node.querySelector("text");
    const [, nx, ny] = (node.getAttribute("transform") ?? "")
      .match(/translate\(([-\d.e]+) ([-\d.e]+)\)/)
      .map(Number);
    const at = label === null ? { x: 0, y: 0 } : { x: nx, y: ny };
    const box = rect.getBBox();
    const cs = getComputedStyle(text);
    const ctx = document.createElement("canvas").getContext("2d");
    ctx.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const ink = ctx.measureText(text.textContent.replace("/", ""));
    const baseline = Number(text.getAttribute("y")) - at.y;
    return {
      kind: node.classList.contains("map-dec") ? "decision" : "route",
      w: box.width,
      h: box.height,
      top: box.y,
      fontSize: cs.fontSize,
      anchorX: Number(text.getAttribute("x")) - at.x - (box.x + box.width / 2),
      anchor: cs.textAnchor,
      inkOffset:
        baseline -
        (ink.actualBoundingBoxAscent - ink.actualBoundingBoxDescent) / 2 -
        (box.y + box.height / 2),
      text: text.textContent,
    };
  });

async function openMap(page, cdp) {
  await pressM(cdp);
  await page.waitForFunction(MAP_OPEN, { timeout: 3000 });
  await sleep(60); // one frame for the view
  return page.evaluate(READ_MAP);
}

// Independent parts (each opens its own browser); the runner runs them
// side by side and prints their checks in this order.
export const parts = [
  mainView,
  endings,
  spoilers,
  markerInView,
  header,
  hints,
  fullSize,
  memory,
  lineWidths,
  oneLook,
  chapters,
  chapterRoutes,
  heldSpan,
  returnLanes,
  slowList,
  joinDots,
  litShapes,
  lineHover,
  routeLines,
  partClick,
  routeFolds,
];

async function mainView({ check, open }) {
  const { page, cdp } = await open("main", {
    closeHelp: true,
    manualChoices: true,
  });
  // Tall enough that the whole demo, Route 3 and its doors included, is
  // shorter than the map view at Full size.
  await page.setViewport({ width: 1024, height: 860 });

  // Reach the outer decision and play route 2 (the ending) through.
  await spaceTo(page, cdp, "branch-decide");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "2");
  await sleep(100);
  await spaceTo(page, cdp, "route2-end");
  const before = await currentItemId(page);

  // Open with m: the tree, its marks and the here-marker.
  const map = await openMap(page, cdp);
  const outerNode = map.decisions.find((d) => d.text.startsWith("Demo"));
  // Not reached, so (spoilers off) shown by placeholder, not its question.
  const nestedNode = map.decisions.find((d) => d.inert);
  const route1 = map.routes.find((r) => r.text.includes("Route 1"));
  const route2 = map.routes.find((r) => r.text.includes("Route 2"));
  check(
    "m opens the map with the demo's four decisions and nine routes",
    map.open && map.decisions.length === 4 && map.routes.length === 9,
    { decisions: map.decisions.length, routes: map.routes.length },
  );
  check(
    "marks: outer reached, nested not; route 2 played and the last pick, route 1 unseen",
    outerNode?.inert === false &&
      nestedNode?.inert === true &&
      route2?.state === "played" &&
      route2?.last === true &&
      route1?.state === "unseen" &&
      route1?.inert === false,
    { outerNode, nestedNode, route1, route2 },
  );
  const figures = await page.evaluate(READ_NODE_FIGURES);
  check(
    "nodes are a size up (Phase 40): decisions 52 x 28, route pills 32 x 24, their 13 px figures centred (digits' ink within 0.25 px of the node's centre line)",
    figures.length === 13 &&
      figures.every(
        (f) =>
          (f.kind === "decision"
            ? f.w === 52 && f.h === 28
            : f.w === 32 && f.h === 24) &&
          f.top === -f.h / 2 &&
          f.fontSize === "13px" &&
          f.anchor === "middle" &&
          f.anchorX === 0 &&
          Math.abs(f.inkOffset) <= 0.25,
      ),
    { figures },
  );
  check(
    "the 'you are here' marker is drawn inside the view, on route 2's line",
    map.here !== null &&
      map.view !== null &&
      inside(map.here, map.view) &&
      // On its row right of the pill, or where the line wraps onto the
      // next row, on its ending mark there.
      ((Math.abs(centre(map.here).y - centre(route2.box).y) < 4 &&
        map.here.x > route2.box.x + route2.box.w) ||
        onEnding(map)),
    { here: map.here, route2: route2?.box },
  );
  check(
    "at route 2's last screen the marker sits on route 2's ending mark",
    onEnding(map),
    { here: map.here, ends: map.ends },
  );

  // Full size (Phase 41): scale exactly 1, and the demo, shorter than the
  // view, sits still in it: the wheel, a drag and the scrolling keys move
  // nothing, nor do the old zoom and pan inputs.
  const opened = await page.evaluate(READ_MAP_VIEW);
  const at = centre(map.view);
  for (const [deltaX, deltaY] of [
    [0, -300],
    [0, 300],
    [200, 0],
  ])
    await cdp.send("Input.dispatchMouseEvent", {
      type: "mouseWheel",
      x: at.x,
      y: at.y,
      deltaX,
      deltaY,
    });
  const from = { x: map.view.x + 20, y: map.view.y + map.view.h - 20 };
  await mouse(cdp, "mouseMoved", from.x, from.y, 0);
  await mouse(cdp, "mousePressed", from.x, from.y, 1);
  for (let i = 1; i <= 5; i += 1)
    await mouse(cdp, "mouseMoved", from.x + 30 * i, from.y - 10 * i, 1);
  await mouse(cdp, "mouseReleased", from.x + 150, from.y - 50, 0);
  for (const [key, code] of [
    ["ArrowDown", 40],
    ["PageDown", 34],
    ["End", 35],
    ["ArrowLeft", 37],
  ])
    await pressNavKey(cdp, key, code);
  await pressPlus(cdp);
  await sleep(80);
  const still = await page.evaluate(READ_MAP_VIEW);
  const panned = await page.evaluate(READ_MAP);
  check(
    "m opens the demo at Full size (the Full size half pressed), scale exactly 1, shorter than the view so still: the wheel, a drag, the scrolling keys and + move nothing",
    opened.view === "full" &&
      opened.scale === 1 &&
      opened.bar === null &&
      still.x === opened.x &&
      still.y === opened.y &&
      still.scale === 1,
    { opened, still },
  );
  check(
    "the drag clicked nothing: the map is still open",
    panned.open === true,
  );

  // No text selection: a drag from the map up over the header, a double
  // click on the map and on the header's title select nothing.
  const sel = () => page.evaluate(() => String(window.getSelection()));
  const v0 = panned.view;
  await mouse(cdp, "mouseMoved", v0.x + 300, v0.y + 200, 0);
  await mouse(cdp, "mousePressed", v0.x + 300, v0.y + 200, 1);
  for (let i = 1; i <= 8; i += 1)
    await mouse(cdp, "mouseMoved", v0.x + 300 - 25 * i, v0.y + 200 - 40 * i, 1);
  await mouse(cdp, "mouseReleased", v0.x + 100, v0.y - 120, 0);
  const afterDrag = await sel();
  const dbl = async (x, y) => {
    for (const clickCount of [1, 2]) {
      for (const type of ["mousePressed", "mouseReleased"])
        await cdp.send("Input.dispatchMouseEvent", {
          type,
          x,
          y,
          button: "left",
          buttons: type === "mousePressed" ? 1 : 0,
          clickCount,
        });
    }
    await sleep(60);
    return sel();
  };
  const titleBox = await page.evaluate(() => {
    const r = document.querySelector(".map-title").getBoundingClientRect();
    return { x: r.x + 30, y: r.y + r.height / 2 };
  });
  const afterDblTitle = await dbl(titleBox.x, titleBox.y);
  const afterDblMap = await dbl(v0.x + 10, v0.y + 10);
  // WebKit has only the prefixed property: its userSelect is undefined.
  const userSelect = await page.evaluate((prefixedOnly) => {
    const s = getComputedStyle(document.getElementById("branchmap"));
    return prefixedOnly
      ? [s.webkitUserSelect]
      : [s.userSelect, s.webkitUserSelect];
  }, onWebKit);
  check(
    "dragging or double-clicking on the map selects no text (user-select: none, -webkit- too)",
    afterDrag === "" &&
      afterDblTitle === "" &&
      afterDblMap === "" &&
      userSelect.every((v) => v === "none") &&
      (await page.evaluate(MAP_OPEN)),
    { afterDrag, afterDblTitle, afterDblMap, userSelect },
  );

  // Fit: every node inside the view.
  await pressF(cdp);
  await sleep(60);
  const fit = await page.evaluate(READ_MAP);
  const fitView = await page.evaluate(READ_MAP_VIEW);
  const all = [...fit.decisions, ...fit.routes];
  check(
    "F switches to Fit (its half pressed), the whole tree in the view",
    fitView.view === "fit" &&
      all.length === 13 &&
      all.every((n) => inside(n.box, fit.view)),
    {
      view: fit.view,
      pressed: fitView.view,
      outside: all.filter((n) => !inside(n.box, fit.view)),
    },
  );

  // An unreached decision is inert: a click changes nothing.
  const nestedFit = fit.decisions.find((d) => d.inert);
  const nestedRoute = fit.routes.find((r) => r.inert);
  await click(cdp, centre(nestedFit.box).x, centre(nestedFit.box).y);
  await sleep(80);
  await click(cdp, centre(nestedRoute.box).x, centre(nestedRoute.box).y);
  await sleep(80);
  check(
    "an unreached decision and its routes are inert: clicks leave the map open",
    (await page.evaluate(MAP_OPEN)) && (await currentItemId(page)) === before,
  );

  // Escape closes the map and returns to the game, where it was.
  await pressEscape(cdp);
  await sleep(80);
  check(
    "Escape closes the map back to the game, not the Esc screen",
    (await page.evaluate(MAP_CLOSED)) &&
      !(await helpOpen(page)) &&
      (await currentItemId(page)) === before,
    { item: await currentItemId(page) },
  );

  // A click on a reached route enters it at its first screen and closes.
  // The map reopens in the view it was left in: Fit.
  const again = await openMap(page, cdp);
  const reopenedAt = (await page.evaluate(READ_MAP_VIEW)).view;
  const fitted = await page.evaluate(READ_MAP);
  const r1 = fitted.routes.find((r) => r.text.includes("Route 1"));
  await click(cdp, centre(r1.box).x, centre(r1.box).y);
  await sleep(150);
  check(
    "the map reopens at Fit, as it was left; clicking a reached route there jumps to its first screen and closes the map",
    again.open &&
      reopenedAt === "fit" &&
      (await page.evaluate(MAP_CLOSED)) &&
      (await currentItemId(page)) === "route1-start",
    { reopenedAt, item: await currentItemId(page) },
  );
  // The jump's route pill shows on the story, never over the map: the map
  // closed before it, and reopening the map at once drops it.
  const pillAfterJump = await page.evaluate(
    () => document.getElementById("flash")?.textContent ?? null,
  );
  await openMap(page, cdp);
  const pillOverMap = await page.evaluate(
    () => document.getElementById("flash") !== null,
  );
  await pressEscape(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  check(
    "a jump's route pill shows once the map has closed, and reopening the map drops it",
    (pillAfterJump ?? "").startsWith("Route: Route 1") && !pillOverMap,
    { pillAfterJump, pillOverMap },
  );
  // Reading on from there is plain reading: the nested decision fires.
  await spaceTo(page, cdp, "route1-nest");
  await pressSpace(cdp);
  let nestedFired = true;
  try {
    await page.waitForFunction(CHOICE_OPEN, { timeout: 2000 });
  } catch {
    nestedFired = false;
  }
  const nestedChoice = await page.evaluate(READ_CHOICE);
  check(
    "reading on from the jump reaches the nested decision as usual",
    nestedFired && (nestedChoice.prompt ?? "").startsWith("Nested"),
    nestedChoice.prompt,
  );
  await pressDigit(cdp, "1");
  await sleep(100);

  // The map over a decision click: the outer choice screen, walk route lit.
  await openMap(page, cdp);
  await showMapView(page, cdp, "fit");
  const m3 = await page.evaluate(READ_MAP);
  const outer3 = m3.decisions.find((d) => d.text.startsWith("Demo"));
  await click(cdp, centre(outer3.box).x, centre(outer3.box).y);
  await sleep(150);
  const choice = await page.evaluate(READ_CHOICE);
  check(
    "clicking a reached decision opens its choice screen, the last pick highlighted",
    (await page.evaluate(MAP_CLOSED)) &&
      choice.hidden === false &&
      (choice.prompt ?? "").startsWith("Demo") &&
      choice.rows?.find((r) => r.next)?.label.includes("Route 1") === true,
    choice,
  );

  // The wheel over the open map never walks the story behind it.
  const under = await currentItemId(page);
  const underChoice = await page.evaluate(CHOICE_OPEN);
  await openMap(page, cdp);
  for (let i = 0; i < 4; i += 1) {
    await cdp.send("Input.dispatchMouseEvent", {
      type: "mouseWheel",
      x: 400,
      y: 400,
      deltaX: 0,
      deltaY: i % 2 === 0 ? -120 : 120,
    });
    await sleep(130);
  }
  await pressEscape(cdp);
  await sleep(80);
  check(
    "while the map is open the wheel is the map's: the story stays put",
    (await currentItemId(page)) === under &&
      (await page.evaluate(CHOICE_OPEN)) === underChoice,
    { under, now: await currentItemId(page) },
  );

  // M from the Esc screen replaces it: the next Escape returns to the game.
  await pressEscape(cdp);
  await page.waitForFunction(HELP_OPEN, { timeout: 3000 });
  await pressM(cdp);
  await sleep(80);
  const replaced = (await page.evaluate(MAP_OPEN)) && !(await helpOpen(page));
  await pressEscape(cdp);
  await sleep(80);
  check(
    "M on the Esc screen replaces it with the map; Escape then returns to the game",
    replaced && (await page.evaluate(MAP_CLOSED)) && !(await helpOpen(page)),
    { replaced },
  );

  // Fit fills the map view at any window size, and a resize while the map
  // is open (entering or leaving fullscreen) fits it again.
  // Fills it, or (the compact demo in a big window, Phase 35) stops at
  // the 3x zoom-in limit, centred.
  const fills = (m) => {
    const w = m.world;
    const v = m.view;
    if (w === null || v === null || !inside(w, v)) return false;
    if (Math.max(w.w / v.w, w.h / v.h) > 0.93) return true;
    return (
      Math.abs(m.scale - 3) < 1e-9 &&
      Math.abs(w.x + w.w / 2 - (v.x + v.w / 2)) < 40 &&
      Math.abs(w.y + w.h / 2 - (v.y + v.h / 2)) < 40
    );
  };
  const sized = async (width, height) => {
    await page.setViewport({ width, height });
    await sleep(250);
    return page.evaluate(READ_MAP);
  };
  await page.setViewport({ width: 1280, height: 720 });
  await sleep(100);
  await openMap(page, cdp);
  await showMapView(page, cdp, "fit");
  const fit720 = await page.evaluate(READ_MAP);
  const fit1080 = await sized(1920, 1080);
  await page.screenshot({ path: join(shots, "fit-1920x1080.png") });
  const fit1440 = await sized(2560, 1440);
  await page.screenshot({ path: join(shots, "fit-resized-2560x1440.png") });
  const back720 = await sized(1280, 720);
  await page.screenshot({
    path: join(shots, "fit-resized-back-1280x720.png"),
  });
  check(
    "Fit fills the view at 1280x720 (or stops at the 3x limit, centred), and stays so after resizes to 1920x1080, 2560x1440 and back",
    [fit720, fit1080, fit1440, back720].every(fills) &&
      fit1440.scale >= fit720.scale &&
      back720.scale === fit720.scale &&
      JSON.stringify(back720.world) === JSON.stringify(fit720.world),
    {
      scales: [fit720, fit1080, fit1440, back720].map((m) => m.scale),
      world: [fit720, fit1080, fit1440, back720].map((m) => m.world),
      view: [fit720, fit1080, fit1440, back720].map((m) => m.view),
    },
  );
  // Opened at 2560x1440, F fills it too.
  await pressEscape(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  await page.setViewport({ width: 2560, height: 1440 });
  await sleep(100);
  await openMap(page, cdp);
  await showMapView(page, cdp, "fit");
  const fitBig = await page.evaluate(READ_MAP);
  await page.screenshot({ path: join(shots, "fit-2560x1440.png") });
  check(
    "Fit fills the view (or stops at 3x, centred) when opened at 2560x1440",
    fills(fitBig),
    {
      scale: fitBig.scale,
      world: fitBig.world,
      view: fitBig.view,
    },
  );
  await pressEscape(cdp);
}

// The demo read through with play-all (everything seen but Route 3's
// "Choose again", the route going back, which Play all never takes): at
// the story's
// last screen, and the end state after it, the marker is on the story's
// end mark; back on route 2's last screen (picked from its choice screen),
// on route 2's.
async function endings({ check, open }) {
  const { page, cdp } = await open("endings", { closeHelp: true });
  await page.setViewport({ width: 1280, height: 720 });
  const reached = await spaceTo(page, cdp, "after-end", 80);
  const atEnd = await openMap(page, cdp);
  await pressM(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  await pressSpace(cdp); // the end state: the press stays on the last screen
  await sleep(150);
  const stays = (await currentItemId(page)) === "after-end";
  const endState = await openMap(page, cdp);
  await page.screenshot({ path: join(shots, "fit-here-story-end.png") });
  check(
    "fully seen, at the story's last screen and in the end state the marker sits on the story's end mark",
    reached &&
      stays &&
      atEnd.routes
        .filter((r) => !r.text.includes("Choose again"))
        .every((r) => r.state === "played") &&
      onStoryEnd(atEnd) &&
      onStoryEnd(endState),
    { reached, stays, here: [atEnd.here, endState.here], ends: atEnd.ends },
  );
  await pressM(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  let onChoice = false;
  for (let i = 0; i < 12 && !onChoice; i += 1) {
    await wheel(cdp, true, 1);
    await sleep(80);
    onChoice =
      (await currentItemId(page)) === "branch-decide" &&
      (await page.evaluate(CHOICE_OPEN));
  }
  await pressDigit(cdp, "2");
  await sleep(150);
  await pressSpace(cdp);
  await sleep(150);
  const item2 = await currentItemId(page);
  const atRoute2 = await openMap(page, cdp);
  await page.screenshot({ path: join(shots, "fit-here-route2-end.png") });
  check(
    "fully seen, on route 2's last screen the marker sits on route 2's ending mark",
    onChoice && item2 === "route2-end" && onEnding(atRoute2),
    { onChoice, item2, here: atRoute2.here, ends: atRoute2.ends },
  );
}

// Every question and route label the demo's map could show, and what
// "absent" means: neither the string nor its first 12 characters (a
// truncated label keeps a prefix) anywhere in the panel's markup, which
// holds the SVG text, the aria labels, the titles and the tooltip.
const OUTER = branch("outer");
const NESTED = branch("nested");
const textsOf = (b) => [b.prompt, ...b.routes.map((r) => r.label)];
const READ_SPOIL = (strings) => {
  const panel = document.getElementById("branchmap");
  const html = panel?.outerHTML ?? "";
  const button = panel?.querySelector('[data-act="spoil"]');
  const tools = Array.from(panel?.querySelectorAll(".map-tool") ?? []).map(
    (el) => {
      const r = el.getBoundingClientRect();
      return { x: r.x, y: r.y, w: r.width, h: r.height };
    },
  );
  const head = panel?.querySelector(".map-head")?.getBoundingClientRect();
  const view = panel?.querySelector(".map-view")?.getBoundingClientRect();
  return {
    found: strings.filter(
      (t) => html.includes(t) || html.includes(t.slice(0, 12)),
    ),
    prompts: (html.match(/Decision not reached/g) ?? []).length,
    unseen: (html.match(/Unseen route/g) ?? []).length,
    pressed: button?.getAttribute("aria-pressed") ?? null,
    label: button?.textContent ?? null,
    tools,
    head: head ? { w: head.width, h: head.height } : null,
    viewH: view?.height ?? 0,
    win: { w: window.innerWidth, h: window.innerHeight },
    boxes: Array.from(panel?.querySelectorAll("[data-d],[data-r]") ?? []).map(
      (el) => el.getAttribute("transform"),
    ),
  };
};

async function spoilers({ check, open }) {
  const { page, cdp } = await open("spoilers", {
    closeHelp: true,
    manualChoices: true,
  });
  const all = [...textsOf(OUTER), ...textsOf(NESTED)];
  const read = () => page.evaluate(READ_SPOIL, all);
  const shot = (name) =>
    page.screenshot({ path: join(shots, `spoil-${name}.png`) });

  // Early in the demo, nothing reached: every question and label hidden.
  await page.setViewport({ width: 1920, height: 1080 });
  await sleep(100);
  const early = await openMap(page, cdp);
  const off = await read();
  // Hover a route pill: its tooltip says the placeholder.
  const pill = early.routes.find((r) => r.inert);
  await mouse(cdp, "mouseMoved", centre(pill.box).x, centre(pill.box).y, 0);
  await sleep(80);
  const tip = await page.evaluate(
    () => document.querySelector(".map-tip")?.textContent ?? "",
  );
  const offHover = await read();
  await shot("off-1920x1080");
  await pressF(cdp);
  await sleep(80);
  const offFit = await read();
  check(
    "spoilers off by default: early on, no question or route label is in the map's DOM (tooltip and aria included); placeholders shown",
    off.pressed === "false" &&
      off.label === "Spoilers: Off" &&
      off.found.length === 0 &&
      offHover.found.length === 0 &&
      offFit.found.length === 0 &&
      off.prompts >= 2 &&
      off.unseen >= 4 &&
      /^\d+\. Unseen route/.test(tip) &&
      early.decisions.every((d) => d.text.startsWith("Decision not reached:")),
    { off, tip, fitFound: offFit.found },
  );

  // S shows everything, the tree where it was; at 800x600 the header fits.
  const pre = await page.evaluate(READ_MAP);
  await pressS(cdp);
  await sleep(80);
  const on = await read();
  const post = await page.evaluate(READ_MAP);
  await shot("on-1920x1080");
  check(
    "S turns spoilers on: every question and label shows, the tree does not move",
    on.pressed === "true" &&
      on.label === "Spoilers: On" &&
      on.found.length === all.length &&
      on.prompts === 0 &&
      on.unseen === 0 &&
      pre.tx === post.tx &&
      pre.ty === post.ty &&
      pre.scale === post.scale &&
      JSON.stringify(offFit.boxes) === JSON.stringify(on.boxes),
    {
      on: on.found,
      prompts: on.prompts,
      unseen: on.unseen,
      sameBoxes: JSON.stringify(offFit.boxes) === JSON.stringify(on.boxes),
      pre: [pre.tx, pre.ty],
      post: [post.tx, post.ty],
    },
  );
  await page.setViewport({ width: 800, height: 600 });
  await sleep(250);
  await shot("on-800x600");
  const small = await read();
  // The header button toggles too.
  const button = small.tools[0];
  await click(cdp, centre(button).x, centre(button).y);
  await sleep(80);
  const smallOff = await read();
  await shot("off-800x600");
  check(
    "at 800x600 the header (with the Spoilers button) fits and leaves the map most of the screen; the button toggles",
    small.tools.every(
      (t) => t.x >= 0 && t.x + t.w <= small.win.w && t.y >= 0,
    ) &&
      small.viewH > small.win.h * 0.6 &&
      smallOff.pressed === "false" &&
      smallOff.found.length === 0,
    { tools: small.tools, head: small.head, viewH: small.viewH },
  );
  await pressEscape(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });

  // The outer decision reached (its choice up, no route played): its
  // question and both labels show; the nested one stays hidden.
  await page.setViewport({ width: 1280, height: 720 });
  await spaceTo(page, cdp, "branch-decide");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await openMap(page, cdp);
  const reached = await read();
  check(
    "once the first decision is reached its question and route labels show, unplayed ones too; the nested decision's stay hidden",
    textsOf(OUTER).every((t) => reached.found.includes(t)) &&
      textsOf(NESTED).every((t) => !reached.found.includes(t)) &&
      reached.prompts > 0 &&
      reached.unseen > 0,
    reached,
  );

  // On, then a reload: still on.
  await pressS(cdp);
  await sleep(150);
  await pressEscape(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  await sleep(300);
  await page.reload();
  await sleep(800);
  await openMap(page, cdp);
  const reloaded = await read();
  check(
    "the Spoilers setting survives a reload",
    reloaded.pressed === "true" && reloaded.found.length === all.length,
    reloaded,
  );
}

// The marker's ring and label, and the map view, on screen.
const READ_MARKER = () => {
  const panel = document.getElementById("branchmap");
  const box = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  };
  return {
    view: box(panel?.querySelector(".map-view")),
    ring: box(panel?.querySelector(".map-here-ring")),
    label: box(panel?.querySelector(".map-here-label")),
  };
};

// The "you are here" marker is drawn at a fixed pixel size; Full size
// (centred on it) and Fit keep its ring and label wholly inside the map
// view, with the reader at the story's start (the start dot, at a band's
// left edge) and at its end (the end square), at a small and a large
// window.
async function markerInView({ check, open }) {
  const { page, cdp } = await open("marker", { closeHelp: true });
  const sizes = [
    [800, 600],
    [1920, 1080],
  ];
  const measure = async (where) => {
    const seen = [];
    for (const [width, height] of sizes) {
      await page.setViewport({ width, height });
      await sleep(150);
      await openMap(page, cdp);
      await showMapView(page, cdp, "full");
      await pressC(cdp);
      await sleep(100);
      const full = await page.evaluate(READ_MARKER);
      await showMapView(page, cdp, "fit");
      const fitted = await page.evaluate(READ_MARKER);
      if (width === 800)
        await page.screenshot({
          path: join(shots, `mark-${where}-${width}x${height}.png`),
        });
      for (const [when, m] of [
        ["Full size", full],
        ["Fit", fitted],
      ])
        seen.push({
          at: `${width}x${height} ${when}`,
          ok:
            m.view !== null &&
            m.label !== null &&
            m.ring !== null &&
            m.label.w > 0 &&
            inside(m.label, m.view) &&
            inside(m.ring, m.view),
          label: m.label,
          view: m.view,
        });
      await pressM(cdp);
      await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
    }
    return seen;
  };
  const start = await measure("start");
  check(
    "at the story's start, at Full size and at Fit, the marker's ring and label lie inside the map view (800x600, 1920x1080)",
    start.every((s) => s.ok),
    start,
  );
  const reached = await spaceTo(page, cdp, "after-end", 80);
  const end = await measure("end");
  check(
    "at the story's end, at Full size and at Fit, the marker's ring and label lie inside the map view (800x600, 1920x1080)",
    reached && end.every((s) => s.ok),
    { reached, end },
  );
}

// The header (Phase 33; Phase 35 added Newest bookmark; Phase 41 made the
// last two the halves of "Full size | Fit"): the title and exactly five
// buttons, each hinting its key (data-hint, no native title), the halves
// both F with the view on show pressed, on one line; no hint or legend
// text; the map gets the rest.
const READ_HEAD = () => {
  const panel = document.getElementById("branchmap");
  const head = panel?.querySelector(".map-head");
  const rect = (el) => {
    const r = el.getBoundingClientRect();
    return { x: r.x, y: r.y, w: r.width, h: r.height };
  };
  return {
    buttons: Array.from(head?.querySelectorAll("button") ?? []).map((b) => ({
      act: b.getAttribute("data-act"),
      text: b.textContent,
      title: b.getAttribute("title"),
      hint: b.getAttribute("data-hint"),
      pressed: b.getAttribute("aria-pressed"),
      box: rect(b),
    })),
    title: head?.querySelector(".map-title")?.textContent ?? null,
    titleBox: rect(head.querySelector(".map-title")),
    texts: Array.from(head?.children ?? []).map((el) => el.className),
    head: rect(head),
    viewH: panel.querySelector(".map-view").getBoundingClientRect().height,
    win: { w: innerWidth, h: innerHeight },
  };
};

async function header({ check, open }) {
  const { page, cdp } = await open("header", { closeHelp: true });
  for (const [width, height] of [
    [800, 600],
    [1920, 1080],
  ]) {
    await page.setViewport({ width, height });
    await sleep(150);
    await openMap(page, cdp);
    const h = await page.evaluate(READ_HEAD);
    await page.screenshot({
      path: join(shots, `simp-header-${width}x${height}.png`),
      clip: { x: 0, y: 0, width, height: Math.min(height, h.head.h + 160) },
    });
    const mid = (b) => b.y + b.h / 2;
    const want = [
      ["spoil", "Spoilers: Off", "shortcut: S"],
      ["newest", "Newest bookmark", "shortcut: N"],
      ["here", "Centre", "shortcut: C"],
      ["full", "Full size", "shortcut: F"],
      ["fit", "Fit", "shortcut: F"],
    ];
    const halves = h.buttons.slice(3).map((b) => b.pressed);
    // The two halves touch: one button cut in two.
    const [full, fit] = h.buttons.slice(3).map((b) => b.box);
    check(
      `at ${width}x${height} the header is the title and exactly five buttons (Spoilers, Newest bookmark, Centre, and the halves of Full size | Fit, Full size pressed, both hinting F) hinting their keys (no title attribute), on one line, no hint or legend`,
      h.title === "Branch map" &&
        h.buttons.length === 5 &&
        halves.join() === "true,false" &&
        Math.abs(fit.x - (full.x + full.w)) <= 2 &&
        want.every(
          ([act, text, hint], i) =>
            h.buttons[i].act === act &&
            h.buttons[i].text === text &&
            h.buttons[i].hint === hint &&
            h.buttons[i].title === null,
        ) &&
        h.texts.length === 2 &&
        h.buttons.every(
          (b) =>
            Math.abs(mid(b.box) - mid(h.titleBox)) < 4 &&
            b.box.x + b.box.w <= h.win.w,
        ) &&
        // One line: the header is at most its Phase 40 height (its
        // min-height, clamp(56px, 7.4vh, 80px)), the view takes the rest.
        h.head.h <= 80.5 &&
        h.viewH >= h.win.h - 80.5,
      h,
    );
    await pressM(cdp);
    await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  }
}

// A header button's drawn hint, read one animation frame after the hover
// or focus that shows it: its ::after box (from the button's box and the
// pseudo-element's computed offsets), visibility, opacity and text.
const READ_HINT = async (act) => {
  const framed = await Promise.race([
    new Promise((r) => requestAnimationFrame(() => r(true))),
    new Promise((r) => setTimeout(() => r(false), 500)),
  ]);
  const b = document.querySelector(`.map-tool[data-act="${act}"]`);
  const cs = getComputedStyle(b, "::after");
  const br = b.getBoundingClientRect();
  const w = Number.parseFloat(cs.width);
  const h = Number.parseFloat(cs.height);
  const right = br.right - Number.parseFloat(cs.right);
  const top = br.top + Number.parseFloat(cs.top);
  const described = document.getElementById(
    b.getAttribute("aria-describedby") ?? "",
  );
  return {
    hint: b.getAttribute("data-hint"),
    content: cs.content,
    visibility: cs.visibility,
    opacity: cs.opacity,
    transition: cs.transitionDuration,
    box: { x: right - w, y: top, w, h },
    button: { x: br.x, y: br.y, w: br.width, h: br.height },
    win: { w: innerWidth, h: innerHeight },
    title: b.getAttribute("title"),
    keys: b.getAttribute("aria-keyshortcuts"),
    described: described?.textContent ?? null,
    focusVisible: b.matches(":focus-visible"),
    framed,
    active: document.activeElement?.className ?? null,
  };
};

const hintShown = (r, text) =>
  r.framed &&
  r.hint === text &&
  r.content.includes(text) &&
  r.visibility === "visible" &&
  r.opacity === "1" &&
  r.title === null &&
  r.described === text &&
  r.box.w > 20 &&
  r.box.x >= 0 &&
  r.box.y >= r.button.y + r.button.h &&
  r.box.x + r.box.w <= r.win.w &&
  r.box.y + r.box.h <= r.win.h;

// The header's key hints: a hover shows each button's at once (no title,
// no transition), below it and inside the window; leaving hides it;
// keyboard focus shows it too.
async function hints({ check, open }) {
  const { page, cdp } = await open("hints", { closeHelp: true });
  // A bookmark, so Newest bookmark is live (it is disabled with none).
  await pressB(cdp);
  await sleep(300);
  const tools = [
    ["spoil", "shortcut: S"],
    ["newest", "shortcut: N"],
    ["here", "shortcut: C"],
    ["full", "shortcut: F"],
    ["fit", "shortcut: F"],
  ];
  for (const [width, height] of [
    [800, 600],
    [1920, 1080],
  ]) {
    await page.setViewport({ width, height });
    await sleep(150);
    await openMap(page, cdp);
    const hovered = [];
    for (const [act, text] of tools) {
      const b = await page.evaluate((a) => {
        const r = document
          .querySelector(`.map-tool[data-act="${a}"]`)
          .getBoundingClientRect();
        return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
      }, act);
      await mouse(cdp, "mouseMoved", b.x, b.y, 0);
      const r = await page.evaluate(READ_HINT, act);
      hovered.push({ act, ok: hintShown(r, text), r });
      if (width === 800 && act === "fit")
        await page.screenshot({
          path: join(shots, "hint-hover-800x600.png"),
        });
    }
    check(
      `at ${width}x${height} hovering each header button shows its key hint within a frame, below it and inside the window, with no title attribute`,
      hovered.every((h) => h.ok && h.r.transition === "0s"),
      hovered,
    );
    // Off the header: no hint shows.
    await mouse(cdp, "mouseMoved", width / 2, height / 2, 0);
    const away = await Promise.all(
      tools.map(([act]) => page.evaluate(READ_HINT, act)),
    );
    check(
      `at ${width}x${height} moving off the buttons hides every hint`,
      away.every((r) => r.visibility === "hidden" && r.opacity === "0"),
      away.map((r) => [r.visibility, r.opacity]),
    );
    await pressM(cdp);
    await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  }

  // Keyboard focus: Tab is the player's skip key (render/keys.ts), so it
  // never walks onto the buttons; focus each from script right after a
  // key press (the map's M), which Chrome treats as keyboard focus
  // (:focus-visible), and its hint shows.
  await page.setViewport({ width: 800, height: 600 });
  await sleep(150);
  await mouse(cdp, "mouseMoved", 400, 500, 0);
  await openMap(page, cdp);
  const focused = {};
  for (const [act, text] of tools) {
    await page.evaluate(
      (a) => document.querySelector(`.map-tool[data-act="${a}"]`).focus(),
      act,
    );
    const r = await page.evaluate(READ_HINT, act);
    focused[act] = { ok: r.focusVisible && hintShown(r, text), r };
    if (act === "spoil")
      await page.screenshot({ path: join(shots, "hint-focus-800x600.png") });
  }
  check(
    "keyboard focus on each header button shows its key hint (:focus-visible), inside the window",
    tools.every(([act]) => focused[act]?.ok === true),
    focused,
  );
  await pressM(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
}

// The map's transform, the marker ring's centre and the start dot's centre
// on screen (the start dot is the 6-unit circle in the drawn layer's dots).
const READ_VIEW = () => {
  const panel = document.getElementById("branchmap");
  const vr = panel.querySelector(".map-view").getBoundingClientRect();
  const t = [
    null,
    ...panel.querySelector(".map-stage").dataset.view.split(" "),
  ];
  const tx = Number(t[1]);
  const ty = Number(t[2]);
  const sc = Number(t[3]);
  const layer = ".map-detail";
  const d = panel.querySelector(`${layer} .map-dot`)?.getAttribute("d") ?? "";
  const m = d.match(/M([-\d.e]+) ([-\d.e]+)a6 6/);
  const ring = panel.querySelector(".map-here-ring").getBoundingClientRect();
  const viewEl = panel.querySelector(".map-view");
  return {
    tx,
    ty,
    sc,
    // The map measures its view in whole pixels (clientWidth/Height).
    view: { w: viewEl.clientWidth, h: viewEl.clientHeight, top: vr.top },
    height: Number(panel.querySelector(".map-svg").getAttribute("height")),
    ring: { x: ring.x + ring.width / 2, y: ring.y + ring.height / 2 },
    start: m
      ? {
          x: vr.x + tx + (Number(m[1]) + 6) * sc,
          y: vr.y + ty + Number(m[2]) * sc,
        }
      : null,
  };
};

const sameView = (a, b) =>
  Math.abs(a.tx - b.tx) < 0.01 &&
  Math.abs(a.ty - b.ty) < 0.01 &&
  Math.abs(a.sc - b.sc) < 1e-6;
const ringOnStart = (v) =>
  v.start !== null &&
  Math.hypot(v.ring.x - v.start.x, v.ring.y - v.start.y) <= 2;
// Full size centred on the marker: its ring at the view's middle height,
// or as near as the map's top and bottom let it be (the view scrolled to
// that end); a map no taller than the view sits still in its middle.
const centredOnRing = (v) => {
  if (v.height * v.sc <= v.view.h)
    return Math.abs(v.ty - Math.round((v.view.h - v.height * v.sc) / 2)) < 0.01;
  const mid = v.view.top + v.view.h / 2;
  if (Math.abs(v.ring.y - mid) <= 1) return true;
  const top = Math.abs(v.ty) < 0.01;
  const bottom = Math.abs(v.ty - (v.view.h - v.height)) < 0.01;
  return (top && v.ring.y < mid) || (bottom && v.ring.y > mid);
};

// Bookmarks on the demo's lead-in, so its map is taller than an 800x600
// view at Full size and scrolls.
async function bookmarked(page, cdp, ids) {
  for (const id of ids) {
    await spaceTo(page, cdp, id);
    const before = (await readBookmarks(page)).length;
    await pressB(cdp);
    for (let i = 0; i < 40; i += 1) {
      if ((await readBookmarks(page)).length > before) break;
      await sleep(50);
    }
  }
}
const SCROLL_IDS = [
  "text-speech",
  "text-narration",
  "text-bare",
  "anim-orbit",
  "video-chain",
];

async function wheelAt(cdp, x, y, deltaY, deltaX = 0, modifiers = 0) {
  await cdp.send("Input.dispatchMouseEvent", {
    type: "mouseWheel",
    x,
    y,
    deltaX,
    deltaY,
    modifiers,
  });
}

// Phase 41, two views: Full size scrolls up and down and nothing else
// moves it; Fit does not move; the header's halves, F, C and N.
async function fullSize({ check, open }) {
  const { page, cdp } = await open("views", { closeHelp: true });
  await page.setViewport({ width: 800, height: 600 });
  await bookmarked(page, cdp, SCROLL_IDS);
  const v = () => page.evaluate(READ_MAP_VIEW);
  await openMap(page, cdp);
  const first = await v();
  const cards = await page.evaluate(READ_MAP_CARDS);
  const world = await page.evaluate(() => {
    const r = document
      .querySelector("#branchmap .map-world")
      .getBoundingClientRect();
    return { left: r.left, right: r.right };
  });
  await page.screenshot({ path: join(shots, "views-full-800x600.png") });
  check(
    "Full size at 800x600: scale exactly 1, the bands as wide as the view (every card and line across it), taller than the view, with its scroll bar shown",
    first.view === "full" &&
      first.scale === 1 &&
      first.height > first.vh &&
      first.bar !== null &&
      first.thumb.height < first.bar.height &&
      world.left >= first.viewRect.left &&
      world.right <= first.viewRect.right &&
      cards.cards.length === 5 &&
      cards.cards.every(
        (c) =>
          c.rect.left >= first.viewRect.left &&
          c.rect.right <= first.viewRect.right,
      ),
    {
      first,
      world,
      cards: cards.cards.map((c) => [c.rect.left, c.rect.right]),
    },
  );

  // The wheel scrolls (a trackpad's swipe arrives the same way); sideways,
  // or with ctrl (a pinch), it does nothing.
  const mid = {
    x: first.viewRect.left + first.vw / 2,
    y: first.viewRect.top + first.vh / 2,
  };
  await pressNavKey(cdp, "Home", 36);
  await sleep(60);
  const top = await v();
  await wheelAt(cdp, mid.x, mid.y, 100);
  await sleep(60);
  const wheeled = await v();
  await wheelAt(cdp, mid.x, mid.y, 0, 150);
  await wheelAt(cdp, mid.x, mid.y, -120, 0, 2);
  await sleep(60);
  const ignored = await v();
  check(
    "at Full size the wheel scrolls down by its delta; a sideways wheel and a ctrl+wheel (pinch) move nothing; the scale stays 1",
    top.y === 0 &&
      Math.abs(wheeled.y + 100) < 0.01 &&
      wheeled.x === top.x &&
      sameScroll(ignored, wheeled) &&
      ignored.scale === 1,
    { top: top.y, wheeled: wheeled.y, ignored },
  );

  // The keys: up and down 80 px, Page Up / Page Down most of a view, Home
  // and End the top and bottom; left and right, + and -, 0 and 1 nothing.
  const keyed = [];
  for (const [key, code] of [
    ["ArrowDown", 40],
    ["ArrowUp", 38],
    ["PageDown", 34],
    ["End", 35],
    ["PageUp", 33],
    ["Home", 36],
  ]) {
    const before = await v();
    await pressNavKey(cdp, key, code);
    await sleep(60);
    keyed.push({ key, before: before.y, after: (await v()).y });
  }
  const bottomY = first.vh - first.height;
  const page7 = first.vh * 0.875;
  const want = {
    ArrowDown: (y) => y - 80,
    ArrowUp: (y) => y + 80,
    PageDown: (y) => Math.max(bottomY, y - page7),
    End: () => bottomY,
    PageUp: (y) => Math.min(0, y + page7),
    Home: () => 0,
  };
  const beforeOthers = await v();
  await pressNavKey(cdp, "ArrowLeft", 37);
  await pressNavKey(cdp, "ArrowRight", 39);
  await pressPlus(cdp);
  await pressMinus(cdp);
  await pressKey(cdp, "0", "Digit0", 48, "0");
  await pressKey(cdp, "1", "Digit1", 49, "1");
  await sleep(60);
  const afterOthers = await v();
  check(
    "at Full size Up/Down scroll 80 px, Page Up/Page Down most of a view, Home/End the top and bottom; Left/Right, +/-, 0 and 1 move nothing",
    keyed.every((k) => Math.abs(k.after - want[k.key](k.before)) < 0.01) &&
      sameScroll(afterOthers, beforeOthers) &&
      afterOthers.scale === 1 &&
      afterOthers.view === "full",
    { keyed, bottomY, beforeOthers, afterOthers },
  );

  // The scroll bar: its thumb dragged moves the map in proportion (the
  // thumb's travel standing for the map's), and a press on the track
  // below the thumb pages down.
  const atTop = await v();
  const grab = {
    x: (atTop.thumb.left + atTop.thumb.right) / 2,
    y: atTop.thumb.top + 6,
  };
  await mouse(cdp, "mouseMoved", grab.x, grab.y, 0);
  await mouse(cdp, "mousePressed", grab.x, grab.y, 1);
  for (let i = 1; i <= 4; i += 1)
    await mouse(cdp, "mouseMoved", grab.x, grab.y + 10 * i, 1);
  await mouse(cdp, "mouseReleased", grab.x, grab.y + 40, 0);
  await sleep(80);
  const barDragged = await v();
  const travel = atTop.bar.height - atTop.thumb.height;
  const expectY = Math.max(bottomY, -(40 * (atTop.height - atTop.vh)) / travel);
  await pressNavKey(cdp, "Home", 36);
  await sleep(60);
  const home = await v();
  const below = { x: grab.x, y: home.bar.bottom - 4 };
  await mouse(cdp, "mouseMoved", below.x, below.y, 0);
  await mouse(cdp, "mousePressed", below.x, below.y, 1);
  await mouse(cdp, "mouseReleased", below.x, below.y, 0);
  await sleep(80);
  const paged = await v();
  check(
    "dragging the scroll bar's thumb 40 px scrolls the map in proportion, the thumb following; a press on the track below it pages down",
    Math.abs(barDragged.y - expectY) < 0.6 &&
      Math.abs(barDragged.thumb.top - atTop.thumb.top - 40) < 1.5 &&
      Math.abs(paged.y - Math.max(bottomY, -page7)) < 0.01 &&
      (await page.evaluate(MAP_OPEN)),
    { atTop, barDragged, expectY, paged: paged.y },
  );

  // A drag of the map scrolls it by the distance moved up or down (never
  // sideways); a press that moves under 5 px is a click and opens a card.
  await pressNavKey(cdp, "Home", 36);
  await sleep(60);
  const pre = await v();
  const start = { x: mid.x - 150, y: mid.y + 60 };
  await mouse(cdp, "mouseMoved", start.x, start.y, 0);
  await mouse(cdp, "mousePressed", start.x, start.y, 1);
  for (let i = 1; i <= 5; i += 1)
    await mouse(cdp, "mouseMoved", start.x + 12 * i, start.y - 14 * i, 1);
  await mouse(cdp, "mouseReleased", start.x + 60, start.y - 70, 0);
  await sleep(80);
  const dragged = await v();
  check(
    "a drag of the map scrolls it by the distance moved up or down, never sideways, and opens nothing",
    Math.abs(dragged.y - Math.max(bottomY, pre.y - 70)) < 0.01 &&
      dragged.x === pre.x &&
      (await page.evaluate(MAP_OPEN)),
    { pre, dragged },
  );
  const visible = (await page.evaluate(READ_MAP_CARDS)).cards.find(
    (c) =>
      c.rect.top > first.viewRect.top + 10 &&
      c.rect.bottom < first.viewRect.bottom - 10 &&
      !c.newest,
  );
  const jiggle = visible && {
    x: (visible.rect.left + visible.rect.right) / 2,
    y: (visible.rect.top + visible.rect.bottom) / 2,
  };
  if (jiggle) {
    await mouse(cdp, "mouseMoved", jiggle.x, jiggle.y, 0);
    await mouse(cdp, "mousePressed", jiggle.x, jiggle.y, 1);
    await mouse(cdp, "mouseMoved", jiggle.x + 2, jiggle.y + 3, 1);
    await mouse(cdp, "mouseReleased", jiggle.x + 2, jiggle.y + 3, 0);
  }
  let closed = false;
  try {
    await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
    closed = true;
  } catch {}
  await sleep(150);
  check(
    "after scrolling, a click on a card (a press moving under 5 px) still opens its bookmark: the map closes on its screen",
    visible !== undefined &&
      closed &&
      (await currentItemId(page)) === visible.itemId,
    { card: visible?.itemId, closed, item: await currentItemId(page) },
  );

  // Fit does not move: the wheel, a drag and the scrolling keys leave it
  // as it is, with no scroll bar.
  await openMap(page, cdp);
  await showMapView(page, cdp, "fit");
  const fit = await v();
  await page.screenshot({ path: join(shots, "views-fit-800x600.png") });
  await wheelAt(cdp, mid.x, mid.y, 200);
  await mouse(cdp, "mouseMoved", mid.x, mid.y, 0);
  await mouse(cdp, "mousePressed", mid.x, mid.y, 1);
  for (let i = 1; i <= 4; i += 1)
    await mouse(cdp, "mouseMoved", mid.x + 20 * i, mid.y - 25 * i, 1);
  await mouse(cdp, "mouseReleased", mid.x + 80, mid.y - 100, 0);
  for (const [key, code] of [
    ["ArrowDown", 40],
    ["PageDown", 34],
    ["End", 35],
    ["ArrowLeft", 37],
  ])
    await pressNavKey(cdp, key, code);
  await pressPlus(cdp);
  await sleep(80);
  const fitAfter = await v();
  check(
    "Fit does not move: the wheel, a drag, the scrolling keys and + leave it where it was, with no scroll bar, the map still open",
    fit.view === "fit" &&
      fit.bar === null &&
      sameScroll(fitAfter, fit) &&
      fitAfter.x === fit.x &&
      fitAfter.scale === fit.scale &&
      (await page.evaluate(MAP_OPEN)),
    { fit, fitAfter },
  );

  // The header's halves: each shows its view; the pressed one does nothing.
  const half = (act) =>
    page.evaluate((a) => {
      const r = document
        .querySelector(`.map-tool[data-act="${a}"]`)
        .getBoundingClientRect();
      return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
    }, act);
  const clickHalf = async (act) => {
    const at = await half(act);
    await click(cdp, at.x, at.y);
    await sleep(120);
    return v();
  };
  const toFull = await clickHalf("full");
  const fullAgain = await clickHalf("full");
  const toFit = await clickHalf("fit");
  const fitAgain = await clickHalf("fit");
  await pressF(cdp);
  await sleep(120);
  const byF = await v();
  await pressF(cdp);
  await sleep(120);
  const byFBack = await v();
  check(
    "the header's Full size and Fit halves show their view (the pressed half says which; pressing it again changes nothing), and F switches between them",
    toFull.view === "full" &&
      toFull.scale === 1 &&
      sameScroll(fullAgain, toFull) &&
      toFit.view === "fit" &&
      sameScroll(fitAgain, toFit) &&
      fitAgain.scale === toFit.scale &&
      byF.view === "full" &&
      byFBack.view === "fit",
    { toFull, toFit, byF: byF.view, byFBack: byFBack.view },
  );

  // C and N from Fit: Full size, centred on "you are here" or the newest
  // card (as near as the map's ends allow).
  await pressC(cdp);
  await sleep(120);
  const byC = await v();
  const cView = await page.evaluate(READ_VIEW);
  await showMapView(page, cdp, "fit");
  await pressN(cdp);
  await sleep(120);
  const byN = await v();
  const newest = (await page.evaluate(READ_MAP_CARDS)).cards.find(
    (c) => c.newest,
  );
  const newestMid = newest && (newest.rect.top + newest.rect.bottom) / 2;
  const viewMid = byN.viewRect.top + byN.vh / 2;
  check(
    "C and N switch from Fit to Full size, centred on 'you are here' and on the newest card (as near as the map's top and bottom allow)",
    byC.view === "full" &&
      byC.scale === 1 &&
      centredOnRing(cView) &&
      byN.view === "full" &&
      newest !== undefined &&
      (Math.abs(newestMid - viewMid) <= 1 ||
        Math.abs(byN.y) < 0.01 ||
        Math.abs(byN.y - (byN.vh - byN.height)) < 0.01),
    { byC: byC.y, cView, byN: byN.y, newestMid, viewMid },
  );
}

// Two reads of the view show the same scroll (Full size moves only down).
const sameScroll = (a, b) => Math.abs(a.y - b.y) < 0.01 && a.x === b.x;

// The remembered view (Phase 41) and the marker after Reset progress.
async function memory({ check, open }) {
  const { page, cdp } = await open("memory", { closeHelp: true });
  await page.setViewport({ width: 800, height: 600 });
  await bookmarked(page, cdp, SCROLL_IDS);
  // The reader back on an early screen, under the cards' band: the map is
  // taller than the view and "you are here" is not at its top.
  const readView = () => page.evaluate(READ_VIEW);
  const reopen = async () => {
    await pressM(cdp);
    await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
    await sleep(100);
    await openMap(page, cdp);
    return readView();
  };
  const close = async () => {
    await pressM(cdp);
    await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
    await sleep(100);
  };

  // First open: Full size, centred on "you are here" (C changes nothing).
  await openMap(page, cdp);
  const first = await readView();
  const firstView = await page.evaluate(READ_MAP_VIEW);
  await pressC(cdp);
  await sleep(80);
  const centred = await readView();
  check(
    "the first open is Full size, centred on 'you are here' (C then changes nothing)",
    firstView.view === "full" &&
      first.sc === 1 &&
      centredOnRing(first) &&
      sameView(first, centred),
    { first, centred },
  );

  // A scroll, close, reopen: the same place; then after a reload too.
  await pressNavKey(cdp, "Home", 36);
  await pressNavKey(cdp, "ArrowDown", 40);
  await sleep(80);
  const scrolled = await readView();
  const reopened = await reopen();
  check(
    "a scrolled Full size view reopens with the same transform after a close",
    !sameView(scrolled, first) && sameView(scrolled, reopened),
    { scrolled, reopened },
  );
  await close();
  await sleep(200);
  await page.reload();
  await page.waitForFunction(() => document.getElementById("branchmap"), {
    timeout: 5000,
  });
  await sleep(500);
  await openMap(page, cdp);
  const reloaded = await readView();
  await page.screenshot({ path: join(shots, "simp-remembered.png") });
  check(
    "after a reload the map reopens with the same transform",
    sameView(scrolled, reloaded),
    { scrolled, reloaded },
  );

  // C, then a scroll, then C again: each time C leaves it "centred", so
  // the next open centres on "you are here" wherever the reader has got
  // to, after a reload too. The scroll goes to the top: "you are here",
  // past the cards, centres as near as the map's bottom allows, which is
  // where End would scroll to.
  await pressC(cdp);
  await pressNavKey(cdp, "Home", 36);
  await sleep(60);
  const afterScroll = await readView();
  await pressC(cdp);
  await sleep(60);
  await close();
  // Read on: the marker moves on along the story line, past the cards.
  for (let i = 0; i < 6; i += 1) {
    await pressSpace(cdp);
    await sleep(120);
  }
  await openMap(page, cdp);
  const movedOn = await readView();
  await close();
  await page.reload();
  await page.waitForFunction(() => document.getElementById("branchmap"), {
    timeout: 5000,
  });
  await sleep(500);
  await openMap(page, cdp);
  const afterReload = await readView();
  check(
    "C, a scroll, then C again: the next open (and after a reload) centres on 'you are here' where the reader has got to since, not the place scrolled to",
    !sameView(afterScroll, first) &&
      centredOnRing(movedOn) &&
      !sameView(movedOn, afterScroll) &&
      centredOnRing(afterReload) &&
      sameView(afterReload, movedOn),
    { afterScroll, movedOn, afterReload },
  );

  // A resize at Full size keeps what was in the middle of the view there:
  // N puts the newest card there; after the resize (the bands cut again,
  // three cards a band where there were two) the same card is in the
  // middle, or as near it as the map's top and bottom allow.
  await pressN(cdp);
  await sleep(80);
  const cardAt = async (id) => {
    const m = await page.evaluate(READ_MAP_CARDS);
    const c = m.cards.find((x) => x.newest || x.id === id);
    const v = await readView();
    return {
      id: c?.id,
      y: c ? (c.rect.top + c.rect.bottom) / 2 : Number.NaN,
      left: c?.rect.left,
      right: c?.rect.right,
      top: c?.rect.top,
      bottom: c?.rect.bottom,
      mid: m.viewRect.top + m.viewRect.height / 2,
      view: m.viewRect,
      // At the map's top or bottom, or the whole map in view (it sits
      // still in the middle).
      ends:
        Math.abs(v.ty) < 0.01 ||
        Math.abs(v.ty - (v.view.h - v.height)) < 0.01 ||
        v.height * v.sc <= v.view.h,
    };
  };
  const before = await cardAt(null);
  await page.setViewport({ width: 1100, height: 640 });
  await sleep(300);
  const after = await cardAt(before.id);
  const middled = (c) =>
    Math.abs(c.y - c.mid) <= 1 ||
    (c.ends && c.top >= c.view.top && c.bottom <= c.view.bottom);
  check(
    "a window resize at Full size cuts the bands again for the new width and keeps what was in the middle of the view there (N's card)",
    before.id !== undefined &&
      middled(before) &&
      after.id === before.id &&
      middled(after) &&
      after.left >= after.view.left &&
      after.right <= after.view.right,
    { before, after },
  );

  // F, a resize while open: Fit fits again; close, resize, reopen: a fresh
  // Fit for that size (the same as switching to Full size and back).
  await showMapView(page, cdp, "fit");
  await page.setViewport({ width: 900, height: 700 });
  await sleep(300);
  const refitOpen = await readView();
  await pressF(cdp);
  await sleep(80);
  await pressF(cdp);
  await sleep(80);
  const fit900 = await readView();
  await close();
  await page.setViewport({ width: 1000, height: 640 });
  await sleep(200);
  await openMap(page, cdp);
  const refit = await readView();
  await pressF(cdp);
  await sleep(80);
  await pressF(cdp);
  await sleep(80);
  const fit1000 = await readView();
  check(
    "at Fit a resize fits again, and a Fit reopens as a fresh Fit for the window now",
    sameView(refitOpen, fit900) &&
      sameView(refit, fit1000) &&
      !sameView(refit, fit900),
    { refitOpen, fit900, refit, fit1000 },
  );

  // A bookmark added since: a Full size open centres on "you are here",
  // not the place scrolled to before (the top, at 800x600, where the map
  // scrolls).
  await showMapView(page, cdp, "full");
  await page.setViewport({ width: 800, height: 600 });
  await sleep(250);
  await pressNavKey(cdp, "Home", 36);
  await sleep(80);
  const atTop = await readView();
  await close();
  await pressB(cdp);
  await sleep(400);
  await openMap(page, cdp);
  const relaid = await readView();
  check(
    "after a bookmark is added, a Full size open centres on 'you are here' rather than the place scrolled to",
    atTop.ty === 0 &&
      atTop.height > atTop.view.h &&
      centredOnRing(relaid) &&
      relaid.ty < -1,
    { atTop, relaid },
  );

  // Reset progress: the record goes, and the map opens at Full size with
  // the marker's ring on the start dot.
  await close();
  await openSettings(page, cdp);
  await clickCenter(cdp, CONFIG_CONTROL.reset);
  // The wipe is async and ends in a reload: wait for that page, not the
  // old one's Esc screen still up behind the box (as progress does).
  await Promise.all([
    page
      .waitForNavigation({ waitUntil: "load", timeout: 8000 })
      .catch(() => {}),
    clickCenter(cdp, CONFIRM_CONTROL.confirm),
  ]);
  await page.waitForFunction(HELP_OPEN, { timeout: 8000 });
  await pressEscape(cdp);
  await page.waitForFunction(HELP_CLOSED, { timeout: 5000 });
  await page.setViewport({ width: 1920, height: 1080 });
  await sleep(200);
  await openMap(page, cdp);
  const afterReset = await readView();
  const resetView = await page.evaluate(READ_MAP_VIEW);
  await page.screenshot({ path: join(shots, "simp-reset-start.png") });
  await showMapView(page, cdp, "fit");
  const resetFit = await readView();
  check(
    "after Reset progress the map opens at Full size, the marker's ring centred within 2 px of the start dot (at Fit too)",
    resetView.view === "full" &&
      afterReset.sc === 1 &&
      ringOnStart(afterReset) &&
      centredOnRing(afterReset) &&
      ringOnStart(resetFit),
    { afterReset, resetFit },
  );
}

// Phase 40, map lines: a read stretch's line in the drawn layer, on
// screen (the middle of its longest stretch inside the view) with its
// stroke colour and the view's scale.
const READ_SEEN_RUN = () => {
  const panel = document.getElementById("branchmap");
  const layer = ".map-detail";
  const path = panel.querySelector(`${layer} .map-run-seen`);
  if (path === null) return null;
  const [tx, ty, s] = panel
    .querySelector(".map-stage")
    .dataset.view.split(" ")
    .map(Number);
  const vr = panel.querySelector(".map-view").getBoundingClientRect();
  let best = null;
  const d = path.getAttribute("d");
  for (const m of d.matchAll(/M([-\d.e]+) ([-\d.e]+)H([-\d.e]+)/g)) {
    const y = vr.y + ty + Number(m[2]) * s;
    if (y < vr.y + 40 || y > vr.bottom - 40) continue;
    const x0 = Math.max(vr.x + 10, vr.x + tx + Number(m[1]) * s);
    const x1 = Math.min(vr.right - 10, vr.x + tx + Number(m[3]) * s);
    if (x1 > x0 && (best === null || x1 - x0 > best.x1 - best.x0))
      best = { x0, x1, y };
  }
  if (best === null) return null;
  return {
    x: (best.x0 + best.x1) / 2,
    y: best.y,
    scale: s,
    stroke: getComputedStyle(path).stroke,
  };
};

// Everything in the map but the read stretches hidden, so a column of
// pixels across one holds only its line and the ground.
const ONLY_SEEN_RUNS = `.map-node, .map-count, .map-labels, .map-cards, .map-top,
  .map-svg path:not(.map-run-seen) { visibility: hidden !important; }`;

// Where the zoom's restyle lands: the element carrying --line-px, and the
// text inside it (decision figures only) and outside it (counts, pills).
const READ_RESTYLED = () => {
  const svg = document.querySelector("#branchmap .map-svg");
  const holder = Array.from(svg.querySelectorAll("*")).find(
    (el) => el.style.getPropertyValue("--line-px") !== "",
  );
  const texts = Array.from(svg.querySelectorAll("text"));
  const inside = texts.filter((t) => holder?.contains(t));
  return {
    holder: holder?.getAttribute("class") ?? null,
    onSvg: svg.style.getPropertyValue("--line-px") !== "",
    inside: inside.map((t) => t.getAttribute("class")),
    outside: texts.length - inside.length,
  };
};

// A line's painted width in screen pixels from a screenshot (device scale
// 1): down a column across it, each pixel's share of the line's colour
// over the ground (read at the column's ends) summed, over 5 columns.
const PAINTED_WIDTH = async (png, x, y, stroke) => {
  const img = new Image();
  img.src = `data:image/png;base64,${png}`;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  // Several reads from one canvas: without this Chrome warns on the console.
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0);
  const ink = stroke
    .match(/[\d.]+/g)
    .slice(0, 3)
    .reduce((a, v) => a + Number(v), 0);
  const reach = 30;
  const widths = [];
  for (let dx = -2; dx <= 2; dx += 1) {
    const px = ctx.getImageData(
      Math.round(x) + dx,
      Math.round(y) - reach,
      1,
      2 * reach + 1,
    ).data;
    const lum = [];
    for (let i = 0; i < px.length; i += 4)
      lum.push(px[i] + px[i + 1] + px[i + 2]);
    const ends = [...lum.slice(0, 6), ...lum.slice(-6)].sort((a, b) => a - b);
    const ground = ends[Math.floor(ends.length / 2)];
    widths.push(
      lum.reduce(
        (w, v) => w + Math.max(0, Math.min(1, (v - ground) / (ink - ground))),
        0,
      ),
    );
  }
  return widths.reduce((a, b) => a + b, 0) / widths.length;
};

// Map lines (Phase 40): a read stretch keeps its 5 screen pixels at Fit in
// 1280x720 (the demo fits at about 1.3x), Full size (1x) and Fit in
// 3200x1800 (3x, the limit), within half a step of --line-px (2^(1/16),
// render/branchmap.ts LINE_STEPS_PER_OCTAVE 8: 0.22 px) plus 0.5 px; the
// stage's CSS scale once scaled it (6 px at that Fit, 15 px at 3x). The
// restyle a change of scale brings skips the counts and pill numbers.
const LINE_ERROR_PX = 5 * (2 ** (1 / 16) - 1) + 0.5;
async function lineWidths({ check, open }) {
  const { page, cdp } = await open("lines", { closeHelp: true });
  await page.setViewport({ width: 1280, height: 720 });
  // The lead-in read through: its stretch is drawn as read.
  await spaceTo(page, cdp, "branch-decide");
  await openMap(page, cdp);
  const measure = async (name) => {
    await sleep(120);
    await page.screenshot({ path: join(shots, `lines-${name}.png`) });
    const run = await page.evaluate(READ_SEEN_RUN);
    if (run === null) return { name, width: Number.NaN };
    const hide = await page.addStyleTag({ content: ONLY_SEEN_RUNS });
    await sleep(80);
    const png = await page.screenshot({ encoding: "base64" });
    await hide.evaluate((el) => el.remove());
    const width = await page.evaluate(
      PAINTED_WIDTH,
      png,
      run.x,
      run.y,
      run.stroke,
    );
    return { name, scale: run.scale, width: Number(width.toFixed(2)) };
  };
  await showMapView(page, cdp, "fit");
  const fit = await measure("fit");
  await showMapView(page, cdp, "full");
  const full = await measure("full");
  await page.setViewport({ width: 3200, height: 1800 });
  await showMapView(page, cdp, "fit");
  const three = await measure("3x");
  const widths = [fit, full, three].map((m) => m.width);
  check(
    "map lines keep their screen width (Phase 40): a read stretch paints 5 px wide at Fit (1280x720), Full size and Fit at 3x (3200x1800), equal within --line-px's half step plus 0.5 px",
    Math.abs(three.scale - 3) < 1e-9 &&
      fit.scale > 1.2 &&
      full.scale === 1 &&
      widths.every((w) => Math.abs(w - 5) <= LINE_ERROR_PX) &&
      Math.max(...widths) - Math.min(...widths) <= LINE_ERROR_PX,
    { fit, full, three, tolerance: LINE_ERROR_PX },
  );
  const restyled = await page.evaluate(READ_RESTYLED);
  check(
    "a change of scale restyles the world group (--line-px) holding the lines and nodes, with only the decision figures as text; counts and pill numbers sit outside it",
    restyled.holder === "map-world" &&
      !restyled.onSvg &&
      restyled.inside.every((c) => c === "map-dec-c") &&
      restyled.outside > 0,
    restyled,
  );
}

// Phase 41: a node as seen in a screenshot (device pixels) with nothing
// else drawn near it: the box its ink covers (its outline's outer edge),
// found within a quarter of its height around where the layout puts it,
// as the page may draw it a fraction of a CSS pixel from there; the mean
// colour of each cell of a `cols` x `rows` grid over that ink box and a
// sixteenth of it around, so two scales compare cell by cell whatever their
// pixel sizes; and how far the box's middle half strays from the node's
// fill (read inside it, left of its figure): its figure's contrast.
const NODE_GRID = async (png, box, cols, rows) => {
  const img = new Image();
  img.src = `data:image/png;base64,${png}`;
  await img.decode();
  const canvas = document.createElement("canvas");
  canvas.width = img.naturalWidth;
  canvas.height = img.naturalHeight;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0);
  const { data, width, height } = ctx.getImageData(
    0,
    0,
    canvas.width,
    canvas.height,
  );
  const at = (x, y) => {
    const i = (y * width + x) * 4;
    return [data[i], data[i + 1], data[i + 2]];
  };
  const dist = (a, b) => Math.max(...a.map((v, i) => Math.abs(v - b[i])));
  // The ink: pixels well off the ground (the median of the search
  // window's edge), inside the window.
  const m = box.h / 4;
  const wx0 = Math.max(0, Math.floor(box.x - m));
  const wy0 = Math.max(0, Math.floor(box.y - m));
  const wx1 = Math.min(width - 1, Math.ceil(box.x + box.w + m));
  const wy1 = Math.min(height - 1, Math.ceil(box.y + box.h + m));
  const edge = [];
  for (let x = wx0; x <= wx1; x += 1) edge.push(at(x, wy0), at(x, wy1));
  for (let y = wy0; y <= wy1; y += 1) edge.push(at(wx0, y), at(wx1, y));
  edge.sort((p, q) => p[0] + p[1] + p[2] - (q[0] + q[1] + q[2]));
  const ground = edge[Math.floor(edge.length / 2)];
  let ix0 = Number.POSITIVE_INFINITY;
  let iy0 = Number.POSITIVE_INFINITY;
  let ix1 = Number.NEGATIVE_INFINITY;
  let iy1 = Number.NEGATIVE_INFINITY;
  for (let y = wy0 + 1; y < wy1; y += 1)
    for (let x = wx0 + 1; x < wx1; x += 1)
      if (dist(at(x, y), ground) > 60) {
        ix0 = Math.min(ix0, x);
        iy0 = Math.min(iy0, y);
        ix1 = Math.max(ix1, x + 1);
        iy1 = Math.max(iy1, y + 1);
      }
  const ink = { x: ix0, y: iy0, w: ix1 - ix0, h: iy1 - iy0 };
  const mx = ink.w / 16;
  const my = ink.h / 16;
  const grid = [];
  for (let r = 0; r < rows; r += 1)
    for (let c = 0; c < cols; c += 1) {
      const x0 = ink.x - mx + (c * (ink.w + 2 * mx)) / cols;
      const x1 = ink.x - mx + ((c + 1) * (ink.w + 2 * mx)) / cols;
      const y0 = ink.y - my + (r * (ink.h + 2 * my)) / rows;
      const y1 = ink.y - my + ((r + 1) * (ink.h + 2 * my)) / rows;
      const sum = [0, 0, 0];
      let n = 0;
      for (let y = Math.floor(y0); y < Math.ceil(y1); y += 1)
        for (let x = Math.floor(x0); x < Math.ceil(x1); x += 1) {
          if (x < 0 || y < 0 || x >= width || y >= height) continue;
          // Each pixel weighted by how much of it lies in the cell.
          const w =
            Math.max(0, Math.min(x + 1, x1) - Math.max(x, x0)) *
            Math.max(0, Math.min(y + 1, y1) - Math.max(y, y0));
          const px = at(x, y);
          for (let k = 0; k < 3; k += 1) sum[k] += px[k] * w;
          n += w;
        }
      grid.push(sum.map((v) => v / Math.max(n, 1e-9)));
    }
  const fill = at(
    Math.round(ink.x + ink.w * 0.2),
    Math.round(ink.y + ink.h / 2),
  );
  let figure = 0;
  for (
    let y = Math.round(ink.y + ink.h / 4);
    y < ink.y + (3 * ink.h) / 4;
    y += 1
  )
    for (
      let x = Math.round(ink.x + ink.w / 4);
      x < ink.x + (3 * ink.w) / 4;
      x += 1
    )
      figure = Math.max(figure, dist(at(x, y), fill));
  return { grid, figure, ink, expected: box };
};

// Everything but the nodes and their figures hidden (the lines, the marker).
const NODES_ONLY = `.map-detail > path:not(.map-box), .map-top {
  visibility: hidden !important; }`;

// A node's world box on screen now (CSS pixels), from the stage's view.
const SCREEN_BOX = (world) => {
  const panel = document.getElementById("branchmap");
  const [tx, ty, s] = panel
    .querySelector(".map-stage")
    .dataset.view.split(" ")
    .map(Number);
  const vr = panel.querySelector(".map-view").getBoundingClientRect();
  return {
    x: vr.x + tx + world.x * s,
    y: vr.y + ty + world.y * s,
    w: world.w * s,
    h: world.h * s,
    scale: s,
    groups: panel.querySelectorAll(".map-node").length,
  };
};

// The reached decision's and the last pick's world boxes as drawn: from
// their groups, or, merged, from the first capsule of their look's path
// (`M<x + r> <top>`, r half the height).
const READ_LOOK_BOXES = () => {
  const panel = document.getElementById("branchmap");
  const ofGroup = (el) => {
    const [, x, y] = el
      .getAttribute("transform")
      .match(/translate\(([-\d.e]+) ([-\d.e]+)\)/)
      .map(Number);
    const r = el.querySelector("rect");
    const w = Number(r.getAttribute("width"));
    const h = Number(r.getAttribute("height"));
    return { x, y: y - h / 2, w, h };
  };
  const ofPath = (el, w, h) => {
    const [, mx, top] = el
      .getAttribute("d")
      .match(/^M([-\d.e]+) ([-\d.e]+)/)
      .map(Number);
    return { x: mx - h / 2, y: top, w, h };
  };
  const dec = panel.querySelector(".map-node.map-dec.map-reached");
  const pill = panel.querySelector(".map-node.map-route.map-last");
  if (dec !== null && pill !== null)
    return { decision: ofGroup(dec), pill: ofGroup(pill), merged: false };
  const decPath = panel.querySelector("path.map-box.map-dec.map-reached");
  const pillPath = panel.querySelector("path.map-box.map-route.map-last");
  if (decPath === null || pillPath === null) return null;
  return {
    decision: ofPath(decPath, 52, 28),
    pill: ofPath(pillPath, 32, 24),
    merged: true,
  };
};

// A tree of 220 nodes (11 top-level decisions nesting to depth 3, four
// screens a stretch, the demo's stills), so the map draws node groups
// only from 0.6x (mapmodel.ts `nodeGroupMinScale`).
function lookTree() {
  const items = [];
  const branches = [];
  let n = 0;
  const add = (count) => {
    const first = `i${n}`;
    for (let i = 0; i < count; i += 1)
      items.push({ id: `i${n++}`, type: "image", file: "branch-lead.jpg" });
    return [first, `i${n - 1}`];
  };
  const body = (level, nest) => {
    const [first] = add(4);
    if (nest && level < 3) decision(level + 1);
    const [, last] = add(4);
    return [first, last];
  };
  const decision = (level) => {
    const entry = {
      id: `d${branches.length}`,
      after: `i${n - 1}`,
      prompt: `Decision ${branches.length} at level ${level}?`,
      routes: [],
    };
    branches.push(entry);
    const a = body(level, true);
    const b = body(level, level < 1.5);
    const c = body(level, false);
    entry.routes = [
      { id: "a", label: "Carry on", start: a[0], end: a[1] },
      { id: "b", label: "Detour", start: b[0], end: b[1], result: "return" },
      { id: "c", label: "End it", start: c[0], end: c[1] },
    ];
    entry.continuingRoute = "a";
    entry.continueAt = `i${n}`;
    add(1);
  };
  for (let t = 0; t < 11; t += 1) {
    add(4);
    decision(1);
  }
  add(4);
  return {
    schemaVersion: 1,
    storyId: "look-tree",
    title: "Look tree",
    width: 1280,
    height: 720,
    items,
    branches,
  };
}

// One look at every scale (Phase 41, item 1): Fit draws node groups at
// 0.6x and up and merged capsules below, so on the 220-node tree, with its
// first decision reached and route 1 the last pick (a gold outline, "1" in
// it), the window is sized so Fit lands just above (0.61x) and just below
// (0.59x); the decision ("0/3") and the pill must be the same capsule with
// its figure. Screenshots at 4x device pixels so a small node has detail;
// each node is compared on a 10 x 8 grid of mean colours over its box, so
// the two sizes line up.
async function oneLook({ check, open }) {
  const folder = join(demoDir, "..", "look-tree");
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(folder, { recursive: true });
  cpSync(demoDir, folder, { recursive: true });
  const json = JSON.stringify(lookTree());
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  const { page, cdp } = await open("look", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  await page.setViewport({ width: 1600, height: 900, deviceScaleFactor: 4 });
  await spaceTo(page, cdp, "i3");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "1");
  await sleep(150);
  await openMap(page, cdp);
  await showMapView(page, cdp, "fit");
  // Sizes the window (16:9) until Fit's scale is within [lo, hi]: scaled
  // by the ratio of target to scale, then nudged a percent at a time.
  const fitAt = async (lo, hi) => {
    let width = 1600;
    let scale = (await page.evaluate(READ_MAP_VIEW)).scale;
    for (let i = 0; i < 40 && !(scale >= lo && scale <= hi); i += 1) {
      const ratio =
        i < 8 ? (lo + hi) / 2 / scale : scale < lo ? 1.01 : 1 / 1.01;
      width = Math.max(600, Math.min(4000, Math.round(width * ratio)));
      await page.setViewport({
        width,
        height: Math.round((width * 9) / 16),
        deviceScaleFactor: 4,
      });
      await sleep(200);
      scale = (await page.evaluate(READ_MAP_VIEW)).scale;
    }
    // The pointer off the map: no hover ring, no tooltip.
    await mouse(cdp, "mouseMoved", 4, 4, 0);
    await sleep(150);
    return scale;
  };
  const shoot = async (name, world) => {
    const box = await page.evaluate(SCREEN_BOX, world);
    // Whole CSS pixels, so the box's place in the capture is exact.
    const pad = Math.ceil(Math.max(box.w, box.h) * 0.5);
    const clip = {
      x: Math.floor(box.x) - pad,
      y: Math.floor(box.y) - pad,
      width: Math.ceil(box.w) + 2 * pad + 1,
      height: Math.ceil(box.h) + 2 * pad + 1,
    };
    // Not beyond the viewport: that resizes it for the capture, and the
    // map follows a resize.
    const opts = { clip, captureBeyondViewport: false };
    await page.screenshot({ ...opts, path: join(shots, `look-${name}.png`) });
    // Measured with the lines and the marker hidden, so the node stands
    // on the bare ground.
    const hide = await page.addStyleTag({ content: NODES_ONLY });
    await sleep(80);
    const png = await page.screenshot({ ...opts, encoding: "base64" });
    await hide.evaluate((el) => el.remove());
    const dpr = 4;
    const measured = await page.evaluate(
      NODE_GRID,
      png,
      {
        x: (box.x - clip.x) * dpr,
        y: (box.y - clip.y) * dpr,
        w: box.w * dpr,
        h: box.h * dpr,
      },
      10,
      8,
    );
    return { ...measured, scale: box.scale, groups: box.groups };
  };
  const at = async (lo, hi, tag) => {
    const scale = await fitAt(lo, hi);
    const boxes = await page.evaluate(READ_LOOK_BOXES);
    if (boxes === null) return { scale, boxes };
    return {
      scale,
      merged: boxes.merged,
      pill: await shoot(`pill-${tag}`, boxes.pill),
      decision: await shoot(`decision-${tag}`, boxes.decision),
    };
  };
  const above = await at(0.605, 0.62, "above");
  const below = await at(0.58, 0.595, "below");
  // Cell by cell, the largest channel difference, as a share of 255.
  const compare = (a, b) => {
    const diffs = a.grid.map(
      (cell, i) =>
        Math.max(...cell.map((v, k) => Math.abs(v - b.grid[i][k]))) / 255,
    );
    return {
      mean: +(diffs.reduce((p, q) => p + q, 0) / diffs.length).toFixed(3),
      worst: +Math.max(...diffs).toFixed(3),
      figureA: a.figure,
      figureB: b.figure,
    };
  };
  const ok = above.pill !== undefined && below.pill !== undefined;
  const pill = ok ? compare(above.pill, below.pill) : null;
  const decision = ok ? compare(above.decision, below.decision) : null;
  // The same picture (the capsule's ends and the figure included), and a
  // figure standing out of the fill on both.
  const same = (c) =>
    c !== null &&
    c.mean < 0.03 &&
    c.worst < 0.2 &&
    c.figureA > 80 &&
    c.figureB > 80;
  check(
    "one look at every scale (Phase 41): on a 220-node tree, the reached decision and the last pick's pill are the same capsule with their figure at Fit just above 0.6x (node groups) and just below (merged)",
    ok &&
      above.scale >= 0.6 &&
      below.scale < 0.6 &&
      above.merged === false &&
      below.merged === true &&
      above.pill.groups > 0 &&
      below.pill.groups === 0 &&
      same(pill) &&
      same(decision),
    {
      scales: [above.scale, below.scale],
      merged: [above.merged, below.merged],
      pill,
      decision,
    },
  );
}

// ---- Chapters (Phase 61 item 3) -------------------------------------------

const CHAPTER_TWO = "Chapter 2: The island beyond the grey water";

/** A small story with three chapters and one decision (invented text). */
function chapterStory() {
  const line = (id, text) => ({ id, type: "text", text });
  return {
    schemaVersion: 1,
    storyId: "kinetic-chapter-check",
    title: "Chapter check",
    width: 1280,
    height: 720,
    items: [
      line("c1-a", "The ferry leaves the pier at first light."),
      line("c1-b", "Gulls circle the mast."),
      line("decide", "The boat slows by two landings."),
      line("r1-a", "The market smells of bread and tar."),
      line("r1-b", "You buy a paper bag of figs."),
      line("r2-a", "The lighthouse stair winds up and up."),
      line("c2-a", "The island is quiet in the afternoon."),
      line("c2-b", "A path runs along the cliffs."),
      // Read past by no check: chapter 3 stays out of reach from c2-b
      // (a chapter is reached from the line reading shows it after).
      line("c2-c", "The wind picks up over the harbour."),
      line("c3-a", "The evening ferry waits at the jetty."),
      line("c3-b", "The lights of home come into view."),
    ],
    branches: [
      {
        id: "stop",
        after: "decide",
        prompt: "Where to first?",
        routes: [
          { id: "market", label: "The market", start: "r1-a", end: "r1-b" },
          {
            id: "light",
            label: "The lighthouse",
            start: "r2-a",
            end: "r2-a",
            result: "continue",
          },
        ],
        continuingRoute: "market",
        continueAt: "c2-a",
      },
    ],
    chapters: [
      { id: "ch-pier", label: "Chapter 1: The pier", start: "c1-a" },
      { id: "ch-island", label: CHAPTER_TWO, start: "c2-a" },
      { id: "ch-home", label: "Chapter 3: Home again", start: "c3-a" },
    ],
  };
}

// The chapter headings as drawn: each group's key, look, focusability,
// accessible name, box on screen and the label text beside it.
const READ_CHAPTERS = () => {
  const panel = document.getElementById("branchmap");
  return Array.from(panel?.querySelectorAll(".map-detail [data-c]") ?? []).map(
    (el) => {
      const key = el.getAttribute("data-c");
      const r = el.getBoundingClientRect();
      const label = panel.querySelector(`.map-labels [data-chapter="${key}"]`);
      return {
        key,
        reached: el.classList.contains("map-reached"),
        inert: el.classList.contains("map-inert"),
        tabindex: el.getAttribute("tabindex"),
        aria: el.getAttribute("aria-label") ?? "",
        box: { x: r.x, y: r.y, w: r.width, h: r.height },
        text: label?.textContent ?? null,
      };
    },
  );
};
const LINE_TEXT = () =>
  document.getElementById("overlay-text")?.textContent ?? "";
const ESC_CHAPTER = () => {
  const el = document.querySelector("#help .help-chapter");
  return el === null || el.hidden ? null : el.textContent;
};

async function chapters({ check, open }) {
  const folder = join(demoDir, "..", "chapter-check");
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(folder, { recursive: true });
  for (const file of ["index.html", "app.js"])
    cpSync(join(demoDir, file), join(folder, file));
  const story = chapterStory();
  const json = JSON.stringify(story);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  const textOf = (id) => story.items.find((it) => it.id === id).text;
  const { page, cdp } = await open("chapters", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  await page.setViewport({ width: 1600, height: 900 });
  const onLine = (id) =>
    page
      .waitForFunction(
        (text) => document.getElementById("overlay-text")?.textContent === text,
        { timeout: 3000 },
        textOf(id),
      )
      .then(
        () => true,
        () => false,
      );
  const spaceToLine = async (id) => {
    for (let n = 0; n < 12; n += 1) {
      if ((await page.evaluate(LINE_TEXT)) === textOf(id)) return true;
      await pressSpace(cdp);
      await sleep(120);
    }
    return onLine(id);
  };
  const escChapter = async () => {
    await pressEscape(cdp);
    await page.waitForFunction(HELP_OPEN, { timeout: 3000 });
    const line = await page.evaluate(ESC_CHAPTER);
    await pressEscape(cdp);
    await page.waitForFunction(HELP_CLOSED, { timeout: 3000 });
    return line;
  };

  // Chapter 1, then into the market route: the Esc screen names chapter 1
  // there too (the chapter holding the route's decision).
  const atStart = await escChapter();
  await spaceToLine("decide");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "1");
  await onLine("r1-a");
  const inRoute = await escChapter();
  await spaceToLine("c2-b");
  const inTwo = await escChapter();
  check(
    "the Esc screen names the chapter the reader is in: chapter 1 at its start and inside its decision's route, chapter 2 on its second line",
    atStart === "Chapter 1: The pier" &&
      inRoute === "Chapter 1: The pier" &&
      inTwo === CHAPTER_TWO,
    { atStart, inRoute, inTwo },
  );

  // The map: a heading on the main line at each start, in story order.
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const drawn = await page.evaluate(READ_CHAPTERS);
  const start = await page.evaluate(() => {
    const d = document.querySelector("#branchmap .map-detail .map-dot");
    return d === null ? null : d.getBoundingClientRect().y;
  });
  const mid = (h) => h.box.y + h.box.h / 2;
  check(
    "the map draws a heading for each chapter on the main line, left to right in story order",
    drawn.length === 3 &&
      drawn.every((h) => Math.abs(mid(h) - mid(drawn[0])) < 0.5) &&
      drawn[0].box.x < drawn[1].box.x &&
      drawn[1].box.x < drawn[2].box.x &&
      start !== null,
    { drawn },
  );
  const [one, two, three] = drawn;
  check(
    "reached chapters are buttons with their labels (a long one cut with an ellipsis); the one not reached is inert and reads 'Chapter not reached' with Spoilers off",
    one?.reached &&
      one.tabindex === "0" &&
      one.text === "Chapter 1: The pier" &&
      two?.reached &&
      two.text?.endsWith("…") &&
      CHAPTER_TWO.startsWith(two.text.slice(0, -1)) &&
      three?.inert &&
      three.tabindex === null &&
      three.text === "Chapter not reached" &&
      !three.aria.includes("Home again"),
    { one, two, three },
  );
  // Hover: the whole label in the tooltip.
  await mouse(cdp, "mouseMoved", centre(two.box).x, centre(two.box).y, 0);
  await sleep(100);
  const tip = await page.evaluate(
    () => document.querySelector(".map-tip")?.textContent ?? "",
  );
  check(
    "hovering a heading shows the whole label",
    tip.startsWith(CHAPTER_TWO),
    { tip },
  );
  // A click on the chapter not reached does nothing.
  await click(cdp, centre(three.box).x, centre(three.box).y);
  await sleep(150);
  const stillOpen = await page.evaluate(MAP_OPEN);
  const stillLine = await page.evaluate(LINE_TEXT);
  // Spoilers on: its label, still inert.
  await pressS(cdp);
  await sleep(120);
  const spoiled = (await page.evaluate(READ_CHAPTERS))[2];
  await pressS(cdp);
  await sleep(120);
  check(
    "a click on a chapter not reached leaves the map open on the same line; with Spoilers on it shows its label and becomes a button (Phase 63 item 1)",
    stillOpen &&
      stillLine === textOf("c2-b") &&
      spoiled?.text === "Chapter 3: Home again" &&
      spoiled.reached &&
      spoiled.tabindex === "0",
    { stillOpen, stillLine, spoiled },
  );
  // A click on chapter 1 lands on its start and closes the map.
  const first = (await page.evaluate(READ_CHAPTERS))[0];
  await click(cdp, centre(first.box).x, centre(first.box).y);
  await sleep(200);
  const closed = await page.evaluate(MAP_CLOSED);
  const landed = await onLine("c1-a");
  const afterJump = await escChapter();
  check(
    "a click on a reached chapter closes the map and continues from its start, and the Esc screen names it",
    closed && landed && afterJump === "Chapter 1: The pier",
    { closed, line: await page.evaluate(LINE_TEXT), afterJump },
  );
  // Keyboard, as for the map's nodes (Tab is the story's skip key, so a
  // node is focused as assistive tech focuses it): a reached heading takes
  // focus, shows its tooltip, and Enter continues from its start.
  await openMap(page, cdp);
  const focused = await page.evaluate(() => {
    const el = document.querySelector('#branchmap [data-c="1"]');
    el?.focus();
    return document.activeElement?.getAttribute("data-c") ?? null;
  });
  await sleep(80);
  const focusTip = await page.evaluate(
    () => document.querySelector(".map-tip")?.textContent ?? "",
  );
  await pressEnter(cdp);
  await sleep(200);
  const keyLanded = await onLine("c2-a");
  check(
    "a reached chapter's heading takes keyboard focus with its tooltip, and Enter continues from its start",
    focused === "1" &&
      focusTip.startsWith(CHAPTER_TWO) &&
      keyLanded &&
      (await page.evaluate(MAP_CLOSED)),
    { focused, focusTip, line: await page.evaluate(LINE_TEXT) },
  );
  // A reload: the Esc screen still names chapter 2.
  await page.reload();
  await page.waitForFunction(
    (text) => document.getElementById("overlay-text")?.textContent === text,
    { timeout: 10000 },
    textOf("c2-a"),
  );
  if (await helpOpen(page)) {
    await pressEscape(cdp);
    await page.waitForFunction(HELP_CLOSED, { timeout: 3000 });
  }
  const reloaded = await escChapter();
  check(
    "after a reload the Esc screen names the same chapter",
    reloaded === CHAPTER_TWO,
    { reloaded },
  );
  rmSync(folder, { recursive: true, force: true });
}

// ---- Chapters as bookmarks (Phase 63 item 1) -------------------------------

/**
 * A story whose chapters lie in routes and past the old end (invented
 * text): a decision of two routes (north, the continuing route; south, a
 * `continue` route), a chapter inside each, then the join, two lines the
 * reader reads as the old end, and two later parts with a chapter each;
 * the last part ends at a second decision (front, the continuing route;
 * back, a `continue` route with a chapter inside) and its join.
 */
function chapterRouteStory() {
  const line = (id, text) => ({ id, type: "text", text });
  return {
    schemaVersion: 1,
    storyId: "kinetic-chapter-route-check",
    title: "Chapter route check",
    width: 1280,
    height: 720,
    items: [
      line("o-1", "The bus stops at the edge of town."),
      line("decide", "Two streets lead away from the stop."),
      line("a-1", "The north street climbs past the bakery."),
      line("a-2", "Steam rises from a grate."),
      line("a-3", "A bell rings somewhere above."),
      line("b-1", "The south street runs down to the canal."),
      line("b-2", "Boats knock against the quay."),
      line("j-1", "Both streets meet at the square."),
      line("j-2", "The clock strikes noon."),
      line("p2-1", "Part two begins with rain."),
      line("p2-2", "Umbrellas open across the square."),
      line("p3-1", "Evening comes slowly."),
      line("p3-2", "The last bus leaves."),
      line("f-1", "The front seat looks out on the road."),
      line("f-2", "The driver hums a tune."),
      line("k-1", "The back seat rattles over every bump."),
      line("k-2", "A window will not close."),
      line("k-3", "Cold air pours in."),
      line("end-1", "The bus turns onto the coast road."),
    ],
    branches: [
      {
        id: "streets",
        after: "decide",
        prompt: "Which street?",
        routes: [
          { id: "north", label: "Up the hill", start: "a-1", end: "a-3" },
          {
            id: "south",
            label: "Down to the canal",
            start: "b-1",
            end: "b-2",
            result: "continue",
          },
        ],
        continuingRoute: "north",
        continueAt: "j-1",
      },
      {
        id: "seats",
        after: "p3-2",
        prompt: "Where to sit?",
        routes: [
          { id: "front", label: "At the front", start: "f-1", end: "f-2" },
          {
            id: "back",
            label: "At the back",
            start: "k-1",
            end: "k-3",
            result: "continue",
          },
        ],
        continuingRoute: "front",
        continueAt: "end-1",
      },
    ],
    chapters: [
      { id: "ch-north", label: "Part 2: The north street", start: "a-3" },
      { id: "ch-south", label: "Part 2: The south street", start: "b-2" },
      { id: "ch-rain", label: "Part 3: Rain", start: "p2-1" },
      { id: "ch-evening", label: "Part 4: Evening", start: "p3-1" },
      { id: "ch-back", label: "Part 5: The back seat", start: "k-2" },
    ],
  };
}

async function chapterRoutes({ check, open }) {
  const folder = join(demoDir, "..", "chapter-route-check");
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(folder, { recursive: true });
  for (const file of ["index.html", "app.js"])
    cpSync(join(demoDir, file), join(folder, file));
  const story = chapterRouteStory();
  const json = JSON.stringify(story);
  writeFileSync(join(folder, "manifest.json"), json);
  writeFileSync(
    join(folder, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  const textOf = (id) => story.items.find((it) => it.id === id).text;
  const { page, cdp } = await open("chapter-routes", {
    closeHelp: true,
    manualChoices: true,
    folder,
    trace: true,
  });
  await page.setViewport({ width: 1600, height: 900 });
  const onLine = (id) =>
    page
      .waitForFunction(
        (text) => document.getElementById("overlay-text")?.textContent === text,
        { timeout: 3000 },
        textOf(id),
      )
      .then(
        () => true,
        () => false,
      );
  const routes = () =>
    page.evaluate(
      () =>
        window.__kineticTrace
          ?.at(-1)
          ?.routeStack.map((frame) => `${frame.decision}/${frame.route}`) ??
        null,
    );
  const escChapter = async () => {
    await pressEscape(cdp);
    await page.waitForFunction(HELP_OPEN, { timeout: 3000 });
    const line = await page.evaluate(ESC_CHAPTER);
    await pressEscape(cdp);
    await page.waitForFunction(HELP_CLOSED, { timeout: 3000 });
    return line;
  };
  // The headings in layout order: north's, south's, rain's, evening's.
  const headings = async () => {
    await openMap(page, cdp);
    await showMapView(page, cdp, "full");
    return page.evaluate(READ_CHAPTERS);
  };
  const clickHeading = async (heading) => {
    await click(cdp, centre(heading.box).x, centre(heading.box).y);
    await sleep(200);
  };

  // Into the south route: the Esc screen there, before its own chapter,
  // names the north route's (earlier in the array); at its start, its own.
  await pressSpace(cdp);
  await onLine("decide");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "2");
  const onB1 = await onLine("b-1");
  const beforeOwn = await escChapter();
  await pressSpace(cdp);
  const onB2 = await onLine("b-2");
  const atOwn = await escChapter();
  check(
    "the Esc screen inside a route names the last chapter at or before the line in array order: the first route's before the route's own, then its own",
    onB1 &&
      onB2 &&
      beforeOwn === "Part 2: The north street" &&
      atOwn === "Part 2: The south street",
    { onB1, onB2, beforeOwn, atOwn },
  );
  // On to the old end (j-2), past the join.
  await pressSpace(cdp);
  await onLine("j-1");
  await pressSpace(cdp);
  const atOldEnd = await onLine("j-2");

  const drawn = await headings();
  const pills = await page.evaluate(() =>
    Array.from(document.querySelectorAll("#branchmap [data-r]")).map((el) => {
      const r = el.getBoundingClientRect();
      return {
        text: el.getAttribute("aria-label") ?? "",
        mid: r.y + r.height / 2,
      };
    }),
  );
  const [north, south, rain, evening] = drawn;
  const mid = (h) => h.box.y + h.box.h / 2;
  const southPill = pills.find((p) => p.text.includes("Down to the canal"));
  check(
    "a chapter inside the second route is drawn on that route's line, below the main line, and once its start is seen it is a button with its label",
    atOldEnd &&
      drawn.length === 5 &&
      southPill !== undefined &&
      Math.abs(mid(south) - southPill.mid) < 1 &&
      mid(south) > mid(rain) + 10 &&
      south.reached &&
      south.tabindex === "0" &&
      south.aria.startsWith("Part 2: The south street:") &&
      south.text.endsWith("…"),
    { drawn, southPill },
  );
  check(
    "a chapter past the old end, its previous line read and its own not, is a button with its label; one not reached is inert and reads 'Chapter not reached'",
    rain?.reached &&
      rain.tabindex === "0" &&
      rain.text === "Part 3: Rain" &&
      north?.inert &&
      north.tabindex === null &&
      north.text === "Chapter not reached" &&
      evening?.inert &&
      evening.text === "Chapter not reached" &&
      !evening.aria.includes("Evening"),
    { north, rain, evening },
  );
  // A click on the chapter past the old end lands on it.
  await clickHeading(rain);
  const rainClosed = await page.evaluate(MAP_CLOSED);
  const onRain = await onLine("p2-1");
  const rainEsc = await escChapter();
  check(
    "a click on the chapter past the old end closes the map on its first line, and the Esc screen names it",
    rainClosed && onRain && rainEsc === "Part 3: Rain",
    { rainClosed, line: await page.evaluate(LINE_TEXT), rainEsc },
  );
  // A click on the seen chapter inside the south route: the route opens
  // again and Space reads on to the join.
  const [, southAgain] = await headings();
  await clickHeading(southAgain);
  const onSouth = await onLine("b-2");
  const southRoutes = await routes();
  await pressSpace(cdp);
  const southJoined = await onLine("j-1");
  check(
    "a click on the seen chapter inside a route lands on it with the route open, and Space reads on to the join",
    onSouth &&
      JSON.stringify(southRoutes) === JSON.stringify(["streets/south"]) &&
      southJoined,
    { onSouth, southRoutes, line: await page.evaluate(LINE_TEXT) },
  );
  // Not reached, Spoilers off: a click does nothing.
  const [, , , eveningNow] = await headings();
  await clickHeading(eveningNow);
  const inertOpen = await page.evaluate(MAP_OPEN);
  const inertLine = await page.evaluate(LINE_TEXT);
  // Spoilers on: the same chapter is a button, and a click lands on it.
  await pressS(cdp);
  await sleep(150);
  const spoiled = (await page.evaluate(READ_CHAPTERS))[3];
  await clickHeading(spoiled);
  const spoiledClosed = await page.evaluate(MAP_CLOSED);
  const onEvening = await onLine("p3-1");
  check(
    "with Spoilers off a click on a chapter not reached leaves the map open on the same line; with Spoilers on it is a button and a click lands on its first line",
    inertOpen &&
      inertLine === textOf("j-1") &&
      spoiled?.reached &&
      spoiled.tabindex === "0" &&
      spoiled.text === "Part 4: Evening" &&
      spoiledClosed &&
      onEvening,
    { inertOpen, inertLine, spoiled, spoiledClosed, onEvening },
  );
  // Spoilers on, a chapter inside the unread north route: the route opens
  // around it, as `u` lands, and Space reads on to the join.
  const [northSpoiled] = await headings();
  await clickHeading(northSpoiled);
  const onNorth = await onLine("a-3");
  const northRoutes = await routes();
  const northEsc = await escChapter();
  await pressSpace(cdp);
  const northJoined = await onLine("j-1");
  check(
    "with Spoilers on a click on a chapter inside an unread route lands on it with the route opened, Space reading on to the join, and the Esc screen names it",
    northSpoiled?.aria.startsWith("Part 2: The north street:") &&
      onNorth &&
      JSON.stringify(northRoutes) === JSON.stringify(["streets/north"]) &&
      northEsc === "Part 2: The north street" &&
      northJoined,
    {
      northSpoiled,
      onNorth,
      northRoutes,
      northEsc,
      line: await page.evaluate(LINE_TEXT),
    },
  );
  // Phase 63 item 1b: Spoilers on, a chapter inside the back route of the
  // seats decision, whose `after` line (p3-2) is unread. Before the jump
  // the decision is "?" and inert; after it, reached with its route
  // entered, with Spoilers off too, and a click opens its choice screen.
  const seats = () =>
    page.evaluate(() => {
      const panel = document.getElementById("branchmap");
      const node = panel?.querySelector('.map-detail [data-d="1"]');
      const back = Array.from(
        panel?.querySelectorAll(".map-detail [data-r]") ?? [],
      ).find((el) => (el.getAttribute("aria-label") ?? "").includes("back"));
      const r = node?.getBoundingClientRect();
      return node === null || node === undefined
        ? null
        : {
            reached: node.classList.contains("map-reached"),
            inert: node.classList.contains("map-inert"),
            tabindex: node.getAttribute("tabindex"),
            figure: node.querySelector(".map-dec-c")?.textContent ?? null,
            aria: node.getAttribute("aria-label") ?? "",
            box: { x: r.x, y: r.y, w: r.width, h: r.height },
            back: back?.getAttribute("data-state") ?? null,
            backTab: back?.getAttribute("tabindex") ?? null,
          };
    });
  const backHeading = (await headings())[4];
  const seatsBefore = await seats();
  await clickHeading(backHeading);
  const onBack = await onLine("k-2");
  const backRoutes = await routes();
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const seatsSpoiled = await seats();
  await pressS(cdp); // Spoilers off
  await sleep(150);
  const seatsAfter = await seats();
  check(
    "with Spoilers on a jump onto a chapter inside a route whose decision's line is unread leaves that decision reached: before it '?' and inert, after it '0/2' and a button, its route partly seen, with Spoilers off too",
    backHeading?.aria.startsWith("Part 5: The back seat:") &&
      seatsBefore?.inert &&
      seatsBefore.figure === "?" &&
      seatsBefore.tabindex === null &&
      onBack &&
      JSON.stringify(backRoutes) === JSON.stringify(["seats/back"]) &&
      seatsSpoiled?.reached &&
      seatsSpoiled.figure === "0/2" &&
      seatsAfter?.reached &&
      seatsAfter.figure === "0/2" &&
      seatsAfter.tabindex === "0" &&
      seatsAfter.aria.startsWith("Where to sit?") &&
      seatsAfter.back === "partly" &&
      seatsAfter.backTab === "0",
    { backHeading, seatsBefore, onBack, backRoutes, seatsSpoiled, seatsAfter },
  );
  if (seatsAfter !== null)
    await click(cdp, centre(seatsAfter.box).x, centre(seatsAfter.box).y);
  const seatsChoice = await page
    .waitForFunction(CHOICE_OPEN, { timeout: 3000 })
    .then(
      () => true,
      () => false,
    );
  const seatsPrompt = seatsChoice
    ? (await page.evaluate(READ_CHOICE)).prompt
    : null;
  check(
    "a click on that decision's node opens its choice screen",
    seatsChoice && seatsPrompt === "Where to sit?",
    { seatsChoice, seatsPrompt },
  );
  rmSync(folder, { recursive: true, force: true });
}

async function heldSpan({ check, open }) {
  const folder = buildHeldFolder("map");
  const { page, cdp } = await open("held", {
    closeHelp: true,
    manualChoices: true,
    folder,
    trace: true,
  });
  await page.setViewport({ width: 1600, height: 900 });
  const T = HELD_TEXT;
  const onLine = (text) =>
    page
      .waitForFunction(
        (want) => document.getElementById("overlay-text")?.textContent === want,
        { timeout: 3000 },
        text,
      )
      .then(
        () => true,
        () => false,
      );
  const pickOnto = async (digit, text) => {
    await pressSpace(cdp);
    await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
    await sleep(150);
    const prompt = (await page.evaluate(READ_CHOICE)).prompt;
    await pressDigit(cdp, digit);
    return { prompt, landed: await onLine(text) };
  };
  await pressSpace(cdp);
  const onDecide = await onLine(T.decide);
  const ridge = await pickOnto("1", T.ridge);
  await pressSpace(cdp);
  const onCamp = await onLine(T.camp);
  const tend = await pickOnto("1", T.tend);
  const reached =
    onDecide && ridge.landed && onCamp && tend.prompt === HELD_FIRE;

  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const drawn = await page.evaluate(() => {
    const box = (el) => {
      const r = el.getBoundingClientRect();
      return { x: r.x, y: r.y, w: r.width, h: r.height };
    };
    const panel = document.getElementById("branchmap");
    const all = (sel) => Array.from(panel?.querySelectorAll(sel) ?? []);
    return {
      decisions: all("[data-d]").map((el) => ({
        d: el.getAttribute("data-d"),
        text: el.getAttribute("aria-label") ?? "",
        box: box(el),
      })),
      routes: all("[data-r]").map((el) => ({
        r: el.getAttribute("data-r"),
        state: el.getAttribute("data-state"),
        text: el.getAttribute("aria-label") ?? "",
        box: box(el),
      })),
      spans: all("[data-s]").map((el) => ({
        s: el.getAttribute("data-s"),
        state: el.getAttribute("data-state"),
        text: el.getAttribute("aria-label") ?? "",
        box: box(el),
      })),
      feeds: all(".map-feed").length,
    };
  });
  const mid = (b) => b.y + b.h / 2;
  const fire = drawn.decisions.find((d) => d.d === "1");
  const [camp, dawn] = drawn.spans;
  const routeOf = (label) => drawn.routes.find((r) => r.text.includes(label));
  const tendPill = routeOf(HELD_LABELS.tend);
  const sleepPill = routeOf(HELD_LABELS.sleep);
  check(
    "the map draws fire inside camp's box: on camp's row right of its box, its routes below; dawn, which camp's then names, after all of it, right of camp's line and no higher, fed by a line",
    reached &&
      fire !== undefined &&
      camp !== undefined &&
      dawn !== undefined &&
      tendPill !== undefined &&
      sleepPill !== undefined &&
      Math.abs(mid(fire.box) - mid(camp.box)) < 1 &&
      fire.box.x > camp.box.x + camp.box.w &&
      sleepPill.box.y > camp.box.y + camp.box.h &&
      dawn.box.y >= camp.box.y - 1 &&
      dawn.box.x > sleepPill.box.x + sleepPill.box.w &&
      drawn.feeds > 0,
    { reached, fire, camp, dawn, tendPill, sleepPill, feeds: drawn.feeds },
  );
  check(
    "the inner decision's routes carry their own marks (Tend the fire played, Sleep not seen), camp partly read, dawn not seen",
    tendPill?.state === "played" &&
      sleepPill?.state === "unseen" &&
      camp?.state === "partly" &&
      dawn?.state === "unseen",
    { tendPill, sleepPill, camp, dawn },
  );
  // A click on Sleep: the map closes on its line, the ridge still open.
  if (sleepPill !== undefined)
    await click(cdp, centre(sleepPill.box).x, centre(sleepPill.box).y);
  await sleep(200);
  const closed = await page.evaluate(MAP_CLOSED);
  const onSleep = await onLine(T.sleep);
  const routes = await page.evaluate(
    () =>
      window.__kineticTrace
        ?.at(-1)
        ?.routeStack.map((frame) => `${frame.decision}/${frame.route}`) ?? null,
  );
  await pressSpace(cdp);
  const onCamp2 = await onLine(T.camp2);
  await pressSpace(cdp);
  const onDawn = await onLine(T.dawn);
  check(
    "a click on the inner decision's route closes the map on its line with the route that led into the span still open, and reading on goes through camp into dawn",
    closed &&
      onSleep &&
      JSON.stringify(routes) === JSON.stringify(["ways/ridge", "fire/sleep"]) &&
      onCamp2 &&
      onDawn,
    { closed, onSleep, routes, onCamp2, onDawn },
  );
  rmSync(folder, { recursive: true, force: true });
}

// The ways back as drawn (Phase 63 item 12e), world units: each arrowhead's
// tip with the lane its drop leaves (in `drawn`, the base layer, or
// `.map-lit`, the hover's overlay), the decision nodes' boxes, and whether
// the map is lit.
const READ_WAYS = (layer) => {
  const panel = document.getElementById("branchmap");
  const heads = [];
  const d = (sel) =>
    panel?.querySelector(`${layer} ${sel}`)?.getAttribute("d") ?? "";
  const lines = d(".map-return");
  for (const m of d(".map-return-head").matchAll(
    /M[-\d.e]+ [-\d.e]+L([-\d.e]+) ([-\d.e]+)L/g,
  )) {
    const x = Number(m[1]);
    const top = Number(m[2]);
    // Its drop: a quarter turn down at x from its lane.
    let lane = null;
    for (const q of lines.matchAll(
      /M[-\d.e]+ ([-\d.e]+)Q([-\d.e]+) [-\d.e]+ [-\d.e]+ ([-\d.e]+)V/g,
    ))
      if (Number(q[2]) === x && Number(q[3]) > Number(q[1]))
        lane = Number(q[1]);
    heads.push({ x, top, lane });
  }
  const nodes = Array.from(
    panel?.querySelectorAll(".map-detail [data-d]") ?? [],
  ).map((el) => {
    const [, x, y] = (el.getAttribute("transform") ?? "")
      .match(/translate\(([-\d.e]+) ([-\d.e]+)\)/)
      .map(Number);
    const rect = el.querySelector("rect");
    return {
      d: el.getAttribute("data-d"),
      x,
      top: y + Number(rect.getAttribute("y")),
      w: Number(rect.getAttribute("width")),
    };
  });
  return {
    heads,
    nodes,
    lighting:
      panel?.querySelector(".map-svg")?.classList.contains("map-lighting") ??
      false,
    hot: panel?.querySelectorAll(".map-lit .map-hot").length ?? 0,
  };
};

async function returnLanes({ check, open }) {
  const folder = buildLanesFolder("map");
  const { page, cdp } = await open("lanes", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  await page.setViewport({ width: 1280, height: 720 });
  const onLine = (text) =>
    page
      .waitForFunction(
        (want) => document.getElementById("overlay-text")?.textContent === want,
        { timeout: 3000 },
        text,
      )
      .then(
        () => true,
        () => false,
      );
  // Into the north road, so the roads' choice is reached.
  await pressSpace(cdp);
  const onDecide = await onLine(LANES_TEXT.decide);
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await sleep(150);
  await pressDigit(cdp, "1");
  const onNorth = await onLine(LANES_TEXT.north);
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const drawn = await page.evaluate(READ_WAYS, ".map-detail");
  // Each head on its node's top, between its round ends; which node each
  // lands on (the roads' choice is data-d 0, the view's 1).
  const landed = drawn.heads.map((h) => {
    const node = drawn.nodes.find(
      (n) =>
        Math.abs(h.top - n.top) < 0.01 &&
        h.x > n.x + 14 &&
        h.x < n.x + n.w - 14,
    );
    return { ...h, d: node?.d ?? null };
  });
  const toWays = landed.find((h) => h.d === "0");
  const toView = landed.find((h) => h.d === "1");
  check(
    "each way back ends in an arrowhead on the top of its choice's node (the south road's on the roads' choice, Look again's on the view's), the nested choice's lane under its enclosing choice's",
    onDecide &&
      onNorth &&
      landed.length === 2 &&
      toWays !== undefined &&
      toView !== undefined &&
      toWays.lane !== null &&
      toView.lane !== null &&
      toView.lane > toWays.lane &&
      toWays.lane < toWays.top &&
      toView.lane < toView.top,
    { onDecide, onNorth, landed },
  );
  await page.screenshot({ path: join(shots, "lanes-full.png") });

  // Hover: the pill's whole path lit over the dimmed map.
  const pill = async (label) =>
    (await page.evaluate(READ_MAP)).routes.find((r) => r.text.includes(label));
  const node = async (d) =>
    (await page.evaluate(READ_MAP)).decisions.find((n) => n.d === d);
  const litHeads = async () => {
    const lit = await page.evaluate(READ_WAYS, ".map-lit");
    return {
      lighting: lit.lighting,
      hot: lit.hot,
      heads: lit.heads.map((h) => `${h.x} ${h.top}`).sort(),
    };
  };
  const at = (h) => (h === undefined ? "none" : `${h.x} ${h.top}`);
  const hoverOn = async (box) => {
    const c = centre(box);
    await mouse(cdp, "mouseMoved", c.x, c.y, 0);
    await sleep(120);
    return litHeads();
  };
  const south = await pill(LANES_LABELS.south);
  const north = await pill(LANES_LABELS.north);
  const view = await node("1");
  const onSouth = south ? await hoverOn(south.box) : null;
  await page.screenshot({ path: join(shots, "lanes-hover-south.png") });
  const onNorthPill = north ? await hoverOn(north.box) : null;
  await page.screenshot({ path: join(shots, "lanes-hover-north.png") });
  const onView = view ? await hoverOn(view.box) : null;
  const vb = (await page.evaluate(READ_MAP)).view;
  await mouse(cdp, "mouseMoved", vb.x + 8, vb.y + vb.h - 8, 0);
  await sleep(120);
  const off = await litHeads();
  check(
    "a hover on a route pill lights its whole path and dims the rest: the south road its way back to the roads' choice, the north road its nested choice's way back and not the south road's; on a choice node all its routes' ways; moving off clears it",
    onSouth?.lighting === true &&
      onSouth.hot === 1 &&
      JSON.stringify(onSouth.heads) === JSON.stringify([at(toWays)]) &&
      onNorthPill?.lighting === true &&
      JSON.stringify(onNorthPill.heads) === JSON.stringify([at(toView)]) &&
      onView?.lighting === true &&
      JSON.stringify(onView.heads) === JSON.stringify([at(toView)]) &&
      !off.lighting &&
      off.heads.length === 0,
    { onSouth, onNorthPill, onView, off, toWays, toView },
  );

  // Keyboard focus does the same; blurring clears it.
  const focused = await page.evaluate((key) => {
    const el = document.querySelector(
      `#branchmap .map-detail [data-r="${key}"]`,
    );
    el?.focus();
    return document.activeElement === el;
  }, south?.r);
  await sleep(120);
  const onFocus = await litHeads();
  await page.evaluate(() => document.activeElement?.blur());
  await sleep(120);
  const blurred = await litHeads();
  check(
    "keyboard focus on the south road's pill lights its path as a hover does; blurring clears it",
    focused &&
      onFocus.lighting &&
      JSON.stringify(onFocus.heads) === JSON.stringify([at(toWays)]) &&
      !blurred.lighting,
    { focused, onFocus, blurred },
  );
  rmSync(folder, { recursive: true, force: true });
}

// Phase 63 item 12f: the map opened while the bookmark list is slow to
// read (storage busy). It used to stay blank, the marker alone left where
// the last open put it, until a switch of view. Now it is drawn with the
// list read last within LIST_WAIT_MS (150 ms), and the list, once read,
// brings its cards on. A readwrite transaction kept alive on the
// bookmarks store holds the read back.
const READ_DRAWN = () => {
  const panel = document.getElementById("branchmap");
  return {
    ready: panel?.dataset.ready === "true",
    paths: panel?.querySelectorAll(".map-detail path").length ?? 0,
    here: panel?.querySelector(".map-here")?.getAttribute("transform") ?? null,
    hidden: panel?.querySelector(".map-here")?.getAttribute("visibility"),
    cards: panel?.querySelectorAll(".bm-card").length ?? 0,
  };
};
const HOLD_BOOKMARKS = (ms) =>
  new Promise((done) => {
    const req = indexedDB.open("kinetic");
    req.onsuccess = () => {
      const tx = req.result.transaction(["bookmarks", "state"], "readwrite");
      const store = tx.objectStore("bookmarks");
      const until = performance.now() + ms;
      const spin = () => {
        if (performance.now() < until) store.count().onsuccess = spin;
      };
      spin();
      done(true);
    };
    req.onerror = () => done(false);
  });

async function slowList({ check, open }) {
  const { page, cdp } = await open("slowlist", { closeHelp: true });
  await page.setViewport({ width: 1280, height: 720 });
  await pressB(cdp);
  await sleep(300);
  const first = await openMap(page, cdp);
  await page.waitForFunction(
    () => document.getElementById("branchmap")?.dataset.ready === "true",
    { timeout: 3000 },
  );
  const before = await page.evaluate(READ_DRAWN);
  await pressM(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });
  const reached = await spaceTo(page, cdp, "after-start", 80);
  await pressB(cdp);
  await sleep(300);
  const held = await page.evaluate(HOLD_BOOKMARKS, 2500);
  await pressM(cdp);
  await page.waitForFunction(MAP_OPEN, { timeout: 3000 });
  await sleep(400);
  const waiting = await page.evaluate(READ_DRAWN);
  await page.screenshot({ path: join(shots, "slow-list-held.png") });
  let late = waiting;
  for (let i = 0; i < 40 && late.cards < 2; i += 1) {
    await sleep(100);
    late = await page.evaluate(READ_DRAWN);
  }
  check(
    "a map opened while the bookmark list is slow to read is drawn within 150 ms with the list read last (its lines, nodes and marker at the reader's place now), and the list brings its new card on once read",
    first !== null &&
      before.ready &&
      before.cards === 1 &&
      reached &&
      held &&
      waiting.ready &&
      waiting.paths > 0 &&
      waiting.hidden === null &&
      waiting.here !== before.here &&
      waiting.cards === 1 &&
      late.cards === 2 &&
      late.paths > 0,
    { before, reached, held, waiting, late },
  );
}

// Phase 63 item 12g: the map's joins, counts and lit path in world units:
// the route pills (by label), the join dots' centres, the counts (each
// with its line's height and text), and, in the hover's overlay, the end
// marks' centres, the chapter labels, the "continues" ticks' slashes and
// whether the map is lit; the marker's place.
const READ_JOINS = () => {
  const panel = document.getElementById("branchmap");
  const at = (el) =>
    (el?.getAttribute("transform") ?? "")
      .match(/translate\(([-\d.e]+) ([-\d.e]+)\)/)
      ?.slice(1)
      .map(Number) ?? [Number.NaN, Number.NaN];
  // The "continues" ticks' slashes in a layer (one path per look, a
  // segment per slash).
  const slashes = (layer) =>
    Array.from(panel?.querySelectorAll(`${layer} path.map-tick`) ?? []).reduce(
      (n, path) =>
        n + ((path.getAttribute("d") ?? "").match(/M/g) ?? []).length,
      0,
    );
  const centres = (sel, re, dx, dy) => {
    const out = [];
    for (const path of panel?.querySelectorAll(sel) ?? [])
      for (const m of (path.getAttribute("d") ?? "").matchAll(re))
        out.push({ x: Number(m[1]) + dx, y: Number(m[2]) + dy });
    return out;
  };
  const [hx, hy] = at(panel?.querySelector(".map-here"));
  return {
    pills: Array.from(
      panel?.querySelectorAll(".map-detail [data-r]") ?? [],
    ).map((el) => {
      const [x, y] = at(el);
      const r = el.getBoundingClientRect();
      return {
        label: el.getAttribute("aria-label") ?? "",
        x,
        y,
        box: { x: r.x, y: r.y, w: r.width, h: r.height },
      };
    }),
    dots: centres(".map-detail .map-dot", /M([-\d.e]+) ([-\d.e]+)a5 5/g, 5, 0),
    counts: Array.from(panel?.querySelectorAll(".map-count") ?? [])
      .filter((el) => el.closest(".map-lit") === null)
      .map((el) => ({
        x: Number(el.getAttribute("x")),
        y: Number(el.getAttribute("y")) + 6,
        text: el.textContent,
      })),
    lighting:
      panel?.querySelector(".map-svg")?.classList.contains("map-lighting") ??
      false,
    litEnds: centres(".map-lit .map-end", /M([-\d.e]+) ([-\d.e]+)h14/g, 7, 7),
    litChapters: panel?.querySelectorAll(".map-lit [data-chapter]").length ?? 0,
    litTicks: slashes(".map-lit"),
    ticks: slashes(".map-detail"),
    here: { x: hx, y: hy },
  };
};

async function joinDots({ check, open }) {
  const { page, cdp } = await open("joins", {
    closeHelp: true,
    hash: "#start=after-end",
  });
  await page.setViewport({ width: 1280, height: 720 });
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  // Spoilers on, to find the pills by their labels.
  await pressKey(cdp, "s", "KeyS", 83, "s");
  await sleep(150);
  const drawn = await page.evaluate(READ_JOINS);
  const pill = (r, start) => r.pills.find((p) => p.label.startsWith(start));
  const goOn = pill(drawn, "1. Go on:");
  const oneA = pill(drawn, "1. 1a:");
  const onRow = (list, y) => list.filter((p) => Math.abs(p.y - y) < 0.5);
  // On Go on's row: only the doors' join (both doors' lines meet there),
  // right of the next count; Go on's own count reads 2.
  const goOnDots = goOn ? onRow(drawn.dots, goOn.y) : [];
  const goOnCount = goOn
    ? onRow(drawn.counts, goOn.y)
        .filter((c) => c.x > goOn.x)
        .sort((a, b) => a.x - b.x)[0]
    : undefined;
  const oneADots = oneA ? onRow(drawn.dots, oneA.y) : [];
  const oneACount = oneA
    ? onRow(drawn.counts, oneA.y)
        .filter((c) => c.x > oneA.x)
        .sort((a, b) => a.x - b.x)[0]
    : undefined;
  await page.screenshot({ path: join(shots, "joins-full-1280x720.png") });
  check(
    "a join's dot only where lines meet: none after Go on (its count reads 2, its line and the red door's end together) or on route 1's row (1a and route 1 each the only line into their joins; 1a's count reads 3); one where the doors' lines meet",
    goOn !== undefined &&
      oneA !== undefined &&
      goOnDots.length === 1 &&
      goOnCount?.text === "2" &&
      goOnDots[0].x > goOnCount.x &&
      oneADots.length === 0 &&
      oneACount?.text === "3",
    { goOn, goOnDots, goOnCount, oneADots, oneACount },
  );

  // Hover route 1: lit on through both joins and Aftermath to the story's
  // end mark, where the marker sits.
  const litOn = async () => {
    const r1 = pill(await page.evaluate(READ_JOINS), "1. Route 1:");
    if (r1 === undefined) return null;
    await mouse(
      cdp,
      "mouseMoved",
      r1.box.x + r1.box.w / 2,
      r1.box.y + r1.box.h / 2,
      0,
    );
    await sleep(150);
    return page.evaluate(READ_JOINS);
  };
  const atHere = (r) =>
    r.litEnds.length === 1 &&
    Math.abs(r.litEnds[0].x - r.here.x) < 1 &&
    Math.abs(r.litEnds[0].y - r.here.y) < 1;
  const wide = await litOn();
  await page.screenshot({ path: join(shots, "joins-hover-1280x720.png") });
  check(
    "at 1280x720 a hover on route 1's pill lights on through the joins and Aftermath (its heading lit) to the story's end mark, the marker's place, across the band cut before it",
    wide?.lighting &&
      wide.litChapters === 1 &&
      atHere(wide) &&
      wide.ticks > 0 &&
      wide.litTicks >= 2,
    wide && {
      lighting: wide.lighting,
      litChapters: wide.litChapters,
      litEnds: wide.litEnds,
      here: wide.here,
      ticks: wide.ticks,
      litTicks: wide.litTicks,
    },
  );

  // Wrapped at 800x600: more band cuts, the lit path follows them.
  const vb = (await page.evaluate(READ_MAP)).view;
  await mouse(cdp, "mouseMoved", vb.x + 4, vb.y + vb.h - 4, 0);
  await page.setViewport({ width: 800, height: 600 });
  await sleep(400);
  const narrowDrawn = await page.evaluate(READ_JOINS);
  const narrow = await litOn();
  await page.screenshot({ path: join(shots, "joins-hover-800x600.png") });
  check(
    "wrapped at 800x600 the same hover follows route 1's line across each band cut onto the next band, through Aftermath to the story's end mark",
    narrow?.lighting &&
      narrow.litChapters === 1 &&
      atHere(narrow) &&
      narrowDrawn.ticks > wide?.ticks &&
      narrow.litTicks >= 2,
    narrow && {
      litChapters: narrow.litChapters,
      litEnds: narrow.litEnds,
      here: narrow.here,
      ticks: narrowDrawn.ticks,
      litTicks: narrow.litTicks,
    },
  );
}

// Phase 63 item 12h: the drawn line along "Go on"'s row, world units: the
// pill (left edge and line), each straight piece on its row by look (the
// stretches' and the join lines'), and the join dots' centres on it.
const READ_ROW = (prefix) => {
  const panel = document.getElementById("branchmap");
  const pill = Array.from(
    panel?.querySelectorAll(".map-detail [data-r]") ?? [],
  ).find((el) => (el.getAttribute("aria-label") ?? "").startsWith(prefix));
  if (pill === undefined) return null;
  const [x, y] = (pill.getAttribute("transform") ?? "")
    .match(/translate\(([-\d.e]+) ([-\d.e]+)\)/)
    .slice(1)
    .map(Number);
  const pieces = [];
  for (const path of panel.querySelectorAll(
    ".map-detail > path.map-run, .map-detail > path.map-join",
  ))
    for (const m of (path.getAttribute("d") ?? "").matchAll(
      /M([-\d.e]+) ([-\d.e]+)H([-\d.e]+)/g,
    ))
      if (Math.abs(Number(m[2]) - y) < 0.01)
        pieces.push({
          cls: path.getAttribute("class"),
          x0: Number(m[1]),
          x1: Number(m[3]),
        });
  const dots = [];
  for (const path of panel.querySelectorAll(".map-detail > path.map-dot"))
    for (const m of (path.getAttribute("d") ?? "").matchAll(
      /M([-\d.e]+) ([-\d.e]+)a5 5/g,
    ))
      if (Math.abs(Number(m[2]) - y) < 0.01) dots.push(Number(m[1]) + 5);
  return { x, y, pieces, dots };
};

// The row after "Go on" as one line: from the pill's right edge, the
// stretches' pieces end to end (each `looks` in turn), then the one join
// line, into the doors' dot. No join piece where "Go on"'s dot went.
function rowUnbroken(row, looks) {
  if (row === null) return { ok: false, row };
  const eps = 0.01;
  const right = row.x + 32;
  const after = row.pieces
    .filter((p) => p.x0 >= right - eps)
    .sort((a, b) => a.x0 - b.x0);
  const joins = after.filter((p) => p.cls === "map-join");
  const dot = row.dots.find((d) => d > right) ?? Number.NaN;
  const join = joins[0];
  const runs = after.filter(
    (p) => p.cls.startsWith("map-run") && join && p.x1 <= join.x0 + eps,
  );
  const touching = runs.every(
    (p, i) => i === 0 || Math.abs(p.x0 - runs[i - 1].x1) < eps,
  );
  const ok =
    joins.length === 1 &&
    Math.abs(join.x1 - dot) < eps &&
    runs.length === looks.length &&
    runs.every((p, i) => p.cls === `map-run map-run-${looks[i]}`) &&
    Math.abs(runs[0].x0 - right) < eps &&
    Math.abs(runs.at(-1).x1 - join.x0) < eps &&
    touching;
  return { ok, right, dot, runs, joins };
}

// Each drawn element's shape (Phase 63 item 12h): its computed dash
// pattern, width, caps and whether it is filled, with, for the lines, dots
// and end marks (one path per look), its subpaths, and for each node
// (pill, decision, span box, chapter plate) its box in world units.
const READ_SHAPES = () => {
  const shape = (el) => {
    const cs = getComputedStyle(el);
    return {
      dash: cs.strokeDasharray,
      width: cs.strokeWidth,
      cap: cs.strokeLinecap,
      filled: cs.fill !== "none",
    };
  };
  const panel = document.getElementById("branchmap");
  const lines = {};
  for (const path of panel.querySelectorAll(".map-detail > path"))
    lines[path.getAttribute("class")] = {
      shape: shape(path),
      subs: (path.getAttribute("d") ?? "").split(/(?=M)/),
    };
  const nodes = Array.from(
    panel.querySelectorAll(".map-detail > g.map-node"),
  ).map((g) => {
    const [tx, ty] = (g.getAttribute("transform") ?? "")
      .match(/translate\(([-\d.e]+) ([-\d.e]+)\)/)
      .slice(1)
      .map(Number);
    const rect = g.querySelector("rect");
    const b = rect.getBBox();
    return {
      key: g.getAttribute("aria-label"),
      box: [tx + b.x, ty + b.y, b.width, b.height],
      shape: shape(rect),
      hovered: g.matches(":hover"),
    };
  });
  // The hover's overlay: its line paths by look, and each node outline in
  // it measured as its own path.
  const lit = panel.querySelector(".map-world .map-lit");
  const litLines = [];
  const litBoxes = [];
  for (const path of lit?.querySelectorAll(":scope > path") ?? []) {
    const cls = path.getAttribute("class");
    const subs = (path.getAttribute("d") ?? "").split(/(?=M)/);
    if (!cls.startsWith("map-box")) {
      litLines.push({ cls, shape: shape(path), subs });
      continue;
    }
    for (const sub of subs) {
      const one = path.cloneNode();
      one.setAttribute("d", sub);
      lit.append(one);
      const b = one.getBBox();
      one.remove();
      litBoxes.push({
        cls,
        box: [b.x, b.y, b.width, b.height],
        shape: shape(path),
      });
    }
  }
  return {
    lines,
    nodes,
    litLines,
    litBoxes,
    lighting:
      panel.querySelector(".map-svg")?.classList.contains("map-lighting") ??
      false,
  };
};

// Every lit element against its unlit original (`before`, read with the
// map unlit): the same shape; lines' subpaths among the original's, node
// outlines on an original node's box; the hovered node's own outline as
// unlit too (`hovered` nodes under the pointer: none over a line).
function sameShapes(before, during, hovered = 1) {
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 0.01);
  const wrong = [];
  for (const l of during.litLines) {
    const o = before.lines[l.cls];
    if (o === undefined) wrong.push({ line: l.cls, why: "no original" });
    else if (!same(l.shape, o.shape))
      wrong.push({ line: l.cls, lit: l.shape, unlit: o.shape });
    else {
      const missing = l.subs.filter((sub) => !o.subs.includes(sub));
      if (missing.length > 0) wrong.push({ line: l.cls, missing });
    }
  }
  for (const b of during.litBoxes) {
    const o = before.nodes.find((n) => near(n.box, b.box));
    if (o === undefined) wrong.push({ box: b.cls, at: b.box, why: "no node" });
    else if (!same(b.shape, o.shape))
      wrong.push({ box: o.key, lit: b.shape, unlit: o.shape });
  }
  const under = during.nodes.filter((n) => n.hovered);
  for (const n of under) {
    const o = before.nodes.find((m) => m.key === n.key);
    if (!same(n.shape, o?.shape))
      wrong.push({ hovered: n.key, now: n.shape, unlit: o?.shape });
  }
  return {
    ok:
      during.lighting &&
      during.litLines.length > 0 &&
      during.litBoxes.length > 0 &&
      under.length === hovered &&
      wrong.length === 0,
    lines: during.litLines.length,
    boxes: during.litBoxes.length,
    hovered: under.length,
    wrong,
  };
}

async function litShapes({ check, open }) {
  const { page, cdp } = await open("shapes", {
    closeHelp: true,
    manualChoices: true,
  });
  await page.setViewport({ width: 1280, height: 720 });
  // The row's pill by its label: Spoilers on where it is not shown yet.
  const readRow = async () => {
    let row = await page.evaluate(READ_ROW, "1. Go on");
    if (row === null) {
      await pressS(cdp);
      await sleep(150);
      row = await page.evaluate(READ_ROW, "1. Go on");
    }
    return row;
  };
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const unseen = rowUnbroken(await readRow(), ["unseen"]);
  await page.screenshot({ path: join(shots, "shapes-row-unseen.png") });
  await pressM(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });

  // Route 3, the red door, "Go on": its stretch read, the red door's last
  // screen after its join not.
  await spaceTo(page, cdp, "branch-decide");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "3");
  await sleep(100);
  await spaceTo(page, cdp, "route3-start");
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "1");
  await sleep(100);
  const onRed = await spaceTo(page, cdp, "door-red", 3);
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await pressDigit(cdp, "1");
  await sleep(100);
  const onGo = await spaceTo(page, cdp, "red-go", 3);
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const mixed = rowUnbroken(await readRow(), ["seen", "unseen"]);
  await page.screenshot({ path: join(shots, "shapes-row-read.png") });
  check(
    "the line after Go on has no break where its join's dot went: from its pill each stretch meets the next end to end in its own look (all unseen at the start; Go on read, the red door's last screen not, after it) up to the one join line into the doors' dot",
    unseen.ok && onRed && onGo && mixed.ok,
    { unseen, onRed, onGo, mixed },
  );

  // Hover each target in each view; compare what lights with the map
  // unlit.
  const targets = [
    ["Go on", "[data-r]", "1. Go on"],
    ["Route 1", "[data-r]", "1. Route 1"],
    ["the doors' choice", "[data-d]", "Route 3: which door"],
    ["the interlude box", "[data-s]", ""],
  ];
  const results = [];
  for (const view of ["full", "fit"]) {
    await showMapView(page, cdp, view);
    const vb = (await page.evaluate(READ_MAP)).view;
    await mouse(cdp, "mouseMoved", vb.x + 4, vb.y + vb.h - 4, 0);
    await sleep(150);
    const before = await page.evaluate(READ_SHAPES);
    for (const [name, sel, prefix] of targets) {
      const box = await page.evaluate(
        (s, p) => {
          const el = Array.from(
            document.querySelectorAll(`#branchmap .map-detail ${s}`),
          ).find((e) => (e.getAttribute("aria-label") ?? "").startsWith(p));
          const r = el?.getBoundingClientRect();
          return r ? { x: r.x, y: r.y, w: r.width, h: r.height } : null;
        },
        sel,
        prefix,
      );
      if (box === null) {
        results.push({ view, name, ok: false, why: "not found" });
        continue;
      }
      const c = centre(box);
      await mouse(cdp, "mouseMoved", c.x, c.y, 0);
      await sleep(150);
      const during = await page.evaluate(READ_SHAPES);
      if (name === "Go on")
        await page.screenshot({
          path: join(shots, `shapes-hover-${view}.png`),
        });
      results.push({ view, name, ...sameShapes(before, during) });
      await mouse(cdp, "mouseMoved", vb.x + 4, vb.y + vb.h - 4, 0);
      await sleep(150);
    }
  }
  check(
    "a hover on Go on, Route 1, the doors' choice node and the interlude box, at Full size and Fit, draws every lit line, dot, end mark, pill, node and box with its unlit original's dash pattern, width, caps, fill and box, the hovered node's own outline too: only colours and opacity change",
    results.length === 8 && results.every((r) => r.ok),
    results.filter((r) => !r.ok).length === 0
      ? results.map(
          (r) => `${r.view} ${r.name}: ${r.lines} lines, ${r.boxes} boxes`,
        )
      : results.filter((r) => !r.ok),
  );
}

// Phase 63 item 12i: screen points on the demo's lines, from the drawn
// nodes and the view's scale: the doors' lone second-route line (right of
// the blue door's pill), the blue lane "Choose again" and the interlude
// share (left of Go on's pill, on the interlude box's row), the line into
// "Aftermath" (just left of its heading, which starts a band at Fit) and
// the main line
// between "Video" and "Presentation" (before any choice); with the boxes
// of the blue door's pill and the Aftermath heading.
const READ_LINE_POINTS = () => {
  const panel = document.getElementById("branchmap");
  const box = (sel, prefix) => {
    const el = Array.from(
      panel?.querySelectorAll(`.map-detail ${sel}`) ?? [],
    ).find((e) => (e.getAttribute("aria-label") ?? "").startsWith(prefix));
    const r = el?.getBoundingClientRect();
    return r ? { x: r.x, y: r.y, w: r.width, h: r.height } : null;
  };
  const s = Number(
    panel?.querySelector(".map-stage")?.dataset.view.split(" ")[2] ?? "NaN",
  );
  const blue = box("[data-r]", "2. The blue door");
  const goOn = box("[data-r]", "1. Go on");
  const doors = box("[data-d]", "Route 3: which door");
  const interlude = box("[data-s]", "");
  const after = box("[data-c]", "Aftermath");
  const video = box("[data-c]", "Video");
  const look = box("[data-c]", "Presentation");
  const mid = (b) => b.y + b.h / 2;
  if (![blue, goOn, doors, interlude, after, video, look].every(Boolean))
    return null;
  return {
    scale: s,
    blue: { x: blue.x + blue.w + 100 * s, y: mid(blue) },
    lane: {
      x: (doors.x + doors.w / 2 + goOn.x + goOn.w / 2) / 2,
      y: mid(interlude),
    },
    after: { x: after.x - 30 * s, y: mid(after) },
    pre: { x: (video.x + video.w + look.x) / 2, y: mid(video) },
    bluePill: blue,
    afterHeading: after,
  };
};

// What a hover lights and says: whether the map is lit, the lit pills'
// labels (by `data-pill`, from their nodes' labels), how many lit nodes
// are in the hover look, and the tip's rows (a line's: title and prompt
// per route; a node's: its title and status).
const READ_LINE_HOVER = () => {
  const panel = document.getElementById("branchmap");
  const tip = panel?.querySelector(".map-tip");
  const label = (key) =>
    panel
      ?.querySelector(`.map-detail [data-r="${key}"]`)
      ?.getAttribute("aria-label") ?? "";
  return {
    lighting:
      panel?.querySelector(".map-svg")?.classList.contains("map-lighting") ??
      false,
    pills: Array.from(
      panel?.querySelectorAll(".map-lit [data-pill]") ?? [],
    ).map((el) => label(el.getAttribute("data-pill"))),
    hot: panel?.querySelectorAll(".map-lit .map-hot").length ?? 0,
    tip:
      tip === null || tip === undefined || tip.hidden
        ? null
        : Array.from(tip.children).map((el) =>
            el.classList.contains("map-tip-route")
              ? Array.from(el.children).map((c) => c.textContent)
              : el.textContent,
          ),
  };
};

async function lineHover({ check, open }) {
  const { page, cdp } = await open("linehover", { closeHelp: true });
  await page.setViewport({ width: 1280, height: 720 });
  await openMap(page, cdp);
  await pressS(cdp); // Spoilers on: the labels, to find and to read
  await sleep(150);
  const results = [];
  for (const view of ["full", "fit"]) {
    await showMapView(page, cdp, view);
    const vb = (await page.evaluate(READ_MAP)).view;
    const away = async () => {
      await mouse(cdp, "mouseMoved", vb.x + 4, vb.y + vb.h - 4, 0);
      await sleep(120);
    };
    const at = async (p, dy = 0) => {
      await mouse(cdp, "mouseMoved", p.x, p.y + dy, 0);
      await sleep(150);
      return page.evaluate(READ_LINE_HOVER);
    };
    await away();
    const unlit = await page.evaluate(READ_SHAPES);
    const pts = await page.evaluate(READ_LINE_POINTS);
    if (pts === null) {
      results.push({ view, ok: false, why: "nodes not found" });
      continue;
    }
    // Lit pills: exactly these titles (each label is "title: status").
    const lights = (r, titles) =>
      r.lighting &&
      r.hot === 0 &&
      r.pills.length === titles.length &&
      titles.every((t) => r.pills.some((l) => l.startsWith(`${t}:`)));
    // Each line hover's lit elements keep their unlit shapes (item 12h).
    const shapes = [];
    const shaped = async (name) => {
      const s = sameShapes(unlit, await page.evaluate(READ_SHAPES), 0);
      shapes.push({ name, ...s });
    };
    const blue = await at(pts.blue);
    await shaped("blue");
    await page.screenshot({
      path: join(shots, `linehover-${view}-blue-door.png`),
    });
    const lane = await at(pts.lane);
    await shaped("lane");
    await page.screenshot({ path: join(shots, `linehover-${view}-lane.png`) });
    const after = await at(pts.after);
    await shaped("after");
    await page.screenshot({
      path: join(shots, `linehover-${view}-aftermath.png`),
    });
    const pre = await at(pts.pre);
    await page.screenshot({
      path: join(shots, `linehover-${view}-main-line.png`),
    });
    // The hit area: 5 px off the blue door's line still lights it, 8 px
    // off nothing.
    const near = await at(pts.blue, 5);
    const far = await at(pts.blue, 8);
    // A pill over the line, and a heading on it, keep their own hover.
    const pill = await at(centre(pts.bluePill));
    const heading = await at(centre(pts.afterHeading));
    await away();
    const off = await page.evaluate(READ_LINE_HOVER);
    const want = {
      blue: [["2. The blue door", "Route 3: which door first?"]],
      lane: [
        ["1. The red door", "Route 3: which door first?"],
        ["1. Go on", "Open the red door?"],
        ["2. Choose again", "Open the red door?"],
        ["2. The blue door", "Route 3: which door first?"],
      ],
      after: [
        ["1. Route 1: continues the story", "Demo decision: which route?"],
        ["1. 1a: carries on with Route 1", "Nested decision inside Rout…"],
      ],
    };
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    const r = {
      view,
      blue: lights(blue, ["2. The blue door"]) && same(blue.tip, want.blue),
      lane:
        lights(lane, [
          "1. The red door",
          "1. Go on",
          "2. Choose again",
          "2. The blue door",
        ]) && same(lane.tip, want.lane),
      // Route 1's path: its nested choice's routes with it.
      after:
        lights(after, [
          "1. Route 1: continues the story",
          "1. 1a: carries on with Route 1",
          "2. 1b: comes back to this decision",
        ]) && same(after.tip, want.after),
      pre: !pre.lighting && pre.tip === null,
      hitArea: same(near.tip, want.blue) && near.lighting && !far.lighting,
      // Its own path and tip (its decision not reached: no hover look).
      pill:
        pill.lighting &&
        pill.pills.length === 1 &&
        pill.tip?.length === 2 &&
        pill.tip[0] === "2. The blue door",
      heading:
        !heading.lighting &&
        heading.tip?.length === 2 &&
        heading.tip[0] === "Aftermath",
      off: !off.lighting && off.tip === null,
      shapes: shapes.every((x) => x.ok),
    };
    r.ok = Object.entries(r).every(([k, v]) => k === "view" || v === true);
    if (!r.ok)
      Object.assign(r, {
        got: { blue, lane, after, pre, near, far, pill, heading },
        shapes: shapes.filter((x) => !x.ok),
      });
    results.push(r);
  }
  check(
    "at 1280x720, at Full size and Fit, a hover on a line lights the routes whose highlight takes it in, as their pills together, and names them with their choices' prompts, cut short: the doors' lone second-route line the blue door (not Route 3, which holds it), the blue lane Choose again shares with the interlude Choose again and every door route going on into the interlude (Go on after the red door), the line into Aftermath Route 1 (1a with it); the main line before any choice lights nothing and says nothing; every lit line and box keeping its unlit shape; the hit area reaches 5 px off a line, not 8; a pill over a line and a heading on one keep their own hover; moving off clears it",
    results.length === 2 && results.every((r) => r.ok),
    results,
  );
}

/**
 * The routes' lines as `layer` draws them: each colour with the stroke it
 * paints and the levels its runs lie at (screen px), and the rest of what
 * tells a choice from a later test of it.
 */
const READ_ROUTE_LINES = (layer) => {
  const panel = document.getElementById("branchmap");
  const lines = {};
  for (const el of panel.querySelectorAll(`${layer} .map-line`)) {
    const colour = /map-line-(\d)/.exec(el.getAttribute("class"))[1];
    lines[colour] ??= { stroke: getComputedStyle(el).stroke, levels: [] };
    const at = el.getScreenCTM();
    for (const m of el
      .getAttribute("d")
      .matchAll(/M([-\d.e]+) ([-\d.e]+)H([-\d.e]+)/g))
      lines[colour].levels.push(
        [Number(m[1]), Number(m[3])]
          .map((x) => Math.round(x * at.a + at.e))
          .concat(Number(m[2]) * at.d + at.f),
      );
  }
  const tip = panel.querySelector(".map-tip");
  return {
    lines,
    nodes: panel.querySelectorAll(`${layer} [data-d]`).length,
    pills: panel.querySelectorAll(".map-labels [data-pill]").length,
    parts: Array.from(panel.querySelectorAll(`${layer} .map-part`)).map(
      (el) => ({
        label: el.getAttribute("aria-label"),
        button: el.getAttribute("role") === "button",
        w: el.getBoundingClientRect().width,
        text: el.textContent,
        // The lit layer draws all parts of one look as one path.
        boxes: el.getAttribute("d")?.match(/M/g)?.length ?? 1,
      }),
    ),
    ordinary: panel.querySelectorAll(`${layer} .map-run`).length,
    lighting: panel.querySelector(".map-lighting") !== null,
    tip:
      tip === null || tip.hidden
        ? null
        : Array.from(tip.querySelectorAll("strong, span")).map(
            (el) => el.textContent,
          ),
    words: `${panel.textContent} ${Array.from(
      panel.querySelectorAll("[aria-label]"),
    ).map((el) => el.getAttribute("aria-label"))}`,
  };
};

/** Waits for a line of the story on screen. */
const lineShown = (page, id) =>
  page
    .waitForFunction(
      (want) => document.getElementById("overlay-text")?.textContent === want,
      { timeout: 3000 },
      LINES_TEXT[id],
    )
    .then(
      () => true,
      () => false,
    );

/** Reads on with Space to a line; false when a choice comes first. */
async function readTo(page, cdp, id) {
  for (let n = 0; n < 30; n += 1) {
    const at = await page.evaluate(LINE_TEXT);
    if (at === LINES_TEXT[id]) return true;
    if (await page.evaluate(CHOICE_OPEN)) return false;
    await pressSpace(cdp);
    await sleep(90);
  }
  return false;
}

/** Reads on to the choice after this line, and picks a route there. */
async function pickAfter(page, cdp, id, digit) {
  await readTo(page, cdp, id);
  await pressSpace(cdp);
  await page.waitForFunction(CHOICE_OPEN, { timeout: 3000 });
  await sleep(150);
  await pressDigit(cdp, digit);
  await sleep(100);
}

/** The middle of the node whose label starts so. */
const nodeAt = (page, label) =>
  page.evaluate((want) => {
    const el = Array.from(
      document.querySelectorAll("#branchmap .map-detail [data-r]"),
    ).find((e) => (e.getAttribute("aria-label") ?? "").startsWith(want));
    if (el === undefined) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  }, label);

async function routeLines({ check, open }) {
  const folder = buildLinesFolder("map");
  const { page, cdp } = await open("routes", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  await page.setViewport({ width: 1280, height: 720 });
  const read = (layer = ".map-detail") =>
    page.evaluate(READ_ROUTE_LINES, layer);
  const red = `${LINE_LABELS.red}: this part differs`;

  // Before any choice: every part there, none a button, a click nothing.
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const start = await read();
  const firstPart = await page.evaluate(() => {
    const r = document
      .querySelector("#branchmap .map-detail .map-part")
      .getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  });
  await click(cdp, firstPart.x, firstPart.y);
  await sleep(200);
  const still = await page.evaluate(MAP_OPEN);
  const strokes = Object.values(start.lines).map((l) => l.stroke);
  check(
    "a story with two overlapping choices tested four times draws a node for its three real choices and a numbered pill for their seven routes only, a small mark with no figure for each of the nine later parts, five lines each in its own colour, and the ordinary line before and after them",
    start.nodes === 3 &&
      start.pills === 7 &&
      start.parts.length === 9 &&
      start.parts.every((p) => p.w < 12 && p.text === "") &&
      strokes.length === 5 &&
      new Set(strokes).size === 5 &&
      start.ordinary > 0,
    start,
  );
  check(
    "with Spoilers off no part names a route before its choice is reached, none is a button, a click on one does nothing, and the converter's stock question is nowhere on the map",
    start.parts.every((p) => !p.button) &&
      Object.values(LINE_LABELS).every((l) => !start.words.includes(l)) &&
      !start.words.includes(STOCK_PROMPT) &&
      still,
    { parts: start.parts, still },
  );
  await pressM(cdp);
  await page.waitForFunction(MAP_CLOSED, { timeout: 3000 });

  // The blue scarf by the coast road, to the gate's part.
  await pickAfter(page, cdp, "pack", "3");
  await pickAfter(page, cdp, "lane", "1");
  const atGate = await readTo(page, cdp, "gate-other");
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  await page.screenshot({ path: join(shots, "routes-full.png") });
  const now = await read();
  // Just before the chapter's heading all five run side by side.
  const heading = await page.evaluate(() => {
    const r = document
      .querySelector("#branchmap .map-detail [data-c]")
      .getBoundingClientRect();
    return { x: r.x + r.width + 12, y: r.y + r.height / 2 };
  });
  const abreast = Object.values(now.lines)
    .map(({ levels }) =>
      levels.find(
        ([x0, x1, y]) =>
          x0 <= heading.x && x1 >= heading.x && Math.abs(y - heading.y) < 40,
      ),
    )
    .map((level) => level?.[2] ?? Number.NaN)
    .sort((a, b) => a - b);
  const gaps = abreast.slice(1).map((y, i) => y - abreast[i]);
  check(
    "where the routes share the story their five lines run side by side, the lines of one choice 7 px apart and the two choices' a little further, level about the story line",
    atGate &&
      abreast.length === 5 &&
      gaps.map((g) => Math.round(g)).join() === "7,7,10,7" &&
      Math.abs((abreast[0] + abreast[4]) / 2 - heading.y) < 0.6,
    { atGate, abreast, gaps, heading },
  );
  const reached = now.parts.filter((p) => p.button).map((p) => p.label);
  check(
    "a part of a test reached is a button that says whose it is, in the author's words; the ones after it are not",
    reached.length === 4 &&
      reached.filter((l) => l.startsWith(`${red}:`)).length === 2 &&
      reached.some((l) =>
        l.startsWith(
          `${LINE_LABELS.green} or ${LINE_LABELS.blue}: this part differs: `,
        ),
      ),
    now.parts,
  );

  // Hover a route's pill, a part and a line, in each view.
  const results = [];
  for (const view of ["full", "fit"]) {
    await showMapView(page, cdp, view);
    const vb = (await page.evaluate(READ_MAP)).view;
    const hover = async (p) => {
      await mouse(cdp, "mouseMoved", p.x, p.y, 0);
      await sleep(150);
      const lit = await read(".map-lit");
      return { ...lit, tip: lit.tip };
    };
    const pill = await hover(await nodeAt(page, `1. ${LINE_LABELS.red}`));
    await page.screenshot({ path: join(shots, `routes-hover-${view}.png`) });
    const part = await hover(
      await nodeAt(page, `${LINE_LABELS.green} or ${LINE_LABELS.blue}`),
    );
    // The hill road's line down to its own part of the bridge: one route's.
    const drawn = await read();
    const hill = Object.values(drawn.lines)
      .flatMap(({ levels }) => levels)
      .reduce((a, b) => (b[2] > a[2] ? b : a));
    const line = await hover({ x: (hill[0] + hill[1]) / 2, y: hill[2] });
    await mouse(cdp, "mouseMoved", vb.x + 4, vb.y + vb.h - 4, 0);
    await sleep(150);
    const off = await read(".map-lit");
    const r = {
      view,
      // Its line alone.
      pill:
        pill.lighting &&
        Object.keys(pill.lines).length === 1 &&
        // Its three parts, and both of the bridge's, which it passes.
        pill.parts.reduce((n, { boxes }) => n + boxes, 0) === 5,
      pillTip:
        pill.tip?.[0] === `1. ${LINE_LABELS.red}` &&
        pill.tip.slice(2).join("|") ===
          [
            "Differs later at:",
            LINES_TEXT["breeze-1"],
            "The woman at the gate waves at the red scar…",
            "A part not reached yet",
          ].join("|"),
      part:
        part.lighting &&
        Object.keys(part.lines).length === 2 &&
        part.tip?.[0] ===
          `${LINE_LABELS.green} or ${LINE_LABELS.blue}: this part differs`,
      line: line.lighting && Object.keys(line.lines).length === 1,
      off: !off.lighting && off.tip === null,
    };
    r.ok = Object.entries(r).every(([k, v]) => k === "view" || v === true);
    if (!r.ok) Object.assign(r, { got: { pill, part, line, off, hill } });
    results.push(r);
  }
  check(
    "at Full size and Fit a hover on the red scarf's pill lights its line alone with the parts it goes through and says where it differs, two parts by their opening words and the one not reached by none; on the part green and blue share, both their lines, and whose it is; on one route's line that route's alone; moving off clears it",
    results.length === 2 && results.every((r) => r.ok),
    results,
  );
  rmSync(folder, { recursive: true, force: true });
}

/** The strand's level stretches and a layer's lines, on screen. */
const READ_FOLDS = (layer) => {
  const levels = (el) => {
    const at = el.getScreenCTM();
    return Array.from(
      el.getAttribute("d").matchAll(/([-\d.e]+) ([-\d.e]+)H([-\d.e]+)/g),
      (m) => {
        const [a, b] = [Number(m[1]), Number(m[3])].map((x) => x * at.a + at.e);
        return [Math.min(a, b), Math.max(a, b), Number(m[2]) * at.d + at.f];
      },
    );
  };
  const all = (sel) =>
    Array.from(document.querySelectorAll(`#branchmap ${layer} ${sel}`));
  return {
    strand: all(".map-strand").flatMap(levels),
    strandColour: all(".map-strand").map((el) => getComputedStyle(el).stroke),
    lines: all(".map-line").flatMap((el) =>
      levels(el).map((level) => [...level, getComputedStyle(el).stroke]),
    ),
    parts: all(".map-part").reduce(
      (n, el) => n + (el.getAttribute("d")?.match(/M/g)?.length ?? 1),
      0,
    ),
  };
};

async function routeFolds({ check, open }) {
  const folder = buildLinesFolder("folds", foldsManifest());
  const { page, cdp } = await open("folds", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  await page.setViewport({ width: 1280, height: 720 });
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const lastPill = await nodeAt(page, "Unseen route");
  const { scale } = await page.evaluate(READ_MAP);
  const drawn = await page.evaluate(READ_FOLDS, ".map-detail");
  // The routes' lines over the middle of a stretch of the strand.
  const over = ([x0, x1, y]) => {
    const x = (x0 + x1) / 2;
    return drawn.lines
      .filter((l) => l[0] <= x && l[1] >= x && l[2] < y && y - l[2] < 60)
      .map((l) => ({ dy: Math.round(y - l[2]), colour: l[3] }))
      .sort((a, b) => a.dy - b.dy);
  };
  // The strand's last stretch before the first test: all twelve are in play.
  const mark = await page.evaluate(() => {
    const r = document
      .querySelector("#branchmap .map-detail .map-part")
      .getBoundingClientRect();
    return { x: r.x, y: r.y + r.height / 2 };
  });
  const held = drawn.strand
    .filter(
      (s) => s[1] < mark.x && s[1] - s[0] > 20 && Math.abs(s[2] - mark.y) < 60,
    )
    .sort((a, b) => b[1] - a[1])[0];
  const above = held === undefined ? [] : over(held);
  await page.screenshot({ path: join(shots, "folds-full.png") });
  check(
    "with twelve routes in play six lines run side by side in six colours, the other six folded into one strand under them in a colour of its own, at Full size's own scale",
    scale === 1 &&
      lastPill !== null &&
      above.map(({ dy }) => dy).join() === "10,17,27,34,44,51" &&
      new Set(above.map(({ colour }) => colour)).size === 6 &&
      drawn.strandColour.every((c) => above.every((l) => l.colour !== c)),
    { scale, held, above, colours: drawn.strandColour },
  );

  const tip = () =>
    page.evaluate(() => {
      const el = document.querySelector("#branchmap .map-tip");
      return el === null || el.hidden
        ? null
        : Array.from(el.querySelectorAll("strong, span"), (e) => e.textContent);
    });
  const hoverStrand = async () => {
    await mouse(cdp, "mouseMoved", 4, 716, 0);
    await sleep(100);
    await mouse(cdp, "mouseMoved", (held[0] + held[1]) / 2, held[2] + 1, 0);
    await sleep(150);
    return tip();
  };
  const hidden = await hoverStrand();
  await page.evaluate(() => {
    document.querySelector('#branchmap [data-act="spoil"]')?.click();
  });
  await sleep(200);
  const told = await hoverStrand();
  const lit = await page.evaluate(READ_FOLDS, ".map-lit");
  await page.screenshot({ path: join(shots, "folds-strand.png") });
  check(
    "the strand's tip says it holds three choices, their questions only with Spoilers on, and a hover on it lights it",
    hidden?.[0] === "3 choices in this line:" &&
      hidden.length === 4 &&
      hidden.slice(1).every((line) => line === "Decision not reached") &&
      told?.join("|") ===
        [
          "3 choices in this line:",
          ...FOLD_CHOICES.slice(3).map(([prompt]) => prompt),
        ].join("|") &&
      lit.strand.length > 0,
    { hidden, told, lit: lit.strand.length },
  );

  const results = [];
  for (const view of ["full", "fit"]) {
    await showMapView(page, cdp, view);
    const at = await page.evaluate(READ_FOLDS, ".map-detail");
    const pill = await nodeAt(page, `1. ${FOLD_CHOICES[5][1]}`);
    await mouse(cdp, "mouseMoved", pill.x, pill.y, 0);
    await sleep(150);
    const one = await page.evaluate(READ_FOLDS, ".map-lit");
    await page.screenshot({ path: join(shots, `folds-hover-${view}.png`) });
    const said = await tip();
    // Its line where the strand is, over most of the strand's own length.
    const along = at.strand.filter(([x0, x1, y]) =>
      one.lines.some(
        (l) => l[0] <= x0 + 1 && l[1] >= x1 - 1 && Math.abs(l[2] - y) < 0.6,
      ),
    );
    const r = {
      view,
      one: new Set(one.lines.map((l) => l[3])).size === 1,
      noStrand: one.strand.length === 0,
      // The parts of the five tests it passes, and its own of the sixth.
      parts: one.parts === 11,
      along: along.length > 0 && along.some(([x0, x1]) => x1 - x0 > 5),
      tip:
        said?.[0] === `1. ${FOLD_CHOICES[5][1]}` &&
        said.includes("Differs later at:"),
    };
    r.ok = Object.entries(r).every(([k, v]) => k === "view" || v === true);
    if (!r.ok) Object.assign(r, { got: { said, one, strand: at.strand } });
    results.push(r);
    await mouse(cdp, "mouseMoved", 4, 716, 0);
    await sleep(100);
  }
  check(
    "at Full size and Fit a hover on the pill of the choice tested last lights one line, in one colour, on through the parts of the other tests to its own, along the strand's place where it is folded, and says where it differs",
    results.length === 2 && results.every((r) => r.ok),
    results,
  );
  rmSync(folder, { recursive: true, force: true });
}

async function partClick({ check, open }) {
  const folder = buildLinesFolder("part");
  const { page, cdp } = await open("part", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  await page.setViewport({ width: 1280, height: 720 });
  await pickAfter(page, cdp, "pack", "3");
  await pickAfter(page, cdp, "lane", "1");
  const atGate = await readTo(page, cdp, "gate-other");
  await openMap(page, cdp);
  await showMapView(page, cdp, "full");
  const at = await nodeAt(page, `${LINE_LABELS.green}: this part differs`);
  await click(cdp, at.x, at.y);
  const landed = await lineShown(page, "breeze-3");
  const closed = await page.evaluate(MAP_CLOSED);
  // On to the ferry: the later tests read the green scarf's parts, asking
  // nothing; the ordinary choice between them still asks.
  const gate = await readTo(page, cdp, "gate-other");
  await pickAfter(page, cdp, "thirst", "1");
  const bridge = await readTo(page, cdp, "bridge-coast");
  const ferry = await readTo(page, cdp, "ferry-green");
  check(
    "a click on the green scarf's part of the first test, by a reader on the blue one, closes the map and lands on that part, and the story goes on as the green scarf's, its later parts read with no question",
    atGate && landed && closed && gate && bridge && ferry,
    { atGate, landed, closed, gate, bridge, ferry },
  );
  await openMap(page, cdp);
  const words = await page.evaluate(READ_ROUTE_LINES, ".map-detail");
  check(
    "the choice's own question is on its node, and the stock question still nowhere",
    words.words.includes(SCARF_PROMPT) && !words.words.includes(STOCK_PROMPT),
    { words: words.words },
  );
  rmSync(folder, { recursive: true, force: true });
}
