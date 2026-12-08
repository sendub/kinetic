// Play all routes (docs/plan.md Phase 18, "Play all routes shows the
// choice"): with `Play all routes` on, every decision's #choice still shows,
// with a status line and a draining bar counting down for the screen's
// reading time plus comprehension time per row (never under
// AUTO_PICK_MIN_MS, docs/plan.md Phase 20). The row it will pick is marked
// from the countdown's start; then it lights up as picked for
// AUTO_PICK_SHOW_MS and the route starts. The shortest unplayed
// route goes first, the continuing route last. A re-offer says which route
// just ended. Space takes the pick at once; a digit picks another route;
// `c` over the choice freezes the countdown. Inside a skip-all burst there
// is no countdown, only the highlight, and one Tab carries the whole story.
// Tab during a countdown (docs/plan.md Phase 43) shows "Skip on" over the
// choice and changes nothing there; the auto-pick is the answer, and skip
// runs on through the route it enters when that route was read.
// heldSpan (Phase 61 item 12, the folder of heldspan.mjs): a shared span
// holding a decision is read whole by the first route of the pass to reach
// it, its decision's routes included; a later route skips through it as
// read, under its pill, passing the decision inside with no choice screen,
// and the span its `then` names after it; then the outer choice comes back
// with its continuing route next.
// leadReturn (Phase 61 item 13b, heldspan.mjs's second folder): a nested
// choice's route goes on into a span of the enclosing decision, whose
// choice's routes go on into another of its spans; that span's end goes
// back out through the route that led in, so the nested choice comes back
// for its other route before the story carries on.
// leadWalk (Phase 61 item 13c, heldspan.mjs's third folder): an outer route
// and a route of a choice nested in it both go on into one span; after
// the nested route's skip through the span, a wheel notch back from the
// nested choice offered again into the span keeps the nested route as the
// way in, so the span's end offers the nested choice again for its other
// route, not the outer choice.

import {
  branch,
  CHOICE_OPEN,
  CONFIG_CONTROL,
  CONFIG_OPEN,
  clickCenter,
  closeSettings,
  currentItemId,
  HELP_OPEN,
  INSTALL_BRANCH_LOG,
  INSTALL_PILL_LOG,
  item,
  ON_TEXT,
  openSettings,
  pressA,
  pressC,
  pressDigit,
  pressSpace,
  pressTab,
  READ_CHOICE,
  READ_CONFIG_OVERLAY,
  readBranchLog,
  readPills,
  sleep,
  wheel,
} from "./harness.mjs";
import {
  buildHeldFolder,
  HELD_FIRE,
  HELD_LABELS,
  HELD_TEXT,
  HELD_WAYS,
  LEAD_CAIRN,
  LEAD_FIRE,
  LEAD_LABELS,
  LEAD_PATHS,
  LEAD_TEXT,
  leadManifest,
  WALK_DOWN,
  WALK_HALL,
  WALK_LABELS,
  WALK_TEXT,
  walkManifest,
} from "./heldspan.mjs";

export const title =
  "play all routes: on-screen auto-picks, countdown, skip, a span holding a decision read once per pass, a span's end back through the route that led in, also after a wheel notch";

// Story logic, which the engine does not change: Chrome only
// (docs/plan.md Phase 62 item 6).
export const engines = ["chrome"];

const AUTO_PICK_MIN_MS = 2500; // machine.ts
const AUTO_PICK_SHOW_MS = 700; // machine.ts
const MS_PER_CHAR = 60; // DEFAULT_SETTINGS at reading speed 1.00x
const CHOICE_BASE_MS = 1500; // machine/choicetext.ts
const CHOICE_PER_ROW_MS = 1000; // machine/choicetext.ts
const ROUTE_PILL_MS = 1600; // render/app.ts
const TOLERANCE_MS = 500;
// The test time scale (docs/plan.md Phase 62 item 7) of the sessions that
// only wait a countdown out: the player counts each down at a quarter of
// its length (the picked row's highlight keeps its own), long enough for
// the keys they press during one. manualSession, which times countdowns
// against countdownMs, keeps real timers as the canary.
const PLAYALL_SCALE = 0.25;

const outer = branch("outer");
const nested = branch("nested");
const doors = branch("doors");
const redConfirm = branch("red-confirm");
const routeLabel = (b, id) => b.routes.find((r) => r.id === id).label;
/**
 * The countdown for a choice screen, written out longhand: every word it
 * draws (prompt, status line with its "Back in time" lead, each route label
 * and the `seen` marker on each route read, by default the one that just
 * ended) at MS_PER_CHAR, plus the comprehension time for its rows. Neither
 * demo decision draws the return row under play-all (the continuing route
 * goes last).
 */
const countdownMs = (b, backFrom, seen = [backFrom]) => {
  const back =
    backFrom === undefined
      ? ""
      : `Back in time: “${routeLabel(b, backFrom)}” is done. `;
  const rows = b.routes.map((r) =>
    seen.includes(r.id) ? `${r.label} seen` : r.label,
  );
  const screen = [b.prompt, `${back}Play all routes picks in 0 s`, ...rows];
  return Math.max(
    AUTO_PICK_MIN_MS,
    [...screen.join(" ")].length * MS_PER_CHAR +
      CHOICE_BASE_MS +
      CHOICE_PER_ROW_MS * rows.length,
  );
};

// A page-side timeline: every visible change (#choice up/down and its
// rows, the #flash pill text and opacity, the ending hint, the caption, the
// painted image, #choice) recorded once with a performance.now() stamp, so
// holds are measured from the page's own clock, not the driver's polling.
const INSTALL_TIMELINE = () => {
  window.__timeline = [];
  if (window.__timelineObs) window.__timelineObs.disconnect();
  let last = "";
  let lastSnap = null;
  // Skip paces by pictures (docs/plan.md Phase 18): a burst walks its
  // `text` lines in zero time inside one task, so the observer's callback
  // sees only the final DOM. Each line the renderer wrote is still in the
  // mutation records (the nodes it put in #overlay-text keep their text:
  // one record per line drawn, a text node, or several and emphasis
  // elements for a line with text tags), so those are logged first, as
  // hidden-caption entries.
  const lines = (records) => {
    for (const record of records ?? []) {
      if (record.target?.id !== "overlay-text" || lastSnap === null) continue;
      const data = Array.from(record.addedNodes, (n) => n.textContent).join("");
      if (data === "" || data === lastSnap.text) continue;
      lastSnap = { ...lastSnap, text: data };
      last = JSON.stringify(lastSnap);
      window.__timeline.push({ t: performance.now(), ...lastSnap });
    }
  };
  const probe = (records) => {
    lines(records);
    const flash = document.getElementById("flash");
    const hint = document.getElementById("end-card");
    const choice = document.getElementById("choice");
    const img = document.getElementById("visual-image");
    const snap = {
      flash: flash ? flash.textContent : null,
      flashOpaque: flash ? flash.style.opacity !== "0" : null,
      hint: hint !== null && !hint.hidden,
      text: document.getElementById("overlay-text")?.textContent ?? "",
      img: img ? (img.getAttribute("src") ?? "") : "",
      choice: choice !== null && !choice.hidden,
      prompt:
        choice !== null && !choice.hidden
          ? (choice.querySelector(".choice-title")?.textContent ?? "")
          : null,
      // the status line without its ticking seconds, so a tick is no change
      status:
        choice !== null && !choice.hidden
          ? (choice
              .querySelector(".choice-auto:not([hidden]) .choice-auto-text")
              ?.textContent?.replace(/\d+ s$/, "N s") ?? null)
          : null,
      picked:
        choice?.querySelector("[data-choice-picked] .choice-label")
          ?.textContent ?? null,
      next:
        choice?.querySelector("[data-choice-next] .choice-label")
          ?.textContent ?? null,
      // every word #choice draws (prompt, status with its seconds, hint,
      // rows), so the pick can be shown to change none of them (Phase 24)
      words: choice !== null && !choice.hidden ? choice.textContent : null,
    };
    const key = JSON.stringify(snap);
    if (key === last) return;
    last = key;
    lastSnap = snap;
    window.__timeline.push({ t: performance.now(), ...snap });
  };
  window.__timelineObs = new MutationObserver(probe);
  window.__timelineObs.observe(document.body, {
    subtree: true,
    childList: true,
    attributes: true,
    attributeFilter: ["src", "hidden", "style"],
    characterData: true,
  });
  probe();
};

const READ_AUTO = () => {
  const c = document.getElementById("choice");
  if (c === null || c.hidden) return { open: false };
  const auto = c.querySelector(".choice-auto");
  return {
    open: true,
    prompt: c.querySelector(".choice-title")?.textContent ?? "",
    hint: c.querySelector(".choice-hint")?.textContent ?? "",
    autoShown: auto !== null && !auto.hidden,
    status: c.querySelector(".choice-auto-text")?.textContent ?? "",
    barWidth: c.querySelector(".choice-auto-fill")?.getBoundingClientRect()
      .width,
    picked:
      c.querySelector("[data-choice-picked] .choice-label")?.textContent ??
      null,
    next:
      c.querySelector("[data-choice-next] .choice-label")?.textContent ?? null,
    nextLook: (() => {
      const row = c.querySelector("[data-choice-next]");
      const plain = c.querySelector(
        ".choice-row:not([data-choice-next]):not([data-choice-picked])",
      );
      if (row === null || plain === null) return null;
      const a = getComputedStyle(row);
      const b = getComputedStyle(plain);
      return {
        differs:
          a.borderColor !== b.borderColor ||
          a.backgroundColor !== b.backgroundColor ||
          a.boxShadow !== b.boxShadow,
      };
    })(),
    seen: Array.from(c.querySelectorAll(".choice-row")).map(
      (row) => row.querySelector(".choice-seen") !== null,
    ),
  };
};

const readTimeline = (page) => page.evaluate(() => window.__timeline);
const pageNow = (page) => page.evaluate(() => performance.now());

/**
 * Turn the Esc screen's switches on (Phase 26) (play-all always; skip-all when asked). Play all
 * routes is on by default (docs/plan.md Phase 24), so its switch is only
 * clicked if a fresh profile somehow shows it off.
 */
async function configure(page, cdp, { skipAll }) {
  await openSettings(page, cdp);
  const cfg = await page.evaluate(READ_CONFIG_OVERLAY);
  if (skipAll) await clickCenter(cdp, CONFIG_CONTROL.skip);
  if (cfg.playPressed !== "true") await clickCenter(cdp, CONFIG_CONTROL.play);
  const after = await page.evaluate(READ_CONFIG_OVERLAY);
  await closeSettings(page, cdp); // its key closes it (a click never does)
  const closed = !(await page.evaluate(CONFIG_OPEN));
  return { after, closed };
}

/** Space until the screen shows `id`; tolerant of media holds. */
async function walkTo(page, cdp, id, timeoutMs = 40000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if ((await currentItemId(page)) === id) return true;
    await pressSpace(cdp);
    await sleep(120);
  }
  return (await currentItemId(page)) === id;
}

/** Wait until the screen shows `id` (no input). */
async function waitFor(page, id, timeoutMs = 5000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if ((await currentItemId(page)) === id) return true;
    await sleep(40);
  }
  return false;
}

/** Each #choice up/down span: {prompt, shownAt, hiddenAt, ms, entries}. */
function choiceSpans(timeline) {
  const spans = [];
  let open = null;
  for (const e of timeline) {
    if (e.choice && open === null)
      open = { prompt: e.prompt, shownAt: e.t, entries: [] };
    if (open !== null && e.choice) open.entries.push(e);
    if (!e.choice && open !== null) {
      spans.push({ ...open, hiddenAt: e.t, ms: e.t - open.shownAt });
      open = null;
    }
  }
  if (open !== null) spans.push({ ...open, hiddenAt: null, ms: null });
  return spans;
}

/** When the picked row first lit up inside a span, or null. */
const pickedAt = (span) =>
  span.entries.find((e) => e.picked !== null)?.t ?? null;

/**
 * The words #choice drew across a span's picked phase (Phase 24): the
 * countdown's last frame, then every frame from the pick until the choice
 * hid. A clean pick has one distinct text there.
 */
function pickedPhaseWords(span) {
  const lit = span === undefined ? null : pickedAt(span);
  if (lit === null) return null;
  const last = span.entries.filter((e) => e.t < lit).at(-1);
  const during = span.entries.filter((e) => e.t >= lit);
  return {
    last: last?.words ?? null,
    during: [...new Set(during.map((e) => e.words))],
  };
}
const wordsFrozen = (w) =>
  w !== null &&
  w.last !== null &&
  w.during.length === 1 &&
  w.during[0] === w.last;

/** Each #flash pill: its text, when it showed and when its fade began. */
function pillSpans(timeline) {
  const spans = [];
  let open = null;
  for (const e of timeline) {
    if (open !== null && (e.flash !== open.text || e.flashOpaque !== true)) {
      open.fadeAt = e.t;
      open.ms = e.t - open.shownAt;
      spans.push(open);
      open = null;
    }
    if (open === null && e.flash !== null && e.flashOpaque === true) {
      const prev = spans[spans.length - 1];
      // the same pill fading out is not a new pill
      if (!(prev && prev.text === e.flash && prev.fadeAt === e.t)) {
        open = { text: e.flash, shownAt: e.t };
      }
    }
  }
  if (open !== null) spans.push({ ...open, fadeAt: null, ms: null });
  return spans;
}

const firstIndex = (timeline, id) =>
  timeline.findIndex((e) => e.text === item(id).text && item(id).text !== "");
const firstImgIndex = (timeline, id) =>
  timeline.findIndex((e) => e.img === item(id).file);

// Independent parts (each opens its own browser); the runner runs them
// side by side and prints their checks in this order.
export const parts = [
  burstSession,
  manualSession,
  menuSession,
  rewindSession,
  choiceSkipSession,
  heldSpan,
  leadReturn,
  leadWalk,
];

// ---- 8. the way into a span survives a wheel notch back into it -------
async function leadWalk({ check, open }) {
  const folder = buildHeldFolder("leadwalk", walkManifest());
  const { page, cdp } = await open("walk", { closeHelp: true, folder });
  const waitFor = async (fn, arg, timeout = 3000) => {
    try {
      await page.waitForFunction(fn, { timeout }, arg);
      return true;
    } catch {
      return false;
    }
  };
  /** The open choice: its prompt and the row play-all takes. */
  const offer = async () => {
    const opened = await waitFor(CHOICE_OPEN);
    await sleep(150);
    const choice = await page.evaluate(READ_CHOICE);
    return opened
      ? {
          prompt: choice.prompt,
          next: choice.rows?.find((row) => row.next)?.label ?? null,
        }
      : null;
  };
  const read = [];
  /** Space onto each text in turn, noting the ones reached. */
  const through = async (...texts) => {
    for (const text of texts) {
      await pressSpace(cdp);
      if (await waitFor(ON_TEXT, text)) read.push(text);
    }
  };
  const T = WALK_TEXT;
  await through(T.decide);
  await pressSpace(cdp); // the hall counts down: Go left, the shorter
  const first = await offer();
  await through(T.left, T.cellar, T.barrels);
  await pressSpace(cdp); // the cellar ends: the hall again, Go right
  const second = await offer();
  await through(T.right, T.rug);
  await pressSpace(cdp); // the way down counts down: the trapdoor
  const down = await offer();
  await through(T.trapdoor);
  await pressSpace(cdp); // into the cellar, read already: it skips itself
  const downAgain = await offer(); // the stairs next
  await wheel(cdp, true, 1); // back onto the cellar's last line
  const walked = await waitFor(ON_TEXT, T.barrels);
  await pressSpace(cdp); // the cellar ends again: still the trapdoor's
  const afterWalk = await offer();
  await through(T.stairs, T.passage, T.dawn);
  check(
    "play all routes on: Go right holds the way down, whose trapdoor goes on into the cellar as Go right does; after the trapdoor's skip through the cellar, a wheel notch back from the way down offered again onto the cellar's last line keeps the trapdoor as the way in, so the cellar's end offers the way down again with the stairs next, not the hall; every line is read",
    first?.prompt === WALK_HALL &&
      first.next === WALK_LABELS.left &&
      second?.prompt === WALK_HALL &&
      second.next === WALK_LABELS.right &&
      down?.prompt === WALK_DOWN &&
      down.next === WALK_LABELS.trapdoor &&
      downAgain?.prompt === WALK_DOWN &&
      downAgain.next === WALK_LABELS.stairs &&
      walked &&
      afterWalk?.prompt === WALK_DOWN &&
      afterWalk.next === WALK_LABELS.stairs &&
      read.length === 10,
    { first, second, down, downAgain, walked, afterWalk, read },
  );
}

// ---- 7. a span's end goes back through the route that led in ---------
async function leadReturn({ check, open }) {
  const folder = buildHeldFolder("leadreturn", leadManifest());
  const { page, cdp } = await open("lead", { closeHelp: true, folder });
  const waitFor = async (fn, arg, timeout = 3000) => {
    try {
      await page.waitForFunction(fn, { timeout }, arg);
      return true;
    } catch {
      return false;
    }
  };
  /** The open choice: its prompt and the row play-all takes. */
  const offer = async () => {
    const opened = await waitFor(CHOICE_OPEN);
    await sleep(150);
    const choice = await page.evaluate(READ_CHOICE);
    return opened
      ? {
          prompt: choice.prompt,
          next: choice.rows?.find((row) => row.next)?.label ?? null,
        }
      : null;
  };
  const read = [];
  /** Space onto each text in turn, noting the ones reached. */
  const through = async (...texts) => {
    for (const text of texts) {
      await pressSpace(cdp);
      if (await waitFor(ON_TEXT, text)) read.push(text);
    }
  };
  const T = LEAD_TEXT;
  await through(T.decide);
  await pressSpace(cdp); // the paths count down: the ford, the shorter
  const first = await offer();
  await through(T.wade);
  await pressSpace(cdp); // the ford ends: the paths again
  const second = await offer();
  await through(T.climb, T.cairn);
  await pressSpace(cdp); // the cairn counts down
  const cairn = await offer();
  await through(T.down, T.camp);
  await pressSpace(cdp); // the fire counts down
  const fire = await offer();
  await through(T.tend, T.dawn);
  await pressSpace(cdp); // dawn ends: the fire again, for Sleep
  const fireAgain = await offer();
  await through(T.sleep);
  await page.evaluate(INSTALL_PILL_LOG);
  await pressSpace(cdp); // into dawn, read already: it skips itself
  const cairnAgain = await offer(); // back out through Go down
  const pills = await readPills(page);
  await through(T.rest, T.climb2, T.night);
  check(
    "play all routes on: after Sleep, the end of dawn (a span of the outer choice, skipped as read) goes back out through Go down, the route that led into camp, so the cairn's choice comes back with Rest at the cairn next, whose close reads on to the end of the ridge path and then past the outer choice; every line is read",
    first?.prompt === LEAD_PATHS &&
      first.next === LEAD_LABELS.wade &&
      second?.prompt === LEAD_PATHS &&
      second.next === LEAD_LABELS.climb &&
      cairn?.prompt === LEAD_CAIRN &&
      cairn.next === LEAD_LABELS.down &&
      fire?.prompt === LEAD_FIRE &&
      fire.next === LEAD_LABELS.tend &&
      fireAgain?.prompt === LEAD_FIRE &&
      fireAgain.next === LEAD_LABELS.sleep &&
      cairnAgain?.prompt === LEAD_CAIRN &&
      cairnAgain.next === LEAD_LABELS.rest &&
      pills.includes("Read already: skipping") &&
      read.length === 12,
    { first, second, cairn, fire, fireAgain, cairnAgain, pills, read },
  );
}

// ---- 6. a shared span holding a decision, once per pass --------------
async function heldSpan({ check, open }) {
  const folder = buildHeldFolder("playall");
  const { page, cdp } = await open("held", { closeHelp: true, folder });
  const waitFor = async (fn, arg, timeout = 3000) => {
    try {
      await page.waitForFunction(fn, { timeout }, arg);
      return true;
    } catch {
      return false;
    }
  };
  /** The open choice: its prompt and the row play-all takes. */
  const offer = async () => {
    const opened = await waitFor(CHOICE_OPEN);
    await sleep(150);
    const choice = await page.evaluate(READ_CHOICE);
    return opened
      ? {
          prompt: choice.prompt,
          next: choice.rows?.find((row) => row.next)?.label ?? null,
        }
      : null;
  };
  const read = [];
  /** Space onto each text in turn, noting the ones reached. */
  const through = async (...texts) => {
    for (const text of texts) {
      await pressSpace(cdp);
      if (await waitFor(ON_TEXT, text)) read.push(text);
    }
  };
  const T = HELD_TEXT;
  await through(T.decide);
  await pressSpace(cdp); // the ways count down
  const first = await offer();
  await through(T.ridge, T.camp);
  await pressSpace(cdp); // fire counts down
  const fire = await offer();
  await through(T.tend);
  await pressSpace(cdp); // Tend the fire ends: fire again
  const fireAgain = await offer();
  await through(T.sleep, T.camp2, T.dawn);
  await pressSpace(cdp); // dawn joins: the ways again, the ford next
  const second = await offer();
  await through(T.ford);
  await page.evaluate(INSTALL_PILL_LOG);
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressSpace(cdp); // into camp, read already: it skips itself
  const third = await offer(); // past camp and dawn: the ways, the road next
  const pills = await readPills(page);
  const log = await readBranchLog(page);
  await through(T.road, T.home, T.night);
  check(
    "play all routes on: the ridge reads camp whole, fire's two routes included, and dawn after it; the ford reaches camp read already and a skip runs through it on its own under its pill, passing fire with no choice screen, and through dawn; then the ways come back with the road next, and every line is read",
    first?.prompt === HELD_WAYS &&
      first.next === HELD_LABELS.ridge &&
      fire?.prompt === HELD_FIRE &&
      fire.next === HELD_LABELS.tend &&
      fireAgain?.prompt === HELD_FIRE &&
      fireAgain.next === HELD_LABELS.sleep &&
      second?.prompt === HELD_WAYS &&
      second.next === HELD_LABELS.ford &&
      third?.prompt === HELD_WAYS &&
      third.next === HELD_LABELS.road &&
      pills.includes("Read already: skipping") &&
      !log.some((line) => line.endsWith(`|${T.camp}|choice-open`)) &&
      read.length === 11,
    { first, fire, fireAgain, second, third, pills, log, read },
  );
}

// ---- 1. play-all + skip-all: one Tab, highlights only ----------------
async function burstSession({ check, open }) {
  const { page, cdp } = await open("burst", { closeHelp: true });
  const { after, closed } = await configure(page, cdp, { skipAll: true });
  await page.evaluate(INSTALL_TIMELINE);
  await pressTab(cdp);
  const endText = item("after-end").text;
  let reached = false;
  const start = Date.now();
  while (Date.now() - start < 40000) {
    const tl = await readTimeline(page);
    if (tl[tl.length - 1].text === endText) {
      reached = true;
      break;
    }
    await sleep(50);
  }
  await sleep(600); // a trailing overlay or stray advance would still show
  const tl = await readTimeline(page);
  const markers = [
    ["img", "branch-decide"],
    ["text", "route2-start"],
    ["text", "route2-end"],
    ["text", "route1-start"],
    ["text", "route1-nest"],
    ["text", "nest-return"],
    ["text", "nest-continue"],
    ["text", "route1-end"],
    ["text", "after-start"],
    ["text", "after-end"],
  ];
  const idx = markers.map(([kind, id]) =>
    kind === "img" ? firstImgIndex(tl, id) : firstIndex(tl, id),
  );
  const orderOk =
    idx.every((i) => i >= 0) && idx.every((i, k) => k === 0 || i > idx[k - 1]);
  const spans = choiceSpans(tl);
  check(
    "skip-all + play-all set in c before the walk (both switches on, screen closed)",
    after.skipPressed === "true" && after.playPressed === "true" && closed,
    after,
  );
  check(
    "one Tab plays every route once, continuing route last at each decision, then the aftermath",
    reached && orderOk,
    {
      reached,
      order: markers.map(([, id], i) => `${id}@${idx[i]}`).join(" "),
    },
  );
  check(
    "the burst shows each choice in turn (outer, its re-offer after Route 2; Route 3's doors, their re-offer after the interlude, the red door's confirmation; outer again, nested, its re-offer), picked at once with no countdown",
    spans.length === 8 &&
      [outer, outer, doors, doors, redConfirm, outer, nested, nested].every(
        (b, i) => spans[i].prompt === b.prompt,
      ) &&
      spans.every(
        (sp) =>
          sp.ms !== null &&
          Math.abs(sp.ms - AUTO_PICK_SHOW_MS) <= TOLERANCE_MS &&
          sp.entries.every((e) => e.picked !== null) &&
          new Set(sp.entries.map((e) => e.words)).size === 1,
      ),
    spans.map(({ prompt, ms, entries }) => ({
      prompt,
      ms,
      entries: entries.length,
    })),
  );
  check(
    "no ending hint at any play-all route ending in the burst",
    !tl.some((e) => e.hint && e.text !== endText),
    tl.filter((e) => e.hint),
  );
}

/**
 * Route 3 read by Space under Play all routes, from its first item: Space
 * on each choice it opens takes the pick at once (the blue door, the
 * interlude, the red door, Go on), up to route3-end. `ok` is true when
 * each screen came in turn; `seen` names them.
 */
async function spaceThroughRoute3(page, cdp) {
  const seen = [];
  let ok = true;
  const reach = async (id) => {
    const there = await waitFor(page, id, 3000);
    seen.push(there ? id : `missed ${id}`);
    ok = ok && there;
  };
  const takeNow = async () => {
    await pressSpace(cdp); // fires the choice
    await sleep(300);
    const auto = await page.evaluate(READ_AUTO);
    seen.push(auto.open ? `choice: ${auto.prompt}` : "no choice");
    ok = ok && auto.open;
    await pressSpace(cdp); // take it now
  };
  await reach("route3-start");
  await takeNow(); // the doors: the blue one first, the shorter
  await reach("door-blue");
  await pressSpace(cdp);
  await reach("door-interlude");
  await takeNow(); // the doors again: the red one
  await reach("door-red");
  await takeNow(); // the confirmation: Go on
  await reach("red-go");
  await pressSpace(cdp);
  await reach("red-end");
  await pressSpace(cdp);
  await reach("route3-end");
  return { ok, seen };
}

// ---- 2. Manual walk: countdown, highlight, re-offer, Space, digit ----
async function manualSession({ check, open }) {
  // canary: real timers, Phase 62 item 7
  const { page, cdp } = await open("manual", { closeHelp: true });
  const { after, closed } = await configure(page, cdp, { skipAll: false });
  const atDecide = await walkTo(page, cdp, "branch-decide");
  await page.evaluate(INSTALL_TIMELINE);
  const r1 = routeLabel(outer, "route1");
  const r2 = routeLabel(outer, "route2");
  const r3 = routeLabel(outer, "route3");

  // The outer decision fires: the choice counts down, nothing picked yet.
  await pressSpace(cdp);
  await sleep(400);
  const first = await page.evaluate(READ_AUTO);
  check(
    "play-all on (c); the decision shows its choice counting down, with Space offered and nothing picked yet",
    after.playPressed === "true" &&
      closed &&
      atDecide &&
      first.open &&
      first.prompt === outer.prompt &&
      first.autoShown &&
      /^Play all routes picks in \d+ s$/.test(first.status) &&
      first.hint.includes("Space picks now") &&
      first.barWidth > 0 &&
      first.picked === null,
    first,
  );
  check(
    "from the countdown's start the row play-all will pick (Route 2) is marked, and looks different from the others",
    first.next === r2 && first.nextLook?.differs === true,
    { next: first.next, nextLook: first.nextLook },
  );
  const onRoute2 = await waitFor(
    page,
    "route2-start",
    countdownMs(outer) + 3000,
  );
  await sleep(ROUTE_PILL_MS + 600);
  let tl = await readTimeline(page);
  let spans = choiceSpans(tl);
  const span1 = spans[0];
  const lit1 = span1 ? pickedAt(span1) : null;
  const beforeLit1 = span1
    ? span1.entries.filter((e) => lit1 === null || e.t < lit1)
    : [];
  check(
    "the next-pick mark is on Route 2 from the choice's first frame until it lights up as picked",
    beforeLit1.length > 0 && beforeLit1.every((e) => e.next === r2),
    beforeLit1.map(({ t, next, picked }) => ({ t, next, picked })),
  );
  check(
    "it counts down for every word on the screen plus comprehension time, lights up the shortest route (Route 2), then enters it",
    onRoute2 &&
      spans.length === 1 &&
      lit1 !== null &&
      Math.abs(lit1 - span1.shownAt - countdownMs(outer)) <= TOLERANCE_MS &&
      span1.entries.find((e) => e.picked !== null)?.picked === r2 &&
      Math.abs(span1.hiddenAt - lit1 - AUTO_PICK_SHOW_MS) <= TOLERANCE_MS,
    {
      countdown: lit1 === null ? null : lit1 - span1.shownAt,
      expected: countdownMs(outer),
      show: lit1 === null ? null : span1.hiddenAt - lit1,
    },
  );
  const frozen1 = pickedPhaseWords(span1);
  check(
    "the pick changes only the row highlight: #choice's words (status, seconds, hint, rows) stay as the countdown's last frame left them until the choice hides",
    wordsFrozen(frozen1),
    frozen1,
  );
  const firstPills = pillSpans(tl);
  check(
    "the pick shows only the route pill",
    firstPills.length === 1 && firstPills[0].text === `Route: ${r2}`,
    firstPills,
  );

  // Route 2's ending: no end card while play-all carries on.
  await pressSpace(cdp);
  const onEnd = await waitFor(page, "route2-end");
  await sleep(800);
  tl = await readTimeline(page);
  const atEnd = tl.slice(firstIndex(tl, "route2-end"));
  check(
    "no ending hint at a play-all route ending",
    onEnd && atEnd.length > 0 && !atEnd.some((e) => e.hint),
    atEnd,
  );

  // The re-offer says which route ended and marks it seen; Route 3, an
  // ending, goes before the continuing Route 1.
  await pressSpace(cdp);
  await sleep(400);
  const re3 = await page.evaluate(READ_AUTO);
  check(
    "the re-offer leads with the jump back, Route 2 marked seen, Route 3 (the continuing Route 1 goes last) marked as the next pick",
    re3.open &&
      re3.status.startsWith(
        `Back in time: “${r2}” is done. Play all routes picks in`,
      ) &&
      re3.seen.join() === "false,true,false" &&
      re3.next === r3 &&
      re3.picked === null,
    re3,
  );
  // Space takes it now; Route 3 read by Space, each of its choices taken
  // at once (the blue door, the shorter, then the red one; Go on, as Play
  // all never takes Choose again, the route going back).
  await pressSpace(cdp);
  const through3 = await spaceThroughRoute3(page, cdp);
  check(
    "Space takes Route 3 at once; Space through it takes each choice at once: the blue door, the interlude, the red door, Go on, route3-end",
    through3.ok,
    through3,
  );

  // The next re-offer: Route 3 done, Route 1 next.
  const tReoffer = await pageNow(page);
  await pressSpace(cdp);
  await sleep(400);
  const re = await page.evaluate(READ_AUTO);
  check(
    "the next re-offer leads with the jump back, Routes 2 and 3 marked seen, Route 1 marked as the next pick",
    re.open &&
      re.status.startsWith(
        `Back in time: “${r3}” is done. Play all routes picks in`,
      ) &&
      re.seen.join() === "false,true,true" &&
      re.next === r1 &&
      re.picked === null,
    re,
  );
  const reoffered = countdownMs(outer, "route3", ["route2", "route3"]);
  const onRoute1 = await waitFor(page, "route1-start", reoffered + 3000);
  await sleep(ROUTE_PILL_MS + 600);
  tl = await readTimeline(page);
  spans = choiceSpans(tl.filter((e) => e.t >= tReoffer));
  const lit2 = spans[0] ? pickedAt(spans[0]) : null;
  const frozen2 = pickedPhaseWords(spans[0]);
  check(
    "on the re-offer too, the pick changes no word on #choice (the Back-in-time line and seconds stay)",
    wordsFrozen(frozen2),
    frozen2,
  );
  check(
    "its countdown includes the Back-in-time line and the seen marker; then Route 1 starts with only its route pill",
    onRoute1 &&
      lit2 !== null &&
      Math.abs(lit2 - spans[0].shownAt - reoffered) <= TOLERANCE_MS &&
      pillSpans(tl.filter((e) => e.t >= spans[0].hiddenAt))
        .map((p) => p.text)
        .join("|") === `Route: ${r1}`,
    {
      lit: lit2 === null ? null : lit2 - spans[0].shownAt,
      expected: reoffered,
    },
  );

  // Nested decision: Space takes the pick at once, without also stepping.
  await pressSpace(cdp);
  const onNest = await waitFor(page, "route1-nest");
  await pressSpace(cdp); // fires the nested choice
  await sleep(300);
  const nestOpen = (await page.evaluate(READ_AUTO)).open;
  await pressSpace(cdp); // take it now
  const onReturn = await waitFor(page, "nest-return", 800);
  await sleep(400);
  check(
    "Space during the countdown takes the pick at once (1b, the shortest) and does not also step",
    onNest &&
      nestOpen &&
      onReturn &&
      (await currentItemId(page)) === "nest-return",
    { onNest, nestOpen, onReturn },
  );

  // Its re-offer: a digit picks instead of waiting.
  await pressSpace(cdp);
  await sleep(300);
  const nre = await page.evaluate(READ_AUTO);
  await pressDigit(cdp, "1");
  const onContinue = await waitFor(page, "nest-continue", 800);
  check(
    "the nested re-offer names 1b; a digit picks 1a at once",
    nre.open &&
      nre.status.startsWith(
        `Back in time: “${routeLabel(nested, "nest-b")}” is done.`,
      ) &&
      onContinue,
    nre,
  );

  // The continuing route's end joins with no choice (1a ends on its card).
  await pressSpace(cdp);
  const onCard = await waitFor(page, "nest-card");
  await pressSpace(cdp);
  const onR1End = onCard && (await waitFor(page, "route1-end"));
  const tEnd = await pageNow(page);
  await pressSpace(cdp);
  const onAfter = await waitFor(page, "after-start");
  await sleep(600);
  tl = await readTimeline(page);
  check(
    "the continuing route's end joins its continueAt with no choice",
    onR1End &&
      onAfter &&
      !tl.some((e) => e.t >= tEnd && e.choice) &&
      (await currentItemId(page)) === "after-start",
    { onCard, onR1End, onAfter },
  );
}

// ---- 3. The Esc screen's settings work over a choice; `c` is gone -----
async function menuSession({ check, open }) {
  const { page, cdp } = await open("menu", {
    closeHelp: true,
    timeScale: PLAYALL_SCALE,
  });
  await configure(page, cdp, { skipAll: false });
  await walkTo(page, cdp, "branch-decide");
  await pressSpace(cdp); // the choice, counting down
  await sleep(300);
  const cfgUp = await openSettings(page, cdp);
  // Past the scaled countdown and the highlight: frozen, nothing picked.
  await sleep((countdownMs(outer) + 500) * PLAYALL_SCALE + AUTO_PICK_SHOW_MS);
  const frozen = await page.evaluate(READ_AUTO);
  await pressDigit(cdp, "2"); // inert behind the screen
  await sleep(200);
  const stillChoice = (await page.evaluate(READ_AUTO)).open;
  await closeSettings(page, cdp);
  await sleep(200);
  const resumed = await page.evaluate(READ_AUTO);
  const entered = await waitFor(
    page,
    "route2-start",
    countdownMs(outer) * PLAYALL_SCALE + 3000,
  );
  check(
    "Esc opens the settings over a counting-down choice; the countdown is frozen behind it and digits are inert",
    cfgUp && frozen.open && frozen.picked === null && stillChoice,
    { cfgUp, frozen },
  );
  check(
    "closing the Esc screen restarts the countdown, which then picks",
    resumed.open && resumed.picked === null && entered,
    { resumed, entered },
  );

  // `c` is no key (Phase 26): on the Esc screen it changes nothing.
  const helpUp = await openSettings(page, cdp);
  await pressC(cdp);
  await sleep(200);
  const stillUp =
    (await page.evaluate(HELP_OPEN)) && (await page.evaluate(CONFIG_OPEN));
  check(
    "c does nothing on the Esc screen: keys and settings stay up",
    helpUp && stillUp,
    { helpUp, stillUp },
  );
}

// ---- 4. Rolling back restores the routes (docs/plan.md Phase 22) -----
// The user's steps: play-all on, every route played to the end, the
// wheel back to before the first decision, then forward again — with
// Space, and with auto-forward. The repeat shows the choice with its
// countdown and plays every route again in the same order; the rows keep
// their seen marks.
async function rewindSession({ check, open }) {
  const { page, cdp } = await open("rewind", {
    closeHelp: true,
    timeScale: PLAYALL_SCALE,
  });
  await configure(page, cdp, { skipAll: false });
  const where = async () => {
    const c = await page.evaluate(READ_AUTO);
    const id = await currentItemId(page);
    return c.open ? `${id}?` : id;
  };
  /** Space (taking each pick at once) to after-end, logging each screen. */
  const spaceToEnd = async () => {
    const path = [];
    for (let press = 0; press < 80; press += 1) {
      const at = await where();
      if (path[path.length - 1] !== at) path.push(at);
      if (at === "after-end") break;
      await pressSpace(cdp);
      await sleep(150);
    }
    return path;
  };
  /** Wheel back until branch-lead, the item before the decision's own. */
  const rollBack = async () => {
    for (let notch = 0; notch < 20; notch += 1) {
      await wheel(cdp, true, 1);
      if ((await where()) === "branch-lead") return true;
    }
    return false;
  };
  const first = await spaceToEnd();
  const fromDecide = (path) => path.slice(path.indexOf("branch-decide"));
  const back = await rollBack();
  await pressSpace(cdp); // branch-lead -> branch-decide
  await sleep(150);
  await pressSpace(cdp); // fires the outer decision
  await sleep(300);
  const fired = await page.evaluate(READ_AUTO);
  check(
    "walked back before the first decision after play-all finished: Space fires the choice again, counting down, routes still marked seen",
    back &&
      fired.open &&
      fired.prompt === outer.prompt &&
      fired.autoShown &&
      /Play all routes picks in \d+ s$/.test(fired.status) &&
      fired.next === routeLabel(outer, "route2") &&
      fired.seen[0] === true &&
      fired.seen[1] === true,
    { back, fired },
  );
  const again = await spaceToEnd();
  check(
    "the repeat plays every route again, exactly as the first run did",
    JSON.stringify(fromDecide(["branch-decide", ...again])) ===
      JSON.stringify(fromDecide(first)),
    { first: fromDecide(first), again },
  );

  // The same with auto-forward instead of Space.
  const backAgain = await rollBack();
  await pressA(cdp);
  let counting = false;
  let pickedRoute2 = false;
  const start = Date.now();
  while (Date.now() - start < 40000) {
    const c = await page.evaluate(READ_AUTO);
    if (c.open && c.autoShown && c.prompt === outer.prompt) counting = true;
    if ((await currentItemId(page)) === "route2-start") {
      pickedRoute2 = true;
      break;
    }
    await sleep(100);
  }
  check(
    "with auto-forward instead: the choice counts down again and play-all enters Route 2 first",
    backAgain && counting && pickedRoute2,
    { backAgain, counting, pickedRoute2 },
  );
}

// ---- 5. Tab during a countdown (docs/plan.md Phase 43) ----------------
// Route 2 read once (Space takes each pick), then the wheel back before
// the decision: the next pass counts down to Route 2 again. Tab during
// that countdown shows "Skip on" over the choice and leaves it counting;
// the auto-pick enters Route 2 and skip runs it to its last item, read
// before, with no key pressed: "Skip off" when it stops there.
async function choiceSkipSession({ check, open }) {
  const { page, cdp } = await open("choice-skip", {
    closeHelp: true,
    timeScale: PLAYALL_SCALE,
  });
  await configure(page, cdp, { skipAll: false });
  await walkTo(page, cdp, "branch-decide");
  await pressSpace(cdp); // fires: counting down to Route 2
  await sleep(300);
  await pressSpace(cdp); // Space takes the pick at once
  const inRoute = await waitFor(page, "route2-start");
  await pressSpace(cdp); // route2-end
  const atEnd = await waitFor(page, "route2-end");
  let back = false;
  for (let notch = 0; notch < 20 && !back; notch += 1) {
    await wheel(cdp, true, 1);
    back = (await currentItemId(page)) === "branch-lead";
  }
  await pressSpace(cdp); // branch-lead -> branch-decide
  await sleep(150);
  await pressSpace(cdp); // fires again: Route 2 is next once more
  await sleep(300);
  const fired = await page.evaluate(READ_AUTO);
  await page.evaluate(INSTALL_PILL_LOG);
  await page.evaluate(INSTALL_BRANCH_LOG);
  await pressTab(cdp);
  let pillOver = false;
  try {
    await page.waitForFunction(
      () =>
        document.getElementById("flash")?.textContent === "Skip on" &&
        document.getElementById("choice")?.hidden === false,
      { timeout: 2000 },
    );
    pillOver = true;
  } catch {}
  await sleep(500);
  const counting = await page.evaluate(READ_AUTO);
  const ran = await waitFor(
    page,
    "route2-end",
    countdownMs(outer) * PLAYALL_SCALE + AUTO_PICK_SHOW_MS + 3000,
  );
  await sleep(300);
  const log = await readBranchLog(page);
  const startShown = log.some((line) =>
    line.startsWith(`${item("route2-start").file}|`),
  );
  const pills = (await readPills(page)).filter((t) => t.startsWith("Skip "));
  check(
    'Tab during a countdown shows "Skip on" over the choice, which keeps counting; the auto-pick enters Route 2 and skip runs it to its last item, then "Skip off"',
    inRoute &&
      atEnd &&
      back &&
      fired.open &&
      fired.next === routeLabel(outer, "route2") &&
      pillOver &&
      counting.open &&
      counting.picked === null &&
      ran &&
      startShown &&
      pills.join("|") === "Skip on|Skip off",
    { inRoute, atEnd, back, fired, pillOver, counting, ran, startShown, pills },
  );
}
