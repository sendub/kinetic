import { describe, expect, it } from "vitest";
import { createMachine } from "./machine";
import { generate, newCoverage, seeded } from "./reachgen.testkit";
import type {
  Branch,
  Item,
  MachineContext,
  MachineSettings,
  Route,
} from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A choice in a scene several routes go on into, come to again once each of
// its routes has played this pass (docs/plan.md Phase 69 item 8d). With Play
// all routes off it is asked; with it on it is passed, and where that ends
// the story, what follows it in the array, a route of its own, is not read.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

const image = (id: string): Item => ({
  id,
  type: "image",
  file: `${id}.jpg`,
});

/** A route or scene of the items `start` to `end`, by default one item. */
const part = (start: string, more: Partial<Route> = {}): Route => ({
  id: `${start}-way`,
  label: start,
  start,
  end: start,
  ...more,
});

interface Story {
  readonly items: readonly string[];
  readonly branches: readonly Branch[];
}

// door | walk | ride | square | bread | fish
// `out` off the door: walk and ride both go on into the market, square to
// fish. `buy` off the square, inside the market: bread and fish are endings.
const MARKET: Story = {
  items: ["door", "walk", "ride", "square", "bread", "fish"],
  branches: [
    {
      id: "out",
      after: "door",
      prompt: "How do you go?",
      routes: [
        part("walk", { then: "market" }),
        part("ride", { then: "market" }),
      ],
      sharedHolding: [{ id: "market", start: "square", end: "fish" }],
    },
    {
      id: "buy",
      after: "square",
      prompt: "What do you buy?",
      routes: [part("bread"), part("fish")],
    },
  ],
};

/** The market with a route home after it, so that the story goes on. */
const HOME: Story = {
  items: [...MARKET.items, "home"],
  branches: MARKET.branches,
};

/** `buy` in a scene that the market's own choice goes on into. */
const NESTED: Story = {
  items: [
    "door",
    "walk",
    "ride",
    "gate",
    "left",
    "right",
    "square",
    "bread",
  ].concat(["fish"]),
  branches: [
    {
      id: "out",
      after: "door",
      prompt: "How do you go?",
      routes: [part("walk", { then: "town" }), part("ride", { then: "town" })],
      sharedHolding: [{ id: "town", start: "gate", end: "fish" }],
    },
    {
      id: "turn",
      after: "gate",
      prompt: "Which way in?",
      routes: [
        part("left", { then: "market" }),
        part("right", { then: "market" }),
      ],
      sharedHolding: [{ id: "market", start: "square", end: "fish" }],
    },
    MARKET.branches[1],
  ],
};

function machine(
  { items, branches }: Story,
  settings = OFF,
  resumeContext?: MachineContext,
) {
  return createMachine({
    items: items.map(image),
    branches,
    settings,
    autoAdvance: false, // manual: one press is one step
    ...(resumeContext === undefined ? {} : { resumeContext }),
  });
}

type Machine = ReturnType<typeof machine>;

/** The same place in a new machine, from what a save holds. */
function reload(m: Machine, story: Story, settings = OFF): Machine {
  const saved = JSON.parse(JSON.stringify(m.exportContext()));
  m.destroy();
  return machine(story, settings, saved);
}

/** What is on screen: the item, `!` with an end card, or the choice. */
function shown(m: Machine, { items }: Story): string {
  const { choice, cursor, endCard } = m.getState();
  if (choice !== undefined) return `${choice.decisionId}?`;
  return items[cursor] + (endCard === undefined ? "" : "!");
}

/**
 * Reads on from what is on screen, taking `picks` by label, until a choice
 * has none left or Space changes nothing.
 */
function read(m: Machine, story: Story, picks: readonly string[] = []) {
  const left = [...picks];
  const seen: string[] = [shown(m, story)];
  for (let step = 0; step < 40; step += 1) {
    const { choice } = m.getState();
    if (choice === undefined) m.advance();
    else if (choice.autoPick !== undefined) m.choose(choice.autoPick.routeIdx);
    else {
      const pick = left.shift();
      if (pick === undefined) return seen;
      m.choose(choice.routes.findIndex(({ label }) => label === pick));
    }
    const now = shown(m, story);
    if (now === seen[seen.length - 1]) return seen;
    seen.push(now);
  }
  throw new Error(`goes on for ever: ${seen.join(" ")}`);
}

/** The picks that read the market's first way in, both buys, then the other. */
const FIRST = ["walk", "bread", "fish", "ride"];

describe("a choice come to again with every route played, Play all off", () => {
  it("is asked where a second route goes on into its scene", () => {
    expect(read(machine(MARKET), MARKET, FIRST)).toEqual(
      "door out? walk square buy? bread! buy? fish! out? ride square buy?".split(
        " ",
      ),
    );
  });

  it("is asked after a reload on the item before it", () => {
    let m = machine(MARKET);
    read(m, MARKET, FIRST.slice(0, 3));
    m.choose(1);
    m.advance();
    expect(shown(m, MARKET)).toBe("square");
    m = reload(m, MARKET);
    m.advance();
    expect(shown(m, MARKET)).toBe("buy?");
    expect(m.getState().choice?.autoPick).toBeUndefined();
  });

  it("goes on past the routes once one is read, its record kept", () => {
    const m = machine(HOME);
    read(m, HOME, FIRST);
    m.choose(0);
    expect(read(m, HOME)).toEqual(["bread!", "home!"]);
  });

  it("is asked in a scene of a scene", () => {
    const m = machine(NESTED);
    expect(read(m, NESTED, ["walk", "left", "bread", "fish"])).toEqual(
      "door out? walk gate turn? left square buy? bread! buy? fish! turn?".split(
        " ",
      ),
    );
    m.choose(1);
    expect(read(m, NESTED)).toEqual(["right", "square", "buy?"]);
  });

  it.each([
    ["a chapter jump", (m: Machine) => m.enterAt(3)],
    ["the map's jump to its scene", (m: Machine) => m.enterSpan(0, 0)],
    [
      "the wheel back into the way there and Space on",
      (m: Machine) => {
        m.advance();
        m.wheelBack();
        m.advance();
      },
    ],
  ])("is asked after %s", (_, move) => {
    const m = machine(HOME);
    read(m, HOME, FIRST.slice(0, 3));
    m.choose(1);
    expect(shown(m, HOME)).toBe("ride");
    move(m);
    expect(shown(m, HOME)).toBe("square");
    m.advance();
    m.advance();
    expect(shown(m, HOME)).toBe("buy?");
  });

  it("is asked at every arrival in generated stories, a pass after another in one saved state", () => {
    const passed: number[] = [];
    let arrivals = 0;
    for (let seed = 1; seed <= 400; seed += 1) {
      const covered = newCoverage();
      const { items, branches = [] } = generate(seeded(seed), covered);
      // A join inside a route no one entered is a fault of its own.
      if (covered.farJoins > 0) continue;
      const story: Story = { items: items.map(({ id }) => id), branches };
      const rand = seeded(seed + 9000);
      const upTo = (n: number) => Math.floor(rand() * n);
      let m = machine(story);
      let missed = false;
      for (let step = 0; step < 300; step += 1) {
        const { choice, cursor } = m.getState();
        if (choice !== undefined) {
          m.choose(upTo(choice.routes.length));
          continue;
        }
        if (rand() < 0.05) m = reload(m, story);
        const at = branches.find(({ after }) => after === story.items[cursor]);
        const { number } = m.arrival();
        m.advance();
        const now = m.getState();
        if (at !== undefined) {
          arrivals += 1;
          if (now.choice?.decisionId !== at.id) missed = true;
        } else if (now.choice === undefined && m.arrival().number === number)
          m.enterAt(0); // over: the next pass
      }
      m.destroy();
      if (missed) passed.push(seed);
    }
    expect(arrivals).toBeGreaterThan(4000);
    expect(passed).toEqual([]);
  });
});

describe("a choice come to again with every route played, Play all on", () => {
  it("ends the story there at the next press with one end card, never in a route by default", () => {
    const m = machine(MARKET, ALL);
    expect(read(m, MARKET)).toEqual(
      "door out? walk square buy? bread buy? fish out? ride square square!".split(
        " ",
      ),
    );
    const { number } = m.arrival();
    m.advance();
    m.advance();
    expect(shown(m, MARKET)).toBe("square!");
    expect(m.arrival().number).toBe(number);
  });

  it("goes on past the routes where the story does", () => {
    expect(read(machine(HOME, ALL), HOME)).toEqual(
      "door out? walk square buy? bread buy? fish out? ride square home!".split(
        " ",
      ),
    );
  });

  it("ends the story there after a reload too", () => {
    let m = machine(MARKET, ALL);
    read(m, MARKET);
    m = reload(m, MARKET, ALL);
    m.advance();
    m.advance();
    expect(shown(m, MARKET)).toBe("square!");
  });

  it("is asked there once the setting is turned off", () => {
    const m = machine(MARKET, ALL);
    read(m, MARKET);
    m.setSettings(OFF);
    m.advance();
    expect(shown(m, MARKET)).toBe("buy?");
    expect(m.getState().choice?.autoPick).toBeUndefined();
  });
});
