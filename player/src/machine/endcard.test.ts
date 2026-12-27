import { describe, expect, it } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// The end card shows only where the story ends (docs/content-format.md,
// "Branches", "End card"; docs/plan.md Phase 69 item 8c). A route that
// ends the story often ends on the same item as a route of a decision
// inside it, and that inner route may go on: by `then`, by going back to
// its own choice (`result` "return") or to an outer one (`returnTo`).
// What the inner route does there decides, whatever the outer one's
// `result` says.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// drink | tea | sweet plain | coffee | wash
//   0   |  1  |   2     3   |   4    |  5
// `cup` off item 0: tea 1-3, an ending; coffee, going on to the washing
// up. `sugar` off item 1, inside tea: sweet ends the story, plain is what
// each test says, on the last item of tea.
const ORDER = ["drink", "tea", "sweet", "plain", "coffee", "wash"];

type Route = Branch["routes"][number];

function story(plain: Partial<Route>, coffee: Partial<Route> = {}) {
  const branches: Branch[] = [
    {
      id: "sugar",
      after: "tea",
      prompt: "Sugar?",
      routes: [
        { id: "sweet", label: "Sweet", start: "sweet", end: "sweet" },
        { id: "plain", label: "Plain", start: "plain", end: "plain", ...plain },
      ],
    },
    {
      id: "cup",
      after: "drink",
      prompt: "A drink?",
      routes: [
        { id: "tea", label: "Tea", start: "tea", end: "plain" },
        {
          id: "coffee",
          label: "Coffee",
          start: "coffee",
          end: "coffee",
          then: "washing",
          ...coffee,
        },
      ],
      shared: [{ id: "washing", start: "wash", end: "wash", result: "ending" }],
    },
  ];
  return { items: ORDER.map(image), branches };
}

function machine(
  { items, branches }: { items: Item[]; branches: Branch[] },
  settings = OFF,
) {
  return createMachine({
    items,
    branches,
    settings,
    autoAdvance: false, // manual: one press is one step
  });
}

function to(m: ReturnType<typeof machine>, item: string, picks: number[]) {
  for (let step = 0; step < 12; step += 1) {
    const state = m.getState();
    if (state.choice !== undefined) {
      const pick = picks.shift();
      if (pick === undefined) throw new Error("a choice more than the picks");
      m.choose(pick);
    } else if (state.cursor === ORDER.indexOf(item)) return m.getState();
    else m.advance();
  }
  throw new Error(`${item} not reached`);
}

describe("the end card where routes end on one item", () => {
  it("does not show on a nested route going on by `then` though the route around it ends the story", () => {
    const m = machine(story({ then: "washing" }));
    expect(to(m, "plain", [0, 1]).endCard).toBeUndefined();
    m.advance();
    expect(m.getState().cursor).toBe(5);
    expect(m.getState().endCard).toBeDefined();
  });

  it("does not show on a nested route going back to its own choice", () => {
    const m = machine(story({ result: "return" }));
    expect(to(m, "plain", [0, 1]).endCard).toBeUndefined();
    m.advance();
    expect(m.getState().choice?.decisionId).toBe("sugar");
  });

  it("does not show on a nested route going back to the choice around it", () => {
    const m = machine(story({ result: "return", returnTo: "cup" }));
    expect(to(m, "plain", [0, 1]).endCard).toBeUndefined();
    m.advance();
    expect(m.getState().choice?.decisionId).toBe("cup");
  });

  it("shows on a nested route that ends the story, and on one that ends the route around it", () => {
    const m = machine(story({ result: "ending" }));
    expect(to(m, "sweet", [0, 0]).endCard).toBeDefined();
    expect(
      to(machine(story({ result: "ending" })), "plain", [0, 1]).endCard,
    ).toBeDefined();
    // `sugar` meets past the end of tea: plain ends tea, by tea's result.
    const met = story({ result: "continue" });
    met.branches[0] = {
      ...met.branches[0],
      continuingRoute: "plain",
      continueAt: "coffee",
    };
    met.branches[1] = {
      ...met.branches[1],
      continuingRoute: "coffee",
      continueAt: "wash",
      routes: [
        met.branches[1].routes[0],
        {
          id: "coffee",
          label: "Coffee",
          start: "coffee",
          end: "coffee",
          result: "continue",
        },
      ],
      shared: undefined,
    };
    expect(to(machine(met), "plain", [0, 1]).endCard).toBeDefined();
  });

  it("does not show on the last item of the story when a route going back ends there", () => {
    const items = ["drink", "sweet", "plain"].map(image);
    const m = machine({
      items,
      branches: [
        {
          id: "cup",
          after: "drink",
          prompt: "A drink?",
          routes: [
            { id: "sweet", label: "Sweet", start: "sweet", end: "sweet" },
            {
              id: "plain",
              label: "Plain",
              start: "plain",
              end: "plain",
              result: "return",
            },
          ],
        },
      ],
    });
    m.advance();
    m.choose(1);
    expect(m.getState().cursor).toBe(2);
    expect(m.getState().endCard).toBeUndefined();
    m.advance();
    m.choose(0);
    expect(m.getState().endCard).toBeDefined();
  });

  it("shows once under Play all routes, where every route has played", () => {
    const m = machine(story({ then: "washing" }), ALL);
    const carded: number[] = [];
    for (let step = 0; step < 30; step += 1) {
      const state = m.getState();
      if (state.choice !== undefined) {
        m.choose(state.choice.autoPick?.routeIdx ?? 0);
        continue;
      }
      if (state.endCard !== undefined) {
        carded.push(state.cursor);
        break;
      }
      m.advance();
    }
    expect(carded).toHaveLength(1);
    expect(m.getState().endCard?.unseenRoutes).toBe(0);
  });
});
