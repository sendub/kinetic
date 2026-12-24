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
//
// A third folder (docs/plan.md Phase 69 item 2b) is a day out whose reading
// under Play all routes makes a jump of every kind: `bring` with three
// routes, told apart by two later decisions; `scarf`, told apart once in
// each route of `road`; and a choice whose question is the converter's own,
// with a later decision one of whose routes no pick comes to. These parts
// run in both engines.
//
// - dayPills: the whole reading, the line on the choice screen each time and
//   the pill at each landing read as they show, none over the story's line;
//   a pill is still up after two seconds and goes on the next key.
// - dayKept: a reload on the choice come back to shows the same line; one on
//   a landing shows no pill, nor does the wheel back over the jump and
//   forward; the reading goes on as before.
// - dayInFull: "Skip what you have read when going back" turned off on the
//   Esc screen, kept over a reload: each route plays from the choice in
//   full, only going back for it tells of itself; greyed out with Play all
//   routes; on again after Reset progress.
// - dayNarrow: 375 wide: the line, the Esc screen's row and each pill are
//   inside the window, and no pill is over the story's line.
// - dayArabic: the same words in Arabic, the game's own keeping their
//   direction, inside the window.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { LOCALES } from "../../src/i18n/locales.generated.ts";
import { ALL_ENGINES, runsOn } from "./engines.mjs";
import {
  CHOICE_OPEN,
  clickCenter,
  closeSettings,
  demoDir,
  INSTALL_BRANCH_LOG,
  INSTALL_PILL_LOG,
  ON_TEXT,
  openSettings,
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
  "a decision that follows an earlier one: no choice screen, and each route of the earlier one read whole under play all, saying so as it goes";

// Story logic, which the engine does not change: Chrome only
// (docs/plan.md Phase 62 item 6), but the day's parts, which read what is
// drawn, run in both.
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

const LONG_QUESTION =
  "What do we bring along for the picnic at the top of the hill?";
const LONG_LABEL = "The basket with the blue lid and both flasks";

/** A day out: what the reading jumps to is in the header above. */
function dayManifest() {
  const files = ["route1-start.jpg", "route2-start.jpg", "after-start.jpg"];
  const items = [
    ["lead", "The bus is late, so there is time to pack."],
    ["bring-1", "The basket creaks with every step."],
    ["bring-2", "The rucksack sits easily on your back."],
    ["bring-3", "You walk with your hands in your pockets."],
    ["hill", "At the top, everyone sits down on the grass."],
    ["eat-1", "The tea is still hot."],
    ["eat-2", "Someone passes you a sandwich."],
    ["wind", "The wind gets up in the afternoon."],
    ["fold-1", "The basket has to be packed again."],
    ["fold-2", "The rucksack is empty and light."],
    ["fold-3", "You help the others to pack."],
    ["cold", "It is colder now. You reach for a scarf."],
    ["scarf-1", "The green one smells of wood smoke."],
    ["scarf-2", "The red one is a present from your aunt."],
    ["fork", "The path splits below the trees."],
    ["bridge-1", "The bridge is narrow."],
    ["bridge-2", "A cyclist rings his bell."],
    ["green-b", "He likes the green of your scarf."],
    ["red-b", "He saw your red scarf from afar."],
    ["bridge-3", "On the other side, the lamps are lit."],
    ["ferry-1", "The ferry is nearly full."],
    ["ferry-2", "The ferryman nods at you."],
    ["green-f", "He has a scarf in the same green."],
    ["red-f", "He says that red is hard to lose."],
    ["ferry-3", "The far bank comes closer."],
    ["home", "At home, you look out of the window."],
    ["rain", "It rained in the garden all day."],
    ["dry", "The garden stayed dry."],
    ["cat", "The cat comes in."],
    ["paws", "She shakes one paw after the other."],
    ["sleep", "She has slept through it all."],
    ["bed", "It has been a long day."],
    ["night", "The lights go out."],
  ].map(([id, text], at) => ({
    id,
    type: "image",
    file: files[at % 3],
    text,
    // Drawn where a pill shows, which has to make way.
    ...(id === "wind" ? { box: "sign" } : {}),
  }));
  const decision = (id, prompt, after, continueAt, routes, follows) => ({
    id,
    after,
    prompt,
    ...(follows === undefined ? {} : { follows }),
    routes: routes.map(([route, label, start, end, when], at) => ({
      id: route,
      label,
      start,
      end,
      ...(at < routes.length - 1 ? { result: "continue" } : {}),
      ...(when === undefined ? {} : { when }),
    })),
    continuingRoute: routes[routes.length - 1][0],
    continueAt,
  });
  return {
    schemaVersion: 1,
    storyId: "kinetic-follows-day",
    title: "Kinetic follows day",
    width: 960,
    height: 540,
    boxes: { sign: { x: 100, y: 0, width: 760, height: 36, size: 28 } },
    items,
    branches: [
      decision("bring", LONG_QUESTION, "lead", "hill", [
        ["basket", LONG_LABEL, "bring-1", "bring-1"],
        ["rucksack", "The rucksack", "bring-2", "bring-2"],
        ["nothing", "Nothing", "bring-3", "bring-3"],
      ]),
      decision(
        "eat",
        PROMPT,
        "hill",
        "wind",
        [
          ["tea", "With the basket", "eat-1", "eat-1", ["basket"]],
          ["bite", "Without it", "eat-2", "eat-2", ["rucksack", "nothing"]],
        ],
        "bring",
      ),
      decision(
        "fold",
        PROMPT,
        "wind",
        "cold",
        [
          ["pack", "The basket again", "fold-1", "fold-1", ["basket"]],
          ["light", "The rucksack again", "fold-2", "fold-2", ["rucksack"]],
          ["help", "Nothing to pack", "fold-3", "fold-3", ["nothing"]],
        ],
        "bring",
      ),
      decision("scarf", "Which scarf?", "cold", "fork", [
        ["green", "The green scarf", "scarf-1", "scarf-1"],
        ["red", "The red scarf", "scarf-2", "scarf-2"],
      ]),
      decision("road", "Which way home?", "fork", "home", [
        ["bridge", "Over the bridge", "bridge-1", "bridge-3"],
        ["ferry", "By the ferry", "ferry-1", "ferry-3"],
      ]),
      decision(
        "cyclist",
        PROMPT,
        "bridge-2",
        "bridge-3",
        [
          ["gb", "Green on the bridge", "green-b", "green-b", ["green"]],
          ["rb", "Red on the bridge", "red-b", "red-b", ["red"]],
        ],
        "scarf",
      ),
      decision(
        "ferryman",
        PROMPT,
        "ferry-2",
        "ferry-3",
        [
          ["gf", "Green on the ferry", "green-f", "green-f", ["green"]],
          ["rf", "Red on the ferry", "red-f", "red-f", ["red"]],
        ],
        "scarf",
      ),
      decision("weather", PROMPT, "home", "cat", [
        ["wet", "It rained", "rain", "rain"],
        ["fine", "It stayed dry", "dry", "dry"],
      ]),
      decision(
        "paw",
        PROMPT,
        "cat",
        "bed",
        [
          ["shake", "Wet or dry", "paws", "paws", ["wet", "fine"]],
          ["dream", "The cat slept in", "sleep", "sleep"],
        ],
        "weather",
      ),
    ],
  };
}

const DAY_WALK = [
  "lead <bring> bring-1 hill eat-1 wind fold-1",
  "lead <bring> bring-2 hill eat-2 wind fold-2",
  "lead <bring> bring-3 wind fold-3",
  "cold <scarf> scarf-1 fork <road> bridge-1 bridge-2 green-b bridge-3",
  "<road> ferry-1 ferry-2 green-f",
  "cold <scarf> scarf-2 bridge-2 red-b ferry-2 red-f ferry-3",
  "home <weather> rain cat paws cat sleep",
  "home <weather> dry bed night the end",
].join(" ");
const CUT_QUESTION = "What do we bring along for…";
/** Each landing's item and what its pill says. */
const DAY_PILLS = [
  ["bring-2", `Back to “${CUT_QUESTION}”: The rucksack, 2 of 3`],
  ["hill", "Next part of “The rucksack”"],
  ["wind", "Next part of “The rucksack”"],
  ["bring-3", `Back to “${CUT_QUESTION}”: Nothing, 3 of 3`],
  ["wind", "Next part of “Nothing”"],
  ["scarf-2", "Back to “Which scarf?”: The red scarf, 2 of 2"],
  ["bridge-2", "As if you picked “Over the bridge”"],
  ["ferry-2", "The story goes on"],
  ["cat", "Another outcome: The cat slept in"],
  ["dry", "Back to an earlier choice: It stayed dry, 2 of 2"],
  ["bed", "The story goes on"],
];
const FIRST_LINE =
  "Later scenes depend on this choice, so each route is read whole.";
/** Each choice screen's line, but its countdown. */
const DAY_LINES = [
  ["bring", FIRST_LINE],
  ["bring", "Back to this choice: 1 of 3 routes read. Next: “The rucksack”."],
  ["bring", "Back to this choice: 2 of 3 routes read. Next: “Nothing”."],
  ["scarf", FIRST_LINE],
  ["road", ""],
  ["road", "Back in time: “Over the bridge” is done."],
  ["scarf", "Back to this choice: 1 of 2 routes read. Next: “The red scarf”."],
  ["weather", FIRST_LINE],
  [
    "weather",
    "Back to this choice: 1 of 2 routes read. Next: “It stayed dry”.",
  ],
];

/**
 * In the page: logs each pill as it is put up, with the item under it, its
 * box and whether it is over the story's line, and each choice screen's
 * status line.
 */
const INSTALL_DAY_LOG = () => {
  const log = { pills: [], lines: [] };
  window.__day = log;
  const seen = new WeakSet();
  const old = document.getElementById("flash");
  if (old !== null) seen.add(old);
  const box = (el) => {
    const { left, right, top, bottom } = el.getBoundingClientRect();
    return { left, right, top, bottom };
  };
  let choice = "";
  const scan = () => {
    const pill = document.getElementById("flash");
    if (pill !== null && !seen.has(pill)) {
      seen.add(pill);
      const at = box(pill);
      const lines = [
        ...document.querySelectorAll("#overlay-text, #boxes .box-line"),
      ].map(box);
      log.pills.push({
        item: document.getElementById("stage").getAttribute("data-item"),
        text: pill.textContent,
        inside:
          at.left >= 0 &&
          at.right <= innerWidth &&
          at.top >= 0 &&
          at.bottom <= innerHeight,
        overLine: lines.some(
          (line) =>
            line.bottom > line.top &&
            at.top < line.bottom &&
            at.bottom > line.top &&
            at.left < line.right &&
            at.right > line.left,
        ),
        box: at,
        lines,
      });
    }
    const status = document.querySelector("#choice .choice-auto-text");
    const open =
      document.getElementById("choice")?.hidden === false && status !== null
        ? (window.__kineticTrace?.filter(({ kind }) => kind === "choice")
            .length ?? 0)
        : "";
    if (open !== "" && open !== choice && status.textContent !== "") {
      const at = box(status);
      const decisions = window.__kineticTrace.filter(
        ({ kind }) => kind === "choice",
      );
      log.lines.push({
        decision: decisions[decisions.length - 1]?.decisionId,
        text: status.textContent,
        inside: at.left >= 0 && at.right <= innerWidth,
      });
      choice = open;
    }
  };
  new MutationObserver(scan).observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
    attributes: true,
  });
  scan();
};
const READ_DAY_LOG = () => window.__day;

/** Opens the day out, its log on. */
async function openDay(open, name, options = {}) {
  const opened = await open(name, {
    closeHelp: true,
    folder: buildFolder(name, dayManifest()),
    trace: true,
    ...options,
  });
  await opened.page.evaluate(INSTALL_DAY_LOG);
  return opened;
}

/** One Space, and the time a pill or choice screen takes to come up. */
async function step(page, cdp) {
  const { length } = await page.evaluate(READ_WALK);
  await pressSpace(cdp);
  await waitFor(page, (n) => window.__kineticTrace.length > n, length, 2000);
  await sleep(60);
  return (await page.evaluate(READ_WALK)).slice(length);
}

/** Reads on until `last` has been met `times` times in the trace. */
async function readDayTo(page, cdp, last, times = 1) {
  const met = async () =>
    (await page.evaluate(READ_WALK)).filter((id) => id === last).length;
  for (let press = 0; press < 90 && (await met()) < times; press += 1) {
    await step(page, cdp);
  }
  return (await met()) >= times;
}

/** `text` without the marks that keep a game's words' direction. */
const unmarked = (text) => text.replace(/[\u2068\u2069]/g, "");
/** The jump pills of a log: not the route pills item 2b left as they were. */
const jumpsIn = (log) =>
  log.pills
    .map(({ item, text }) => [item, unmarked(text)])
    .filter(([, text]) => !text.startsWith("Route: "));
const COUNTDOWN = / ?Play all routes picks in \d+ s$/;
const linesIn = (log) =>
  log.lines.map(({ decision, text }) => [
    decision,
    unmarked(text).replace(COUNTDOWN, ""),
  ]);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

const FLASH_TEXT = () => document.getElementById("flash")?.textContent ?? null;

async function dayPills({ check, open }) {
  const { page, cdp } = await openDay(open, "daypills");
  const back = await readDayTo(page, cdp, "bring-2");
  await sleep(2000);
  const held = await page.evaluate(FLASH_TEXT);
  await pressSpace(cdp);
  await sleep(30);
  const next = await page.evaluate(FLASH_TEXT);
  check(
    "a landing's pill is still up after two seconds, and the next key takes it away",
    back &&
      held !== null &&
      unmarked(held) === DAY_PILLS[0][1] &&
      next !== held,
    { back, held, next },
  );

  const over = await readDayTo(page, cdp, "the end");
  const walk = (await page.evaluate(READ_WALK)).join(" ");
  const log = await page.evaluate(READ_DAY_LOG);
  check("the day is read with every route whole", over && walk === DAY_WALK, {
    walk,
  });
  check(
    "each landing's pill says why the story went there, a long question cut and the converter's own never quoted",
    same(jumpsIn(log), DAY_PILLS),
    jumpsIn(log),
  );
  check(
    "a choice later scenes depend on says so, and on coming back how many routes are read and which is next; any other says what it did",
    same(linesIn(log), DAY_LINES),
    linesIn(log),
  );
  const [usual] = log.pills;
  const onSign = log.pills.filter(({ item }) => item === "wind");
  check(
    "every pill is inside the window and off the story's line, making way for one drawn where it shows",
    log.pills.every(({ inside, overLine }) => inside && !overLine) &&
      onSign.length === 2 &&
      onSign.every(({ box }) => Math.abs(box.top - usual.box.top) > 5),
    { usual, onSign, over: log.pills.filter(({ overLine }) => overLine) },
  );
}

async function dayKept({ check, open }) {
  const { page, cdp } = await openDay(open, "daykept");
  const backAtChoice = await readDayTo(page, cdp, "<bring>", 2);
  await sleep(400); // every change is saved as it happens
  await page.reload();
  await waitFor(page, CHOICE_OPEN, undefined, 5000);
  await page.evaluate(INSTALL_DAY_LOG);
  await sleep(200);
  const line = await page.evaluate(
    () => document.querySelector("#choice .choice-auto-text")?.textContent,
  );
  check(
    "a reload on a choice come back to says again how many routes are read and which is next",
    backAtChoice &&
      unmarked(line ?? "").replace(COUNTDOWN, "") === DAY_LINES[1][1],
    { backAtChoice, line },
  );

  await readDayTo(page, cdp, "hill");
  await sleep(400);
  await page.reload();
  const HILL = "At the top, everyone sits down on the grass.";
  const onHill = await waitFor(page, ON_TEXT, HILL, 5000);
  await page.evaluate(INSTALL_DAY_LOG);
  await sleep(400);
  const back = await wheelUntil(
    page,
    cdp,
    true,
    ON_TEXT,
    "The rucksack sits easily on your back.",
    5,
  );
  const forward = await wheelUntil(page, cdp, false, ON_TEXT, HILL, 5);
  await sleep(300);
  const quiet = await page.evaluate(READ_DAY_LOG);
  const flash = await page.evaluate(FLASH_TEXT);
  check(
    "a reload on a landing shows no pill, nor does the wheel back over the jump and forward",
    onHill && back && forward && quiet.pills.length === 0 && flash === null,
    { onHill, back, forward, pills: quiet.pills, flash },
  );

  await readDayTo(page, cdp, "cold");
  const jumps = jumpsIn(await page.evaluate(READ_DAY_LOG));
  check(
    "read on from there, the landings still ahead tell of themselves as before",
    same(jumps, DAY_PILLS.slice(2, 5)),
    jumps,
  );
}

const SKIP_BACK = '[data-config-action="skip-back"]';
const READ_SKIP_BACK = () => {
  const toggle = document.querySelector('[data-config-action="skip-back"]');
  const row = toggle?.closest(".config-row")?.getBoundingClientRect();
  return {
    on: toggle?.getAttribute("aria-pressed"),
    off: toggle?.hasAttribute("disabled"),
    label:
      toggle?.parentElement?.querySelector(".config-label")?.firstChild
        ?.textContent ?? null,
    inside: row !== undefined && row.left >= 0 && row.right <= innerWidth,
  };
};

async function dayInFull({ check, open }) {
  const { page, cdp } = await openDay(open, "dayinfull");
  await openSettings(page, cdp);
  const before = await page.evaluate(READ_SKIP_BACK);
  await clickCenter(cdp, SKIP_BACK);
  const clicked = await page.evaluate(READ_SKIP_BACK);
  await closeSettings(page, cdp);
  await sleep(400);
  await page.reload();
  await waitFor(page, ON_TEXT, dayManifest().items[0].text, 5000);
  await page.evaluate(INSTALL_DAY_LOG);
  await openSettings(page, cdp);
  const kept = await page.evaluate(READ_SKIP_BACK);
  await closeSettings(page, cdp);
  check(
    "the setting is on at first, and turned off it is still off after a reload",
    before.on === "true" &&
      !before.off &&
      clicked.on === "false" &&
      kept.on === "false",
    { before, clicked, kept },
  );

  await readDayTo(page, cdp, "cold");
  const walk = (await page.evaluate(READ_WALK)).join(" ");
  const log = await page.evaluate(READ_DAY_LOG);
  check(
    "with it off, going back plays each route from the choice in full, and only going back tells of itself",
    walk.endsWith(
      "<bring> bring-1 hill eat-1 wind fold-1 lead <bring> bring-2 hill eat-2 wind fold-2 lead <bring> bring-3 hill eat-2 wind fold-3 cold",
    ) && same(jumpsIn(log), [DAY_PILLS[0], DAY_PILLS[3]]),
    { walk, jumps: jumpsIn(log) },
  );

  await setPlayAll(page, cdp, false);
  await openSettings(page, cdp);
  const greyed = await page.evaluate(READ_SKIP_BACK);
  await clickCenter(cdp, SKIP_BACK);
  const unmoved = await page.evaluate(READ_SKIP_BACK);
  await clickCenter(cdp, ".config-reset");
  await sleep(150);
  await clickCenter(cdp, '[data-confirm-action="confirm"]');
  await waitFor(page, ON_TEXT, dayManifest().items[0].text, 5000);
  await sleep(400);
  await openSettings(page, cdp);
  const reset = await page.evaluate(READ_SKIP_BACK);
  check(
    "it is greyed out and answers no click while Play all routes is off, and Reset progress turns both on again",
    greyed.off &&
      greyed.on === "false" &&
      unmoved.on === "false" &&
      reset.on === "true" &&
      !reset.off,
    { greyed, unmoved, reset },
  );
}

/** The day at 375 wide, up to the scarf: its log and the Esc screen's row. */
async function narrowDay(open, name, options) {
  const { page, cdp } = await openDay(open, name, options);
  await page.setViewport({ width: 375, height: 667, deviceScaleFactor: 1 });
  await openSettings(page, cdp);
  const row = await page.evaluate(READ_SKIP_BACK);
  await closeSettings(page, cdp);
  const read = await readDayTo(page, cdp, "<road>");
  return { read, row, log: await page.evaluate(READ_DAY_LOG) };
}

const allFit = ({ row, log }) =>
  row.inside &&
  log.lines.every(({ inside }) => inside) &&
  log.pills.every(({ inside, overLine }) => inside && !overLine);

async function dayNarrow({ check, open }) {
  const day = await narrowDay(open, "daynarrow");
  check(
    "at 375 wide the same pills and lines show, all inside the window and no pill over the story's line",
    day.read &&
      allFit(day) &&
      same(jumpsIn(day.log), DAY_PILLS.slice(0, 5)) &&
      same(linesIn(day.log).slice(0, 4), DAY_LINES.slice(0, 4)),
    { ...day, jumps: jumpsIn(day.log), lines: linesIn(day.log) },
  );
}

async function dayArabic({ check, open }) {
  const day = await narrowDay(open, "dayarabic", { languages: ["ar"] });
  const ar = LOCALES.ar;
  const fill = (text, values) =>
    text.replace(/\{(\w+)\}/g, (_, name) => String(values[name]));
  const number = new Intl.NumberFormat("ar");
  const isolate = (text) => `\u2068${text}\u2069`;
  const [back, part] = day.log.pills
    .filter(({ item }) => ["bring-2", "hill"].includes(item))
    .slice(-2);
  const wantBack = fill(ar["pill.goBack"], {
    choice: isolate(CUT_QUESTION),
    label: isolate("The rucksack"),
    nth: number.format(2),
    total: number.format(3),
  });
  const wantPart = fill(ar["pill.nextPart"], {
    label: isolate("The rucksack"),
  });
  const wantLine = fill(ar["choice.autoPickWholeBack"].few, {
    read: number.format(1),
    count: number.format(3),
    label: isolate("The rucksack"),
    seconds: "",
  }).split("«")[0];
  check(
    "in Arabic at 375 wide the pills, the line and the setting read in Arabic, the game's own words kept in their direction, all inside the window",
    day.read &&
      allFit(day) &&
      back?.text === wantBack &&
      part?.text === wantPart &&
      day.log.lines[1]?.text.startsWith(wantLine) &&
      day.row.label === ar["config.skipBack"],
    { ...day, wantBack, wantPart, wantLine },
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
  runsOn(ALL_ENGINES, dayPills),
  runsOn(ALL_ENGINES, dayKept),
  runsOn(ALL_ENGINES, dayInFull),
  runsOn(ALL_ENGINES, dayNarrow),
  runsOn(ALL_ENGINES, dayArabic),
];
