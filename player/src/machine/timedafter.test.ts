import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A decision's timed `after` item (docs/content-format.md, "Timing" and
// "Branches"; docs/plan.md Phase 67 item 1): the converter gives a bare
// picture a decision hangs off `moveOn: 0` where Ren'Py shows what the
// decision leads to over it with no wait (an `if` on an earlier pick's
// first line, a menu). Reading on to it settles the decision at once: a
// following decision enters its route, or passes, with no key, Play all
// routes on or off (docs/plan.md Phase 69 item 2); an ordinary decision's
// choice screen shows at once. No landing stops on it: the wheel back from
// the route's first line, a bookmark or a resume on it go to the stop
// before.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

function picture(id: string, extra: Partial<Item> = {}): Item {
  return { id, type: "image", file: `${id}.jpg`, ...extra } as Item;
}

function line(id: string, words: string): Item {
  return { id, type: "text", text: words };
}

// intro d1 | a-1 | b-1 | c-1 | mid pic | x-1 | y-1 | z-1 | join end
//  0     1 | 2   | 3   | 4   | 5   6   | 7   | 8   | 9   | 10   11
// d1 off `d1`: A, B, C (continuing), each rejoining at `mid`. `pic` is a
// bare picture that moves on at once; d2 off it follows d1: X takes A, Y
// takes B, Z (no `when`, continuing) the rest; all rejoin at `join`.
const ITEMS: Item[] = [
  picture("intro", { text: "It begins." }),
  line("d1", "Three doors."),
  line("a-1", "Door A."),
  line("b-1", "Door B."),
  line("c-1", "Door C."),
  line("mid", "Later."),
  picture("pic", { moveOn: 0 }),
  line("x-1", "After door A."),
  line("y-1", "After door B."),
  line("z-1", "After another door."),
  picture("join", { text: "Together." }),
  line("end", "The end."),
];
const MID = 5;
const PIC = 6;
const X1 = 7;
const Y1 = 8;
const JOIN = 10;

const D1: Branch = {
  id: "d1",
  after: "d1",
  prompt: "Which door?",
  routes: [
    {
      id: "r-a",
      label: "Door A",
      start: "a-1",
      end: "a-1",
      result: "continue",
    },
    {
      id: "r-b",
      label: "Door B",
      start: "b-1",
      end: "b-1",
      result: "continue",
    },
    { id: "r-c", label: "Door C", start: "c-1", end: "c-1" },
  ],
  continuingRoute: "r-c",
  continueAt: "mid",
};
const D2: Branch = {
  id: "d2",
  after: "pic",
  prompt: "Which fits your story so far?",
  follows: "d1",
  routes: [
    {
      id: "x",
      label: "After door A",
      start: "x-1",
      end: "x-1",
      result: "continue",
      when: ["r-a"],
    },
    {
      id: "y",
      label: "After door B",
      start: "y-1",
      end: "y-1",
      result: "continue",
      when: ["r-b"],
    },
    { id: "z", label: "After another", start: "z-1", end: "z-1" },
  ],
  continuingRoute: "z",
  continueAt: "join",
};
// No route takes door B: a reader who chose it passes d2 on to `join`.
const GAP_D2: Branch = {
  ...D2,
  routes: [D2.routes[0], { ...D2.routes[2], when: ["r-c"] }],
};
// d2 as an ordinary decision, the shape a menu after a bare picture takes.
const MENU_D2: Branch = {
  id: "d2",
  after: "pic",
  prompt: "Which next?",
  routes: D2.routes.map(({ when: _when, ...route }) => route),
  continuingRoute: "z",
  continueAt: "join",
};

function machine(
  opts: {
    branches?: readonly Branch[];
    settings?: MachineSettings;
    auto?: boolean;
    resumeContext?: MachineContext;
  } = {},
) {
  return createMachine({
    items: ITEMS,
    branches: opts.branches ?? [D1, D2],
    settings: opts.settings ?? OFF,
    autoAdvance: opts.auto === true,
    resumeContext: opts.resumeContext,
  });
}

type M = ReturnType<typeof createMachine>;
const at = (m: M) => m.getState().cursor;

/** Read to `mid` through door `door` of d1 (0 A, 1 B, 2 C). */
function toMid(m: M, door: number): void {
  m.advance(); // d1
  m.advance(); // its choice opens
  m.choose(door);
  m.advance(); // the route's end joins at mid
  expect(at(m)).toBe(MID);
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("reading on over a timed after item", () => {
  it("enters the following decision's route with no key (Play all routes off)", () => {
    const m = machine();
    toMid(m, 0);
    m.advance(); // onto pic, which moves on at once
    expect(at(m)).toBe(PIC);
    vi.advanceTimersByTime(0);
    expect(at(m)).toBe(X1);
    expect(m.getState().choice).toBeUndefined();
    expect(m.getState().transition).toBe("advance");
    expect(m.openFrames()).toEqual([{ decision: 1, route: 0 }]);
    expect(m.visitedList()).toContain(PIC);
    m.destroy();
  });

  it("does so in auto-forward too, with no hold on the picture", () => {
    const m = machine();
    toMid(m, 1);
    m.setAutoAdvance(true);
    vi.advanceTimersByTime(1500); // mid's text hold
    expect(at(m)).toBe(PIC);
    vi.advanceTimersByTime(1); // a 0 ms timer runs on the next tick
    expect(at(m)).toBe(Y1);
    expect(m.getState().choice).toBeUndefined();
    m.destroy();
  });

  it("passes the decision on to its continueAt when no route takes the pick", () => {
    const m = machine({ branches: [D1, GAP_D2] });
    toMid(m, 1);
    m.advance();
    vi.advanceTimersByTime(0);
    expect(at(m)).toBe(JOIN);
    expect(m.getState().choice).toBeUndefined();
    expect(m.openFrames()).toEqual([]);
    m.destroy();
  });

  it("enters the matching route with Play all routes on too", () => {
    // Every route of d1 played this pass, door A the last pick: on mid.
    const m = machine({
      settings: ALL,
      resumeContext: {
        lastShown: MID,
        visited: [0, 1, 2, 3, 4, MID],
        stack: [],
        playedRoutes: [{ decision: 0, routes: [0, 1, 2] }],
        lastPicks: [{ decision: 0, route: 0 }],
      },
    });
    expect(at(m)).toBe(MID);
    m.advance();
    expect(at(m)).toBe(PIC);
    vi.advanceTimersByTime(0);
    expect(m.getState().choice).toBeUndefined();
    expect(at(m)).toBe(X1);
    m.destroy();
  });

  it("shows an ordinary decision's choice screen at once, which then waits", () => {
    const m = machine({ branches: [D1, MENU_D2] });
    toMid(m, 0);
    m.advance();
    vi.advanceTimersByTime(0);
    expect(m.getState().choice?.decisionId).toBe("d2");
    vi.advanceTimersByTime(60_000);
    expect(m.getState().choice?.decisionId).toBe("d2");
    expect(at(m)).toBe(PIC);
    m.choose(1);
    expect(at(m)).toBe(Y1);
    m.destroy();
  });

  it("Space on the choice screen over it picks nothing and moves nothing", () => {
    const m = machine({ branches: [D1, MENU_D2] });
    toMid(m, 0);
    m.advance();
    vi.advanceTimersByTime(0);
    m.advance();
    expect(m.getState().choice?.decisionId).toBe("d2");
    expect(at(m)).toBe(PIC);
    m.destroy();
  });

  it("a return route's end re-offers the choice over the picture, which waits", () => {
    const back: Branch = {
      ...MENU_D2,
      routes: [
        { ...MENU_D2.routes[0], result: "return" },
        ...MENU_D2.routes.slice(1),
      ],
    };
    const m = machine({ branches: [D1, back] });
    toMid(m, 0);
    m.advance();
    vi.advanceTimersByTime(0);
    m.choose(0);
    m.advance(); // off X: the choice again
    expect(m.getState().choice?.decisionId).toBe("d2");
    vi.advanceTimersByTime(60_000);
    expect(m.getState().choice?.decisionId).toBe("d2");
    m.choose(2);
    expect(at(m)).toBe(9);
    m.destroy();
  });

  it("a reload with the choice open over the picture reopens that choice, which waits", () => {
    const m = machine({ branches: [D1, MENU_D2] });
    toMid(m, 0);
    m.advance();
    vi.advanceTimersByTime(0);
    expect(m.getState().choice?.decisionId).toBe("d2");
    const context = m.exportContext();
    m.destroy();
    const again = machine({ branches: [D1, MENU_D2], resumeContext: context });
    expect(again.getState().choice?.decisionId).toBe("d2");
    expect(at(again)).toBe(PIC);
    vi.advanceTimersByTime(60_000);
    expect(again.getState().choice?.decisionId).toBe("d2");
    again.destroy();
  });
});

describe("no landing stops on a timed after item", () => {
  function readInto(m: M): void {
    toMid(m, 0);
    m.advance();
    vi.advanceTimersByTime(0);
    expect(at(m)).toBe(X1);
  }

  // The wheel walks through a decision's choice screen, a following
  // one's too (follows.test.ts): drawn over the picture, it is a screen
  // of its own, never the timed picture alone, and its next notch back
  // passes the picture to the stop before.
  for (const [name, branches] of [
    ["a following decision", [D1, D2]],
    ["an ordinary decision", [D1, MENU_D2]],
  ] as const) {
    it(`the wheel back from ${name}'s route's first line: its choice screen, then the stop before`, () => {
      const m = machine({ branches });
      toMid(m, 0);
      m.advance();
      vi.advanceTimersByTime(0);
      if (m.getState().choice !== undefined) m.choose(0);
      expect(at(m)).toBe(X1);
      m.wheelBack();
      expect(m.getState().choice?.decisionId).toBe("d2");
      expect(at(m)).toBe(PIC);
      // A walked-to choice screen waits: the picture's clock does not run.
      vi.advanceTimersByTime(10_000);
      expect(m.getState().choice?.decisionId).toBe("d2");
      m.wheelBack();
      expect(at(m)).toBe(MID);
      expect(m.getState().choice).toBeUndefined();
      // A wheel landing is no reading on: nothing moves by itself.
      vi.advanceTimersByTime(10_000);
      expect(at(m)).toBe(MID);
      m.wheelForward();
      expect(m.getState().choice?.decisionId).toBe("d2");
      m.wheelForward();
      expect(at(m)).toBe(X1);
      expect(m.openFrames()).toEqual([{ decision: 1, route: 0 }]);
      m.destroy();
    });
  }

  it("a saved place while the picture shows names the stop before", () => {
    const m = machine();
    toMid(m, 0);
    m.advance(); // on pic, its clock not yet run
    expect(at(m)).toBe(PIC);
    expect(m.exportPlace().lastShown).toBe(MID);
    m.destroy();
  });

  it("a bookmark on the picture lands on the stop before; one on the route's first line lands there", () => {
    const m = machine();
    readInto(m);
    m.goTo(PIC);
    expect(at(m)).toBe(MID);
    m.goTo(X1);
    expect(at(m)).toBe(X1);
    expect(m.openFrames()).toEqual([{ decision: 1, route: 0 }]);
    m.destroy();
  });

  it("a resume on the picture lands on the stop before, from which reading on enters the route", () => {
    const m = machine({
      resumeContext: {
        lastShown: PIC,
        visited: [0, 1, 2, MID, PIC],
        stack: [],
        playedRoutes: [{ decision: 0, routes: [0] }],
        lastPicks: [{ decision: 0, route: 0 }],
      },
    });
    expect(at(m)).toBe(MID);
    m.advance();
    vi.advanceTimersByTime(0);
    expect(at(m)).toBe(X1);
    expect(m.openFrames()).toEqual([{ decision: 1, route: 0 }]);
    m.destroy();
  });

  it("a resume on the route's first line stays there, its frame open", () => {
    const m = machine();
    readInto(m);
    const place = m.exportPlace();
    expect(place.lastShown).toBe(X1);
    m.destroy();
    const back = machine({
      resumeContext: { ...place, visited: [0, 1, 2, MID, PIC, X1] },
    });
    expect(at(back)).toBe(X1);
    expect(back.openFrames()).toEqual([{ decision: 1, route: 0 }]);
    back.destroy();
  });
});

describe("the map's route rows over a timed after item", () => {
  it("a route row enters the route; the choice screen it opens over the picture waits", () => {
    const m = machine();
    toMid(m, 0);
    m.advance();
    vi.advanceTimersByTime(0);
    expect(at(m)).toBe(X1);
    m.showChoice(1);
    expect(m.getState().choice?.decisionId).toBe("d2");
    vi.advanceTimersByTime(60_000);
    expect(m.getState().choice?.decisionId).toBe("d2");
    m.choose(1, "map");
    expect(at(m)).toBe(Y1);
    expect(m.openFrames()).toEqual([{ decision: 1, route: 1 }]);
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(Y1);
    m.destroy();
  });
});
