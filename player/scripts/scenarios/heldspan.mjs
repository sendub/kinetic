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

// A third folder (docs/plan.md Phase 61 item 13c): an outer route and a
// route of a decision nested in it both go on into one span, so the last
// picks alone cannot say which led in. Invented text:
//
// lead decide | left | right rug trapdoor stairs passage | cellar barrels |
//   dawn
//
// `hall` off decide, a pure choice: Go left and Go right, both then
// `cellar`. `down` off rug, inside Go right, a pure choice: the trapdoor
// (then `cellar`) and the stairs, whose close reads on to the passage.
// Under Play all routes the end of `cellar` after the trapdoor offers
// `down` again for the stairs, also after a wheel notch back into the span.
export const WALK_TEXT = {
  lead: "Night falls on the old house.",
  decide: "A long hall runs left and right.",
  left: "You go left, past the kitchen.",
  right: "You go right, into the study.",
  rug: "A trapdoor lies under the rug.",
  trapdoor: "You lift the trapdoor and drop down.",
  stairs: "You take the back stairs instead.",
  passage: "A narrow passage leads down.",
  cellar: "You reach the cellar.",
  barrels: "Old barrels line the walls.",
  dawn: "Dawn comes through the cellar grate.",
};
export const WALK_HALL = "Which way along the hall?";
export const WALK_DOWN = "Which way down?";
export const WALK_LABELS = {
  left: "Go left",
  right: "Go right",
  trapdoor: "The trapdoor",
  stairs: "The stairs",
};

export function walkManifest() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, start, end, extra = {}) => ({
    id,
    label: WALK_LABELS[id],
    start,
    end,
    ...extra,
  });
  const T = WALK_TEXT;
  return {
    schemaVersion: 1,
    storyId: "kinetic-lead-walk",
    title: "Kinetic lead walk",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", T.lead),
      at("decide", "branch-decide.jpg", T.decide),
      at("left-1", "route1-start.jpg", T.left),
      at("right-1", "route2-start.jpg", T.right),
      at("rug", "branch-lead.jpg", T.rug),
      at("trapdoor-1", "route1-start.jpg", T.trapdoor),
      at("stairs-1", "text-bare.jpg", T.stairs),
      at("passage", "after-start.jpg", T.passage),
      at("cellar", "branch-lead.jpg", T.cellar),
      at("barrels", "route2-start.jpg", T.barrels),
      at("dawn", "branch-title.jpg", T.dawn),
    ],
    branches: [
      {
        id: "hall",
        after: "decide",
        prompt: WALK_HALL,
        routes: [
          route("left", "left-1", "left-1", { then: "cellar" }),
          route("right", "right-1", "passage", { then: "cellar" }),
        ],
        shared: [{ id: "cellar", start: "cellar", end: "barrels" }],
      },
      {
        id: "down",
        after: "rug",
        prompt: WALK_DOWN,
        routes: [
          route("trapdoor", "trapdoor-1", "trapdoor-1", { then: "cellar" }),
          route("stairs", "stairs-1", "stairs-1"),
        ],
      },
    ],
  };
}

// A fourth folder (docs/plan.md Phase 61 item 13d): a decision held by a
// span has a continuing route that joins past the span's end, on the first
// line of the span the holding span goes on into. Invented text:
//
// lead decide | path | boat | cave tide swim wait cave-2 | tower tower-2 |
//   morning
//
// `ways` off decide: the cliff path (then the span `shelter`) and the boat
// (then the span `light`). `shelter` (cave..cave-2, in `sharedHolding`)
// holds `tide`, and its `then` goes on into `light` (tower..tower-2),
// which returns to `ways`. `tide` off tide: Swim out, its continuing
// route, joins at tower, past the end of `shelter`; Wait on the ledge
// returns.
export const JOIN_TEXT = {
  lead: "A storm gathers over the bay.",
  decide: "A cliff path and a small boat wait.",
  path: "You climb down the cliff path.",
  boat: "You row the boat around the point.",
  cave: "You shelter in a sea cave.",
  tide: "The tide is coming in fast.",
  swim: "You swim out through the arch.",
  wait: "You wait on a ledge above the water.",
  cave2: "The cave fills with water.",
  tower: "You reach the lighthouse.",
  tower2: "The lamp turns slowly overhead.",
  morning: "Morning comes, calm and grey.",
};
export const JOIN_WAYS = "Which way to the lighthouse?";
export const JOIN_TIDE = "Swim, or wait?";
export const JOIN_LABELS = {
  path: "The cliff path",
  boat: "The boat",
  swim: "Swim out",
  wait: "Wait on the ledge",
};

export function joinManifest() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, start, end, extra = {}) => ({
    id,
    label: JOIN_LABELS[id],
    start,
    end,
    ...extra,
  });
  const T = JOIN_TEXT;
  return {
    schemaVersion: 1,
    storyId: "kinetic-far-join",
    title: "Kinetic far join",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", T.lead),
      at("decide", "branch-decide.jpg", T.decide),
      at("path-1", "route1-start.jpg", T.path),
      at("boat-1", "route2-start.jpg", T.boat),
      at("cave", "branch-lead.jpg", T.cave),
      at("tide", "branch-decide.jpg", T.tide),
      at("swim-1", "route1-start.jpg", T.swim),
      at("wait-1", "text-bare.jpg", T.wait),
      at("cave-2", "after-start.jpg", T.cave2),
      at("tower", "intro-title.jpg", T.tower),
      at("tower-2", "after-start.jpg", T.tower2),
      at("morning", "branch-title.jpg", T.morning),
    ],
    branches: [
      {
        id: "ways",
        after: "decide",
        prompt: JOIN_WAYS,
        routes: [
          route("path", "path-1", "path-1", { then: "shelter" }),
          route("boat", "boat-1", "boat-1", { then: "light" }),
        ],
        shared: [
          { id: "light", start: "tower", end: "tower-2", result: "return" },
        ],
        sharedHolding: [
          { id: "shelter", start: "cave", end: "cave-2", then: "light" },
        ],
      },
      {
        id: "swimming",
        after: "tide",
        prompt: JOIN_TIDE,
        routes: [
          route("swim", "swim-1", "swim-1"),
          route("wait", "wait-1", "wait-1", { result: "return" }),
        ],
        continuingRoute: "swim",
        continueAt: "tower",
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
