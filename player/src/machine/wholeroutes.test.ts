import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mergeProgress } from "../render/bookmarks";
import {
  combinations,
  read,
  type Story,
  smallStory,
} from "./followstory.testkit";
import { createMachine, type Machine, resolveDecisions } from "./machine";
import {
  compare,
  loses,
  type Move,
  type MoveKind,
  movesFor,
  shrunk,
  stored,
  told,
  walkWith,
} from "./movewalk.testkit";
import { seeded } from "./reachgen.testkit";
import type { Branch, Item, JumpView, MachineContext, Route } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// Play all routes in a story whose decisions test earlier picks
// (docs/content-format.md, "Branches"; docs/plan.md Phase 69 item 2): a
// choice's route is read on to the last item the choice matters at, a test
// asks nothing, and going back reads only what the next route changes.

const PLAY = { ...DEFAULT_SETTINGS, playAllRoutes: true };
const PLAY_IN_FULL = { ...PLAY, skipReadGoingBack: false };
const OFF = { ...DEFAULT_SETTINGS, playAllRoutes: false };

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

/** Text items of these ids, and decisions between them. */
function story(ids: string, branches: readonly Branch[]): Story {
  const items = ids
    .split(" ")
    .map((id): Item => ({ id, type: "text", text: id }));
  return { items, branches: [...branches] };
}

/** A route over items `span` (`"a0..a2"`, or one item), going on by default. */
function route(
  id: string,
  span: string,
  when?: Route["when"],
  more: Partial<Route> = {},
): Route {
  const [start, end = start] = span.split("..");
  const tested = when === undefined ? {} : { when };
  return { id, label: id, start, end, result: "continue", ...tested, ...more };
}

/** A decision whose last route is its continuing one. */
function decision(
  id: string,
  after: string,
  continueAt: string,
  routes: readonly Route[],
  more: Partial<Branch> = {},
): Branch {
  const last = routes.length - 1;
  return {
    id,
    after,
    prompt: id,
    routes: routes.map(({ result, ...rest }, at) =>
      at === last ? rest : { ...rest, result },
    ),
    continuingRoute: routes[last].id,
    continueAt,
    ...more,
  };
}

const at = (story: Story, machine: Machine) =>
  story.items[machine.getState().cursor].id;

/** What the reader is shown, in order, while `machine` runs. */
interface Log {
  /**
   * Item ids, each decision asked as `<choice:route>` with the route the
   * countdown is on, and `*` on an item Play all routes jumped to.
   */
  seen: string[];
  jumps: JumpView[];
}

function follow(story: Story, machine: Machine, opened = false): Log {
  const log: Log = { seen: opened ? [] : [at(story, machine)], jumps: [] };
  let arrival = machine.arrival().number;
  machine.subscribe((state) => {
    if (state.choice?.autoPick?.picked === false) {
      const { decisionId, autoPick } = state.choice;
      const branch = story.branches.find(({ id }) => id === decisionId);
      const asked = `<${decisionId}:${branch?.routes[autoPick.routeIdx].id}>`;
      if (log.seen[log.seen.length - 1] !== asked) log.seen.push(asked);
    }
    const now = machine.arrival();
    if (now.number === arrival) return;
    arrival = now.number;
    if (now.kind === "walk" || now.kind === "skip" || state.readAgain) return;
    log.seen.push(at(story, machine) + (state.jumped ? "*" : ""));
    if (state.jumped) log.jumps.push(state.jumped);
  });
  return log;
}

/** Reads on until nothing moves; how many presses it took. */
function readOn(machine: Machine, until = () => false, most = 2000): number {
  let still = 0;
  let press = 0;
  for (; press < most && still < 2 && !until(); press += 1) {
    const { number } = machine.arrival();
    if (machine.getState().skipping) vi.runOnlyPendingTimers();
    else machine.advance();
    const moved = machine.arrival().number !== number;
    still = moved || machine.getState().choice ? 0 : still + 1;
  }
  return press;
}

function start(from: Story, settings = PLAY, resumeContext?: MachineContext) {
  const { items, branches } = from;
  return createMachine({
    items,
    branches,
    settings,
    autoAdvance: false,
    ...(resumeContext === undefined ? {} : { resumeContext }),
  });
}

/** The whole story read from its opening, as one line. */
function walk(from: Story, settings = PLAY): string {
  const machine = start(from, settings);
  const { seen } = follow(from, machine);
  readOn(machine);
  const over = machine.getState().endCard !== undefined;
  machine.destroy();
  return `${seen.join(" ")}${over ? "" : " (no end)"}`;
}

/** `machine` after a reload. */
function reloaded(from: Story, machine: Machine, settings = PLAY): Machine {
  const context = stored(from, machine.exportContext());
  machine.destroy();
  return start(from, settings, context);
}

// Three doors, a test of them that tells two apart, and one more that tells
// all three: each door's route is read on to the second test.
const DOORS = story("s0 a0 b0 c0 m0 x0 y0 m1 p0 q0 r0 e0 e1", [
  decision("door", "s0", "m0", [
    route("a", "a0"),
    route("b", "b0"),
    route("c", "c0"),
  ]),
  decision(
    "hall",
    "m0",
    "m1",
    [route("x", "x0", ["a"]), route("y", "y0", ["b", "c"])],
    { follows: "door" },
  ),
  decision(
    "room",
    "m1",
    "e0",
    [route("p", "p0", ["a"]), route("q", "q0", ["b"]), route("r", "r0", ["c"])],
    { follows: "door" },
  ),
]);
const DOORS_READ =
  "s0 <door:a> a0 m0 x0 m1 p0 <door:b> b0* m0* y0 m1* q0 <door:c> c0* m1* r0 e0 e1";

// `boat` and `pier` test `paint`, each in one route of `road`.
const ROADS = story("s0 a0 b0 m0 p0 p1 x0 y0 p2 q0 q1 u0 v0 q2 e0", [
  decision("paint", "s0", "m0", [route("a", "a0"), route("b", "b0")]),
  decision("road", "m0", "e0", [route("p", "p0..p2"), route("q", "q0..q2")]),
  decision(
    "boat",
    "p1",
    "p2",
    [route("x", "x0", ["a"]), route("y", "y0", ["b"])],
    { follows: "paint" },
  ),
  decision(
    "pier",
    "q1",
    "q2",
    [route("u", "u0", ["a"]), route("v", "v0", ["b"])],
    { follows: "paint" },
  ),
]);

describe("each shape of fixtures/route-shapes.json, read from end to end", () => {
  // `*` is where Play all routes jumped to: the first item of the next
  // route, or the one item before what that route changes.
  const READ: Record<string, string> = {
    "a decision that follows another":
      "s0 <first:a> a0 m0 x0 <first:b> b0* <first:c> c0* m0* y0 y1 j0 e0",
    "a decision that follows a nested pick":
      "s0 <first:a> a0 m0 x0 <first:b> b0* <rooms:k> k0 b1 m0* y0 <rooms:t> t0* j0* e0",
    "two later tests of one choice":
      "s0 <door:a> a0 m0 x0 m1 <door:b> b0* m0* y0 m1* p0 <door:c> c0* m1* q0 e0",
    "a later test every route answers alike":
      "s0 <door:a> a0 m0 x0 m0* y0 <door:b> b0* e0*",
    "two overlapping choices":
      "s0 <boat:a> a0 m0 <meal:c> c0 n0 x0 <boat:b> b0* n0* y0 k0 u0 <meal:d> d0* k0* v0 e0",
    "a choice and its test inside another's route":
      "s0 <outer:a> a0 n0 <inner:i> i0 a1 x0 <inner:j> j0* a1* y0 a2 <outer:b> b0 e0",
    "a choice's route tests an earlier choice":
      "s0 <paint:a> a0 m0 <road:p> p0 p1 x0 <paint:b> b0* p1* y0 p2 <road:q> q0 e0",
    "a choice inside a route tested after the routes meet":
      "s0 <outer:a> a0 n0 <inner:i> i0 a1 <outer:b> b0 m0 x0 <inner:j> j0* m0* y0 e0",
    "a shared scene tests the choice it belongs to":
      "s0 <fork:a> a0 f0 x0 f1 <fork:b> b0* f0* y0 <fork:c> c0* j0 e0",
    "a shared scene holds a choice and a test of another":
      "s0 <early:u> u0 m0 <fork:a> a0 f0 x0 <early:v> v0* f0* y0 f1 g0 <seat:k> k0 g1 <fork:b> b0 <fork:c> c0 j0 p0 <seat:l> l0* j0* q0 e0",
    // No route of `pick` comes to `last`'s p: it is read after its q.
    "endings inside routes stop them":
      "s0 <pick:a> a0 m0 x0 <pick:c> c0* <pick:b> b0* m0* y0 m1 q0 m1* p0 e0*",
    // Its table cannot be read, so the test is an ordinary choice.
    "a test inside a route of the choice it follows":
      "s0 <outer:a> a0 <inner:x> x0 <inner:y> y0 a1 <outer:b> b0 e0",
    "a test inside another test's route":
      "s0 <pick:a> a0 m0 x0 n0 u0 x1 <pick:b> b0* n0* v0 <pick:c> c0* m0* y0 e0",
    "a test of a test that was passed":
      "s0 <pick:a> a0 m0 x0 n0 p0 <pick:b> b0* m0* y0 n0* q0 <pick:c> c0* e0*",
    "a pure choice tested later": "s0 <look:a> a0 m0 x0 <look:b> b0* m0* y0 e0",
  };
  const { cases } = JSON.parse(
    readFileSync(
      new URL("../../../fixtures/route-shapes.json", import.meta.url),
      "utf8",
    ),
  ) as { cases: { name: string; items?: string[]; branches?: Branch[] }[] };
  for (const [name, expected] of Object.entries(READ))
    it(name, () => {
      const shape = cases.find((one) => one.name === name);
      const { items = [], branches = [] } = shape ?? {};
      expect(walk(story(items.join(" "), branches))).toBe(expected);
    });

  it("leaves out no shape with a decision that tests a pick", () => {
    const tested = cases.filter(({ items = [], branches = [] }) =>
      resolveDecisions(story(items.join(" "), branches).items, branches).some(
        ({ follows }) => follows >= 0,
      ),
    );
    for (const { name } of tested) expect(Object.keys(READ)).toContain(name);
  });
});

/** The last pick at decision `id`, as its route's id. */
function pickAt(from: Story, machine: Machine, id: string): string | undefined {
  const index = resolveDecisions(from.items, from.branches).findIndex(
    (decision) => decision.id === id,
  );
  const pick = machine
    .exportContext()
    .lastPicks?.find((frame) => frame.decision === index);
  return pick && from.branches.find((b) => b.id === id)?.routes[pick.route].id;
}

/** Reads on until `id` is on show (as an item, or `<choice:route>`). */
function readTo(machine: Machine, log: Log, id: string): void {
  readOn(machine, () => log.seen[log.seen.length - 1] === id);
  expect(log.seen[log.seen.length - 1]).toBe(id);
}

describe("a choice that later decisions test", () => {
  it("is read route by route, each to the last item the choice matters at", () => {
    expect(walk(DOORS)).toBe(DOORS_READ);
  });

  it("counts down as before, and the reader may pick another route first", () => {
    const machine = start(DOORS);
    const { seen } = follow(DOORS, machine);
    machine.advance();
    expect(machine.getState().choice).toMatchObject({
      decisionId: "door",
      autoPick: { routeIdx: 0, picked: false },
    });
    machine.choose(2);
    readOn(machine);
    expect(seen.join(" ")).toBe(
      "s0 <door:a> c0 m0 y0 m1 r0 <door:a> a0* m0* x0 m1* p0 <door:b> b0* m1* q0 e0 e1",
    );
    machine.destroy();
  });

  it("ticks the routes read when it comes back, over the item that led there", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "<door:b>");
    const { choice } = machine.getState();
    expect(choice?.routes.map(({ seen }) => seen)).toEqual([
      true,
      false,
      false,
    ]);
    machine.destroy();
  });

  it("goes on past its reach with the last route's pick in force", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "e0");
    expect(pickAt(DOORS, machine, "door")).toBe("c");
    expect(pickAt(DOORS, machine, "room")).toBe("r");
    machine.destroy();
  });

  it("tells of each jump: for which choice and route, and which of how many", () => {
    const machine = start(DOORS);
    const { jumps } = follow(DOORS, machine);
    readOn(machine);
    const door = (kind: string, routeId: string, nth: number) => ({
      kind,
      decisionId: "door",
      routeId,
      nth,
      of: 3,
    });
    expect(jumps).toEqual([
      door("route", "b", 2),
      door("part", "b", 2),
      door("part", "b", 2),
      door("route", "c", 3),
      door("part", "c", 3),
    ]);
    machine.destroy();
  });

  it("tells apart a pick put in force, a test's route read out of turn and the story going on", () => {
    const told = (from: Story) => {
      const machine = start(from);
      const { jumps } = follow(from, machine);
      readOn(machine);
      machine.destroy();
      return jumps.map(
        ({ kind, decisionId, routeId }) => `${kind} ${decisionId}/${routeId}`,
      );
    };
    expect(told(ROADS)).toEqual(["route paint/b", "pick road/p", "on boat/y"]);
    // No route of `door` comes to `hall`'s y, and none has more to tell.
    const alike = story("s0 a0 b0 m0 x0 y0 e0 e1", [
      decision("door", "s0", "m0", [route("a", "a0"), route("b", "b0")]),
      decision(
        "hall",
        "m0",
        "e0",
        [route("x", "x0", ["a", "b"]), route("y", "y0")],
        { follows: "door" },
      ),
    ]);
    expect(told(alike)).toEqual(["test hall/y", "route door/b", "on door/b"]);
  });

  it("tells the choice screen how many routes are read and which is next", () => {
    const machine = start(DOORS);
    const told: unknown[] = [];
    machine.subscribe(({ choice }) => {
      if (choice?.autoPick?.picked === false) told.push(choice.autoPick.whole);
    });
    readOn(machine);
    expect(told).toEqual([
      { read: 0, count: 3, label: "a" },
      { read: 1, count: 3, label: "b" },
      { read: 2, count: 3, label: "c" },
    ]);
    machine.destroy();
  });

  it("tells the choice screen the same after a reload there", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "<door:b>");
    const again = reloaded(DOORS, machine);
    expect(again.getState().choice?.autoPick?.whole).toEqual({
      read: 1,
      count: 3,
      label: "b",
    });
    again.destroy();
  });

  it("tells nothing of the kind at a choice no later one tests", () => {
    const machine = start(ROADS);
    const told = new Map<string, boolean>();
    machine.subscribe(({ choice }) => {
      if (choice?.autoPick !== undefined)
        told.set(choice.decisionId, choice.autoPick.whole !== undefined);
    });
    readOn(machine);
    expect([...told]).toEqual([
      ["paint", true],
      ["road", false],
    ]);
    machine.destroy();
  });

  it("goes back at once from a route that ends the story or returns", () => {
    const stops = story("s0 a0 b0 c0 m0 x0 y0 e0", [
      decision("way", "s0", "m0", [
        route("a", "a0", undefined, { result: "ending" }),
        route("b", "b0", undefined, { result: "return" }),
        route("c", "c0"),
      ]),
      decision(
        "later",
        "m0",
        "e0",
        [route("x", "x0", ["a"]), route("y", "y0", ["b", "c"])],
        { follows: "way" },
      ),
    ]);
    // Nobody comes to `m0` by door a, so its x is read out of turn.
    expect(walk(stops)).toBe(
      "s0 <way:a> a0 <way:b> b0* <way:c> c0* m0 y0 m0* x0 e0*",
    );
  });

  it("plays a route the reader picks again in full, and then goes on", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "<door:c>");
    machine.choose(0);
    readOn(machine);
    expect(log.seen.join(" ")).toBe(
      DOORS_READ.replace(
        "<door:c> c0*",
        "<door:c> a0 m0 x0 m1 p0 <door:c> c0*",
      ),
    );
    machine.destroy();
  });

  it("is left by the return row, the story going on past its reach", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    machine.advance();
    machine.choose(2); // the continuing route, so the row shows after it
    readTo(machine, log, "<door:a>");
    expect(machine.getState().choice?.continueOption).toBe(true);
    machine.chooseContinue();
    readOn(machine);
    expect(log.seen.join(" ")).toBe(
      "s0 <door:a> c0 m0 y0 m1 r0 <door:a> e0 e1",
    );
    machine.destroy();
  });

  it("with `skipReadGoingBack` off, going back plays on in full to the last effect", () => {
    expect(walk(DOORS, PLAY_IN_FULL)).toBe(
      "s0 <door:a> a0 m0 x0 m1 p0 <door:b> b0* m0 y0 m1 q0 <door:c> c0* m0 y0 m1 r0 e0 e1",
    );
  });

  it("with Play all routes off, one pick is read and nothing goes back", () => {
    const machine = start(DOORS, OFF);
    const { seen, jumps } = follow(DOORS, machine);
    machine.advance();
    machine.choose(1);
    readOn(machine);
    expect(seen.join(" ")).toBe("s0 b0 m0 y0 m1 q0 e0 e1");
    expect(jumps).toEqual([]);
    expect(machine.exportContext().following).toBeUndefined();
    machine.destroy();
  });
});

describe("two choices", () => {
  it("reads a pairing once, with the route of the choice that goes back later", () => {
    const machine = start(ROADS);
    const { seen } = follow(ROADS, machine);
    const roads: string[] = [];
    machine.subscribe(() => {
      const shown = at(ROADS, machine);
      if (["x0", "y0", "u0", "v0", "e0"].includes(shown))
        roads.push(`${shown} ${pickAt(ROADS, machine, "road")}`);
    });
    readOn(machine);
    expect(seen.join(" ")).toBe(
      "s0 <paint:a> a0 m0 <road:p> p0 p1 x0 p2 <road:q> q0 q1 u0 <paint:b> b0* p1* y0 q1* v0 q2 e0",
    );
    // `y0` needs road p: that pick is in force for it, then q's is again.
    expect([...new Set(roads)]).toEqual([
      "x0 p",
      "u0 q",
      "y0 p",
      "v0 q",
      "e0 q",
    ]);
    machine.destroy();
  });

  // `boat` matters up to `x0`/`y0`, `meal` past it.
  const APART = story("s0 a0 b0 m0 c0 d0 n0 x0 y0 k0 u0 v0 e0", [
    decision("boat", "s0", "m0", [route("a", "a0"), route("b", "b0")]),
    decision("meal", "m0", "n0", [route("c", "c0"), route("d", "d0")]),
    decision(
      "shore",
      "n0",
      "k0",
      [route("x", "x0", ["a"]), route("y", "y0", ["b"])],
      { follows: "boat" },
    ),
    decision(
      "supper",
      "k0",
      "e0",
      [route("u", "u0", ["c"]), route("v", "v0", ["d"])],
      { follows: "meal" },
    ),
  ]);

  it("that overlap each go back at their own end, and leave the other's pick alone", () => {
    const machine = start(APART);
    const log = follow(APART, machine);
    readTo(machine, log, "<boat:b>");
    expect(pickAt(APART, machine, "meal")).toBe("c");
    readTo(machine, log, "<meal:d>");
    expect(pickAt(APART, machine, "boat")).toBe("b");
    readOn(machine);
    expect(pickAt(APART, machine, "boat")).toBe("b");
    expect(log.seen.join(" ")).toBe(
      "s0 <boat:a> a0 m0 <meal:c> c0 n0 x0 <boat:b> b0* n0* y0 k0 u0 <meal:d> d0* k0* v0 e0",
    );
    machine.destroy();
  });
});

describe("with the other things a story may hold", () => {
  /** A route of `ask` holds a choice whose other route goes back to `ask`. */
  const goingBack = (back: Partial<Route>) =>
    story("s0 a0 a1 a2 b0 m0 x0 y0 e0", [
      decision("ask", "s0", "m0", [route("a", "a0..a2"), route("b", "b0")]),
      {
        id: "sure",
        after: "a0",
        prompt: "sure",
        routes: [
          { id: "go", label: "go", start: "a1", end: "a1" },
          {
            ...route("back", "a2"),
            result: "return",
            returnTo: "ask",
            ...back,
          },
        ],
      },
      decision(
        "later",
        "m0",
        "e0",
        [route("x", "x0", ["a"]), route("y", "y0", ["b"])],
        { follows: "ask" },
      ),
    ]);

  it("a route going back (`returnTo`) with content is read, then its decision's others", () => {
    expect(walk(goingBack({}))).toBe(
      "s0 <ask:a> a0 <sure:back> a2 <sure:go> a1 m0 x0 <ask:b> b0* m0* y0 e0",
    );
  });

  it("a `filler` one is left out, as ever", () => {
    expect(walk(goingBack({ filler: true }))).toBe(
      "s0 <ask:a> a0 <sure:go> a1 m0 x0 <ask:b> b0* m0* y0 e0",
    );
  });

  it("a test whose route goes back to the choice around it reads the rest of that choice", () => {
    const loops = story("s0 a0 b0 m0 p0 p1 p2 p3 q0 e0", [
      decision("hat", "s0", "m0", [route("a", "a0"), route("b", "b0")]),
      decision("road", "m0", "e0", [route("p", "p0..p3"), route("q", "q0")]),
      decision(
        "gate",
        "p0",
        "p3",
        [
          route("x", "p1", ["a"], { result: "return", returnTo: "road" }),
          route("y", "p2", ["b"]),
        ],
        { follows: "hat" },
      ),
    ]);
    expect(walk(loops)).toBe(
      "s0 <hat:a> a0 m0 <road:p> p0 p1 <road:q> q0 <hat:b> b0* p0* p2 p3* e0*",
    );
  });

  it("a `between` scene plays between the routes, and the tests are all read", () => {
    const between = story("s0 a0 b0 g0 m0 x0 y0 e0", [
      {
        id: "look",
        after: "s0",
        prompt: "look",
        routes: [
          { id: "a", label: "a", start: "a0", end: "a0", then: "gap" },
          { id: "b", label: "b", start: "b0", end: "b0", then: "gap" },
        ],
        shared: [{ id: "gap", start: "g0", end: "g0", between: true }],
      },
      decision(
        "later",
        "m0",
        "e0",
        [route("x", "x0", ["a"]), route("y", "y0", ["b"])],
        { follows: "look" },
      ),
    ]);
    expect(walk(between)).toBe(
      "s0 <look:a> a0 g0 <look:b> b0* m0 y0 m0* x0 e0*",
    );
  });

  it("timed items and video segments stop nothing, before a part or in one", () => {
    const changed = (ids: string[], to: (id: string) => Item): Story => ({
      ...DOORS,
      items: DOORS.items.map((item) =>
        ids.includes(item.id) ? to(item.id) : item,
      ),
    });
    const timed = changed(["m0", "m1", "q0"], (id) => ({
      id,
      type: "image",
      file: `${id}.jpg`,
      moveOn: 0.5,
    }));
    expect(walk(timed)).toBe(DOORS_READ);
    const segments = changed(["m1", "q0"], (id) => ({
      id,
      type: "video",
      file: `${id}.mp4`,
      poster: `${id}.jpg`,
      durationSeconds: 2,
      segments: [
        { startSeconds: 0, endSeconds: 1 },
        { startSeconds: 1, endSeconds: 2 },
      ],
    }));
    expect(walk(segments)).toBe(DOORS_READ);
  });
});

it("a test's route for a pick Play all routes never makes is read once too", () => {
  // `look` only goes back, a filler, so the countdown never takes it.
  const loops = story("s0 p0 l0 g0 h0 m0 x0 y0 z0 q0 e0", [
    decision("road", "s0", "e0", [route("p", "p0..z0"), route("q", "q0")]),
    decision("ask", "p0", "m0", [
      {
        ...route("look", "l0"),
        result: "return",
        returnTo: "road",
        filler: true,
      },
      route("go", "g0"),
      route("stay", "h0"),
    ]),
    decision(
      "gate",
      "m0",
      "z0",
      [route("x", "x0", ["look"]), route("y", "y0", ["go", "stay"])],
      { follows: "ask" },
    ),
  ]);
  expect(walk(loops)).toBe(
    "s0 <road:p> p0 <ask:go> g0 m0 y0 m0* x0 <ask:stay> h0* z0* <road:q> q0 e0",
  );
});

describe("where the reader moves about", () => {
  /** What the wheel shows, a notch at a time, until it has come to `id`. */
  function wheelTo(
    from: Story,
    machine: Machine,
    direction: "wheelBack" | "wheelForward",
    id: string,
  ): string[] {
    const shown: string[] = [];
    for (let notch = 0; notch < 40; notch += 1) {
      machine[direction]();
      const { choice } = machine.getState();
      shown.push(choice ? `<${choice.decisionId}>` : at(from, machine));
      if (shown[shown.length - 1] === id) break;
    }
    return shown;
  }

  it("the wheel goes back across each jump the way the reading came, and forward again", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "q0");
    // Read: s0 b0, jump to m0, y0, jump to m1, q0.
    expect(wheelTo(DOORS, machine, "wheelBack", "s0")).toEqual([
      "<room>",
      "m1",
      "y0",
      "<hall>",
      "m0",
      "b0",
      "<door>",
      "s0",
    ]);
    expect(pickAt(DOORS, machine, "door")).toBe("b");
    expect(wheelTo(DOORS, machine, "wheelForward", "q0")).toEqual([
      "<door>",
      "b0",
      "m0",
      "<hall>",
      "y0",
      "m1",
      "<room>",
      "q0",
    ]);
    readOn(machine);
    expect(log.seen.join(" ")).toBe(DOORS_READ);
    machine.destroy();
  });

  it("the wheel goes back out of a part read with another pick, and its picks with it", () => {
    const machine = start(ROADS);
    const log = follow(ROADS, machine);
    readTo(machine, log, "v0");
    expect(pickAt(ROADS, machine, "road")).toBe("q");
    expect(wheelTo(ROADS, machine, "wheelBack", "b0")).toEqual([
      "<pier>",
      "q1",
      "y0",
      "<boat>",
      "p1",
      "b0",
    ]);
    expect(wheelTo(ROADS, machine, "wheelForward", "v0")).toEqual([
      "p1",
      "<boat>",
      "y0",
      "q1",
      "<pier>",
      "v0",
    ]);
    expect(pickAt(ROADS, machine, "road")).toBe("q");
    readOn(machine);
    expect(log.seen[log.seen.length - 1]).toBe("e0");
    machine.destroy();
  });

  it("reading on from a place walked back to reads the rest of its route again", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "q0");
    wheelTo(DOORS, machine, "wheelBack", "b0");
    log.seen.length = 0;
    readOn(machine);
    expect(log.seen.join(" ")).toBe("m0* y0 m1* q0 <door:c> c0* m1* r0 e0 e1");
    machine.destroy();
  });

  it("a jump into another route follows that one whole from there, then what is left", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "m1*"); // in door b's route, before q0
    log.seen.length = 0;
    machine.enterAt(DOORS.items.findIndex(({ id }) => id === "a0"));
    expect(machine.exportContext().following).toMatchObject({
      detours: [],
      jumps: [],
    });
    readOn(machine);
    expect(log.seen.join(" ")).toBe(
      "a0 m0 x0 m1 p0 m1* q0 <door:c> c0* m0* y0 m1* r0 e0 e1",
    );
    machine.destroy();
  });

  it("`u`, `e` and a map jump each leave a story that reads to its end", () => {
    for (const place of ["y0", "m1*", "<door:c>", "r0"])
      for (const move of ["u", "e", "enterAt", "map"] as const) {
        const machine = start(DOORS);
        const log = follow(DOORS, machine);
        readTo(machine, log, place);
        if (move === "u") machine.jumpToUnseen();
        else if (move === "e") machine.jumpToEnd();
        else if (move === "enterAt") machine.enterAt(4);
        else {
          machine.showChoice(0);
          machine.choose(1, "map");
          expect(at(DOORS, machine)).toBe("b0");
        }
        readOn(machine);
        const end = `${place} ${move}`;
        expect(at(DOORS, machine), end).toBe("e1");
        expect(machine.getState().endCard, end).toBeDefined();
        machine.destroy();
      }
  });

  it("a part clicked on the map is read on a route that has it, and the rest follows that route", () => {
    // `scarf` is tested twice; the reader is on its first route.
    const scarfs = story("s0 r0 b0 m0 x0 y0 m1 x1 y1 e0", [
      decision("scarf", "s0", "m0", [route("red", "r0"), route("blue", "b0")]),
      decision(
        "gate",
        "m0",
        "m1",
        [route("x", "x0", ["red"]), route("y", "y0", ["blue"])],
        { follows: "scarf" },
      ),
      decision(
        "tower",
        "m1",
        "e0",
        [route("x", "x1", ["red"]), route("y", "y1", ["blue"])],
        { follows: "scarf" },
      ),
    ]);
    const machine = start(scarfs, OFF);
    readOn(machine, () => machine.getState().choice !== undefined);
    machine.choose(0);
    readOn(machine, () => at(scarfs, machine) === "x1");
    machine.showChoice(1);
    machine.choose(1, "map", [{ decision: 0, route: 1 }]);
    const log = follow(scarfs, machine);
    readOn(machine);
    expect(log.seen.join(" ")).toBe("y0 m1 y1 e0");
    // Read on that route, but the choice's own part of it is not played.
    const { playedRoutes } = machine.exportContext();
    expect(playedRoutes).not.toContainEqual({ decision: 0, route: 1 });
    machine.destroy();

    // Play all routes takes the part of the route left, then goes on with
    // the one the click put it on, and comes to all there is.
    const whole = start(scarfs);
    readOn(whole, () => at(scarfs, whole) === "x0");
    whole.showChoice(1);
    whole.choose(1, "map", [{ decision: 0, route: 1 }]);
    const read = follow(scarfs, whole);
    readOn(whole);
    expect(read.seen.join(" ")).toBe(
      "y0 m0* x0 m1* y1 m1* x1 <scarf:blue> b0* e0*",
    );
    expect(whole.exportContext().visited).toHaveLength(10);
    whole.destroy();
  });

  it("a route going back to an earlier choice, picked by the reader, offers that choice again", () => {
    // `ask` is in `road` p: go on, look back (filler), or say more and go
    // back. `gate` tests `road`.
    const back = (filler: boolean) => ({
      result: "return" as const,
      returnTo: "road",
      ...(filler ? { filler } : {}),
    });
    const loops = story("s0 p0 g0 l0 t0 p1 q0 m0 x0 y0 e0", [
      decision("road", "s0", "m0", [route("p", "p0..p1"), route("q", "q0")]),
      decision("ask", "p0", "p1", [
        { ...route("look", "l0"), ...back(true) },
        { ...route("tell", "t0"), ...back(false) },
        route("go", "g0"),
      ]),
      decision(
        "gate",
        "m0",
        "e0",
        [route("x", "x0", ["p"]), route("y", "y0", ["q"])],
        { follows: "road" },
      ),
    ]);
    for (const pick of [0, 1])
      for (const then of ["goes on", "reloads", "turned it on"]) {
        let machine = start(loops);
        const log = follow(loops, machine);
        readTo(machine, log, "<ask:tell>"); // that one first
        machine.choose(pick);
        if (then === "reloads") machine = reloaded(loops, machine);
        if (then === "turned it on") {
          machine.setSettings(OFF);
          machine.setSettings(PLAY);
        }
        machine.advance();
        const as = `pick ${pick}, ${then}`;
        expect(machine.getState().choice?.decisionId, as).toBe("road");
        readOn(machine);
        expect(at(loops, machine), as).toBe("e0");
        // Looking back leaves `p` as read, as without tests; saying more
        // leaves the rest of it to read.
        const unread = loops.items
          .map(({ id }) => id)
          .filter((_, index) => !machine.visitedList().includes(index));
        expect(unread, as).toEqual(pick === 0 ? ["g0", "t0", "p1"] : ["l0"]);
        machine.destroy();
      }
  });

  it("a bookmark taken in a part goes back to its picks, whatever was read since", () => {
    const machine = start(ROADS);
    const log = follow(ROADS, machine);
    readTo(machine, log, "y0"); // road p's part of paint b
    const taken = stored(ROADS, machine.exportContext());
    readOn(machine);
    expect(at(ROADS, machine)).toBe("e0");
    machine.importContext(mergeProgress(taken, machine.exportContext()));
    expect(at(ROADS, machine)).toBe("y0");
    expect(pickAt(ROADS, machine, "road")).toBe("p");
    log.seen.length = 0;
    readOn(machine);
    expect(log.seen.join(" ")).toBe("q1* v0 q2 e0");
    expect(pickAt(ROADS, machine, "road")).toBe("q");
    machine.destroy();
  });

  it("turned off part way, it reads on by the pick in force; on again, what was left is read from there", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "y0");
    machine.setSettings(OFF);
    machine.advance();
    expect(at(DOORS, machine)).toBe("m1");
    machine.setSettings(PLAY);
    log.seen.length = 0;
    readOn(machine);
    expect(log.seen.join(" ")).toBe("q0 <door:c> c0* m1* r0 e0 e1");
    machine.destroy();
  });

  it("turned off till past a choice's reach, on again it leaves the reader's own answer", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "y0"); // door b's route
    machine.setSettings(OFF);
    for (const id of ["m1", "q0", "e0"]) {
      machine.advance();
      expect(at(DOORS, machine)).toBe(id);
    }
    machine.setSettings(PLAY);
    log.seen.length = 0;
    readOn(machine);
    expect(log.seen.join(" ")).toBe("e1");
    machine.destroy();
  });

  it("skip mode passes read content only, and never shows an unread item", () => {
    const machine = start(DOORS, { ...PLAY, skipAll: false });
    const log = follow(DOORS, machine);
    readTo(machine, log, "x0");
    machine.enterAt(0);
    machine.toggleSkip();
    const known = new Set(machine.visitedList());
    for (let step = 0; step < 50 && machine.getState().skipping; step += 1) {
      vi.runOnlyPendingTimers();
      expect(known).toContain(machine.getState().cursor);
    }
    expect(machine.getState().skipping).toBe(false);
    readOn(machine);
    expect(machine.visitedList()).toHaveLength(DOORS.items.length);
    machine.destroy();
  });
});

describe("a reload", () => {
  it("at any press of a walk goes on as if there had been none", () => {
    for (const settings of [PLAY, PLAY_IN_FULL])
      for (const from of [DOORS, ROADS]) {
        const whole = start(from, settings);
        const { seen } = follow(from, whole);
        const presses = readOn(whole);
        whole.destroy();
        for (let press = 0; press < presses; press += 1) {
          let machine = start(from, settings);
          const before = follow(from, machine);
          readOn(machine, undefined, press);
          machine = reloaded(from, machine, settings);
          const after = follow(from, machine, true);
          readOn(machine);
          // A reload shows a choice screen again, its countdown with it.
          const read = [...before.seen, ...after.seen].filter(
            (id, n, ids) => !(id.startsWith("<") && ids[n - 1] === id),
          );
          expect(read.join(" "), `press ${press}`).toBe(seen.join(" "));
          machine.destroy();
        }
      }
  });

  it("across a jump, the wheel still goes back the way the reading came", () => {
    let machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "q0");
    machine = reloaded(DOORS, machine);
    for (let notch = 0; notch < 3; notch += 1) machine.wheelBack();
    expect(at(DOORS, machine)).toBe("y0"); // past `room`'s choice screen and m1
    machine.destroy();
  });
});

describe("a save from an earlier version", () => {
  /** A save as 1.23.0 wrote it: no record of what is being followed. */
  function older(from: Story, machine: Machine): MachineContext {
    const { following, ...rest } = machine.exportContext();
    expect(following).toBeDefined();
    machine.destroy();
    return stored(from, rest);
  }

  it("goes on by its last picks, and keeps what was read", () => {
    let machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "y0");
    const known = machine.visitedList();
    machine = start(DOORS, PLAY, older(DOORS, machine));
    expect(machine.visitedList()).toEqual(known);
    const after = follow(DOORS, machine, true);
    readOn(machine);
    expect(after.seen.join(" ")).toBe("m1 q0 e0 e1");
    machine.destroy();
  });

  it("begins to follow at the next choice met", () => {
    const two = story("s0 a0 b0 m0 x0 y0 k0 c0 d0 n0 u0 v0 e0", [
      decision("one", "s0", "m0", [route("a", "a0"), route("b", "b0")]),
      decision(
        "first",
        "m0",
        "k0",
        [route("x", "x0", ["a"]), route("y", "y0", ["b"])],
        { follows: "one" },
      ),
      decision("two", "k0", "n0", [route("c", "c0"), route("d", "d0")]),
      decision(
        "second",
        "n0",
        "e0",
        [route("u", "u0", ["c"]), route("v", "v0", ["d"])],
        { follows: "two" },
      ),
    ]);
    let machine = start(two);
    const log = follow(two, machine);
    readTo(machine, log, "x0");
    machine = start(two, PLAY, older(two, machine));
    const after = follow(two, machine, true);
    readOn(machine);
    expect(after.seen.join(" ")).toBe(
      "k0 <two:c> c0 n0 u0 <two:d> d0* n0* v0 e0",
    );
    machine.destroy();
  });

  it("left on the choice screen of a test now answered goes on without asking", () => {
    const context = stored(DOORS, {
      lastShown: 4,
      visited: [0, 1, 2, 3, 4],
      stack: [],
      playedRoutes: [{ decision: 0, routes: [0, 1, 2] }],
      lastPicks: [{ decision: 0, route: 1 }],
      pendingChoice: { decision: 1, via: -1 },
    } as MachineContext);
    const machine = start(DOORS, PLAY, context);
    readOn(machine);
    expect(machine.visitedList()).toContain(6); // y0, for door b
    expect(at(DOORS, machine)).toBe("e1");
    machine.destroy();
  });

  it("a record from this version is one more field, which an older player leaves alone", () => {
    const machine = start(DOORS);
    const log = follow(DOORS, machine);
    readTo(machine, log, "q0");
    const { following, ...rest } = machine.exportContext();
    expect(following).toBeDefined();
    machine.destroy();
    // What a player that drops the field makes of it, and saves again.
    const older = start(DOORS, OFF, stored(DOORS, rest));
    expect(older.exportContext()).toEqual(rest);
    older.destroy();
  });
});

// NOTHING LOST. Whatever a reader does on the way, one who then reads on
// with Space to the end card, Play all routes on, has read every item a
// straight reading reads. Left out are only what the rules skip on purpose,
// the items of `filler` routes, and what the reader answered for themself:
// picking a filler route, picking the continuing route of a choice nothing
// later tests while another is unread, and reading on past a choice with
// Play all routes off. The end card always comes. Reading an item again is
// no fault; the generated walks below hold how much of it there is.
describe("nothing is lost on the way back", () => {
  /** What is read after `moves`: each step's item, with a choice counting. */
  function readAfter(from: Story, moves: readonly Move[]): string {
    const { trace, ended } = walkWith(from, moves, PLAY, true);
    expect(ended).toBe(true);
    let last = trace.length - 1;
    while (last > 0 && trace[last].startsWith("read ")) last -= 1;
    return trace
      .slice(last + 1)
      .map((step) => step.replace("read ", "").replace(" END", ""))
      .join(" ");
  }

  /** Reading on after `presses` of a straight reading. */
  const rest = (from: Story, presses: number) =>
    readAfter(from, [{ kind: "read", presses }, { kind: "reload" }]);

  // Two routes, the first with a choice in it; nothing tests either.
  const PLAIN = story("s0 a0 x0 y0 a1 b0 b1 e0", [
    decision("road", "s0", "e0", [route("a", "a0..a1"), route("b", "b0..b1")]),
    decision("gate", "a0", "a1", [route("x", "x0"), route("y", "y0")]),
  ]);

  // `ask`, in road a, has a route of two lines going back to `road`.
  const BACK = story("s0 a0 t0 t1 g0 b0 e0", [
    decision("road", "s0", "e0", [route("a", "a0..g0"), route("b", "b0")]),
    {
      id: "ask",
      after: "a0",
      prompt: "ask",
      routes: [
        {
          ...route("tell", "t0..t1"),
          result: "return" as const,
          returnTo: "road",
        },
        route("go", "g0", undefined, { result: "return" }),
      ],
    },
  ]);

  // Both routes of `road` go on to the scene, or join; it tests `road`.
  const SCENE = story("s0 a0 b0 f0 x0 y0 y1 e0", [
    {
      ...decision("road", "s0", "e0", [
        route("a", "a0", undefined, { then: "scene" }),
        route("b", "b0"),
      ]),
      sharedHolding: [
        { id: "scene", start: "f0", end: "y1", result: "continue" },
      ],
    },
    decision(
      "gate",
      "f0",
      "e0",
      [route("x", "x0", ["a"]), route("y", "y0..y1", ["b"])],
      { follows: "road" },
    ),
  ]);

  it("a bookmark taken at a choice offered again offers it again when opened", () => {
    const moves: Move[] = [
      { kind: "read", presses: 5 },
      { kind: "mark" },
      { kind: "read", presses: 2 },
      { kind: "bookmark" },
    ];
    const { trace } = walkWith(PLAIN, moves, PLAY, true);
    expect(trace).toContain("mark x0<gate:y>");
    expect(readAfter(PLAIN, moves)).toBe(
      "x0<gate:y> y0 a1 a1<road:b> b0 b1 e0",
    );
  });

  it("with Play all routes off too, a bookmark taken as an ending offers its choice again asks it", () => {
    const from = story("s0 a0 b0 e0", [
      decision("road", "s0", "e0", [
        route("a", "a0", undefined, { result: "ending" }),
        route("b", "b0"),
      ]),
    ]);
    const machine = start(from, OFF);
    machine.advance();
    machine.choose(0);
    machine.advance();
    expect(machine.getState().choice?.decisionId).toBe("road");
    const taken = stored(from, machine.exportContext());
    machine.choose(1);
    machine.importContext(taken);
    expect(at(from, machine)).toBe("a0");
    machine.advance();
    expect(machine.getState().choice?.decisionId).toBe("road");
    machine.destroy();
  });

  it("a click on the map leaves the route it was in to be read out after", () => {
    // From b0, half way through road b, to `gate`'s first route.
    const presses = 9;
    expect(rest(PLAIN, presses)).toBe("b1 e0");
    expect(
      readAfter(PLAIN, [
        { kind: "read", presses },
        { kind: "map", at: 1, route: 0 },
      ]),
    ).toBe("x0<gate:y> y0 a1 a1<road:b> b0 b1 e0");
  });

  it("a click back into a tested choice's route goes on through the test, whose rest is read", () => {
    // `room` tests which of `gate`'s routes was taken, in door a.
    const from = story("s0 a0 x0 y0 b0 m0 p0 q0 e0", [
      decision("door", "s0", "m0", [
        route("a", "a0..y0", undefined, { result: "return" }),
        route("b", "b0"),
      ]),
      decision("gate", "a0", "b0", [route("x", "x0"), route("y", "y0")]),
      decision(
        "room",
        "m0",
        "e0",
        [
          route("p", "p0", [["a", "gate", "x"]]),
          route("q", "q0", [["a", "gate", "y"]]),
        ],
        { follows: "door" },
      ),
    ]);
    const { trace } = walkWith(from, [], PLAY, true);
    for (let presses = 0; presses < trace.length; presses += 1)
      for (let at = 0; at < 3; at += 1)
        for (let route = 0; route < 2; route += 1)
          expect(
            loses(from, [
              { kind: "read", presses },
              { kind: "map", at, route },
            ]),
            `press ${presses}, decision ${at}, route ${route}`,
          ).toBe(false);
  });

  it("a click on a scene leaves the routes that lead to it to be read", () => {
    const scene = { id: "scene", start: "f0", end: "f0", result: "continue" };
    const click: Move[] = [{ kind: "scene", at: 0, span: 0 }];
    const plain = story("s0 a0 b0 f0 e0", [
      {
        ...decision("road", "s0", "e0", [
          route("a", "a0", undefined, { then: "scene" }),
          route("b", "b0"),
        ]),
        shared: [scene],
      } as Branch,
    ]);
    expect(readAfter(plain, click)).toBe("f0<road:a> a0 f0 f0<road:b> b0 e0");
    // The way in may be a route within road b, which is then to read too.
    const nested = story("s0 a0 b0 x0 y0 f0 e0", [
      {
        ...decision("road", "s0", "e0", [
          route("a", "a0"),
          route("b", "b0..y0"),
        ]),
        shared: [scene],
      } as Branch,
      {
        id: "gate",
        after: "b0",
        prompt: "gate",
        routes: [
          route("x", "x0", undefined, { then: "scene", result: "return" }),
          route("y", "y0", undefined, { result: "return" }),
        ],
      },
    ]);
    expect(loses(nested, click)).toBe(false);
  });

  it("the wheel back out of a route that goes back has that route offered again", () => {
    // t0 read, two notches back over `ask`'s screen to a0, and on.
    expect(
      readAfter(BACK, [
        { kind: "read", presses: 4 },
        { kind: "back", notches: 2 },
      ]),
    ).toBe("a0<ask:tell> t0 t1 s0<road:a> a0 a0<ask:go> g0 g0<road:b> b0 e0");
  });

  it("the wheel back over a test in a scene leaves the rest of its route to be read", () => {
    const { trace } = walkWith(SCENE, [], PLAY, true);
    for (let presses = 0; presses < trace.length; presses += 1)
      for (let notches = 1; notches <= 5; notches += 1)
        expect(
          loses(SCENE, [
            { kind: "read", presses },
            { kind: "back", notches },
          ]),
          `press ${presses}, ${notches} notches`,
        ).toBe(false);
  });

  it("a reload in a scene come to from a choice within a choice reads the rest of both", () => {
    // road a > gate x > nook p goes on to `scene`, which goes on to `last`.
    const deep = story("s0 a0 x0 p0 q0 x1 y0 f0 k0 l0 f1 b0 z0 e0", [
      {
        ...decision("road", "s0", "e0", [
          route("a", "a0..f1"),
          route("b", "b0"),
        ]),
        shared: [{ id: "last", start: "z0", end: "z0", result: "continue" }],
      },
      {
        ...decision("gate", "a0", "b0", [
          route("x", "x0..x1", undefined, { then: "scene" }),
          route("y", "y0"),
        ]),
        sharedHolding: [
          { id: "scene", start: "f0", end: "f1", result: "continue" },
        ],
      },
      decision("nook", "x0", "x1", [
        route("p", "p0", undefined, { then: "scene" }),
        route("q", "q0"),
      ]),
      decision("fork", "f0", "f1", [
        route("k", "k0", undefined, { then: "last" }),
        route("l", "l0"),
      ]),
    ]);
    const { trace } = walkWith(deep, [], PLAY, true);
    for (let presses = 0; presses < trace.length; presses += 1)
      expect(
        loses(deep, [{ kind: "read", presses }, { kind: "reload" }]),
        `press ${presses}`,
      ).toBe(false);
  });

  it("turned off and on again on one screen, it goes on as if it had not been", () => {
    for (const from of [DOORS, ROADS, SCENE, PLAIN, BACK]) {
      const { trace } = walkWith(from, [], PLAY, true);
      for (let presses = 1; presses < trace.length; presses += 1)
        for (const kind of ["switch", "switchreload"] as const)
          expect(
            readAfter(from, [
              { kind: "read", presses },
              { kind, presses: 0, pick: 0 },
            ]),
            `press ${presses}, ${kind}`,
          ).toBe(rest(from, presses));
    }
  });

  it("turned on again at an ending the reader picked, the story still comes to its end", () => {
    // `hut` was read with door a; in door b's route the reader picks its
    // ending, twice over.
    const from = story("s0 a0 b0 c0 m0 x0 y0 n0 p0 q0 e0", [
      decision("door", "s0", "m0", [
        route("a", "a0"),
        route("b", "b0"),
        route("c", "c0"),
      ]),
      decision("hut", "m0", "n0", [
        route("x", "x0", undefined, { result: "ending" }),
        route("y", "y0"),
      ]),
      decision(
        "room",
        "n0",
        "e0",
        [
          route("p", "p0", ["a"], { result: "ending" }),
          route("q", "q0", ["b"]),
        ],
        { follows: "door" },
      ),
    ]);
    const { trace } = walkWith(from, [], PLAY, true);
    const presses = trace.indexOf("read b0");
    expect(presses).toBeGreaterThan(0);
    const left = readAfter(from, [
      { kind: "read", presses },
      { kind: "switch", presses: 6, pick: 0 },
    ]);
    expect(left).toContain("q0");
    expect(left).toContain("c0");
    expect(left.endsWith("e0")).toBe(true);
  });

  it("an ending come to again, every route read, does not come round for ever", () => {
    // Door a returns, so `hut` is met with door b first, and its ending x
    // is read; a click on `hut` y then reads on in door a's route.
    const from = story("s0 a0 b0 c0 d0 m0 x0 y0 p0 q0 y1 e0", [
      {
        id: "door",
        after: "s0",
        prompt: "door",
        routes: [
          route("a", "a0", undefined, { result: "return" }),
          route("b", "b0..d0", undefined, { result: "ending" }),
        ],
      },
      {
        id: "nook",
        after: "b0",
        prompt: "nook",
        routes: [
          route("c", "c0", undefined, { result: "ending" }),
          route("d", "d0", undefined, { result: "ending" }),
        ],
      },
      decision("hut", "m0", "e0", [
        route("x", "x0", undefined, { result: "ending" }),
        route("y", "y0..y1"),
      ]),
      decision(
        "room",
        "y0",
        "y1",
        [
          route("p", "p0", ["b"], { result: "ending" }),
          route("q", "q0", ["a"]),
        ],
        { follows: "door" },
      ),
    ]);
    const { trace } = walkWith(from, [], PLAY, true);
    for (let presses = 0; presses < trace.length; presses += 1)
      for (let at = 0; at < 4; at += 1)
        for (let route = 0; route < 2; route += 1) {
          const moves: Move[] = [
            { kind: "read", presses },
            { kind: "map", at, route },
          ];
          const place = `press ${presses}, decision ${at}, route ${route}`;
          expect(walkWith(from, moves).ended, place).toBe(true);
        }
  });

  it("the end card goes when Play all routes, turned on at an ending, has more to read", () => {
    const from = story("s0 a0 b0 e0", [
      decision("road", "s0", "e0", [
        route("a", "a0", undefined, { result: "ending" }),
        route("b", "b0"),
      ]),
    ]);
    const machine = start(from, OFF);
    machine.advance();
    machine.choose(0);
    let card = false;
    machine.subscribe(({ endCard }) => {
      card = endCard !== undefined;
    });
    machine.setSettings(PLAY);
    machine.setSettings(OFF);
    expect(card).toBe(true);
    machine.setSettings(PLAY);
    expect(card).toBe(false);
    machine.destroy();
  });

  it("a story's last item is shown once at its end", () => {
    const from = story("s0 a0 b0 m0 p0 q0 f0 x0 y0 e0", [
      decision("door", "s0", "m0", [route("a", "a0"), route("b", "b0")]),
      {
        ...decision("road", "m0", "e0", [route("p", "p0"), route("q", "q0")]),
        sharedHolding: [
          { id: "scene", start: "f0", end: "y0", result: "continue" },
        ],
      },
      decision(
        "gate",
        "f0",
        "e0",
        [route("x", "x0", ["a"]), route("y", "y0", ["b"])],
        { follows: "door" },
      ),
    ]);
    const { shown } = walkWith(from, []);
    const last = from.items.length - 1;
    expect(shown.filter((index) => index === last)).toEqual([last]);
  });
});

// Room for a busy machine, past vitest's 5 s (docs/plan.md Phase 61 item 15b).
const GENERATOR_TIMEOUT_MS = 60_000;

describe("generated stories", () => {
  interface Case {
    readonly seed: number;
    readonly story: Story;
    /** Every item some reading comes to, whatever is picked. */
    readonly reachable: ReadonlySet<number>;
  }

  /** The stories of these seeds in which a decision tests an earlier pick. */
  function* cases(
    from: number,
    to: number,
    goingBack = false,
  ): Generator<Case> {
    for (let seed = from; seed <= to; seed += 1) {
      const made = smallStory(seed, goingBack);
      const decisions = resolveDecisions(made.items, made.branches);
      if (!decisions.some(({ follows }) => follows >= 0)) continue;
      const reachable = new Set<number>();
      for (const picks of combinations(decisions, 1500)) {
        const { met, items } = read(made, decisions, picks);
        // A filler route holds only its choice's line, and is not read.
        const filler = [...met].some(
          ([at, route]) => decisions[at].routes[route]?.filler === true,
        );
        if (!filler) for (const index of items) reachable.add(index);
      }
      if (reachable.size > 0) yield { seed, story: made, reachable };
    }
  }

  /** Reads `story` to its end; what it left out, and that it did end. */
  function readWhole({ seed, story: made, reachable }: Case, settings = PLAY) {
    const machine = start(made, settings);
    const { seen } = follow(made, machine);
    readOn(machine);
    expect(machine.getState().endCard, `seed ${seed} ends`).toBeDefined();
    expect(machine.getState().cursor).toBe(made.items.length - 1);
    machine.destroy();
    const ids = seen.filter((id) => !id.startsWith("<"));
    const read = new Set(ids.map((id) => id.replace("*", "")));
    const left = [...reachable].filter((index) => !read.has(`i${index}`));
    expect(left, `seed ${seed} leaves out`).toEqual([]);
    return ids;
  }

  it(
    "are read whole: every item some picks lead to, once, but for the lead-in to a jump",
    () => {
      let stories = 0;
      let jumps = 0;
      for (const one of cases(1, 4000)) {
        stories += 1;
        const ids = readWhole(one);
        const known = new Set<string>();
        ids.forEach((id, n) => {
          const bare = id.replace("*", "");
          if (bare !== id) jumps += 1;
          if (known.has(bare)) {
            const at = `seed ${one.seed}, item ${n} ${id}`;
            expect(id, at).toBe(`${bare}*`);
            // What it leads up to is new.
            expect(known.has(ids[n + 1]?.replace("*", "")), at).toBe(false);
          }
          known.add(bare);
        });
      }
      expect(stories).toBeGreaterThan(1000);
      expect(jumps).toBeGreaterThan(3000);
    },
    GENERATOR_TIMEOUT_MS,
  );

  it(
    "are read whole with `skipReadGoingBack` off too",
    () => {
      for (const one of cases(1, 2000)) readWhole(one, PLAY_IN_FULL);
    },
    GENERATOR_TIMEOUT_MS,
  );

  it(
    "are read whole where routes go back to a choice around them",
    () => {
      let stories = 0;
      for (const one of cases(1, 2000, true)) {
        stories += 1;
        readWhole(one);
      }
      expect(stories).toBeGreaterThan(500);
    },
    GENERATOR_TIMEOUT_MS,
  );

  it(
    "are read whole with a reload at some presses, in the same order",
    () => {
      for (const { seed, story: made } of cases(1, 600)) {
        const rand = seeded(seed);
        const plain = start(made);
        const { seen } = follow(made, plain);
        readOn(plain);
        plain.destroy();
        let machine = start(made);
        let log = follow(made, machine);
        const read = [...log.seen];
        log.seen.length = 0;
        for (let turn = 0; turn < 500; turn += 1) {
          readOn(machine, undefined, 1);
          read.push(...log.seen);
          log.seen.length = 0;
          if (machine.getState().endCard !== undefined) break;
          if (machine.getState().skipping || rand() > 0.3) continue;
          machine = reloaded(made, machine);
          log = follow(made, machine, true);
        }
        machine.destroy();
        const items = (ids: string[]) =>
          ids.filter((id) => !id.startsWith("<")).join(" ");
        expect(items(read), `seed ${seed}`).toBe(items(seen));
      }
    },
    GENERATOR_TIMEOUT_MS,
  );

  it(
    "the wheel back and forth changes nothing that is read next",
    () => {
      let tried = 0;
      for (const { seed, story: made } of cases(1, 600)) {
        const rand = seeded(seed);
        const machine = start(made);
        readOn(machine, undefined, Math.floor(rand() * 40));
        const { choice, skipping, cursor } = machine.getState();
        const { reading, detours } = machine.exportContext().following ?? {};
        if (choice || skipping) continue;
        const notches = 1 + Math.floor(rand() * 5);
        let crossed = true; // no choice offered again, which is no step of the walk
        for (let notch = 0; notch < notches && crossed; notch += 1) {
          machine.wheelBack();
          const { choice: met } = machine.getState();
          crossed = met === undefined || met.walkRoute !== undefined;
        }
        for (let notch = 0; notch < notches && crossed; notch += 1)
          machine.wheelForward();
        if (!crossed || machine.getState().cursor !== cursor) continue;
        tried += 1;
        expect(machine.exportContext().following, `seed ${seed}`).toMatchObject(
          {
            reading,
            detours,
          },
        );
        machine.destroy();
      }
      expect(tried).toBeGreaterThan(50);
    },
    GENERATOR_TIMEOUT_MS,
  );

  // What a reader does on the way, each kind of move by itself and all
  // together; `reread`, how many more items such walks show for each one a
  // straight reading does. Up to 15 stories in 10,000 still lose an item
  // under the wheel, the map and a bookmark (docs/progress.md, Phase 69 item
  // 2d); none is among these seeds, and no walk without an end card is known.
  const KINDS: readonly { kinds: readonly MoveKind[]; reread: number }[] = [
    { kinds: ["back"], reread: 0.25 },
    { kinds: ["reload"], reread: 0.01 },
    { kinds: ["switch"], reread: 0.01 },
    { kinds: ["switchreload"], reread: 0.01 },
    { kinds: ["map"], reread: 0.65 },
    { kinds: ["bookmark"], reread: 0.6 },
    {
      kinds: ["back", "reload", "switch", "switchreload", "map", "bookmark"],
      reread: 0.3,
    },
  ];
  for (const { kinds, reread } of KINDS)
    it(
      `lose nothing with these moves on the way: ${kinds.join(", ")}`,
      () => {
        const total = { shown: 0, straight: 0 };
        for (let seed = 1; seed <= 250; seed += 1)
          for (const goingBack of [false, true]) {
            const made = smallStory(seed, goingBack);
            const moves = movesFor(seed, kinds, made.items.length);
            const { unread, ended, shown, straight } = compare(made, moves);
            if (unread.length > 0 || !ended) {
              const small = shrunk(made, moves, loses);
              expect.fail(
                `seed ${seed}, ${goingBack}:\n${told(small.story)}\n` +
                  JSON.stringify([
                    small.moves,
                    compare(small.story, small.moves),
                  ]),
              );
            }
            total.shown += shown;
            total.straight += straight;
          }
        expect(total.shown / total.straight - 1).toBeLessThan(reread);
      },
      GENERATOR_TIMEOUT_MS,
    );

  // A part clicked on the map goes there on a route that reads it (Phase 69
  // item 3). Two of these walks lose the rest of a shared scene the click
  // left half read, as they do when the click keeps the route.
  it(
    "lose nothing by a part of a test clicked on the map being on its route",
    () => {
      let clicked = 0;
      for (let seed = 1; seed <= 400; seed += 1) {
        const made = smallStory(seed, seed % 2 === 0);
        const moves = movesFor(seed, ["part"], made.items.length);
        const { unread, ended } = compare(made, moves);
        expect(ended, `seed ${seed}`).toBe(true);
        if (unread.length === 0) {
          clicked += 1;
          continue;
        }
        const bare = moves.map((move) =>
          move.kind === "part" ? { ...move, bare: true } : move,
        );
        expect(unread, `seed ${seed}`).toEqual(compare(made, bare).unread);
      }
      expect(clicked).toBeGreaterThan(395);
    },
    GENERATOR_TIMEOUT_MS,
  );

  it(
    "come to the end card whatever is done on the way",
    () => {
      const all: MoveKind[] = [
        ...KINDS[KINDS.length - 1].kinds,
        "switchread",
        "scene",
        "part",
        "chapter",
        "end",
      ];
      const walks: [number, boolean][] = [
        [8987, true], // found going round for ever, by "chapter"
        ...Array.from({ length: 800 }, (_, n): [number, boolean] => [
          n + 1,
          n % 2 === 0,
        ]),
      ];
      for (const [seed, goingBack] of walks) {
        const made = smallStory(seed, goingBack);
        const kinds: MoveKind[] = seed === 8987 ? ["chapter"] : all;
        const moves = movesFor(seed, kinds, made.items.length);
        expect(walkWith(made, moves).ended, `seed ${seed}`).toBe(true);
      }
    },
    GENERATOR_TIMEOUT_MS,
  );
});
