// A small folder for shared spans that hold decisions (docs/content-format.md,
// "Branches"; docs/plan.md Phase 61 item 12), built at run time from the
// demo's pictures, for the `shared`, `playall` and `branchmap` scenario
// files (each runs its own part on its own copy). Invented text:
//
// lead decide | ridge | ford | road | camp tend sleep camp-2 | dawn | home night
//
// `ways` off decide: the ridge and the ford go on to the shared span
// `camp` (in `sharedHolding`, as it holds a decision), the road is the
// continuing route (joining at home). `camp`
// (camp..camp-2) holds the decision `fire`: Tend the fire (an ending: the
// choice again) and Sleep (its continuing route, joining at camp-2).
// `camp`'s own `then` goes on into the span `dawn`, whose "continue" joins
// at home.

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { demoDir } from "./harness.mjs";

export const HELD_TEXT = {
  lead: "Evening comes to the valley.",
  decide: "Two paths and a road lead on.",
  ridge: "The ridge path is narrow and windy.",
  ford: "The ford is cold and shallow.",
  road: "The road runs on towards the village.",
  camp: "You make camp by the river.",
  tend: "You tend the fire until it roars.",
  sleep: "You lie down by the embers and sleep.",
  camp2: "The fire burns low.",
  dawn: "Dawn breaks over the hills.",
  home: "The village comes into view.",
  night: "Night falls over the village.",
};
export const HELD_WAYS = "Which way on?";
export const HELD_FIRE = "What now, by the fire?";
export const HELD_LABELS = {
  ridge: "The ridge path",
  ford: "The ford",
  road: "The road",
  tend: "Tend the fire",
  sleep: "Sleep",
};

export function heldManifest() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, start, end, extra = {}) => ({
    id,
    label: HELD_LABELS[id],
    start,
    end,
    ...extra,
  });
  const T = HELD_TEXT;
  return {
    schemaVersion: 1,
    storyId: "kinetic-held-span",
    title: "Kinetic held span",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", T.lead),
      at("decide", "branch-decide.jpg", T.decide),
      at("ridge-1", "route1-start.jpg", T.ridge),
      at("ford-1", "route2-start.jpg", T.ford),
      at("road-1", "text-bare.jpg", T.road),
      at("camp", "branch-lead.jpg", T.camp),
      at("tend-1", "route1-start.jpg", T.tend),
      at("sleep-1", "route2-start.jpg", T.sleep),
      at("camp-2", "after-start.jpg", T.camp2),
      at("dawn", "intro-title.jpg", T.dawn),
      at("home", "after-start.jpg", T.home),
      at("night", "branch-title.jpg", T.night),
    ],
    branches: [
      {
        id: "ways",
        after: "decide",
        prompt: HELD_WAYS,
        routes: [
          route("ridge", "ridge-1", "ridge-1", { then: "camp" }),
          route("ford", "ford-1", "ford-1", { then: "camp" }),
          route("road", "road-1", "road-1"),
        ],
        continuingRoute: "road",
        continueAt: "home",
        shared: [
          { id: "dawn", start: "dawn", end: "dawn", result: "continue" },
        ],
        // `camp` holds `fire`, so it goes in `sharedHolding` (since 1.16.0).
        sharedHolding: [
          { id: "camp", start: "camp", end: "camp-2", then: "dawn" },
        ],
      },
      {
        id: "fire",
        after: "camp",
        prompt: HELD_FIRE,
        routes: [
          route("tend", "tend-1", "tend-1"),
          route("sleep", "sleep-1", "sleep-1"),
        ],
        continuingRoute: "sleep",
        continueAt: "camp-2",
      },
    ],
  };
}

// A second folder (docs/plan.md Phase 61 item 13b): a route of a nested
// decision goes on into a span of the decision enclosing it, and that span
// holds a decision whose routes both go on into another span of the
// enclosing decision. Invented text:
//
// lead decide | climb cairn down rest climb-2 | wade | camp tend sleep |
//   dawn | night
//
// `paths` off decide, a pure choice: Climb the ridge (holding `cairn`) and
// Wade the ford. `cairn` off cairn, a pure choice: Go down to the river
// (then `camp`, a span of `paths`) and Rest at the cairn, whose close
// reads on to climb-2. `camp` (in `sharedHolding`) holds `fire`, a pure
// choice: Tend the fire and Sleep, both then `dawn`, a span of `paths`.
// Under Play all routes the end of `dawn` after Sleep goes back out through
// Go down, the route that led into `camp`, so `cairn` comes back for Rest.
export const LEAD_TEXT = {
  lead: "Evening comes to the valley.",
  decide: "A ridge path and a ford lead on.",
  climb: "You climb the ridge path.",
  cairn: "The path forks at a cairn.",
  down: "You go down to the river.",
  rest: "You rest at the cairn for a while.",
  climb2: "The ridge path ends at a lookout.",
  wade: "You wade across the ford.",
  camp: "You make camp by the river.",
  tend: "You tend the fire until it roars.",
  sleep: "You lie down by the embers and sleep.",
  dawn: "Dawn breaks over the hills.",
  night: "Night falls over the valley.",
};
export const LEAD_PATHS = "Which way on?";
export const LEAD_CAIRN = "Down to the river, or rest?";
export const LEAD_FIRE = "What now, by the fire?";
export const LEAD_LABELS = {
  climb: "Climb the ridge",
  wade: "Wade the ford",
  down: "Go down to the river",
  rest: "Rest at the cairn",
  tend: "Tend the fire",
  sleep: "Sleep",
};

export function leadManifest() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, start, end, extra = {}) => ({
    id,
    label: LEAD_LABELS[id],
    start,
    end,
    ...extra,
  });
  const T = LEAD_TEXT;
  return {
    schemaVersion: 1,
    storyId: "kinetic-lead-return",
    title: "Kinetic lead return",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", T.lead),
      at("decide", "branch-decide.jpg", T.decide),
      at("climb-1", "route1-start.jpg", T.climb),
      at("cairn", "branch-lead.jpg", T.cairn),
      at("down-1", "route2-start.jpg", T.down),
      at("rest-1", "text-bare.jpg", T.rest),
      at("climb-2", "after-start.jpg", T.climb2),
      at("wade-1", "route2-start.jpg", T.wade),
      at("camp", "branch-lead.jpg", T.camp),
      at("tend-1", "route1-start.jpg", T.tend),
      at("sleep-1", "route2-start.jpg", T.sleep),
      at("dawn", "intro-title.jpg", T.dawn),
      at("night", "branch-title.jpg", T.night),
    ],
    branches: [
      {
        id: "paths",
        after: "decide",
        prompt: LEAD_PATHS,
        routes: [
          route("climb", "climb-1", "climb-2"),
          route("wade", "wade-1", "wade-1"),
        ],
        shared: [{ id: "dawn", start: "dawn", end: "dawn" }],
        sharedHolding: [{ id: "camp", start: "camp", end: "sleep-1" }],
      },
      {
        id: "cairn",
        after: "cairn",
        prompt: LEAD_CAIRN,
        routes: [
          route("down", "down-1", "down-1", { then: "camp" }),
          route("rest", "rest-1", "rest-1"),
        ],
      },
      {
        id: "fire",
        after: "camp",
        prompt: LEAD_FIRE,
        routes: [
          route("tend", "tend-1", "tend-1", { then: "dawn" }),
          route("sleep", "sleep-1", "sleep-1", { then: "dawn" }),
        ],
      },
    ],
  };
}

/**
 * A fresh copy of the demo folder named `name`, with `manifest` (by default
 * heldManifest()).
 */
export function buildHeldFolder(name, manifest = heldManifest()) {
  const dir = join(dirname(demoDir), `demo-held-${name}`);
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
