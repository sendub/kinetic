import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A wheel step back then forward comes back to the same screen with the
// same open frames (docs/content-format.md, "The wheel's timeline";
// docs/plan.md Phase 61 item 13d). Each story below is a shape the
// validator accepts in which the walk once stuck, came back somewhere
// else, or opened frames reading never opened.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

interface Story {
  readonly items: readonly string[];
  readonly branches: readonly Branch[];
}

function route(
  id: string,
  start: string,
  end: string,
  more: Partial<Branch["routes"][number]> = {},
): Branch["routes"][number] {
  return { id, label: id, start, end, ...more };
}

// intro d | a-1 | b-1 | c-1 e f-1 g-1 c-2 | t-1 t-2 | end
//  0    1 | 2   | 3   | 4   5 6   7   8   | 9   10  | 11
// `way` off d: left (a-1, then `cellar`) and right (b-1, then `attic`).
// `cellar` (c-1..c-2) holds `door` off e and leads on into `attic`
// (t-1..t-2), which returns to `way`. `door`'s continuing route, front
// (f-1), joins at t-1, past `cellar`'s end: the first item of `attic`.
const HELD: Story = {
  items: ["intro", "d", "a-1", "b-1", "c-1", "e", "f-1", "g-1", "c-2"].concat([
    "t-1",
    "t-2",
    "end",
  ]),
  branches: [
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [
        route("left", "a-1", "a-1", { then: "cellar" }),
        route("right", "b-1", "b-1", { then: "attic" }),
      ],
      shared: [{ id: "attic", start: "t-1", end: "t-2", result: "return" }],
      sharedHolding: [
        { id: "cellar", start: "c-1", end: "c-2", then: "attic" },
      ],
    },
    {
      id: "door",
      after: "e",
      prompt: "Which door?",
      routes: [
        route("front", "f-1", "f-1"),
        route("back", "g-1", "g-1", { result: "return" }),
      ],
      continuingRoute: "front",
      continueAt: "t-1",
    },
  ],
};

// intro d | a-1 | b-1 | c-1 e f-1 g-1 w-1 c-2 | after end
//  0    1 | 2   | 3   | 4   5 6   7   8   9   | 10    11
// `way` off d: left and main (b-1), both into `cellar` (c-1..c-2), which
// holds `door` off e; main continues at `after`. `door`'s routes, front
// and back, both lead into `well` (w-1..c-2), which ends on the item that
// ends `cellar` and returns to `door`.
const NESTED: Story = {
  items: ["intro", "d", "a-1", "b-1", "c-1", "e", "f-1", "g-1", "w-1"].concat([
    "c-2",
    "after",
    "end",
  ]),
  branches: [
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [
        route("left", "a-1", "a-1", { then: "cellar" }),
        route("main", "b-1", "b-1", { then: "cellar" }),
      ],
      continuingRoute: "main",
      continueAt: "after",
      sharedHolding: [
        { id: "cellar", start: "c-1", end: "c-2", result: "continue" },
      ],
    },
    {
      id: "door",
      after: "e",
      prompt: "Which door?",
      routes: [
        route("front", "f-1", "f-1", { then: "well" }),
        route("back", "g-1", "g-1", { then: "well" }),
      ],
      shared: [{ id: "well", start: "w-1", end: "c-2", result: "return" }],
    },
  ],
};

// intro z | y-1 | x-1 | d | a-1 | b-1 | c-1 c-2 | end
//  0    1 | 2   | 3   | 4 | 5   | 6   | 7   8   | 9
// `stay` off z: stay (y-1), continuing at c-1, and away (x-1), which
// returns. c-1 is the first item of `cellar` (c-1..c-2), the span `way`
// off d leads into from left.
const FAR_SPAN: Story = {
  items: ["intro", "z", "y-1", "x-1", "d", "a-1", "b-1", "c-1", "c-2"].concat([
    "end",
  ]),
  branches: [
    {
      id: "stay",
      after: "z",
      prompt: "Stay or go?",
      routes: [
        route("stay", "y-1", "y-1"),
        route("away", "x-1", "x-1", { result: "return" }),
      ],
      continuingRoute: "stay",
      continueAt: "c-1",
    },
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [
        route("left", "a-1", "a-1", { then: "cellar" }),
        route("right", "b-1", "b-1"),
      ],
      shared: [{ id: "cellar", start: "c-1", end: "c-2", result: "return" }],
    },
  ],
};

// intro z | y-1 | x-1 | d | a-1 a-2 | b-1 | end
//  0    1 | 2   | 3   | 4 | 5   6   | 7   | 8
// As FAR_SPAN, but stay continues at a-1, the first item of `way`'s left.
const FAR_ROUTE: Story = {
  items: ["intro", "z", "y-1", "x-1", "d", "a-1", "a-2", "b-1", "end"],
  branches: [
    {
      id: "stay",
      after: "z",
      prompt: "Stay or go?",
      routes: [
        route("stay", "y-1", "y-1"),
        route("away", "x-1", "x-1", { result: "return" }),
      ],
      continuingRoute: "stay",
      continueAt: "a-1",
    },
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [route("left", "a-1", "a-2"), route("right", "b-1", "b-1")],
    },
  ],
};

// intro d | a-1 e | f-1 | g-1 | a-2 | b-1 | after
//  0    1 | 2   3 | 4   | 5   | 6   | 7   | 8
// `way` off d, a pure choice: left (a-1..a-2) and right (b-1). `door`
// off e inside left: front (f-1) continues at `after`, past left's end,
// and back (g-1) returns, so `way` is offered again over g-1.
const CASCADE: Story = {
  items: ["intro", "d", "a-1", "e", "f-1", "g-1", "a-2", "b-1", "after"],
  branches: [
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [route("left", "a-1", "a-2"), route("right", "b-1", "b-1")],
    },
    {
      id: "door",
      after: "e",
      prompt: "Which door?",
      routes: [
        route("front", "f-1", "f-1"),
        route("back", "g-1", "g-1", { result: "return" }),
      ],
      continuingRoute: "front",
      continueAt: "after",
    },
  ],
};

// intro d | a-1 e | g-1 | f-1 | a-2 | b-1 | c-1 c-2 | end
//  0    1 | 2   3 | 4   | 5   | 6   | 7   | 8   9   | 10
// `way` off d, a pure choice: left (a-1..a-2) and right (b-1); `door`
// off e inside left: back (g-1) and front (f-1), both into `cellar`
// (c-1..c-2), `way`'s span, which returns. Play all routes closes `door`
// at `cellar`'s end.
const CLOSE: Story = {
  items: ["intro", "d", "a-1", "e", "g-1", "f-1", "a-2", "b-1", "c-1"].concat([
    "c-2",
    "end",
  ]),
  branches: [
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [route("left", "a-1", "a-2"), route("right", "b-1", "b-1")],
      shared: [{ id: "cellar", start: "c-1", end: "c-2", result: "return" }],
    },
    {
      id: "door",
      after: "e",
      prompt: "Which door?",
      routes: [
        route("back", "g-1", "g-1", { then: "cellar" }),
        route("front", "f-1", "f-1", { then: "cellar" }),
      ],
    },
  ],
};

// intro d | a-1 | b-1 e f-1 g-1 | c-1 c-2 | after end
//  0    1 | 2   | 3   4 5   6   | 7   8   | 9     10
// `way` off d: left (a-1) and main (b-1..g-1), continuing at `after`.
// `door` off e inside main: front (f-1) and back (g-1), both into
// `cellar` (c-1..c-2), `way`'s ending span. Under Play all routes the
// end of `cellar` led into from inside main joins at `after`.
const LAST_SPAN: Story = {
  items: ["intro", "d", "a-1", "b-1", "e", "f-1", "g-1", "c-1", "c-2"].concat([
    "after",
    "end",
  ]),
  branches: [
    {
      id: "way",
      after: "d",
      prompt: "Which way?",
      routes: [route("left", "a-1", "a-1"), route("main", "b-1", "g-1")],
      continuingRoute: "main",
      continueAt: "after",
      shared: [{ id: "cellar", start: "c-1", end: "c-2", result: "ending" }],
    },
    {
      id: "door",
      after: "e",
      prompt: "Which door?",
      routes: [
        route("front", "f-1", "f-1", { then: "cellar" }),
        route("back", "g-1", "g-1", { then: "cellar" }),
      ],
    },
  ],
};

function machine(story: Story, settings: MachineSettings = OFF) {
  return createMachine({
    items: story.items.map(image),
    branches: story.branches,
    settings,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

/** The screen shown: the item or choice, and the open frames. */
function screen(m: M): string {
  const state = m.getState();
  const frames = m
    .exportContext()
    .stack.map((frame) =>
      "span" in frame
        ? `${frame.decision}s${frame.span}`
        : `${frame.decision}r${frame.route}`,
    )
    .join(",");
  return `${state.cursor}${state.choice ? `?${state.choice.decisionId}` : ""}[${frames}]`;
}

/**
 * Read the story to its end, picking `picks` in turn at each choice (the
 * auto-pick under Play all routes), recording each screen. With `trip`, a
 * wheel step back then forward at each screen first, recording where it
 * went wrong; a re-offer of Play all routes is left out, as the walk is in
 * story order, not reading order.
 */
function read(
  m: M,
  picks: readonly number[],
  trip: boolean,
): { screens: string[]; wrong: string[] } {
  const screens: string[] = [];
  const wrong: string[] = [];
  let pick = 0;
  for (let n = 0; n < 400 && screens.length < 80; n += 1) {
    const state = m.getState();
    const here = screen(m);
    const fresh = screens[screens.length - 1] !== here;
    if (fresh) screens.push(here);
    if (state.skipping) {
      vi.advanceTimersByTime(DEFAULT_SETTINGS.skipDwellMs);
      continue;
    }
    const reOffer = state.choice?.autoPick?.backFromLabel !== undefined;
    if (fresh && trip && !reOffer) {
      m.wheelBack();
      const back = screen(m);
      if (back === here && state.cursor !== 0)
        wrong.push(`back stays at ${here}`);
      else if (back !== here) {
        m.wheelForward();
        const again = screen(m);
        // A choice before any of its routes is read stands before an
        // unread item, which the wheel does not step onto.
        const unread = again === back && state.choice !== undefined;
        if (again !== here && !unread)
          wrong.push(`${here} > ${back} > ${again}`);
      }
    }
    const choice = m.getState().choice;
    if (choice !== undefined) {
      m.choose(choice.autoPick?.routeIdx ?? picks[pick++ % picks.length]);
      continue;
    }
    m.advance();
    const after = m.getState();
    if (after.cursor === state.cursor && after.choice === undefined) break;
  }
  return { screens, wrong };
}

/** Every pick sequence of `length` choices between the first two routes. */
function pickings(length: number): number[][] {
  return Array.from({ length: 2 ** length }, (_, n) =>
    Array.from({ length }, (_, bit) => (n >> bit) & 1),
  );
}

const STORIES: [string, Story][] = [
  ["a held decision joining past its span's end", HELD],
  ["two nested spans ending on one item", NESTED],
  ["a far join onto a span's first item", FAR_SPAN],
  ["a far join onto a route's first item", FAR_ROUTE],
  ["a nested join past the route's end", CASCADE],
  ["a choice closed at a span's end", CLOSE],
  ["an ending span led into from the continuing route", LAST_SPAN],
];

/** Read on from the opening, taking `picks` in turn at each choice. */
function readTo(m: M, picks: readonly number[], cursor: number): void {
  let pick = 0;
  for (let n = 0; n < 50 && screen(m) !== `${cursor}[${frames(m)}]`; n += 1) {
    if (m.getState().choice !== undefined) m.choose(picks[pick++]);
    else m.advance();
  }
  expect(m.getState().cursor).toBe(cursor);
  expect(m.getState().choice).toBeUndefined();
}

function frames(m: M): string {
  return screen(m)
    .replace(/^[^[]*\[/, "")
    .replace(/\]$/, "");
}

describe("the three shapes the walk went wrong in", () => {
  it("from a span's first item a held decision's far join reached, the walk steps back into its route", () => {
    const m = machine(HELD);
    readTo(m, [0, 0], 9); // left, into `cellar`; front joins at t-1
    expect(screen(m)).toBe("9[0r0]");
    m.wheelBack();
    expect(screen(m)).toBe("6[0r0,1r0]"); // f-1, inside front
    m.wheelForward();
    expect(screen(m)).toBe("9[0r0]");
    m.destroy();
  });

  it("past two spans ending on one item, the walk back and forward comes back past both", () => {
    const m = machine(NESTED);
    readTo(m, [1, 0, 1], 10); // main; front, then back, into `well`
    expect(screen(m)).toBe("10[]");
    // `door`, closed at `well`'s end, standing at c-2; `well` returns, so
    // the screen is drawn over `door`'s after item, e (docs/plan.md Phase
    // 63 item 12c).
    m.wheelBack();
    expect(screen(m)).toBe("5?door[0r1]");
    m.wheelForward();
    expect(screen(m)).toBe("10[]");
    m.wheelBack();
    m.wheelBack();
    expect(screen(m)).toBe("9[0r1,1r1]"); // c-2, in `well`, led into by back
    m.wheelForward();
    expect(screen(m)).toBe("5?door[0r1]");
    m.wheelForward();
    expect(screen(m)).toBe("10[]");
    m.destroy();
  });

  it("a far join onto a span's first item opens no frames on the walk back to it", () => {
    const m = machine(FAR_SPAN);
    readTo(m, [0], 7); // stay joins at c-1, no route open
    expect(screen(m)).toBe("7[]");
    m.wheelBack();
    expect(screen(m)).toBe("2[0r0]"); // y-1, inside stay
    m.wheelForward();
    expect(screen(m)).toBe("7[]");
    m.advance(); // c-2
    expect(screen(m)).toBe("8[]");
    m.destroy();
  });
});

describe("every screen of every reading comes back after a step back and forward", () => {
  for (const [name, story] of STORIES) {
    it(`${name}, Play all routes off`, () => {
      vi.useFakeTimers();
      for (const picks of pickings(3)) {
        const { screens, wrong } = read(machine(story), picks, true);
        expect(wrong, `picks ${picks}`).toEqual([]);
        expect(screens.length).toBeGreaterThan(4);
      }
    });

    it(`${name}, Play all routes on`, () => {
      vi.useFakeTimers();
      const plain = read(machine(story, ALL), [0], false);
      const { screens, wrong } = read(machine(story, ALL), [0], true);
      expect(wrong).toEqual([]);
      // Reading on from a walked-to screen plays its routes again as from
      // there (docs/plan.md Phase 22), so every screen of the plain reading
      // is still read.
      for (const shown of plain.screens) expect(screens).toContain(shown);
    });
  }
});

// intro ask | a | b-ask b1 b2 | tail
//   0    1  | 2 |   3   4  5 |  6
// `outer` off ask, a pure choice: A, and B holding `inner` (off b-ask, a
// pure choice: B1, B2), whose close past b2 passes B's end.
const CHAIN: Story = {
  items: ["intro", "ask", "a", "b-ask", "b1", "b2", "tail"],
  branches: [
    {
      id: "outer",
      after: "ask",
      prompt: "Which?",
      routes: [route("a", "a", "a"), route("b", "b-ask", "b2")],
    },
    {
      id: "inner",
      after: "b-ask",
      prompt: "Which?",
      routes: [route("b1", "b1", "b1"), route("b2", "b2", "b2")],
    },
  ],
};

// intro d | a | n m m1 m2 | c | x | tail
//   0   1 | 2 | 3 4 5  6  | 7 | 8 |  9
// `d` off d, a pure choice: A, and B (n..x) holding `n` off n: N0 (m..m2)
// holding `m` off m (a pure choice: M1, going on to `n`'s ending span x,
// and M2), and N2 (c), the continuing route, joining at tail, past B's end.
const FAR_CLOSE: Story = {
  items: ["intro", "d", "a", "n", "m", "m1", "m2", "c", "x", "tail"],
  branches: [
    {
      id: "d",
      after: "d",
      prompt: "Which?",
      routes: [route("a", "a", "a"), route("b", "n", "x")],
    },
    {
      id: "n",
      after: "n",
      prompt: "Which?",
      routes: [route("n0", "m", "m2"), route("n2", "c", "c")],
      shared: [{ id: "x", start: "x", end: "x" }],
      continuingRoute: "n2",
      continueAt: "tail",
    },
    {
      id: "m",
      after: "m",
      prompt: "Which?",
      routes: [route("m1", "m1", "m1", { then: "x" }), route("m2", "m2", "m2")],
    },
  ],
};

// intro d | a | p p1 p2 q q1 q2 | s | tail
//   0   1 | 2 | 3 4  5  6 7  8  | 9 |  10
// `d` off d, a pure choice: A, and B (p..q2) holding `p` off p (P1 going
// on to `d`'s span s, P2 continuing at q) and `q` off q (Q1 returning, Q2
// continuing at tail, past B's end). `q` is listed first, so its join
// into tail comes first in story order.
const TWO_WAYS: Story = {
  items: ["intro", "d", "a", "p", "p1", "p2", "q", "q1", "q2", "s", "tail"],
  branches: [
    {
      id: "q",
      after: "q",
      prompt: "Which?",
      routes: [
        route("q1", "q1", "q1", { result: "return" }),
        route("q2", "q2", "q2"),
      ],
      continuingRoute: "q2",
      continueAt: "tail",
    },
    {
      id: "d",
      after: "d",
      prompt: "Which?",
      routes: [route("a", "a", "a"), route("b", "p", "q2")],
      shared: [{ id: "s", start: "s", end: "s" }],
    },
    {
      id: "p",
      after: "p",
      prompt: "Which?",
      routes: [route("p1", "p1", "p1", { then: "s" }), route("p2", "p2", "p2")],
      continuingRoute: "p2",
      continueAt: "q",
    },
  ],
};

describe("the walk back past a region comes the way reading came (docs/plan.md Phase 63 item 8c)", () => {
  it("a nested pure choice closing past its holder's end: one screen per closing choice, both ways", () => {
    const m = machine(CHAIN);
    // A, then B and both of its nested routes: the closes pass both
    // choices unshown, onto tail.
    readTo(m, [0, 1, 0, 1], 6);
    m.wheelBack();
    expect(screen(m)).toBe("5?outer[]");
    m.wheelBack();
    expect(screen(m)).toBe("5?inner[0r1]");
    m.wheelBack();
    expect(screen(m)).toBe("5[0r1,1r1]");
    m.wheelForward();
    expect(screen(m)).toBe("5?inner[0r1]");
    m.wheelForward();
    expect(screen(m)).toBe("5?outer[]");
    m.wheelForward();
    expect(screen(m)).toBe("6[]");
    m.destroy();
  });

  it("past a route ending on a nested span's end, whose own step stops, the walk comes back by the join that passed it", () => {
    const first = machine(FAR_CLOSE);
    // A; B: N0, M1 into x (an ending: `n` offered again), then N2,
    // joining at tail past B's end, closing `d`.
    readTo(first, [0, 1, 0, 0, 1], 9);
    // A reload: nothing says how reading came.
    const m = createMachine({
      items: FAR_CLOSE.items.map(image),
      branches: FAR_CLOSE.branches,
      settings: OFF,
      autoAdvance: false,
      resumeContext: first.exportContext(),
    });
    first.destroy();
    m.wheelBack();
    expect(screen(m)).toBe("7?d[]"); // over c, not x
    m.wheelBack();
    expect(screen(m)).toBe("7[0r1,1r1]");
    m.wheelForward();
    m.wheelForward();
    expect(screen(m)).toBe("9[]");
    m.destroy();
  });

  it("of two ways that both follow the last picks, the walk comes back by the one reading came by", () => {
    const m = machine(TWO_WAYS);
    // A; B: P2 joins at q, Q2 joins at tail past B's end, closing `d`.
    readTo(m, [0, 1, 1, 1], 10);
    // `p`'s choice again from the map: P1 into s, whose end closes `d`.
    m.showChoice(2);
    m.choose(0);
    m.advance(); // s
    expect(screen(m)).toBe("9[2r0]");
    m.advance();
    expect(screen(m)).toBe("10[]");
    m.wheelBack();
    expect(screen(m)).toBe("9?d[]"); // over s, not over q2
    m.wheelBack();
    expect(screen(m)).toBe("9[2r0]");
    m.wheelForward();
    m.wheelForward();
    expect(screen(m)).toBe("10[]");
    m.destroy();
  });
});
