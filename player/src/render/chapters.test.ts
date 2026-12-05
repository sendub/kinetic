import { describe, expect, it } from "vitest";
import { createMachine, resolveDecisions } from "../machine/machine";
import type { Branch, Chapter, Item } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import { mergeProgress } from "./bookmarks";
import {
  chapterAt,
  chapterContext,
  onMainLine,
  resolveChapters,
} from "./chapters";

// Chapters (docs/plan.md Phase 61 item 3): which the player keeps, the one
// a place is in, and the context a click on one restores.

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

describe("onMainLine: in no decision's region", () => {
  const decisions = resolveDecisions(ITEMS, BRANCHES);
  it("the main line is before, between and after the regions", () => {
    const main = ITEMS.map((_, i) => i).filter((i) => onMainLine(decisions, i));
    // open pick | join after fork | tail (a pure choice's region runs to
    // its shared span's end; then its line carries on after it).
    expect(main.map((i) => ITEMS[i].id)).toEqual([
      "open",
      "pick",
      "join",
      "after",
      "fork",
      "tail",
    ]);
  });
});

describe("resolveChapters: the ones the player shows", () => {
  it("keeps chapters on the main line in order, each with its index and start", () => {
    expect(
      resolve([
        chapter("one", "open"),
        chapter("two", "join"),
        chapter("three", "tail"),
      ]),
    ).toEqual([
      { index: 0, id: "one", label: "Chapter one", start: 0 },
      { index: 1, id: "two", label: "Chapter two", start: 6 },
      { index: 2, id: "three", label: "Chapter three", start: 12 },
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
      chapter("inroute", "a2"), // inside a route
      chapter("inspan", "shared"), // inside a shared span
      chapter("ingap", "gap"), // in a region gap no route covers
      chapter("two", "fork"),
      chapter("back", "join"), // not after the chapter before
      null,
      { id: 3, label: "x", start: "tail" },
      chapter("three", "tail"),
    ]);
    expect(kept.map((c) => [c.index, c.id, c.start])).toEqual([
      [0, "one", 0],
      [1, "two", 8],
      [2, "three", 12],
    ]);
  });
});

describe("chapterAt: the chapter a place is in", () => {
  const chapters = resolve([chapter("one", "pick"), chapter("two", "fork")]);
  const at = (id: string) =>
    chapterAt(
      chapters,
      ITEMS.findIndex((item) => item.id === id),
    )?.id ?? null;

  it("none before the first, none with no chapters", () => {
    expect(at("open")).toBeNull();
    expect(chapterAt([], 5)).toBeNull();
  });

  it("the last whose start is at or before the item", () => {
    expect(at("pick")).toBe("one");
    expect(at("after")).toBe("one");
    expect(at("fork")).toBe("two");
    expect(at("tail")).toBe("two");
  });

  it("inside a route, the chapter holding its decision", () => {
    expect(at("a2")).toBe("one");
    expect(at("b1")).toBe("one");
    expect(at("t1")).toBe("two");
    expect(at("shared")).toBe("two");
  });
});

describe("chapterContext: a click continues from the chapter's start", () => {
  const decisions = resolveDecisions(ITEMS, BRANCHES);
  const machine = () =>
    createMachine({
      items: ITEMS,
      branches: BRANCHES,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });

  it("lands on the start with no open route, keeping the reader's progress", () => {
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
    expect(m.getState().cursor).toBe(11);
    expect(before.stack).not.toEqual([]);
    const at = 6; // join, the second chapter's start
    m.importContext(
      mergeProgress(chapterContext(before, at, decisions), before),
    );
    const state = m.getState();
    expect(state.cursor).toBe(at);
    expect(state.choice).toBeUndefined();
    const after = m.exportContext();
    expect(after.stack).toEqual([]);
    // The seen set and routes ever played stay the reader's.
    expect(after.visited).toEqual(expect.arrayContaining([...before.visited]));
    expect(after.playedRoutes).toEqual(before.playedRoutes);
  });

  it("plays the later decisions afresh: this pass keeps only those before the start", () => {
    const current = {
      lastShown: 12,
      visited: [0, 1, 4, 6, 7, 8, 9, 11, 12],
      stack: [],
      playedRoutes: [
        { decision: 0, routes: [1] },
        { decision: 1, routes: [0] },
      ],
      passRoutes: [
        { decision: 0, routes: [1] },
        { decision: 1, routes: [0] },
      ],
    };
    const restored = chapterContext(current, 6, decisions);
    expect(restored).toEqual({
      lastShown: 6,
      visited: [],
      stack: [],
      playedRoutes: [],
      completedRoutes: [],
      passRoutes: [{ decision: 0, routes: [1] }],
      lastPicks: [],
    });
    // An older context without the pass record reads its played routes.
    const older = { ...current, passRoutes: undefined };
    expect(chapterContext(older, 0, decisions).passRoutes).toEqual([]);
  });
});
