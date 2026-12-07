import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// The lead into a span after a wheel walk or a jump (docs/content-format.md,
// "Branches"; docs/plan.md Phase 61 item 13c). Several routes lead into one
// shared span: routes of its own decision, and a route of a decision nested
// in one of them. The last picks alone cannot always say which of them led
// in: an outer route and a route of a decision nested in it are both the
// last pick at their decisions. The place a wheel walk or a jump lands
// decides instead: a route walked or jumped into is the lead; a jump or a
// walk into the span itself keeps the route that led in before it.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// intro d | a-1 | b-1 e f-1 g-1 b-2 | s-1 s-2 | end
//  0    1 | 2   | 3   4 5   6   7   | 8   9   | 10
// `d` off d, a pure choice: Go left (a-1, then `cellar`) and Go right
// (b-1..b-2, then `cellar`); the span `cellar` (s-1..s-2) returns to `d`.
// `e` off e inside Go right, a pure choice: the trapdoor (f-1, then
// `cellar`, the enclosing decision's span) and the stairs (g-1), whose
// close falls through to b-2. So `cellar` has three leads, Go left, Go
// right and the trapdoor; Go right and the trapdoor can both be the last
// pick at their decisions.
const ITEMS = [
  "intro",
  "d",
  "a-1",
  "b-1",
  "e",
  "f-1",
  "g-1",
  "b-2",
  "s-1",
  "s-2",
  "end",
];
const D = 0;
const E = 1;
const LEFT = 0;
const RIGHT = 1;
const TRAPDOOR = 0;
const STAIRS = 1;
const F1 = 5;
const G1 = 6;
const S1 = 8;
const S2 = 9;
const END = 10;

const BRANCHES: readonly Branch[] = [
  {
    id: "d",
    after: "d",
    prompt: "Which way?",
    routes: [
      {
        id: "left",
        label: "Go left",
        start: "a-1",
        end: "a-1",
        then: "cellar",
      },
      {
        id: "right",
        label: "Go right",
        start: "b-1",
        end: "b-2",
        then: "cellar",
      },
    ],
    shared: [{ id: "cellar", start: "s-1", end: "s-2" }],
  },
  {
    id: "e",
    after: "e",
    prompt: "Which way down?",
    routes: [
      {
        id: "trapdoor",
        label: "The trapdoor",
        start: "f-1",
        end: "f-1",
        then: "cellar",
      },
      { id: "stairs", label: "The stairs", start: "g-1", end: "g-1" },
    ],
  },
];

function machine(
  opts: { settings?: MachineSettings; resumeContext?: MachineContext } = {},
) {
  return createMachine({
    items: ITEMS.map(image),
    branches: BRANCHES,
    settings: opts.settings ?? OFF,
    resumeContext: opts.resumeContext,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

function stack(m: M) {
  return m.exportContext().stack;
}

function completedAt(m: M, index: number): readonly number[] {
  return (
    m.exportContext().completedRoutes?.find((set) => set.decision === index)
      ?.routes ?? []
  );
}

function unseen(m: M): string[] {
  const seen = new Set(m.visitedList());
  return ITEMS.filter((_, i) => !seen.has(i));
}

/** Read from the opening, picking Go right, then the trapdoor, into `cellar`. */
function throughTrapdoor(m: M): void {
  m.advance(); // d
  m.advance(); // fires d
  m.choose(RIGHT);
  m.advance(); // e
  m.advance(); // fires e
  m.choose(TRAPDOOR);
  m.advance(); // into `cellar`
  expect(m.getState().cursor).toBe(S1);
}

/** Space through play-all, recording each offer, until nothing moves. */
function playAll(m: M, stopAt?: (offer: string) => boolean): string[] {
  const offers: string[] = [];
  for (let n = 0; n < 300; n += 1) {
    const state = m.getState();
    if (state.skipping) {
      vi.advanceTimersByTime(DEFAULT_SETTINGS.skipDwellMs);
      continue;
    }
    const auto = state.choice?.autoPick;
    if (state.choice !== undefined && auto !== undefined) {
      const back =
        auto.backFromLabel === undefined ? "" : `<${auto.backFromLabel}`;
      const offer = `${state.choice.decisionId}:${state.choice.routes[auto.routeIdx].label}${back}`;
      if (offers[offers.length - 1] !== offer) offers.push(offer);
      if (stopAt?.(offer)) return offers;
    }
    m.advance();
    const after = m.getState();
    if (
      after.cursor === state.cursor &&
      after.choice === undefined &&
      state.choice === undefined &&
      !after.skipping
    )
      break;
  }
  return offers;
}

/** Play all from the opening until the trapdoor has led into `cellar`. */
function playAllToTrapdoor(m: M): void {
  expect(playAll(m, (offer) => offer === "e:The trapdoor")).toEqual([
    "d:Go left",
    "d:Go right<Go left",
    "e:The trapdoor",
  ]);
  m.advance(); // takes the auto-pick: f-1
  m.advance(); // into `cellar`, read already this pass: a skip burst
  expect(m.getState().cursor).toBe(S1);
  if (m.getState().skipping) m.toggleSkip(); // read on by hand
  expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
}

describe("the reading the guards start from", () => {
  it("Play all routes reads every item, the trapdoor's span end offering `e` again", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    expect(playAll(m)).toEqual([
      "d:Go left",
      "d:Go right<Go left",
      "e:The trapdoor",
      "e:The stairs<The trapdoor",
    ]);
    expect(unseen(m)).toEqual([]);
    expect(m.getState().cursor).toBe(END);
    m.destroy();
  });
});

describe("a wheel walk inside the span keeps the route that led in", () => {
  it("Play all routes off: the span's end completes the trapdoor, not Go right", () => {
    const m = machine();
    throughTrapdoor(m);
    m.advance(); // s-2
    m.wheelBack(); // s-1
    m.wheelForward(); // s-2
    expect(m.getState().cursor).toBe(S2);
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    m.advance(); // `cellar` returns to `d`
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(completedAt(m, E)).toEqual([TRAPDOOR]);
    expect(completedAt(m, D)).toEqual([]);
    m.destroy();
  });

  it("Play all routes on: the span's end offers `e` again, so the stairs are read", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    playAllToTrapdoor(m);
    m.advance(); // s-2
    m.wheelBack(); // s-1
    m.wheelForward(); // s-2
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    expect(playAll(m)).toEqual(["e:The stairs<The trapdoor"]);
    expect(unseen(m)).toEqual([]);
    expect(m.getState().cursor).toBe(END);
    m.destroy();
  });

  it("Play all routes on: the walk back from `e` offered again over the span's end keeps the trapdoor", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    playAllToTrapdoor(m);
    m.advance(); // s-2
    m.advance(); // `cellar` ends: `e` offered again, over s-2
    expect(m.getState().choice?.decisionId).toBe("e");
    m.wheelBack(); // s-2, inside `cellar`
    expect(m.getState().cursor).toBe(S2);
    expect(m.getState().choice).toBeUndefined();
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    expect(playAll(m)).toEqual(["e:The stairs<The trapdoor"]);
    expect(unseen(m)).toEqual([]);
    m.destroy();
  });

  it("Play all routes on: after a reload on `e` offered again, the walk back into the span keeps the trapdoor", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    playAllToTrapdoor(m);
    m.advance(); // s-2
    m.advance(); // `e` offered again, over s-2
    const saved = m.exportContext();
    m.destroy();
    expect(saved.choice).toBe(E);
    const again = machine({ settings: ALL, resumeContext: saved });
    expect(again.getState().choice?.decisionId).toBe("e");
    again.wheelBack(); // s-2
    expect(again.getState().cursor).toBe(S2);
    expect(stack(again)).toEqual([{ decision: E, route: TRAPDOOR }]);
    expect(playAll(again)).toEqual(["e:The stairs<The trapdoor"]);
    expect(unseen(again)).toEqual([]);
    again.destroy();
  });

  it("the walk back from the span's first item goes to the trapdoor, the way in", () => {
    const m = machine();
    throughTrapdoor(m);
    m.wheelBack();
    expect(m.getState().cursor).toBe(F1);
    expect(stack(m)).toEqual([
      { decision: D, route: RIGHT },
      { decision: E, route: TRAPDOOR },
    ]);
    m.wheelForward();
    expect(m.getState().cursor).toBe(S1);
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    m.destroy();
  });
});

describe("a jump decides the lead by where it lands", () => {
  it("the map's jump into the span keeps the route that led in", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    playAllToTrapdoor(m);
    m.advance(); // s-2
    m.enterSpan(D, 0); // the map: `cellar`'s start
    expect(m.getState().cursor).toBe(S1);
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    expect(playAll(m)).toEqual(["e:The stairs<The trapdoor"]);
    expect(unseen(m)).toEqual([]);
    m.destroy();
  });

  it("a jump into the span from inside a route leading in takes that route", () => {
    const m = machine();
    m.advance(); // d
    m.advance(); // fires d
    m.choose(RIGHT);
    m.advance(); // e
    m.advance(); // fires e
    m.choose(TRAPDOOR);
    expect(m.getState().cursor).toBe(F1);
    m.enterSpan(D, 0); // the map, before the trapdoor's end was read
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    m.advance(); // s-2
    m.advance(); // `cellar` returns to `d`
    expect(completedAt(m, E)).toEqual([TRAPDOOR]);
    expect(completedAt(m, D)).toEqual([]);
    m.destroy();
  });

  it("a jump into the span from the stairs, inside the outer route, takes the outer route", () => {
    const m = machine();
    throughTrapdoor(m);
    m.advance(); // s-2
    m.advance(); // `cellar` returns to `d`
    m.choose(RIGHT);
    m.advance(); // e
    m.advance(); // fires e
    m.choose(STAIRS);
    expect(m.getState().cursor).toBe(G1);
    m.enterSpan(D, 0);
    expect(stack(m)).toEqual([{ decision: D, route: RIGHT }]);
    m.destroy();
  });

  it("a walk back into the outer route, then the map's jump into the span, takes the outer route", () => {
    const m = machine();
    throughTrapdoor(m);
    for (let n = 0; n < 20 && m.getState().cursor !== 4; n += 1) m.wheelBack();
    expect(m.getState().cursor).toBe(4); // e, inside Go right
    expect(stack(m)).toEqual([{ decision: D, route: RIGHT }]);
    m.enterSpan(D, 0);
    expect(stack(m)).toEqual([{ decision: D, route: RIGHT }]);
    m.destroy();
  });

  it("a URL start inside the trapdoor, then the map's jump into the span, takes the trapdoor", () => {
    const m = createMachine({
      items: ITEMS.map(image),
      branches: BRANCHES,
      settings: OFF,
      resumeContext: {
        visited: [0, 1, 2, 3, 4],
        lastShown: 4,
        stack: [],
        playedRoutes: [],
      },
      startAt: F1,
      autoAdvance: false,
    });
    expect(stack(m)).toEqual([
      { decision: D, route: RIGHT },
      { decision: E, route: TRAPDOOR },
    ]);
    m.enterSpan(D, 0);
    expect(stack(m)).toEqual([{ decision: E, route: TRAPDOOR }]);
    m.destroy();
  });

  it("a reload inside the nested route keeps it as the lead for a jump into the span", () => {
    const m = machine();
    m.advance(); // d
    m.advance(); // fires d
    m.choose(RIGHT);
    m.advance(); // e
    m.advance(); // fires e
    m.choose(TRAPDOOR);
    expect(m.getState().cursor).toBe(F1);
    const saved = m.exportContext();
    m.destroy();
    const again = machine({ resumeContext: saved });
    again.enterSpan(D, 0);
    expect(stack(again)).toEqual([{ decision: E, route: TRAPDOOR }]);
    again.destroy();
  });
});

describe("routes of one decision leading into one span", () => {
  it("the last pick decides, after a walk and after a jump", () => {
    const m = machine();
    m.advance(); // d
    m.advance(); // fires d
    m.choose(LEFT);
    m.advance(); // into `cellar`
    m.advance(); // s-2
    m.wheelBack();
    m.wheelForward();
    expect(stack(m)).toEqual([{ decision: D, route: LEFT }]);
    m.enterSpan(D, 0);
    expect(stack(m)).toEqual([{ decision: D, route: LEFT }]);
    m.advance(); // s-2
    m.advance(); // `cellar` returns to `d`
    expect(completedAt(m, D)).toEqual([LEFT]);
    m.destroy();
  });
});

// intro d | b-1 g h-1 k-1 f m-1 n-1 b-2 | q-1 | s-1 s-2 | end
//  0    1 | 2   3 4   5   6 7   8   9   | 10  | 11  12  | 13
// Two decisions one after the other inside Go right, each with a route
// into `cellar`: `g` (the ladder, h-1, into `cellar`; or on, k-1, its
// continuing route, to f) and `f` (the well, m-1, into `cellar`; or on,
// n-1, to b-2). A reader who went on at `g` and down the well, then came
// back and took the ladder, has both the ladder and the well as last picks.
const SIBLING_ITEMS = [
  "intro",
  "d",
  "b-1",
  "g",
  "h-1",
  "k-1",
  "f",
  "m-1",
  "n-1",
  "b-2",
  "q-1",
  "s-1",
  "s-2",
  "end",
];
const LADDER = 0;
const H1 = 4;
const SIBLING_S1 = 11;
const SIBLING_S2 = 12;

const SIBLING_BRANCHES: readonly Branch[] = [
  {
    id: "d",
    after: "d",
    prompt: "Which way?",
    routes: [
      {
        id: "right",
        label: "Go right",
        start: "b-1",
        end: "b-2",
        then: "cellar",
      },
      {
        id: "home",
        label: "Go home",
        start: "q-1",
        end: "q-1",
        result: "ending",
      },
    ],
    shared: [{ id: "cellar", start: "s-1", end: "s-2" }],
  },
  {
    id: "g",
    after: "g",
    prompt: "The ladder?",
    routes: [
      {
        id: "ladder",
        label: "The ladder",
        start: "h-1",
        end: "h-1",
        then: "cellar",
      },
      { id: "on", label: "Walk on", start: "k-1", end: "k-1" },
    ],
    continuingRoute: "on",
    continueAt: "f",
  },
  {
    id: "f",
    after: "f",
    prompt: "The well?",
    routes: [
      {
        id: "well",
        label: "The well",
        start: "m-1",
        end: "m-1",
        then: "cellar",
      },
      { id: "on", label: "Walk on", start: "n-1", end: "n-1" },
    ],
    continuingRoute: "on",
    continueAt: "b-2",
  },
];

describe("two nested decisions with routes into one span", () => {
  function sibling() {
    return createMachine({
      items: SIBLING_ITEMS.map(image),
      branches: SIBLING_BRANCHES,
      settings: OFF,
      autoAdvance: false,
    });
  }

  /** Walk on at `g`, down the well, back to `d`, then the ladder. */
  function wellThenLadder(m: ReturnType<typeof sibling>): void {
    m.advance(); // d
    m.advance(); // fires d
    m.choose(0); // Go right
    m.advance(); // g
    m.advance(); // fires g
    m.choose(1); // walk on
    m.advance(); // f
    m.advance(); // fires f
    m.choose(0); // the well
    m.advance(); // into `cellar`
    m.advance(); // s-2
    m.advance(); // `cellar` returns to `d`
    expect(m.getState().choice?.decisionId).toBe("d");
    m.choose(0); // Go right again
    m.advance(); // g
    m.advance(); // fires g
    m.choose(LADDER);
    m.advance(); // into `cellar`
    expect(m.getState().cursor).toBe(SIBLING_S1);
  }

  it("a walk inside the span keeps the ladder, though the well is a last pick too", () => {
    const m = sibling();
    wellThenLadder(m);
    m.advance(); // s-2
    m.wheelBack();
    m.wheelForward();
    expect(m.getState().cursor).toBe(SIBLING_S2);
    expect(stack(m)).toEqual([{ decision: 1, route: LADDER }]);
    m.advance(); // `cellar` returns to `d`
    // The ladder completes, as well as walking on, read first; not Go right.
    expect(completedAt(m, 1)).toEqual([LADDER, 1]);
    expect(completedAt(m, 0)).toEqual([]);
    m.destroy();
  });

  it("the walk back from the span's first item goes up the ladder", () => {
    const m = sibling();
    wellThenLadder(m);
    m.wheelBack();
    expect(m.getState().cursor).toBe(H1);
    m.destroy();
  });
});
