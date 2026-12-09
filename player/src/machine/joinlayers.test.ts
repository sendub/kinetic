import { describe, expect, it } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// Sprites over the reader's picture (docs/plan.md Phase 65 item 4b;
// docs/content-format.md, "Sprites over the reader's picture"): after a
// join of routes that left different pictures, a text item's `layers`
// are drawn over the picture the reader's own route left
// (`visualIndexAt`), and the lines after it keep them until a picture
// item; `layersIndexAt` names that text item along the same path.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const eve = { file: "eve.png", x: 360, y: 40, width: 240, height: 500 };

// idx id     type          role
//  0  d      image         decision D's `after`
//  1  a-1    image         route A (continue)
//  2  b-1    image         route B, D's continuing route
//  3  j-1    text layers   D's continueAt: Eve arrives
//  4  j-2    text          N's `after`
//  5  r-1    text          N's route R (continue)
//  6  s-1    image         N's route S, N's continuing route
//  7  j-3    text layers=[]  N's continueAt: Eve leaves
//  8  pic    image
//  9  fin    text
const ITEMS: readonly Item[] = [
  { id: "d", type: "image", file: "d.jpg" },
  { id: "a-1", type: "image", file: "a.jpg" },
  { id: "b-1", type: "image", file: "b.jpg" },
  { id: "j-1", type: "text", text: "Eve arrives.", layers: [eve] },
  { id: "j-2", type: "text", text: "Pick again." },
  { id: "r-1", type: "text", text: "Stay." },
  { id: "s-1", type: "image", file: "s.jpg" },
  { id: "j-3", type: "text", text: "Eve leaves.", layers: [] },
  { id: "pic", type: "image", file: "pic.jpg" },
  { id: "fin", type: "text", text: "The end." },
];
const at = (id: string): number => ITEMS.findIndex((item) => item.id === id);

const BRANCHES: readonly Branch[] = [
  {
    id: "D",
    after: "d",
    prompt: "Which way?",
    routes: [
      { id: "a", label: "A", start: "a-1", end: "a-1", result: "continue" },
      { id: "b", label: "B", start: "b-1", end: "b-1" },
    ],
    continuingRoute: "b",
    continueAt: "j-1",
  },
  {
    id: "N",
    after: "j-2",
    prompt: "Stay or go?",
    routes: [
      { id: "r", label: "R", start: "r-1", end: "r-1", result: "continue" },
      { id: "s", label: "S", start: "s-1", end: "s-1" },
    ],
    continuingRoute: "s",
    continueAt: "j-3",
  },
];

function machine(resumeContext?: MachineContext) {
  return createMachine({
    items: ITEMS,
    branches: BRANCHES,
    settings: OFF,
    resumeContext,
    autoAdvance: false,
  });
}

type M = ReturnType<typeof machine>;

function readTo(m: M, id: string, picks: Record<string, number>): void {
  const target = at(id);
  for (let guard = 0; m.getState().cursor !== target; guard += 1) {
    if (guard > 100) throw new Error(`never reached ${id}`);
    const choice = m.getState().choice;
    if (choice !== undefined) m.choose(picks[choice.decisionId] ?? 0);
    else m.advance();
  }
}

/** The picture on show and the text item whose layers go over it. */
const stack = (m: M): [string, string | null] => [
  ITEMS[m.visualIndex()].id,
  m.layersIndex() < 0 ? null : ITEMS[m.layersIndex()].id,
];

describe("a text item's layers over the reader's picture", () => {
  it("each route's picture is under the join's sprites, and the lines after keep them", () => {
    for (const [pick, picture] of [
      [0, "a-1"],
      [1, "b-1"],
    ] as const) {
      const m = machine();
      readTo(m, "j-1", { D: pick });
      expect(stack(m)).toEqual([picture, "j-1"]);
      m.advance();
      expect(stack(m)).toEqual([picture, "j-1"]);
      m.destroy();
    }
  });

  it("a nested route's first line keeps them; its own picture ends them", () => {
    const viaR = machine();
    readTo(viaR, "r-1", { D: 0, N: 0 });
    expect(stack(viaR)).toEqual(["a-1", "j-1"]);
    readTo(viaR, "j-3", {});
    // The nested join's empty list: the picture without sprites.
    expect(stack(viaR)).toEqual(["a-1", "j-3"]);
    viaR.destroy();

    const viaS = machine();
    readTo(viaS, "s-1", { D: 1, N: 1 });
    expect(stack(viaS)).toEqual(["s-1", null]);
    readTo(viaS, "j-3", {});
    expect(stack(viaS)).toEqual(["s-1", "j-3"]);
    viaS.destroy();
  });

  it("a picture item ends them", () => {
    const m = machine();
    readTo(m, "fin", { D: 0, N: 0 });
    expect(stack(m)).toEqual(["pic", null]);
    m.destroy();
  });

  it("a reload and the wheel back onto a line under them resolve the same stack", () => {
    const m = machine();
    readTo(m, "j-2", { D: 0 });
    const saved = m.exportContext();
    m.destroy();
    const again = machine(saved);
    expect(again.getState().cursor).toBe(at("j-2"));
    expect(stack(again)).toEqual(["a-1", "j-1"]);
    again.wheelBack();
    expect(again.getState().cursor).toBe(at("j-1"));
    expect(stack(again)).toEqual(["a-1", "j-1"]);
    again.wheelBack();
    expect(stack(again)).toEqual(["a-1", null]);
    again.destroy();
  });

  it("layersIndexAt answers for any item on the path now; a picture item has none", () => {
    const m = machine();
    readTo(m, "fin", { D: 1, N: 0 });
    expect(m.layersIndexAt(at("j-2"))).toBe(at("j-1"));
    expect(m.visualIndexAt(at("j-2"))).toBe(at("b-1"));
    expect(m.layersIndexAt(at("r-1"))).toBe(at("j-1"));
    expect(m.layersIndexAt(at("j-3"))).toBe(at("j-3"));
    expect(m.layersIndexAt(at("b-1"))).toBe(-1);
    expect(m.layersIndexAt(-1)).toBe(-1);
    expect(m.layersIndexAt(ITEMS.length)).toBe(-1);
    m.destroy();
  });
});
