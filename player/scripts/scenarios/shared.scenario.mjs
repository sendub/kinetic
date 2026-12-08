// Shared spans (docs/content-format.md, "Branches"; docs/plan.md Phase 60
// item 9f). A small folder built here from the demo's images: `ways`
// offers the bridge (which ends in the fall), the tunnel (holding the
// choice `doors`: the left door ends in the fall too, the right door goes
// on through the tunnel) and the road (the continuing route, on to home).
// The fall is one shared span of `ways`, laid out once after its routes,
// whose end returns to the choice.
//
// - read: with Play all routes off, the bridge's end goes on into the fall
//   with no choice screen and no new route pill, and the fall's end offers
//   the choice again, drawn as first offered over `decide` (docs/plan.md
//   Phase 63 item 12c); the tunnel's left door, a nested route, reads the
//   fall again (no skip with Play all routes off) and its end offers the
//   outer choice, over `decide` too.
// - playall: with Play all routes on, the bridge reads the fall, whose end
//   offers the ways again over `decide`; the left
//   door then reaches it read already, so a skip runs through it on its
//   own under the pill "Read already: skipping" (no "Skip off" after it),
//   and the doors come back by themselves with the right door next.
// - nested (item 9i2): with Play all routes on, the fall's end after the
//   left door offers the doors again ("Back in time: “The left door” is
//   done."), the tunnel still open: the right door reads on through the
//   rest of the tunnel, whose end brings the outer choice back with the
//   road next, and the road reaches home: every line read once.
// - reload: in the fall by the left door, a reload resumes there, and the
//   fall's end still offers the outer choice (the route that led in kept).
// - holding (Phase 61 item 12, the folder of heldspan.mjs): with Play all
//   routes off, the ridge's span `camp` fires its own decision `fire`, the
//   ridge still the open route under it; a reload inside Tend the fire
//   resumes there and its end offers `fire` again with Tend the fire
//   seen; Sleep joins inside the span, whose `then` goes on into `dawn`
//   with no choice screen, and dawn's "continue" joins at home.
// - farJoin (Phase 61 item 13d, heldspan.mjs's fourth folder): with Play
//   all routes off, a decision held by a span joins past the span's end on
//   the first line of the span after it; a wheel notch back from there
//   goes back into the route that joined, and a notch forward comes back
//   with the same routes open, and reading goes on as before.
// - between (Phase 63 item 3): a pure choice "which path to follow first"
//   whose three storylines each go on to one between-only span ("Time
//   passes."), with Play all routes off (the reader picks each in turn)
//   and on (play-all's picks): the scene plays once between each two
//   storylines, never after the last, never skipped as read already, and
//   the join comes once, straight after the last storyline.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import {
  CHOICE_OPEN,
  demoDir,
  INSTALL_BRANCH_LOG,
  INSTALL_PILL_LOG,
  ON_TEXT,
  pressDigit,
  pressSpace,
  READ_CHOICE,
  readBranchLog,
  readPills,
  sleep,
  wheel,
} from "./harness.mjs";
import {
  buildHeldFolder,
  HELD_FIRE,
  HELD_TEXT,
  HELD_WAYS,
  JOIN_TEXT,
  JOIN_TIDE,
  JOIN_WAYS,
  joinManifest,
} from "./heldspan.mjs";

export const title =
  "shared spans: a route's end reads its span, Play all routes skips a span read already and offers a nested route's choice again after it, a reload in a span keeps its route, a span holds a decision and goes on into another span, a wheel notch back and forward over a far join, a between-only span plays between storylines only";

// Story logic, which the engine does not change: Chrome only
// (docs/plan.md Phase 62 item 6).
export const engines = ["chrome"];

const TEXT = {
  lead: "Dusk on the mountain path.",
  decide: "Three ways lead down.",
  a1: "The bridge sways underfoot.",
  b1: "The tunnel is cold and dark.",
  cave: "Two doors stand in the rock.",
  x1: "The left door gives way.",
  y1: "The right door opens on stairs.",
  b2: "The tunnel climbs back to the light.",
  c1: "The road winds slowly down.",
  f1: "You fall.",
  f2: "You wake at the top of the path.",
  home: "The lights of home appear.",
  night: "Night settles over the valley.",
};
const WAYS = "Which way down?";
const DOORS = "Which door?";

function manifestFor() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, label, start, end, extra = {}) => ({
    id,
    label,
    start,
    end,
    ...extra,
  });
  return {
    schemaVersion: 1,
    storyId: "kinetic-shared",
    title: "Kinetic shared",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", TEXT.lead),
      at("decide", "branch-decide.jpg", TEXT.decide),
      at("a-1", "route1-start.jpg", TEXT.a1),
      at("b-1", "route2-start.jpg", TEXT.b1),
      at("cave", "branch-lead.jpg", TEXT.cave),
      at("x-1", "route1-start.jpg", TEXT.x1),
      at("y-1", "route2-start.jpg", TEXT.y1),
      at("b-2", "route2-start.jpg", TEXT.b2),
      at("c-1", "text-bare.jpg", TEXT.c1),
      at("f-1", "branch-title.jpg", TEXT.f1),
      at("f-2", "intro-title.jpg", TEXT.f2),
      at("home", "after-start.jpg", TEXT.home),
      at("night", "intro-title.jpg", TEXT.night),
    ],
    branches: [
      {
        id: "ways",
        after: "decide",
        prompt: WAYS,
        routes: [
          route("bridge", "The bridge", "a-1", "a-1", { then: "fall" }),
          route("tunnel", "The tunnel", "b-1", "b-2"),
          route("road", "The road", "c-1", "c-1"),
        ],
        continuingRoute: "road",
        continueAt: "home",
        shared: [{ id: "fall", start: "f-1", end: "f-2", result: "return" }],
      },
      {
        id: "doors",
        after: "cave",
        prompt: DOORS,
        routes: [
          route("left", "The left door", "x-1", "x-1", { then: "fall" }),
          route("right", "The right door", "y-1", "y-1"),
        ],
        continuingRoute: "right",
        continueAt: "b-2",
      },
    ],
  };
}

/** A fresh copy of the demo folder for one part, with this manifest. */
function buildFolder(name) {
  const dir = join(dirname(demoDir), `demo-shared-${name}`);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(manifestFor(), null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return dir;
}

async function waitFor(page, fn, arg, timeout = 3000) {
  try {
    await page.waitForFunction(fn, { timeout }, arg);
    return true;
  } catch {
    return false;
  }
}

/** Space, then wait until the overlay shows `text`. */
async function spaceOnto(page, cdp, text) {
  await pressSpace(cdp);
  return waitFor(page, ON_TEXT, text);
}

/** The open choice's prompt, or null when none shows. */
async function openPrompt(page) {
  const opened = await waitFor(page, CHOICE_OPEN);
  if (!opened) return null;
  await sleep(150);
  return (await page.evaluate(READ_CHOICE)).prompt ?? null;
}

/** Space onto a choice screen and pick `digit`, landing on `text`. */
async function pick(page, cdp, digit, text) {
  await pressSpace(cdp);
  const prompt = await openPrompt(page);
  await pressDigit(cdp, digit);
  const landed = await waitFor(page, ON_TEXT, text);
  return { prompt, landed };
}

/** With Play all routes off: the tunnel, the cave and the left door. */
async function leftDoor(page, cdp) {
  const tunnel = await pick(page, cdp, "2", TEXT.b1);
  const onCave = await spaceOnto(page, cdp, TEXT.cave);
  const door = await pick(page, cdp, "1", TEXT.x1);
  return (
    tunnel.prompt === WAYS &&
    tunnel.landed &&
    onCave &&
    door.prompt === DOORS &&
    door.landed
  );
}

/** The item the stage shows (`data-item`), under a choice too. */
const STAGE_ITEM = () =>
  document.getElementById("stage")?.getAttribute("data-item") ?? null;

async function read({ check, open }) {
  const folder = buildFolder("read");
  const { page, cdp } = await open("read", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  const onDecide = await spaceOnto(page, cdp, TEXT.decide);
  const bridge = await pick(page, cdp, "1", TEXT.a1);
  await page.evaluate(INSTALL_BRANCH_LOG);
  await page.evaluate(INSTALL_PILL_LOG);
  const onF1 = await spaceOnto(page, cdp, TEXT.f1);
  await sleep(400); // any choice screen or pill would have shown by now
  const log = await readBranchLog(page);
  const pills = await readPills(page);
  const onF2 = await spaceOnto(page, cdp, TEXT.f2);
  await pressSpace(cdp);
  const again = await openPrompt(page);
  // The fall returns: its choice is drawn as first offered, over `decide`
  // (docs/plan.md Phase 63 item 12c).
  const againOver = await waitFor(page, ON_TEXT, TEXT.decide);
  const againItem = await page.evaluate(STAGE_ITEM);
  check(
    "play all routes off: the bridge's end goes on into the fall with no choice screen and no route pill, and the fall's end offers the choice again as first offered, over the decision's own item",
    onDecide &&
      bridge.prompt === WAYS &&
      bridge.landed &&
      onF1 &&
      log.every((line) => line.endsWith("|choice-shut")) &&
      !pills.some((pill) => pill.startsWith("Route:")) &&
      onF2 &&
      again === WAYS &&
      againOver &&
      againItem === "decide",
    { onDecide, bridge, onF1, log, pills, onF2, again, againOver, againItem },
  );

  // The choice is up over `decide`: pick the tunnel from it.
  await pressDigit(cdp, "2");
  const onTunnel = await waitFor(page, ON_TEXT, TEXT.b1);
  const onCave = await spaceOnto(page, cdp, TEXT.cave);
  const door = await pick(page, cdp, "1", TEXT.x1);
  await page.evaluate(INSTALL_PILL_LOG);
  const fallAgain = await spaceOnto(page, cdp, TEXT.f1);
  await sleep(400);
  const pillsAgain = await readPills(page);
  const onF2Again = await spaceOnto(page, cdp, TEXT.f2);
  await pressSpace(cdp);
  const outer = await openPrompt(page);
  const outerOver = await waitFor(page, ON_TEXT, TEXT.decide);
  const outerItem = await page.evaluate(STAGE_ITEM);
  check(
    "the left door, a nested route, reads the fall again (no skip with play all routes off), and the fall's end offers the outer choice over its own item",
    onTunnel &&
      onCave &&
      door.prompt === DOORS &&
      door.landed &&
      fallAgain &&
      pillsAgain.length === 0 &&
      onF2Again &&
      outer === WAYS &&
      outerOver &&
      outerItem === "decide",
    {
      onTunnel,
      onCave,
      door,
      fallAgain,
      pillsAgain,
      onF2Again,
      outer,
      outerOver,
      outerItem,
    },
  );
}

async function playall({ check, open }) {
  const folder = buildFolder("playall");
  const { page, cdp } = await open("playall", { closeHelp: true, folder });
  /** The row play-all will take on the open choice, by label. */
  const nextRow = async () => {
    const opened = await waitFor(page, CHOICE_OPEN);
    await sleep(150);
    const choice = await page.evaluate(READ_CHOICE);
    return opened
      ? (choice.rows?.find((row) => row.next)?.label ?? null)
      : null;
  };
  const onDecide = await spaceOnto(page, cdp, TEXT.decide);
  await pressSpace(cdp); // the choice counts down
  const first = await nextRow();
  const onA1 = await spaceOnto(page, cdp, TEXT.a1); // Space takes it now
  const onF1 = await spaceOnto(page, cdp, TEXT.f1); // read the first time
  const onF2 = await spaceOnto(page, cdp, TEXT.f2);
  await pressSpace(cdp); // the fall returns: the choice again
  const second = await nextRow();
  // Drawn as first offered, over `decide` (docs/plan.md Phase 63 item 12c).
  const secondItem = await page.evaluate(STAGE_ITEM);
  const onB1 = await spaceOnto(page, cdp, TEXT.b1);
  const onCave = await spaceOnto(page, cdp, TEXT.cave);
  await pressSpace(cdp); // the doors count down
  const door = await nextRow();
  const onX1 = await spaceOnto(page, cdp, TEXT.x1);
  await page.evaluate(INSTALL_PILL_LOG);
  await pressSpace(cdp); // into the fall, read already: it skips itself
  const third = await nextRow(); // the fall's end brings the doors back
  await sleep(300);
  const pills = await readPills(page);
  check(
    "play all routes on: the bridge reads the fall, whose end offers the ways again over their own item; the left door reaches it read already, a skip runs through it on its own under its pill (no skip off after it), and the doors come back with the right door next",
    onDecide &&
      first === "The bridge" &&
      onA1 &&
      onF1 &&
      onF2 &&
      second === "The tunnel" &&
      secondItem === "decide" &&
      onB1 &&
      onCave &&
      door === "The left door" &&
      onX1 &&
      third === "The right door" &&
      pills.includes("Read already: skipping") &&
      !pills.includes("Skip off") &&
      !pills.includes("Skip on"),
    {
      onDecide,
      first,
      steps: { onA1, onF1, onF2, onB1, onCave, onX1 },
      second,
      secondItem,
      door,
      third,
      pills,
    },
  );
}

async function nested({ check, open }) {
  const folder = buildFolder("nested");
  const { page, cdp } = await open("nested", { closeHelp: true, folder });
  /** The open choice: its prompt, the row play-all takes, its status. */
  const offer = async () => {
    const opened = await waitFor(page, CHOICE_OPEN);
    await sleep(150);
    const choice = await page.evaluate(READ_CHOICE);
    const status = await page.evaluate(
      () =>
        document.querySelector(".choice-auto:not([hidden]) .choice-auto-text")
          ?.textContent ?? "",
    );
    return opened
      ? {
          prompt: choice.prompt,
          next: choice.rows?.find((row) => row.next)?.label ?? null,
          status,
        }
      : null;
  };
  const read = [];
  /** Space onto each text in turn, noting the ones reached. */
  const through = async (...texts) => {
    for (const text of texts) {
      if (await spaceOnto(page, cdp, text)) read.push(text);
    }
  };
  await through(TEXT.decide);
  await pressSpace(cdp); // the ways count down: the bridge
  await through(TEXT.a1, TEXT.f1, TEXT.f2);
  await pressSpace(cdp); // the fall returns: the tunnel next
  await through(TEXT.b1, TEXT.cave);
  await pressSpace(cdp); // the doors count down: the left door
  await through(TEXT.x1);
  await pressSpace(cdp); // into the fall, read already: it skips itself
  const doors = await offer(); // the doors again, for the right door
  await through(TEXT.y1, TEXT.b2);
  await pressSpace(cdp); // the tunnel's end: the ways again
  const ways = await offer();
  await through(TEXT.c1, TEXT.home, TEXT.night);
  check(
    "play all routes on: the fall's end after the left door offers the doors again for the right door, which reads on through the tunnel; the tunnel's end offers the ways for the road, and every line is read",
    doors?.prompt === DOORS &&
      doors.next === "The right door" &&
      doors.status.includes("“The left door” is done.") &&
      ways?.prompt === WAYS &&
      ways.next === "The road" &&
      ways.status.includes("“The tunnel” is done.") &&
      read.length === 12,
    { doors, ways, read },
  );
}

async function reload({ check, open }) {
  const folder = buildFolder("reload");
  const { page, cdp } = await open("reload", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  const onDecide = await spaceOnto(page, cdp, TEXT.decide);
  const left = await leftDoor(page, cdp);
  const onF1 = await spaceOnto(page, cdp, TEXT.f1);
  await sleep(400); // every change is saved as it happens
  await page.reload();
  const resumed = await waitFor(page, ON_TEXT, TEXT.f1, 5000);
  await sleep(300);
  const resumedChoice = await page.evaluate(CHOICE_OPEN);
  const onF2 = await spaceOnto(page, cdp, TEXT.f2);
  await pressSpace(cdp);
  const outer = await openPrompt(page);
  check(
    "in the fall by the left door, a reload resumes there, and the fall's end still offers the outer choice",
    onDecide &&
      left &&
      onF1 &&
      resumed &&
      !resumedChoice &&
      onF2 &&
      outer === WAYS,
    { onDecide, left, onF1, resumed, resumedChoice, onF2, outer },
  );
}

/** The open routes as the item trace has them, `decision/route`. */
const READ_ROUTES = () =>
  window.__kineticTrace
    ?.at(-1)
    ?.routeStack.map((frame) => `${frame.decision}/${frame.route}`) ?? null;

async function holding({ check, open }) {
  const folder = buildHeldFolder("shared");
  const { page, cdp } = await open("holding", {
    closeHelp: true,
    manualChoices: true,
    folder,
    trace: true,
  });
  const T = HELD_TEXT;
  const onDecide = await spaceOnto(page, cdp, T.decide);
  const ridge = await pick(page, cdp, "1", T.ridge);
  const onCamp = await spaceOnto(page, cdp, T.camp);
  await sleep(300); // a choice screen would have shown by now
  const campChoice = await page.evaluate(CHOICE_OPEN);
  const tend = await pick(page, cdp, "1", T.tend);
  check(
    "play all routes off: the ridge's end goes on into its span camp with no choice screen, and camp fires its own decision, fire",
    onDecide &&
      ridge.prompt === HELD_WAYS &&
      ridge.landed &&
      onCamp &&
      !campChoice &&
      tend.prompt === HELD_FIRE &&
      tend.landed,
    { onDecide, ridge, onCamp, campChoice, tend },
  );

  // A reload inside Tend the fire: back on its line, and its end (an
  // ending) offers fire again with Tend the fire seen.
  await sleep(400); // every change is saved as it happens
  await page.reload();
  const resumed = await waitFor(page, ON_TEXT, T.tend, 5000);
  await sleep(300);
  const resumedChoice = await page.evaluate(CHOICE_OPEN);
  await pressSpace(cdp);
  const again = await openPrompt(page);
  const rows = (await page.evaluate(READ_CHOICE)).rows ?? [];
  check(
    "a reload inside a route of the decision camp holds resumes there, and that route's end offers the decision again, its route seen",
    resumed &&
      !resumedChoice &&
      again === HELD_FIRE &&
      rows[0]?.seen !== null &&
      rows[1]?.seen === null,
    { resumed, resumedChoice, again, rows },
  );

  await pressDigit(cdp, "2");
  const onSleep = await waitFor(page, ON_TEXT, T.sleep);
  const routes = await page.evaluate(READ_ROUTES);
  const onCamp2 = await spaceOnto(page, cdp, T.camp2);
  await page.evaluate(INSTALL_BRANCH_LOG);
  const onDawn = await spaceOnto(page, cdp, T.dawn);
  await sleep(300);
  const log = await readBranchLog(page);
  const onHome = await spaceOnto(page, cdp, T.home);
  check(
    "Sleep, the ridge still open under it, joins inside camp; camp's then goes on into dawn with no choice screen, and dawn's continue joins at home",
    onSleep &&
      JSON.stringify(routes) === JSON.stringify(["ways/ridge", "fire/sleep"]) &&
      onCamp2 &&
      onDawn &&
      log.every((line) => line.endsWith("|choice-shut")) &&
      onHome,
    { onSleep, routes, onCamp2, onDawn, log, onHome },
  );
}

async function farJoin({ check, open }) {
  const folder = buildHeldFolder("farjoin", joinManifest());
  const { page, cdp } = await open("farjoin", {
    closeHelp: true,
    manualChoices: true,
    folder,
    trace: true,
  });
  const T = JOIN_TEXT;
  const onDecide = await spaceOnto(page, cdp, T.decide);
  const path = await pick(page, cdp, "1", T.path);
  const onCave = await spaceOnto(page, cdp, T.cave);
  const onTide = await spaceOnto(page, cdp, T.tide);
  const swim = await pick(page, cdp, "1", T.swim);
  const onTower = await spaceOnto(page, cdp, T.tower);
  const joined = await page.evaluate(READ_ROUTES);
  await wheel(cdp, true, 1);
  const back = await waitFor(page, ON_TEXT, T.swim);
  const backRoutes = await page.evaluate(READ_ROUTES);
  await wheel(cdp, false, 1);
  const forward = await waitFor(page, ON_TEXT, T.tower);
  const forwardRoutes = await page.evaluate(READ_ROUTES);
  const onTower2 = await spaceOnto(page, cdp, T.tower2);
  await pressSpace(cdp); // the lighthouse's span returns to the ways
  const again = await openPrompt(page);
  check(
    "play all routes off: Swim out, held by the cave's span, joins past its end on the lighthouse's first line; a wheel notch back goes back to Swim out, a notch forward comes back to the lighthouse with the cliff path still open, and the lighthouse's end offers the ways again",
    onDecide &&
      path.prompt === JOIN_WAYS &&
      path.landed &&
      onCave &&
      onTide &&
      swim.prompt === JOIN_TIDE &&
      swim.landed &&
      onTower &&
      JSON.stringify(joined) === JSON.stringify(["ways/path"]) &&
      back &&
      JSON.stringify(backRoutes) ===
        JSON.stringify(["ways/path", "swimming/swim"]) &&
      forward &&
      JSON.stringify(forwardRoutes) === JSON.stringify(["ways/path"]) &&
      onTower2 &&
      again === JOIN_WAYS,
    {
      onDecide,
      path,
      onCave,
      onTide,
      swim,
      onTower,
      joined,
      back,
      backRoutes,
      forward,
      forwardRoutes,
      onTower2,
      again,
    },
  );
}

// A pure choice of storylines with a between-only span (Phase 63 item 3).
const BETWEEN_TEXT = {
  lead: "Morning in the valley town.",
  decide: "Three storylines wait to be followed.",
  a1: "Boats knock against the pier.",
  b1: "The mill wheel turns.",
  b2: "Flour hangs in the air.",
  c1: "The tower stair winds up.",
  c2: "Wind whistles through the slits.",
  c3: "The bell hangs silent.",
  g1: "Time passes.",
  g2: "The days grow shorter.",
  home: "The three paths meet in the square.",
  night: "Night falls on the town.",
};
const FIRST = "Which path to follow first?";

function betweenManifest() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, label, start, end) => ({
    id,
    label,
    start,
    end,
    then: "gap",
  });
  const T = BETWEEN_TEXT;
  return {
    schemaVersion: 1,
    storyId: "kinetic-between",
    title: "Kinetic between",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", T.lead),
      at("decide", "branch-decide.jpg", T.decide),
      at("a-1", "route1-start.jpg", T.a1),
      at("b-1", "route2-start.jpg", T.b1),
      at("b-2", "route2-start.jpg", T.b2),
      at("c-1", "text-bare.jpg", T.c1),
      at("c-2", "text-bare.jpg", T.c2),
      at("c-3", "text-bare.jpg", T.c3),
      at("g-1", "branch-title.jpg", T.g1),
      at("g-2", "branch-title.jpg", T.g2),
      at("home", "after-start.jpg", T.home),
      at("night", "intro-title.jpg", T.night),
    ],
    branches: [
      {
        id: "first",
        after: "decide",
        prompt: FIRST,
        routes: [
          route("harbour", "The harbour", "a-1", "a-1"),
          route("mill", "The mill", "b-1", "b-2"),
          route("tower", "The tower", "c-1", "c-3"),
        ],
        shared: [{ id: "gap", start: "g-1", end: "g-2", between: true }],
      },
    ],
  };
}

/** A fresh copy of the demo folder with the between manifest. */
function buildBetweenFolder(name) {
  const dir = join(dirname(demoDir), `demo-shared-${name}`);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(betweenManifest(), null, 2);
  writeFileSync(join(dir, "manifest.json"), json);
  writeFileSync(
    join(dir, "manifest.js"),
    `window.KINETIC_MANIFEST = ${json};\n`,
  );
  return dir;
}

const OVERLAY_TEXT = () =>
  document.getElementById("overlay-text")?.textContent ?? "";

/**
 * Reads on from the opening until the story ends: Space on each line, and
 * on each choice screen a digit from `picks` (Play all routes off) or
 * Space to take play-all's pick. The lines shown, a choice as `?prompt`.
 */
async function readThrough(page, cdp, picks) {
  const shown = [];
  for (let n = 0; n < 40; n += 1) {
    if (await page.evaluate(CHOICE_OPEN)) {
      await sleep(150);
      shown.push(`?${(await page.evaluate(READ_CHOICE)).prompt}`);
      const before = await page.evaluate(OVERLAY_TEXT);
      const pick = picks.shift();
      if (pick === undefined) await pressSpace(cdp);
      else await pressDigit(cdp, pick);
      await waitFor(
        page,
        (was) =>
          (document.getElementById("choice")?.hidden ?? true) &&
          (document.getElementById("overlay-text")?.textContent ?? "") !== was,
        before,
      );
      shown.push(await page.evaluate(OVERLAY_TEXT));
      continue;
    }
    const before = await page.evaluate(OVERLAY_TEXT);
    await pressSpace(cdp);
    const moved = await waitFor(
      page,
      (was) => {
        const p = document.getElementById("choice");
        if (p !== null && !p.hidden) return true;
        return (
          (document.getElementById("overlay-text")?.textContent ?? "") !== was
        );
      },
      before,
      2000,
    );
    if (!moved) break;
    if (!(await page.evaluate(CHOICE_OPEN)))
      shown.push(await page.evaluate(OVERLAY_TEXT));
  }
  return shown;
}

async function between({ check, open }) {
  const T = BETWEEN_TEXT;
  const expected = [
    T.decide,
    `?${FIRST}`,
    T.a1,
    T.g1,
    T.g2,
    `?${FIRST}`,
    T.b1,
    T.b2,
    T.g1,
    T.g2,
    `?${FIRST}`,
    T.c1,
    T.c2,
    T.c3,
    T.home,
    T.night,
  ];
  for (const manual of [true, false]) {
    const name = manual ? "between-off" : "between-on";
    const folder = buildBetweenFolder(name);
    const { page, cdp } = await open(name, {
      closeHelp: true,
      manualChoices: manual,
      folder,
    });
    await page.evaluate(INSTALL_PILL_LOG);
    const shown = await readThrough(page, cdp, manual ? ["1", "2", "3"] : []);
    const pills = await readPills(page);
    check(
      `play all routes ${manual ? "off" : "on"}: the scene plays once between each two storylines, never after the last nor skipped as read already, and the join comes once, after the last storyline`,
      JSON.stringify(shown) === JSON.stringify(expected) &&
        !pills.includes("Read already: skipping"),
      { shown, pills },
    );
  }
}

// Independent parts (each opens its own browser and folder).
export const parts = [read, playall, nested, reload, holding, farJoin, between];
