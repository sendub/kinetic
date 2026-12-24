// A decision that follows an earlier one (docs/content-format.md,
// "Branches"; docs/plan.md Phase 60 item 5). A small folder built here
// from the demo's images: `doors` offers four doors (D the continuing
// route), all rejoining in the hall; `after-doors` off the hall follows
// it, with a route for door A, one for door B and one for door C (the
// continuing route), and none for door D.
//
// - matched: with Play all routes off, door B picked, the hall's Space
//   enters "After door B" with no choice screen between (a page-side log
//   proves it) and its route pill shows; a reload inside the route
//   resumes there and reading on joins the rest of the day; a wheel walk
//   back to the hall and Space again enters the same route, no choice.
// - passed: door D picked, the hall's Space goes straight on to the rest
//   of the day: no choice, no route pill.
// - unknown: opened at the hall from the URL (no pick known at `doors`),
//   Space there shows the decision's choice screen.
// - turnedOn: door B picked with Play all routes off, then turned on: at
//   the hall Space enters B's route with no choice screen, and its end
//   joins the rest of the day.
// - playall: the whole story with Play all routes on (docs/plan.md Phase
//   69 item 2): each door is read whole, its hall route with it, before
//   the four doors come back for the next; after the first, what lies
//   between the two is passed but for the line before the hall's route.
//   The hall's choice never shows. The wheel goes back over a jump the
//   way the reading came and forward again, and a reload between a jump
//   and the end of its part goes on with the rest.
//
// A second folder (docs/plan.md Phase 61 item 11) follows a pick made at a
// nested decision: `where` offers the garden or the house (the continuing
// route), the house holding `rooms` (kitchen, then attic, the continuing
// route); `after-where` off the hall follows `where`, its routes' `when`
// naming the garden, and the paths house > rooms > kitchen and house >
// rooms > attic.
//
// - nested: with Play all routes off, the house then the kitchen picked,
//   the hall's Space enters "After the kitchen" with no choice screen and
//   its route pill shows; a reload inside the route resumes there and
//   reading on joins the rest of the day.
// - nestedPlayall: the whole story with Play all routes on: the garden to
//   its hall route, then the house, whose rooms are each read to theirs.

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
  setPlayAll,
  sleep,
  wheelUntil,
} from "./harness.mjs";

export const title =
  "a decision that follows an earlier one: no choice screen, and each route of the earlier one read whole under play all";

// Story logic, which the engine does not change: Chrome only
// (docs/plan.md Phase 62 item 6).
export const engines = ["chrome"];

const TEXT = {
  lead: "Morning at the old house.",
  decide: "Four doors stand open.",
  a1: "Door A: a quiet library.",
  b1: "Door B: a busy kitchen.",
  c1: "Door C: a cold garden.",
  d1: "Door D: the long hallway.",
  hall: "Later, everyone meets in the hall.",
  x1: "You smell of old books.",
  y1: "Flour still dusts your sleeves.",
  y2: "Someone hands you warm bread.",
  z1: "Frost clings to your boots.",
  z2: "Your hands are numb.",
  z3: "Someone lends you gloves.",
  day: "The day goes on.",
  night: "Night falls over the house.",
};
const PROMPT = "Which fits your story so far?";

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
    storyId: "kinetic-follows",
    title: "Kinetic follows",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", TEXT.lead),
      at("decide", "branch-decide.jpg", TEXT.decide),
      at("a-1", "route1-start.jpg", TEXT.a1),
      at("b-1", "route2-start.jpg", TEXT.b1),
      at("c-1", "text-bare.jpg", TEXT.c1),
      at("d-1", "route1-start.jpg", TEXT.d1),
      at("hall", "after-start.jpg", TEXT.hall),
      at("x-1", "route1-start.jpg", TEXT.x1),
      at("y-1", "route2-start.jpg", TEXT.y1),
      at("y-2", "route2-start.jpg", TEXT.y2),
      at("z-1", "text-bare.jpg", TEXT.z1),
      at("z-2", "text-bare.jpg", TEXT.z2),
      at("z-3", "text-bare.jpg", TEXT.z3),
      at("day", "after-start.jpg", TEXT.day),
      at("night", "intro-title.jpg", TEXT.night),
    ],
    branches: [
      {
        id: "doors",
        after: "decide",
        prompt: "Which door?",
        routes: [
          route("a", "Door A", "a-1", "a-1", { result: "continue" }),
          route("b", "Door B", "b-1", "b-1", { result: "continue" }),
          route("c", "Door C", "c-1", "c-1", { result: "continue" }),
          route("d", "Door D", "d-1", "d-1"),
        ],
        continuingRoute: "d",
        continueAt: "hall",
      },
      {
        id: "after-doors",
        after: "hall",
        prompt: PROMPT,
        follows: "doors",
        routes: [
          route("x", "After door A", "x-1", "x-1", {
            result: "continue",
            when: ["a"],
          }),
          route("y", "After door B", "y-1", "y-2", {
            result: "continue",
            when: ["b"],
          }),
          route("z", "After door C", "z-1", "z-3", { when: ["c"] }),
        ],
        continuingRoute: "z",
        continueAt: "day",
      },
    ],
  };
}

const NEST = {
  decide: "The garden gate or the house door?",
  garden: "You walk among the roses.",
  inside: "You step into the house.",
  kitchen: "The kitchen smells of soup.",
  attic: "The attic is full of trunks.",
  inside2: "You stay inside a while.",
  hall: "Later, everyone meets in the hall.",
  x1: "Petals cling to your coat.",
  y1: "You still taste the soup.",
  z1: "Dust covers your hands.",
  day: "The day goes on.",
};

/** The nested folder's manifest: `after-where` follows `where` through `rooms`. */
function nestedManifest() {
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
    storyId: "kinetic-follows-nested",
    title: "Kinetic follows nested",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", TEXT.lead),
      at("decide", "branch-decide.jpg", NEST.decide),
      at("g-1", "route1-start.jpg", NEST.garden),
      at("h-1", "route2-start.jpg", NEST.inside),
      at("k-1", "text-bare.jpg", NEST.kitchen),
      at("t-1", "route1-start.jpg", NEST.attic),
      at("h-2", "route2-start.jpg", NEST.inside2),
      at("hall", "after-start.jpg", NEST.hall),
      at("x-1", "route1-start.jpg", NEST.x1),
      at("y-1", "text-bare.jpg", NEST.y1),
      at("z-1", "route2-start.jpg", NEST.z1),
      at("day", "after-start.jpg", NEST.day),
    ],
    branches: [
      {
        id: "where",
        after: "decide",
        prompt: "Where to?",
        routes: [
          route("garden", "The garden", "g-1", "g-1", { result: "continue" }),
          route("house", "The house", "h-1", "h-2"),
        ],
        continuingRoute: "house",
        continueAt: "hall",
      },
      {
        id: "rooms",
        after: "h-1",
        prompt: "Which room?",
        routes: [
          route("kitchen", "The kitchen", "k-1", "k-1", { result: "continue" }),
          route("attic", "The attic", "t-1", "t-1"),
        ],
        continuingRoute: "attic",
        continueAt: "h-2",
      },
      {
        id: "after-where",
        after: "hall",
        prompt: PROMPT,
        follows: "where",
        routes: [
          route("x", "After the garden", "x-1", "x-1", {
            result: "continue",
            when: ["garden"],
          }),
          route("y", "After the kitchen", "y-1", "y-1", {
            result: "continue",
            when: [["house", "rooms", "kitchen"]],
          }),
          route("z", "After the attic", "z-1", "z-1", {
            when: [["house", "rooms", "attic"]],
          }),
        ],
        continuingRoute: "z",
        continueAt: "day",
      },
    ],
  };
}

/** A fresh copy of the demo folder for one part, with this manifest. */
function buildFolder(name, manifest = manifestFor()) {
  const dir = join(dirname(demoDir), `demo-follows-${name}`);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  cpSync(demoDir, dir, { recursive: true });
  const json = JSON.stringify(manifest, null, 2);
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

/** From the lead, Space onto `decide`, fire `doors` and pick `digit`. */
async function pickDoor(page, cdp, digit, text) {
  const onDecide = await spaceOnto(page, cdp, TEXT.decide);
  await pressSpace(cdp);
  const opened = await waitFor(page, CHOICE_OPEN);
  await sleep(150);
  await pressDigit(cdp, digit);
  const onDoor = await waitFor(page, ON_TEXT, text);
  const onHall = await spaceOnto(page, cdp, TEXT.hall);
  return onDecide && opened && onDoor && onHall;
}

/** Space at the hall with the page logs on: what showed on the way. */
async function spaceFromHall(page, cdp, text) {
  await page.evaluate(INSTALL_BRANCH_LOG);
  await page.evaluate(INSTALL_PILL_LOG);
  const arrived = await spaceOnto(page, cdp, text);
  await sleep(400); // any choice screen or pill would have shown by now
  const log = await readBranchLog(page);
  const pills = await readPills(page);
  const choice = await page.evaluate(CHOICE_OPEN);
  return {
    arrived,
    noChoice: !choice && log.every((line) => line.endsWith("|choice-shut")),
    log,
    pills,
  };
}

async function matched({ check, open }) {
  const folder = buildFolder("matched");
  const { page, cdp } = await open("matched", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  const picked = await pickDoor(page, cdp, "2", TEXT.b1);
  const entry = await spaceFromHall(page, cdp, TEXT.y1);
  check(
    "play all routes off: door B picked, Space at the hall enters After door B with no choice screen, and its route pill shows",
    picked &&
      entry.arrived &&
      entry.noChoice &&
      entry.pills.includes("Route: After door B"),
    { picked, ...entry },
  );

  await sleep(400); // every change is saved as it happens
  await page.reload();
  const resumed = await waitFor(page, ON_TEXT, TEXT.y1, 5000);
  await sleep(300);
  const resumedChoice = await page.evaluate(CHOICE_OPEN);
  const onY2 = await spaceOnto(page, cdp, TEXT.y2);
  const onDay = await spaceOnto(page, cdp, TEXT.day);
  const dayChoice = await page.evaluate(CHOICE_OPEN);
  check(
    "a reload inside the route resumes there, and reading on joins the rest of the day",
    resumed && !resumedChoice && onY2 && onDay && !dayChoice,
    { resumed, resumedChoice, onY2, onDay, dayChoice },
  );

  const AT_HALL = (text) =>
    (document.getElementById("overlay-text")?.textContent ?? "") === text &&
    document.getElementById("choice")?.hidden !== false;
  const backAtHall = await wheelUntil(page, cdp, true, AT_HALL, TEXT.hall);
  await sleep(300);
  const again = await spaceFromHall(page, cdp, TEXT.y1);
  check(
    "walked back to the hall, Space fires the decision again and enters After door B, no choice",
    backAtHall && again.arrived && again.noChoice,
    { backAtHall, ...again },
  );
}

async function passed({ check, open }) {
  const folder = buildFolder("passed");
  const { page, cdp } = await open("passed", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  const picked = await pickDoor(page, cdp, "4", TEXT.d1);
  const step = await spaceFromHall(page, cdp, TEXT.day);
  check(
    "play all routes off: door D, which no route takes, passes the decision: Space at the hall goes on to the rest of the day, no choice, no route pill",
    picked &&
      step.arrived &&
      step.noChoice &&
      !step.pills.some((pill) => pill.startsWith("Route:")),
    { picked, ...step },
  );
}

async function unknown({ check, open }) {
  const folder = buildFolder("unknown");
  const { page, cdp } = await open("unknown", {
    closeHelp: true,
    manualChoices: true,
    folder,
    hash: "#start=hall",
  });
  const atHall = await waitFor(page, ON_TEXT, TEXT.hall);
  await pressSpace(cdp);
  const opened = await waitFor(page, CHOICE_OPEN);
  await sleep(150);
  const choice = await page.evaluate(READ_CHOICE);
  check(
    "with no pick known at the earlier decision, Space at the hall shows the decision's choice screen",
    atHall &&
      opened &&
      choice.prompt === PROMPT &&
      choice.rows.map((row) => row.label).join("|") ===
        "After door A|After door B|After door C",
    { atHall, opened, choice },
  );
}

/**
 * What the page's item trace holds: item ids, and `<decision>` for a
 * choice, which one offered again shows over its own item.
 */
const READ_WALK = () =>
  (window.__kineticTrace ?? []).map((record) =>
    record.kind === "item"
      ? record.itemId
      : record.kind === "choice"
        ? `<${record.decisionId}>`
        : "the end",
  );

/** Reads on with Space, which also takes a choice's pick, until `last` shows. */
async function readWalk(page, cdp, last) {
  for (let press = 0; press < 60; press += 1) {
    const { length } = await page.evaluate(READ_WALK);
    await pressSpace(cdp);
    await waitFor(page, (n) => window.__kineticTrace.length > n, length, 2000);
    const walk = await page.evaluate(READ_WALK);
    if (walk.slice(length).includes(last)) return walk.join(" ");
  }
  return (await page.evaluate(READ_WALK)).join(" ");
}

async function turnedOn({ check, open }) {
  const folder = buildFolder("turnedon");
  const { page, cdp } = await open("turnedon", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  const picked = await pickDoor(page, cdp, "2", TEXT.b1);
  const { after, closed } = await setPlayAll(page, cdp, true);
  const on = after.playPressed === "true" && closed;
  const entry = await spaceFromHall(page, cdp, TEXT.y1);
  const onY2 = await spaceOnto(page, cdp, TEXT.y2);
  const joined = await spaceFromHall(page, cdp, TEXT.day);
  check(
    "play all routes turned on past the choice: Space at the hall enters After door B with no choice screen, its route pill shows, and its end joins the rest of the day",
    picked &&
      on &&
      entry.arrived &&
      entry.noChoice &&
      entry.pills.includes("Route: After door B") &&
      onY2 &&
      joined.arrived &&
      joined.noChoice,
    { picked, on, entry, onY2, joined },
  );
}

async function playall({ check, open }) {
  const folder = buildFolder("playall");
  const { page, cdp } = await open("playall", {
    closeHelp: true,
    folder,
    trace: true,
  });
  const first = await readWalk(page, cdp, "y-1");
  check(
    "play all routes on: door A is read whole, its hall route with it and no choice there, before the doors come back; then door B, the hall's line, and what follows it",
    first === "lead decide <doors> a-1 hall x-1 decide <doors> b-1 hall y-1",
    { walk: first },
  );

  const back = await wheelUntil(page, cdp, true, ON_TEXT, TEXT.b1, 5);
  const forward = await wheelUntil(page, cdp, false, ON_TEXT, TEXT.y1, 5);
  await sleep(400); // every change is saved as it happens
  await page.reload();
  const resumed = await waitFor(page, ON_TEXT, TEXT.y1, 5000);
  const rest = await readWalk(page, cdp, "the end");
  check(
    "the wheel goes back to door B and forward again, and a reload in its hall route goes on with the rest of it, then doors C and D, each to the end of what depends on it, then the rest of the day",
    back &&
      forward &&
      resumed &&
      rest ===
        "y-1 y-2 decide <doors> c-1 hall z-1 z-2 z-3 decide <doors> d-1 day night the end",
    { back, forward, resumed, walk: rest },
  );
}

/** From the lead: the house, then the kitchen, read on to the hall. */
async function pickHouseKitchen(page, cdp) {
  const onDecide = await spaceOnto(page, cdp, NEST.decide);
  await pressSpace(cdp);
  const opened = await waitFor(page, CHOICE_OPEN);
  await sleep(150);
  await pressDigit(cdp, "2");
  const inside = await waitFor(page, ON_TEXT, NEST.inside);
  await pressSpace(cdp);
  const rooms = await waitFor(page, CHOICE_OPEN);
  await sleep(150);
  const roomChoice = await page.evaluate(READ_CHOICE);
  await pressDigit(cdp, "1");
  const kitchen = await waitFor(page, ON_TEXT, NEST.kitchen);
  const inside2 = await spaceOnto(page, cdp, NEST.inside2);
  const hall = await spaceOnto(page, cdp, NEST.hall);
  return (
    onDecide &&
    opened &&
    inside &&
    rooms &&
    roomChoice.prompt === "Which room?" &&
    kitchen &&
    inside2 &&
    hall
  );
}

async function nested({ check, open }) {
  const folder = buildFolder("nested", nestedManifest());
  const { page, cdp } = await open("nested", {
    closeHelp: true,
    manualChoices: true,
    folder,
  });
  const picked = await pickHouseKitchen(page, cdp);
  const entry = await spaceFromHall(page, cdp, NEST.y1);
  check(
    "play all routes off: the house, then the kitchen at the nested decision: Space at the hall enters After the kitchen with no choice screen, and its route pill shows",
    picked &&
      entry.arrived &&
      entry.noChoice &&
      entry.pills.includes("Route: After the kitchen"),
    { picked, ...entry },
  );

  await sleep(400); // every change is saved as it happens
  await page.reload();
  const resumed = await waitFor(page, ON_TEXT, NEST.y1, 5000);
  await sleep(300);
  const resumedChoice = await page.evaluate(CHOICE_OPEN);
  const onDay = await spaceOnto(page, cdp, NEST.day);
  const dayChoice = await page.evaluate(CHOICE_OPEN);
  check(
    "a reload inside the route a nested pick chose resumes there, and reading on joins the rest of the day",
    resumed && !resumedChoice && onDay && !dayChoice,
    { resumed, resumedChoice, onDay, dayChoice },
  );
}

async function nestedPlayall({ check, open }) {
  const folder = buildFolder("nestedplayall", nestedManifest());
  const { page, cdp } = await open("nestedplayall", {
    closeHelp: true,
    folder,
    trace: true,
  });
  const walk = await readWalk(page, cdp, "the end");
  check(
    "play all routes on: the garden to its hall route, then the house, each of its rooms to that room's hall route, then the rest of the day, no choice at the hall",
    walk ===
      "lead decide <where> g-1 hall x-1 decide <where> h-1 <rooms> k-1 h-2 hall y-1 h-1 <rooms> t-1 hall z-1 day the end",
    { walk },
  );
}

// Independent parts (each opens its own browser and folder).
export const parts = [
  matched,
  passed,
  unknown,
  turnedOn,
  playall,
  nested,
  nestedPlayall,
];
