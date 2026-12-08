import { describe, expect, it } from "vitest";
import { createMachine, resolveDecisions } from "../machine/machine";
import type { Branch, Chapter, Item } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import { chapterAt, chapterLeads, resolveChapters } from "./chapters";

// Chapters (docs/plan.md Phase 61 item 3, Phase 63 item 1): which the
// player keeps, what reading shows each start after, the one a place is in,
// and the landing a click on one makes (`Machine.enterAt`).

const line = (id: string): Item => ({ id, type: "text", text: id }) as Item;

//  open | pick | a1 a2 | b1 | (gap) | join after | fork | s1 | t1 | shared | tail
//  0      1      2  3    4    5       6    7       8      9    10   11       12
const ITEMS = [
  "open",
  "pick",
  "a1",
  "a2",
  "b1",
  "gap",
  "join",
  "after",
  "fork",
  "s1",
  "t1",
  "shared",
  "tail",
].map(line);
const BRANCHES: Branch[] = [
  {
    id: "first",
    after: "pick",
    prompt: "Which way?",
    routes: [
      { id: "a", label: "A", start: "a1", end: "a2" },
      { id: "b", label: "B", start: "b1", end: "b1", result: "continue" },
    ],
    continuingRoute: "a",
    continueAt: "join",
  },
  {
    id: "second",
    after: "fork",
    prompt: "And now?",
    routes: [
      { id: "s", label: "S", start: "s1", end: "s1", then: "together" },
      { id: "t", label: "T", start: "t1", end: "t1", then: "together" },
    ],
    shared: [
      { id: "together", start: "shared", end: "shared", result: "ending" },
    ],
  },
];
const at = (id: string) => ITEMS.findIndex((item) => item.id === id);

const chapter = (id: string, start: string, label = `Chapter ${id}`) => ({
  id,
  label,
  start,
});

function resolve(chapters: readonly unknown[]) {
  return resolveChapters({
    items: ITEMS,
    branches: BRANCHES,
    chapters: chapters as Chapter[],
  });
}

describe("resolveChapters: the ones the player shows", () => {
  it("keeps a chapter at any item, in story order of their starts, each with its index", () => {
    const kept = resolve([
      chapter("tail", "tail"),
      chapter("inspan", "shared"), // inside a shared span
      chapter("one", "open"),
      chapter("inroute", "a2"), // inside a route
      chapter("gap", "gap"), // in a region gap no route covers
    ]);
    expect(kept.map((c) => [c.index, c.id, c.start])).toEqual([
      [0, "one", 0],
      [1, "inroute", 3],
      [2, "gap", 5],
      [3, "inspan", 11],
      [4, "tail", 12],
    ]);
  });

  it("keeps two chapters with one label, one per route", () => {
    const kept = resolve([
      chapter("part-a", "a2", "Part 3"),
      chapter("part-b", "b1", "Part 3"),
    ]);
    expect(kept.map((c) => [c.id, c.label, c.start])).toEqual([
      ["part-a", "Part 3", 3],
      ["part-b", "Part 3", 4],
    ]);
  });

  it("no field, an empty one or one that is not a list: none", () => {
    expect(resolveChapters({ items: ITEMS })).toEqual([]);
    expect(resolve([])).toEqual([]);
    expect(
      resolveChapters({
        items: ITEMS,
        chapters: "x" as unknown as Chapter[],
      }),
    ).toEqual([]);
  });

  it("skips what it cannot use and shows the rest (the validator refuses these)", () => {
    const kept = resolve([
      chapter("one", "open"),
      chapter("one", "after"), // an id used before
      { id: "blank", label: "  ", start: "after" }, // a blank label
      chapter("lost", "nowhere"), // a start no item has
      chapter("again", "open"), // a start an earlier entry has
      null,
      { id: 3, label: "x", start: "tail" },
      chapter("three", "tail"),
    ]);
    expect(kept.map((c) => [c.index, c.id, c.start])).toEqual([
      [0, "one", 0],
      [1, "three", 12],
    ]);
  });

  it("gives each its leads", () => {
    const kept = resolve([chapter("join", "join"), chapter("pick", "pick")]);
    expect(kept.map((c) => [c.id, c.leads])).toEqual([
      ["pick", [0]],
      ["join", [3, 4, 5]],
    ]);
  });
});

describe("chapterLeads: what a forward step shows the start after", () => {
  const leads = chapterLeads(resolveDecisions(ITEMS, BRANCHES), ITEMS.length);
  const of = (id: string) => leads(at(id)).map((i) => ITEMS[i].id);

  it("the item before, by a plain step", () => {
    expect(of("open")).toEqual([]);
    expect(of("pick")).toEqual(["open"]);
    expect(of("a2")).toEqual(["a1"]); // inside a route
    expect(of("after")).toEqual(["join"]);
  });

  it("none for a route's first item (a pick enters it) nor after a decision's `after` item", () => {
    expect(of("a1")).toEqual([]);
    expect(of("b1")).toEqual([]);
    expect(of("s1")).toEqual([]);
    expect(of("t1")).toEqual([]);
  });

  it("a join: the continuing and `continue` routes' ends (and the item before)", () => {
    expect(of("join")).toEqual(["a2", "b1", "gap"]);
  });

  it("a shared span's first item: the ends of the routes whose `then` names it", () => {
    expect(of("shared")).toEqual(["s1", "t1"]);
  });

  it("past a pure choice's region: its routes' and spans' ends without `then`", () => {
    expect(of("tail")).toEqual(["shared"]);
  });

  it("a nested choice closing past its route's end goes on as that route's end", () => {
    //  o | d | r1a r1n | x | y | r2 | j
    //  0   1   2   3     4   5   6    7
    const items = ["o", "d", "r1a", "r1n", "x", "y", "r2", "j"].map(line);
    const branches: Branch[] = [
      {
        id: "outer",
        after: "d",
        prompt: "?",
        routes: [
          { id: "r1", label: "R1", start: "r1a", end: "y" },
          { id: "r2", label: "R2", start: "r2", end: "r2" },
        ],
        continuingRoute: "r1",
        continueAt: "j",
      },
      {
        id: "inner",
        after: "r1n",
        prompt: "?",
        routes: [
          { id: "x", label: "X", start: "x", end: "x" },
          { id: "y", label: "Y", start: "y", end: "y" },
        ],
      },
    ];
    const nested = chapterLeads(
      resolveDecisions(items, branches),
      items.length,
    );
    // R2 ends the story's reading of it (the choice again); the inner
    // pure choice closes past R1's end, which joins at j.
    expect(nested(7)).toEqual([4, 5]);
    expect(nested(6)).toEqual([]);
  });
});

describe("chapterAt: the chapter a place is in", () => {
  const chapters = resolve([
    chapter("two", "fork"),
    chapter("one", "pick"),
    chapter("in-b", "b1"),
  ]);
  const name = (id: string) => chapterAt(chapters, at(id))?.id ?? null;

  it("none before the first, none with no chapters", () => {
    expect(name("open")).toBeNull();
    expect(chapterAt([], 5)).toBeNull();
  });

  it("the last whose start is at or before the item in array order", () => {
    expect(name("pick")).toBe("one");
    expect(name("a2")).toBe("one");
    expect(name("b1")).toBe("in-b");
    expect(name("fork")).toBe("two");
    expect(name("tail")).toBe("two");
  });

  it("after a route's chapter, a later route and the line on name it too (array order)", () => {
    // `gap` and `join` follow b1 in the array: the chapter in route b.
    expect(name("gap")).toBe("in-b");
    expect(name("after")).toBe("in-b");
  });
});

describe("Machine.enterAt: a click on a chapter lands on its start", () => {
  const machine = () =>
    createMachine({
      items: ITEMS,
      branches: BRANCHES,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });

  it("on the main line: no open route, the reader's progress kept", () => {
    const m = machine();
    m.advance();
    m.advance(); // the first choice, opened by reading
    m.choose(1); // route b: b1
    m.advance(); // join
    m.advance(); // after
    m.advance(); // fork
    m.advance(); // the second choice
    m.choose(0); // route s: s1
    m.advance(); // the shared span
    const before = m.exportContext();
    expect(m.getState().cursor).toBe(at("shared"));
    expect(before.stack).not.toEqual([]);
    m.enterAt(at("join"));
    const state = m.getState();
    expect(state.cursor).toBe(at("join"));
    expect(state.choice).toBeUndefined();
    expect(m.arrival().kind).toBe("jump");
    expect(state.transition).toBe("nav"); // seen before
    const after = m.exportContext();
    expect(after.stack).toEqual([]);
    expect(after.visited).toEqual(expect.arrayContaining([...before.visited]));
    expect(after.playedRoutes).toEqual(before.playedRoutes);
    // The played-this-pass record keeps the decisions before the start.
    expect(after.passRoutes).toEqual([{ decision: 0, routes: [1] }]);
  });

  it("inside a route not read (Spoilers on): its frame open and played, and Space reads on in it", () => {
    const m = machine();
    m.advance();
    m.advance();
    m.choose(0); // route a: a1
    m.enterAt(at("b1"));
    const state = m.getState();
    expect(state.cursor).toBe(at("b1"));
    expect(state.transition).toBe("advance"); // new content: its media plays
    const ctx = m.exportContext();
    expect(ctx.stack).toEqual([{ decision: 0, route: 1 }]);
    expect(ctx.visited).toContain(at("b1"));
    expect(ctx.playedRoutes).toEqual([{ decision: 0, routes: [0, 1] }]);
    expect(ctx.lastPicks).toEqual([{ decision: 0, route: 1 }]);
    m.advance(); // b is a `continue` route: on to the join
    expect(m.getState().cursor).toBe(at("join"));
  });

  it("in a shared span: the route leading in opened, reading on to the span's end", () => {
    const m = machine();
    m.enterAt(at("shared"));
    expect(m.getState().cursor).toBe(at("shared"));
    expect(m.exportContext().stack).toEqual([{ decision: 1, route: 0 }]);
  });

  it("a place out of range does nothing", () => {
    const m = machine();
    m.enterAt(-1);
    m.enterAt(ITEMS.length);
    m.enterAt(1.5);
    expect(m.getState().cursor).toBe(0);
  });
});
