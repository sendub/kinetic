import { describe, expect, it } from "vitest";
import { createMachine } from "../machine/machine";
import type { Branch, Item, Route } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import { cutBands, layOutStrip, type MapModel, markMap } from "./mapmodel";

// The map draws an end mark only where the story ends (docs/plan.md Phase 69
// item 8d), by the rule of the end card (machine.ts `endOutcome`): a route
// that ends the story often ends on the same item as a route of a choice
// inside it, and what that inner route does there decides.

// drink | tea | sweet plain | coffee | wash
//   0   |  1  |   2     3   |   4    |  5
// `cup` off item 0: tea 1-3, an ending; coffee, going on to the washing up.
// `sugar` off item 1, inside tea: sweet ends the story, plain is what each
// test says, on the last item of tea.
const ORDER = ["drink", "tea", "sweet", "plain", "coffee", "wash"];
const items: Item[] = ORDER.map((id) => ({
  id,
  type: "image",
  file: `${id}.jpg`,
}));

const part = (start: string, more: Partial<Route> = {}): Route => ({
  id: start,
  label: start,
  start,
  end: start,
  ...more,
});

const story = (plain: Partial<Route>): Branch[] => [
  {
    id: "sugar",
    after: "tea",
    prompt: "Sugar?",
    routes: [part("sweet"), part("plain", plain)],
  },
  {
    id: "cup",
    after: "drink",
    prompt: "A drink?",
    routes: [
      part("tea", { end: "plain" }),
      part("coffee", { then: "washing" }),
    ],
    shared: [{ id: "washing", start: "wash", end: "wash", result: "ending" }],
  },
];

const mapOf = (branches: Branch[]): MapModel =>
  cutBands(layOutStrip(items, branches), 1900);

/** The routes and scenes with an end mark, by label or id. */
function marked(model: MapModel): string[] {
  return model.endOwners.flatMap((of) =>
    of?.kind === "route"
      ? [model.routes[of.key].label]
      : of?.kind === "span"
        ? [model.spans[of.key].id]
        : [],
  );
}

/** Whether the end card shows on `plain`, come to by tea. */
function cardOnPlain(branches: Branch[]): boolean {
  const m = createMachine({
    items,
    branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    autoAdvance: false,
  });
  for (const pick of [0, 1]) {
    while (m.getState().choice === undefined) m.advance();
    m.choose(pick);
  }
  expect(ORDER[m.getState().cursor]).toBe("plain");
  return m.getState().endCard !== undefined;
}

describe("the map's end marks where routes end on one item", () => {
  it.each<[string, Partial<Route>, string]>([
    ["goes on by `then`", { then: "washing" }, "shared"],
    ["goes back to its own choice", { result: "return" }, "returns"],
    [
      "goes back to the choice around it",
      { result: "return", returnTo: "cup" },
      "returns",
    ],
  ])(
    "has none for the outer route where the inner one %s",
    (_, plain, outcome) => {
      const model = mapOf(story(plain));
      expect(cardOnPlain(story(plain))).toBe(false);
      expect(marked(model).sort()).toEqual(["sweet", "washing"]);
      expect(model.routes.find(({ label }) => label === "tea")?.outcome).toBe(
        outcome,
      );
    },
  );

  it("has one for each where both end the story there", () => {
    expect(cardOnPlain(story({}))).toBe(true);
    expect(marked(mapOf(story({}))).sort()).toEqual([
      "plain",
      "sweet",
      "tea",
      "washing",
    ]);
  });

  it("puts the reader on the line there, not on a mark", () => {
    const at = (plain: Partial<Route>) => {
      const model = mapOf(story(plain));
      const { here } = markMap(model, {
        visited: [0, 1, 3],
        playedRoutes: [{ decision: 1, routes: [0] }],
        lastPicks: [{ decision: 1, route: 0 }],
        cursor: 3,
      });
      return model.ends.some(({ x, y }) => x === here.x && y === here.y);
    };
    expect(at({ then: "washing" })).toBe(false);
    expect(at({})).toBe(true);
  });
});
