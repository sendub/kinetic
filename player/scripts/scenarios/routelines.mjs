// A small folder for the branch map's lines of the routes that later scenes
// depend on (docs/plan.md Phase 69 item 3), built at run time from the demo's
// pictures for the `branchmap` scenario file: two choices that overlap.
// Invented text; what tests what:
//
// `scarf` (red, green, blue) off pack, then `road` (coast, hill) off lane.
// `breeze`, inside the coast road, tests the scarf: red and green have a
// part each, blue goes straight on. `gate` tests it again: red one part, green and
// blue another. `tea`, an ordinary choice. `bridge` tests the road, a part
// each, and is the last place it matters. `ferry` tests the scarf, a part
// each, the last place that one does; then the evening and the end.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { demoDir } from "./harness.mjs";

export const SCARF_PROMPT = "Which scarf do you take?";
export const ROAD_PROMPT = "Which road into town?";
export const LINE_LABELS = {
  red: "The red scarf",
  green: "The green scarf",
  blue: "The blue scarf",
  coast: "The coast road",
  hill: "The hill road",
};
/** What the converter writes where the game itself asks nothing. */
export const STOCK_PROMPT = "Which fits your story so far?";

/** Item ids with their lines, in story order. */
export const LINES_TEXT = {
  dawn: "The morning of the market is dry and clear.",
  pack: "By the door hang three scarves.",
  "red-1": "The red one is the warmest.",
  "red-2": "It smells faintly of woodsmoke.",
  "green-1": "The green one was a present.",
  "blue-1": "The blue one is new.",
  "blue-2": "The label is still on it.",
  lane: "Outside, the lane forks.",
  "coast-1": "The coast road follows the harbour wall.",
  "coast-2": "The wind is strong here.",
  "breeze-1": "It lifts the red scarf clean over the wall.",
  "breeze-2": "A man in a rowing boat hands it back.",
  "breeze-3": "It turns the green scarf round your ears.",
  "coast-3": "The first stalls come into sight.",
  "hill-1": "The hill road is steep and quiet.",
  "hill-2": "From the top you can see the whole town.",
  square: "The square is already busy.",
  bell: "A bell rings for the opening.",
  "gate-red-1": "The woman at the gate waves at the red scarf.",
  "gate-red-2": "She has kept you a place in the queue.",
  "gate-other": "You wait in the queue like everyone else.",
  stalls: "Inside there are thirty stalls.",
  thirst: "You could do with a drink.",
  "tea-1": "The tea is strong.",
  "coffee-1": "The coffee is better than you expected.",
  noon: "By noon your bag is full.",
  river: "You carry it down to the river.",
  "bridge-coast": "You know this side of the bridge from the morning.",
  "bridge-hill": "You have not been down here yet today.",
  pier: "The ferry is at the pier.",
  "ferry-red": "The ferryman knew you by the red scarf.",
  "ferry-green": "He asks where the green scarf came from.",
  "ferry-blue": "He points at the label on the blue scarf.",
  across: "The far bank comes closer.",
  home: "You are home before dark.",
  night: "The bag stands in the hall until morning.",
};

export function linesManifest() {
  const route = (id, label, start, end = start, extra = {}) => ({
    id,
    label,
    start,
    end,
    ...extra,
  });
  const on = { result: "continue" };
  return {
    schemaVersion: 1,
    storyId: "kinetic-route-lines",
    title: "Kinetic route lines",
    width: 960,
    height: 540,
    chapters: [
      { id: "town", label: "Into town", start: "square" },
      { id: "water", label: "Over the water", start: "pier" },
    ],
    items: Object.entries(LINES_TEXT).map(([id, text], at) =>
      at === 0
        ? { id, type: "image", file: "intro-title.jpg", text }
        : { id, type: "text", text },
    ),
    branches: [
      {
        id: "scarf",
        after: "pack",
        prompt: SCARF_PROMPT,
        routes: [
          route("red", LINE_LABELS.red, "red-1", "red-2", on),
          route("green", LINE_LABELS.green, "green-1", "green-1", on),
          route("blue", LINE_LABELS.blue, "blue-1", "blue-2"),
        ],
        continuingRoute: "blue",
        continueAt: "lane",
      },
      {
        id: "road",
        after: "lane",
        prompt: ROAD_PROMPT,
        routes: [
          route("coast", LINE_LABELS.coast, "coast-1", "coast-3", on),
          route("hill", LINE_LABELS.hill, "hill-1", "hill-2"),
        ],
        continuingRoute: "hill",
        continueAt: "square",
      },
      {
        id: "breeze",
        after: "coast-2",
        prompt: SCARF_PROMPT,
        follows: "scarf",
        routes: [
          route("red", LINE_LABELS.red, "breeze-1", "breeze-2", {
            ...on,
            when: ["red"],
          }),
          route("green", LINE_LABELS.green, "breeze-3", "breeze-3", {
            when: ["green"],
          }),
        ],
        continuingRoute: "green",
        continueAt: "coast-3",
      },
      {
        id: "gate",
        after: "bell",
        prompt: SCARF_PROMPT,
        follows: "scarf",
        routes: [
          route("red", LINE_LABELS.red, "gate-red-1", "gate-red-2", {
            ...on,
            when: ["red"],
          }),
          route("other", "Otherwise", "gate-other", "gate-other", {
            when: ["green", "blue"],
          }),
        ],
        continuingRoute: "other",
        continueAt: "stalls",
      },
      {
        id: "tea",
        after: "thirst",
        prompt: "Tea or coffee?",
        routes: [
          route("tea", "Tea", "tea-1", "tea-1", on),
          route("coffee", "Coffee", "coffee-1"),
        ],
        continuingRoute: "coffee",
        continueAt: "noon",
      },
      {
        id: "bridge",
        after: "river",
        prompt: STOCK_PROMPT,
        follows: "road",
        routes: [
          route("coast", LINE_LABELS.coast, "bridge-coast", "bridge-coast", {
            ...on,
            when: ["coast"],
          }),
          route("hill", LINE_LABELS.hill, "bridge-hill", "bridge-hill", {
            when: ["hill"],
          }),
        ],
        continuingRoute: "hill",
        continueAt: "pier",
      },
      {
        id: "ferry",
        after: "pier",
        prompt: SCARF_PROMPT,
        follows: "scarf",
        routes: ["red", "green", "blue"].map((id) =>
          route(id, LINE_LABELS[id], `ferry-${id}`, `ferry-${id}`, {
            ...(id === "blue" ? {} : on),
            when: [id],
          }),
        ),
        continuingRoute: "blue",
        continueAt: "across",
      },
    ],
  };
}

/** The questions of `foldsManifest`, with their two answers, in order. */
export const FOLD_CHOICES = [
  ["What goes in the basket?", "Bread", "Pears"],
  ["Which coat do you wear?", "The long coat", "The short coat"],
  ["Who minds the shop?", "Your neighbour", "Your cousin"],
  ["Which lamp do you bring?", "The oil lamp", "The torch"],
  ["Where do you leave the key?", "Under the pot", "On the hook"],
  ["What do you write on the note?", "Back by six", "Back tomorrow"],
];

/**
 * More routes side by side than the map draws (Phase 69 item 3b): six
 * choices of two routes made one after another, then a test of each in the
 * same order, a line of their own for each route and one to go on with.
 */
export function foldsManifest() {
  const lines = { "fold-start": "A list of things to settle before you go." };
  const branches = [];
  const add = (id, after, prompt, labels, on, more = () => ({}), of = {}) => {
    labels.forEach((label, k) => {
      lines[`${id}-${k}`] = `${label}, then.`;
    });
    lines[on] = "That is settled.";
    branches.push({
      id,
      after,
      prompt,
      ...of,
      routes: labels.map((label, k) => ({
        id: `r${k}`,
        label,
        start: `${id}-${k}`,
        end: `${id}-${k}`,
        ...(k === 0 ? { result: "continue" } : {}),
        ...more(k),
      })),
      continuingRoute: "r1",
      continueAt: on,
    });
  };
  let last = "fold-start";
  for (const test of [false, true])
    FOLD_CHOICES.forEach(([prompt, ...labels], n) => {
      const id = `${test ? "test" : "choice"}${n}`;
      add(
        id,
        last,
        prompt,
        labels,
        `${id}-on`,
        (k) => (test ? { when: [`r${k}`] } : {}),
        test ? { follows: `choice${n}` } : {},
      );
      last = `${id}-on`;
    });
  return {
    ...linesManifest(),
    storyId: "kinetic-route-folds",
    title: "Kinetic route folds",
    chapters: [],
    items: Object.entries(lines).map(([id, text]) => ({
      id,
      type: "text",
      text,
    })),
    branches,
  };
}

/** The folder, a copy of the demo with this manifest, beside the demo. */
export function buildLinesFolder(name, manifest = linesManifest()) {
  const dir = join(dirname(demoDir), `demo-routelines-${name}`);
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
