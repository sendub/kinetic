import { afterEach, describe, expect, it, vi } from "vitest";
import { entryThumbSrc } from "../render/bookmarks";
import { playbackModeFor } from "../render/visual";
import { createMachine, visualIndexFor } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A picture that does not carry on (docs/plan.md Phase 61 item 2;
// docs/content-format.md "Text items"): with `carries: false` on an
// image, animation or video item, a `text` item after it never shows it
// and shows the picture before it on the reader's path instead, at a join
// and inside a route alike. With no picture before it on the path, the
// line shows the flagged picture after all.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };

afterEach(() => {
  vi.useRealTimers();
});

// idx id      type   role
//  0  intro   image
//  1  d       image  decision D's `after`
//  2  a-1     image  route A (continue)
//  3  a-card  image  carries false, A's end
//  4  b-1     text   route B (continue)
//  5  b-card  image  carries false, B's end
//  6  c-1     image  route C, D's continuing route
//  7  c-card  image  carries false
//  8  c-2     text   C's end: follows the card inside its route
//  9  join    text   D's continueAt
// 10  last    image
const SHAPE: readonly [string, "image" | "text" | "card"][] = [
  ["intro", "image"],
  ["d", "image"],
  ["a-1", "image"],
  ["a-card", "card"],
  ["b-1", "text"],
  ["b-card", "card"],
  ["c-1", "image"],
  ["c-card", "card"],
  ["c-2", "text"],
  ["join", "text"],
  ["last", "image"],
];
const ITEMS: readonly Item[] = SHAPE.map(([id, kind]) =>
  kind === "text"
    ? { id, type: "text", text: `${id} line` }
    : kind === "card"
      ? { id, type: "image", file: `${id}.jpg`, carries: false }
      : { id, type: "image", file: `${id}.jpg` },
);
const at = (id: string): number => SHAPE.findIndex(([name]) => name === id);

const BRANCHES: readonly Branch[] = [
  {
    id: "D",
    after: "d",
    prompt: "Which way?",
    routes: [
      { id: "a", label: "A", start: "a-1", end: "a-card", result: "continue" },
      { id: "b", label: "B", start: "b-1", end: "b-card", result: "continue" },
      { id: "c", label: "C", start: "c-1", end: "c-2" },
    ],
    continuingRoute: "c",
    continueAt: "join",
  },
];
const D_A = 0;
const D_B = 1;
const D_C = 2;

function machine(resumeContext?: MachineContext) {
  return createMachine({
    items: ITEMS,
    branches: BRANCHES,
    settings: OFF,
    resumeContext,
    autoAdvance: false, // one press is one step
  });
}

type M = ReturnType<typeof machine>;

/** Space until item `id` is on show, picking `picks` at each choice. */
function readTo(m: M, id: string, picks: Record<string, number>): void {
  const target = at(id);
  for (let guard = 0; m.getState().cursor !== target; guard += 1) {
    if (guard > 200) throw new Error(`never reached ${id}`);
    const choice = m.getState().choice;
    if (choice !== undefined) {
      const pick = picks[choice.decisionId];
      if (pick === undefined)
        throw new Error(`no pick for ${choice.decisionId}`);
      m.choose(pick);
    } else m.advance();
  }
}

/** The id of the item whose picture is on show. */
const shown = (m: M): string => ITEMS[m.visualIndex()].id;

describe("a flagged picture at a join", () => {
  it("is shown on its own item", () => {
    const m = machine();
    readTo(m, "a-card", { D: D_A });
    expect(shown(m)).toBe("a-card");
    m.destroy();
  });

  it("after a route ending on it the join shows the picture before it in the route", () => {
    const m = machine();
    readTo(m, "join", { D: D_A });
    expect(shown(m)).toBe("a-1");
    expect(ITEMS[m.visualIndexAt(at("join"))].id).toBe("a-1");
    m.destroy();
  });

  it("with no picture of the route's own before it the join shows the picture before the decision", () => {
    const m = machine();
    readTo(m, "b-1", { D: D_B });
    expect(shown(m)).toBe("d");
    readTo(m, "join", {});
    expect(shown(m)).toBe("d");
    m.destroy();
  });

  it("the wheel walking back onto the join shows the same picture", () => {
    const m = machine();
    readTo(m, "last", { D: D_B });
    m.wheelBack();
    expect(m.getState().cursor).toBe(at("join"));
    expect(shown(m)).toBe("d");
    m.wheelBack();
    expect(m.getState().cursor).toBe(at("b-card"));
    expect(shown(m)).toBe("b-card");
    m.destroy();
  });

  it("a reload at the join with the saved picks shows the same picture", () => {
    const m = machine();
    readTo(m, "join", { D: D_A });
    const saved = m.exportContext();
    m.destroy();
    const again = machine(saved);
    expect(again.getState().cursor).toBe(at("join"));
    expect(shown(again)).toBe("a-1");
    again.destroy();
  });

  it("a bookmark jump to the join follows the reader's picks", () => {
    const m = machine();
    readTo(m, "last", { D: D_B });
    m.goTo(at("join"));
    expect(shown(m)).toBe("d");
    m.destroy();
  });

  it("a bookmark thumbnail on the join shows the line's picture", () => {
    const m = machine();
    readTo(m, "last", { D: D_A });
    const src = entryThumbSrc({ itemId: "join" }, ITEMS, at("join"), (index) =>
      m.visualIndexAt(index),
    );
    expect(src).toBe("a-1.jpg");
    m.destroy();
  });
});

describe("a flagged picture inside a route", () => {
  it("the line after it in its route shows the picture before it", () => {
    const m = machine();
    readTo(m, "c-card", { D: D_C });
    expect(shown(m)).toBe("c-card");
    m.advance();
    expect(m.getState().cursor).toBe(at("c-2"));
    expect(shown(m)).toBe("c-1");
    m.advance();
    expect(m.getState().cursor).toBe(at("join"));
    expect(shown(m)).toBe("c-1");
    m.destroy();
  });

  it("array order skips it too, as a manifest without decisions reads", () => {
    expect(ITEMS[visualIndexFor(ITEMS, at("c-2"))].id).toBe("c-1");
    expect(ITEMS[visualIndexFor(ITEMS, at("join"))].id).toBe("c-1");
    // A media item is its own, flagged or not.
    expect(visualIndexFor(ITEMS, at("c-card"))).toBe(at("c-card"));
  });

  it("a bookmark thumbnail in array order skips it", () => {
    expect(entryThumbSrc({ itemId: "c-2" }, ITEMS, at("c-2"))).toBe("c-1.jpg");
  });
});

describe("a flagged picture with no picture before it", () => {
  const items: Item[] = [
    { id: "card", type: "image", file: "card.jpg", carries: false },
    { id: "l1", type: "text", text: "one" },
    { id: "p", type: "image", file: "p.jpg" },
    { id: "card2", type: "image", file: "card2.jpg", carries: false },
    { id: "l2", type: "text", text: "two" },
  ];

  it("the line shows the flagged picture after all, in array order", () => {
    expect(visualIndexFor(items, 1)).toBe(0);
    expect(visualIndexFor(items, 4)).toBe(2);
  });

  it("and on the reader's path", () => {
    const m = createMachine({ items, settings: OFF, autoAdvance: false });
    m.advance();
    expect(m.visualIndex()).toBe(0);
    m.advance();
    m.advance();
    m.advance();
    expect(m.visualIndex()).toBe(2);
    m.destroy();
  });

  it("with decisions too, the path holding no other picture", () => {
    const branched: Item[] = [
      { id: "card", type: "image", file: "card.jpg", carries: false },
      { id: "l1", type: "text", text: "one" },
      { id: "r1", type: "text", text: "route one" },
      { id: "r2", type: "text", text: "route two" },
      { id: "end", type: "image", file: "end.jpg" },
    ];
    const m = createMachine({
      items: branched,
      branches: [
        {
          id: "Q",
          after: "l1",
          prompt: "Which?",
          routes: [
            { id: "x", label: "X", start: "r1", end: "r1", result: "continue" },
            { id: "y", label: "Y", start: "r2", end: "r2" },
          ],
          continuingRoute: "y",
          continueAt: "end",
        },
      ],
      settings: OFF,
      autoAdvance: false,
    });
    m.advance();
    expect(m.visualIndex()).toBe(0);
    m.advance();
    m.choose(0);
    expect(m.getState().cursor).toBe(2);
    expect(m.visualIndex()).toBe(0);
    m.destroy();
  });
});

describe("a flagged picture is no chain head", () => {
  it("an animation flagged and followed by a line holds its loops, as with no line after it", () => {
    vi.useFakeTimers();
    // Loop time is 4000 ms; its text hold is 1500 ms.
    const animation = (carries?: boolean): Item => ({
      id: "anim",
      type: "animation",
      frames: Array.from({ length: 10 }, (_, i) => `anim.f${i}.jpg`),
      fps: 5,
      loopCount: 2,
      text: "short",
      ...(carries === undefined ? {} : { carries }),
    });
    const story = (carries?: boolean): Item[] => [
      animation(carries),
      { id: "l", type: "text", text: "next" },
      { id: "p", type: "image", file: "p.jpg" },
    ];
    const chained = createMachine({
      items: story(),
      settings: OFF,
      autoAdvance: true,
    });
    const flagged = createMachine({
      items: story(false),
      settings: OFF,
      autoAdvance: true,
    });
    vi.advanceTimersByTime(1500);
    expect(chained.getState().cursor).toBe(1); // a chain: its line's hold
    expect(flagged.getState().cursor).toBe(0); // still looping
    vi.advanceTimersByTime(2500);
    expect(flagged.getState().cursor).toBe(1); // fires at its loop time
    chained.destroy();
    flagged.destroy();
  });

  it("the stage plays it once, not looping under the line after it", () => {
    const card: Item = {
      id: "v",
      type: "video",
      file: "v.mp4",
      poster: "v.poster.jpg",
      durationSeconds: 4,
      carries: false,
    };
    const line: Item = { id: "l", type: "text", text: "next" };
    expect(playbackModeFor(card, line, false, "advance", 0, 1)).toBe(
      "loop-once",
    );
    const { carries: _, ...carried } = card as Item & { carries?: boolean };
    expect(playbackModeFor(carried as Item, line, false, "advance", 0, 1)).toBe(
      "loop-forever",
    );
  });
});
