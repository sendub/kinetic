import { describe, expect, it } from "vitest";
import { createMachine, visualIndexFor } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// The picture under a line follows the reader's path (docs/plan.md Phase 60
// item 9r; docs/content-format.md "Text items"): a `text` item shows the
// latest media item on the path the wheel walks back, so a join shows the
// picture the reader's route left on screen, not the last one in the item
// array.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };

// idx id     type   role
//  0  intro  image
//  1  d      image  decision D's `after`
//  2  a-1    image  route A (continue)
//  3  a-2    text   A's end
//  4  b-1    image  route B, then span `tail`
//  5  b-2    image
//  6  b-3    text   B's end
//  7  c-1    image  route C, D's continuing route
//  8  c-2    text   C's end
//  9  t-1    text   span `tail` (continue)
// 10  t-2    text   its end
// 11  join   text   D's continueAt
// 12  m      image  decision M's `after`
// 13  p-1    image  route P, M's continuing route; Q's `after`
// 14  x-1    image  Q's route X (continue)
// 15  y-1    image  Q's route Y, Q's continuing route
// 16  y-2    image  Y's end
// 17  p-2    text   Q's continueAt, P's end
// 18  s-1    image  M's route S (continue)
// 19  fin    text   M's continueAt
// 20  last   image
const SHAPE: readonly [string, "image" | "text"][] = [
  ["intro", "image"],
  ["d", "image"],
  ["a-1", "image"],
  ["a-2", "text"],
  ["b-1", "image"],
  ["b-2", "image"],
  ["b-3", "text"],
  ["c-1", "image"],
  ["c-2", "text"],
  ["t-1", "text"],
  ["t-2", "text"],
  ["join", "text"],
  ["m", "image"],
  ["p-1", "image"],
  ["x-1", "image"],
  ["y-1", "image"],
  ["y-2", "image"],
  ["p-2", "text"],
  ["s-1", "image"],
  ["fin", "text"],
  ["last", "image"],
];
const ITEMS: readonly Item[] = SHAPE.map(([id, type]) =>
  type === "text"
    ? { id, type, text: `${id} line` }
    : { id, type, file: `${id}.jpg` },
);
const at = (id: string): number => SHAPE.findIndex(([name]) => name === id);

const BRANCHES: readonly Branch[] = [
  {
    id: "D",
    after: "d",
    prompt: "Which way?",
    routes: [
      { id: "a", label: "A", start: "a-1", end: "a-2", result: "continue" },
      { id: "b", label: "B", start: "b-1", end: "b-3", then: "tail" },
      { id: "c", label: "C", start: "c-1", end: "c-2" },
    ],
    continuingRoute: "c",
    continueAt: "join",
    shared: [{ id: "tail", start: "t-1", end: "t-2", result: "continue" }],
  },
  {
    id: "M",
    after: "m",
    prompt: "Which door?",
    routes: [
      { id: "p", label: "P", start: "p-1", end: "p-2" },
      { id: "s", label: "S", start: "s-1", end: "s-1", result: "continue" },
    ],
    continuingRoute: "p",
    continueAt: "fin",
  },
  {
    id: "Q",
    after: "p-1",
    prompt: "Which stair?",
    routes: [
      { id: "x", label: "X", start: "x-1", end: "x-1", result: "continue" },
      { id: "y", label: "Y", start: "y-1", end: "y-2" },
    ],
    continuingRoute: "y",
    continueAt: "p-2",
  },
];
const D_A = 0;
const D_B = 1;
const D_C = 2;
const M_P = 0;
const M_S = 1;
const Q_X = 0;
const Q_Y = 1;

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

describe("the picture at a join is the reader's route's", () => {
  it("array order would show the last route's picture at the join", () => {
    // The rule the player had, and an older player keeps.
    expect(ITEMS[visualIndexFor(ITEMS, at("join"))].id).toBe("c-1");
    expect(ITEMS[visualIndexFor(ITEMS, at("t-1"))].id).toBe("c-1");
  });

  it("after route A the join shows A's last picture", () => {
    const m = machine();
    readTo(m, "a-2", { D: D_A });
    expect(shown(m)).toBe("a-1");
    m.advance();
    expect(m.getState().cursor).toBe(at("join"));
    expect(shown(m)).toBe("a-1");
    m.destroy();
  });

  it("after the continuing route C the join shows C's", () => {
    const m = machine();
    readTo(m, "join", { D: D_C });
    expect(shown(m)).toBe("c-1");
    m.destroy();
  });

  it("route B's span shows B's last picture on its lines, and the join after it too", () => {
    const m = machine();
    readTo(m, "t-1", { D: D_B });
    expect(shown(m)).toBe("b-2");
    m.advance();
    expect(m.getState().cursor).toBe(at("t-2"));
    expect(shown(m)).toBe("b-2");
    m.advance();
    expect(m.getState().cursor).toBe(at("join"));
    expect(shown(m)).toBe("b-2");
    m.destroy();
  });

  it("a nested join shows the nested route's picture, and the outer join after it", () => {
    const viaX = machine();
    readTo(viaX, "p-2", { D: D_A, M: M_P, Q: Q_X });
    expect(shown(viaX)).toBe("x-1");
    readTo(viaX, "fin", {});
    expect(shown(viaX)).toBe("x-1");
    viaX.destroy();

    const viaY = machine();
    readTo(viaY, "p-2", { D: D_A, M: M_P, Q: Q_Y });
    expect(shown(viaY)).toBe("y-2");
    readTo(viaY, "fin", {});
    expect(shown(viaY)).toBe("y-2");
    viaY.destroy();

    const viaS = machine();
    readTo(viaS, "fin", { D: D_A, M: M_S });
    expect(shown(viaS)).toBe("s-1");
    viaS.destroy();
  });

  it("a later pick at the same decision moves the join's picture with it", () => {
    const m = machine();
    readTo(m, "join", { D: D_A });
    expect(shown(m)).toBe("a-1");
    m.showChoice(0);
    m.choose(D_B, "map");
    readTo(m, "join", {});
    expect(shown(m)).toBe("b-2");
    m.destroy();
  });

  it("the wheel walking back onto the join shows the reader's route's picture", () => {
    const m = machine();
    readTo(m, "m", { D: D_B });
    m.wheelBack();
    expect(m.getState().cursor).toBe(at("join"));
    expect(shown(m)).toBe("b-2");
    m.wheelBack();
    expect(m.getState().cursor).toBe(at("t-2"));
    expect(shown(m)).toBe("b-2");
    m.destroy();
  });

  it("visualIndexAt answers for any item on the path now, not just the cursor", () => {
    const m = machine();
    readTo(m, "last", { D: D_A, M: M_P, Q: Q_Y });
    expect(ITEMS[m.visualIndexAt(at("join"))].id).toBe("a-1");
    expect(ITEMS[m.visualIndexAt(at("p-2"))].id).toBe("y-2");
    expect(ITEMS[m.visualIndexAt(at("fin"))].id).toBe("y-2");
    // A media item is its own; an index outside the manifest comes back.
    expect(m.visualIndexAt(at("s-1"))).toBe(at("s-1"));
    expect(m.visualIndexAt(-1)).toBe(-1);
    expect(m.visualIndexAt(ITEMS.length)).toBe(ITEMS.length);
    m.destroy();
  });
});

describe("a reload, a bookmark jump and no pick known", () => {
  it("a reload at the join with the saved picks shows the same picture", () => {
    const m = machine();
    readTo(m, "join", { D: D_B });
    expect(shown(m)).toBe("b-2");
    const saved = m.exportContext();
    m.destroy();
    const again = machine(saved);
    expect(again.getState().cursor).toBe(at("join"));
    expect(shown(again)).toBe("b-2");
    again.destroy();
  });

  it("a reload at a nested join with the saved picks shows the same picture", () => {
    const m = machine();
    readTo(m, "fin", { D: D_A, M: M_P, Q: Q_X });
    const saved = m.exportContext();
    m.destroy();
    const again = machine(saved);
    expect(shown(again)).toBe("x-1");
    again.wheelBack();
    expect(again.getState().cursor).toBe(at("p-2"));
    expect(shown(again)).toBe("x-1");
    again.destroy();
  });

  it("a bookmark jump to the join follows the reader's picks", () => {
    const m = machine();
    readTo(m, "last", { D: D_A, M: M_S });
    m.goTo(at("join"));
    expect(m.getState().cursor).toBe(at("join"));
    expect(shown(m)).toBe("a-1");
    m.destroy();
  });

  it("with no pick known the path is the wheel's: the longest route holding seen content", () => {
    // A load into the join with route A's lines seen and no picks saved.
    const onlyA = machine({
      lastShown: at("join"),
      visited: [0, 1, at("a-1"), at("a-2"), at("join")],
      stack: [],
      playedRoutes: [],
    });
    expect(onlyA.getState().cursor).toBe(at("join"));
    expect(shown(onlyA)).toBe("a-1");
    onlyA.destroy();

    // Every route seen, none picked: B is the longest.
    const all = machine({
      lastShown: at("join"),
      visited: SHAPE.map((_, index) => index).slice(0, at("join") + 1),
      stack: [],
      playedRoutes: [],
    });
    expect(shown(all)).toBe("b-2");
    // The wheel walks back the same way: B's span.
    all.wheelBack();
    expect(all.getState().cursor).toBe(at("t-2"));
    expect(shown(all)).toBe("b-2");
    all.destroy();
  });

  it("a jump into the middle with nothing seen behind it takes the story-order step back", () => {
    const m = machine({
      lastShown: at("fin"),
      visited: [0, at("fin")],
      stack: [],
      playedRoutes: [],
    });
    expect(m.getState().cursor).toBe(at("fin"));
    // No route of M holds seen content: the continuing route P, whose
    // join is Q's continuing route Y.
    expect(shown(m)).toBe("y-2");
    m.destroy();
  });
});

describe("a manifest without decisions keeps the array order", () => {
  it("a line shows the nearest earlier media item", () => {
    const items: Item[] = [
      { id: "p", type: "image", file: "p.jpg" },
      { id: "l1", type: "text", text: "one" },
      { id: "q", type: "image", file: "q.jpg" },
      { id: "l2", type: "text", text: "two" },
    ];
    const m = createMachine({ items, settings: OFF, autoAdvance: false });
    m.advance();
    expect(m.visualIndex()).toBe(0);
    m.advance();
    m.advance();
    expect(m.visualIndex()).toBe(2);
    expect(m.visualIndexAt(1)).toBe(0);
    m.destroy();
  });
});

// A decision opening at a join whose routes left different pictures
// (docs/plan.md Phase 60 item 9r2): the converter gives its later route's
// first line no repeat of a picture, so the line is a `text` item that
// shows the picture the reader's route through the earlier decision left.
//
// idx id     type   role
//  0  intro  image
//  1  d      image  decision D's `after`
//  2  a-1    image  route A (continue)
//  3  b-1    image  route B, D's continuing route
//  4  join   text   D's continueAt, decision N's `after`
//  5  p-1    image  N's route P (continue)
//  6  q-1    text   N's route Q, N's continuing route
//  7  fin    text   N's continueAt
//  8  last   image
const LATER: readonly [string, "image" | "text"][] = [
  ["intro", "image"],
  ["d", "image"],
  ["a-1", "image"],
  ["b-1", "image"],
  ["join", "text"],
  ["p-1", "image"],
  ["q-1", "text"],
  ["fin", "text"],
  ["last", "image"],
];
const LATER_ITEMS: readonly Item[] = LATER.map(([id, type]) =>
  type === "text"
    ? { id, type, text: `${id} line` }
    : { id, type, file: `${id}.jpg` },
);
const LATER_BRANCHES: readonly Branch[] = [
  {
    id: "D",
    after: "d",
    prompt: "Which coat?",
    routes: [
      { id: "a", label: "A", start: "a-1", end: "a-1", result: "continue" },
      { id: "b", label: "B", start: "b-1", end: "b-1" },
    ],
    continuingRoute: "b",
    continueAt: "join",
  },
  {
    id: "N",
    after: "join",
    prompt: "Where now?",
    routes: [
      { id: "p", label: "P", start: "p-1", end: "p-1", result: "continue" },
      { id: "q", label: "Q", start: "q-1", end: "q-1" },
    ],
    continuingRoute: "q",
    continueAt: "fin",
  },
];

describe("a later route's first line after a join of different pictures", () => {
  const laterAt = (id: string): number =>
    LATER.findIndex(([name]) => name === id);
  const later = (resumeContext?: MachineContext) =>
    createMachine({
      items: LATER_ITEMS,
      branches: LATER_BRANCHES,
      settings: OFF,
      resumeContext,
      autoAdvance: false,
    });
  const shownLater = (m: ReturnType<typeof later>): string =>
    LATER_ITEMS[m.visualIndex()].id;
  function readLater(
    m: ReturnType<typeof later>,
    id: string,
    picks: Record<string, number>,
  ): void {
    for (let guard = 0; m.getState().cursor !== laterAt(id); guard += 1) {
      if (guard > 50) throw new Error(`never reached ${id}`);
      const choice = m.getState().choice;
      if (choice !== undefined) m.choose(picks[choice.decisionId]);
      else m.advance();
    }
  }

  it("array order would show the first route's picture there", () => {
    expect(LATER_ITEMS[visualIndexFor(LATER_ITEMS, laterAt("q-1"))].id).toBe(
      "p-1",
    );
  });

  it("shows the picture the reader's route through the earlier decision left", () => {
    for (const [pick, picture] of [
      [0, "a-1"],
      [1, "b-1"],
    ] as const) {
      const m = later();
      readLater(m, "q-1", { D: pick, N: 1 });
      expect(shownLater(m)).toBe(picture);
      m.advance();
      expect(m.getState().cursor).toBe(laterAt("fin"));
      expect(shownLater(m)).toBe(picture);
      m.destroy();
    }
  });

  it("a reload there with the saved picks shows the same picture", () => {
    const m = later();
    readLater(m, "q-1", { D: 0, N: 1 });
    const saved = m.exportContext();
    m.destroy();
    const again = later(saved);
    expect(again.getState().cursor).toBe(laterAt("q-1"));
    expect(shownLater(again)).toBe("a-1");
    again.destroy();
  });
});
