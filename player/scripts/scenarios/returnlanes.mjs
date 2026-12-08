// A small folder for the branch map's ways back over the top (docs/plan.md
// Phase 63 item 12e), built at run time from the demo's pictures for the
// `branchmap` scenario file: two lane levels, a nested choice's way back
// riding under its enclosing choice's. The demo cannot show that (a green
// door that comes back is not in the format: docs/content-format.md, rule
// 35). Invented text:
//
// lead decide | north view | again | walk north-2 | south | east | home
//   night
//
// `ways` off decide: North (holding `look`; "continue", joining at home),
// South (a `return`: the choice again) and East (the continuing route,
// joining at home). `look` off view: Look again (a `return`: its own
// choice again) and Walk on (its continuing route, joining at north-2).

import { cpSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { demoDir } from "./harness.mjs";

export const LANES_TEXT = {
  lead: "Morning at the crossroads.",
  decide: "Three roads lead out of town.",
  north: "The north road climbs into the hills.",
  look: "A view opens over the valley.",
  again: "You look again, slower this time.",
  walk: "You walk on along the ridge.",
  north2: "The road levels out past the ridge.",
  south: "The south road ends at a flooded ford.",
  east: "The east road runs on through the fields.",
  home: "Evening brings you home.",
  night: "Night settles over the town.",
};
export const LANES_WAYS = "Which road?";
export const LANES_LOOK = "Stay and look?";
export const LANES_LABELS = {
  north: "The north road",
  south: "The south road",
  east: "The east road",
  again: "Look again",
  walk: "Walk on",
};

export function lanesManifest() {
  const at = (id, file, text) => ({ id, type: "image", file, text });
  const route = (id, start, end, extra = {}) => ({
    id,
    label: LANES_LABELS[id],
    start,
    end,
    ...extra,
  });
  const T = LANES_TEXT;
  return {
    schemaVersion: 1,
    storyId: "kinetic-return-lanes",
    title: "Kinetic return lanes",
    width: 960,
    height: 540,
    items: [
      at("lead", "intro-title.jpg", T.lead),
      at("decide", "branch-decide.jpg", T.decide),
      at("north-1", "route1-start.jpg", T.north),
      at("view", "branch-lead.jpg", T.look),
      at("again", "look-fade.jpg", T.again),
      at("walk-1", "text-bare.jpg", T.walk),
      at("north-2", "after-start.jpg", T.north2),
      at("south-1", "route2-start.jpg", T.south),
      at("east-1", "route3-start.jpg", T.east),
      at("home", "after-start.jpg", T.home),
      at("night", "branch-title.jpg", T.night),
    ],
    branches: [
      {
        id: "ways",
        after: "decide",
        prompt: LANES_WAYS,
        routes: [
          route("north", "north-1", "north-2", { result: "continue" }),
          route("south", "south-1", "south-1", { result: "return" }),
          route("east", "east-1", "east-1"),
        ],
        continuingRoute: "east",
        continueAt: "home",
      },
      {
        id: "look",
        after: "view",
        prompt: LANES_LOOK,
        routes: [
          route("again", "again", "again", { result: "return" }),
          route("walk", "walk-1", "walk-1"),
        ],
        continuingRoute: "walk",
        continueAt: "north-2",
      },
    ],
  };
}

/** The folder, a copy of the demo with this manifest, beside the demo. */
export function buildLanesFolder(name, manifest = lanesManifest()) {
  const dir = join(dirname(demoDir), `demo-lanes-${name}`);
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
