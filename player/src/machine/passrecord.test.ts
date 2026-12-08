import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// The played-this-pass record (docs/content-format.md, "Branches";
// docs/plan.md Phase 22, Phase 63 item 8b). A route entered afresh plays
// the decisions it holds as the first reading did: their records from an
// earlier reading of the route are dropped on entry, as a walked-to screen
// counts every decision after it as unplayed. And under Play all routes an
// ending route's or ending span's end never carries the reader past it to
// the decision's join, where the wheel's walk stops: with no route left
// unplayed this pass the choice is offered again over that end and the
// pass starts afresh there, as for a route going back (`returnTo`).

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

function machine(
  ids: readonly string[],
  branches: readonly Branch[],
  settings: MachineSettings,
) {
  return createMachine({
    items: ids.map(image),
    branches,
    settings,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

const STOP = -1;

/** The open frames as `decision.route`. */
function frames(m: M): string {
  return m
    .exportContext()
    .stack.map((frame) => `${frame.decision}.${frame.route}`)
    .join(",");
}

/** Where the reader stands: the item, the choice, the frames. */
function where(m: M, ids: readonly string[]): string {
  const state = m.getState();
  const choice =
    state.choice === undefined ? "" : ` ?${state.choice.decisionId}`;
  return `${ids[state.cursor]}${choice} [${frames(m)}]`;
}

/**
 * The item ids a run of presses shows, a choice as `?d` (`?d>n` with the
 * route play-all counts down to). A pick from `picks` answers a choice
 * (`STOP` ends the run there); with none left, play-all's auto-pick takes
 * it, or the run stops.
 */
function readAll(m: M, ids: readonly string[], picks: number[] = []): string[] {
  const shown: string[] = [];
  for (let n = 0; n < 200; n += 1) {
    const before = m.getState();
    if (before.choice !== undefined) {
      const auto = before.choice.autoPick?.routeIdx;
      shown.push(
        `?${before.choice.decisionId}${auto === undefined ? "" : `>${auto}`}`,
      );
      const pick = picks.shift();
      if (pick === STOP || (pick === undefined && auto === undefined)) break;
      if (pick === undefined)
        m.advance(); // play-all's auto-pick
      else m.choose(pick);
    } else m.advance();
    const after = m.getState();
    if (after.cursor === before.cursor && after.choice === undefined) break;
    if (after.choice === undefined && after.cursor !== before.cursor)
      shown.push(ids[after.cursor]);
  }
  return shown;
}

// intro ask | a-1 n-ask n1 n2-1 n2-2 a-end | c-1 c-2 c-3 | after end
//   0    1  |  2    3   4    5    6    7   |  8   9  10  |  11   12
// `outer` off `ask`: A (returning) holds `inner`, a pure choice off
// `n-ask` whose close falls through to `a-end`; C continues at `after`.
const NESTED = [
  "intro",
  "ask",
  "a-1",
  "n-ask",
  "n1",
  "n2-1",
  "n2-2",
  "a-end",
  "c-1",
  "c-2",
  "c-3",
  "after",
  "end",
];
const A = 0;
const C = 1;
const N1 = 0;
const N2 = 1;

function nested(): readonly Branch[] {
  return [
    {
      id: "outer",
      after: "ask",
      prompt: "Where?",
      routes: [
        { id: "a", label: "A", start: "a-1", end: "a-end", result: "return" },
        { id: "c", label: "C", start: "c-1", end: "c-3" },
      ],
      continuingRoute: "c",
      continueAt: "after",
    },
    {
      id: "inner",
      after: "n-ask",
      prompt: "Which?",
      routes: [
        { id: "n1", label: "N1", start: "n1", end: "n1", result: "return" },
        {
          id: "n2",
          label: "N2",
          start: "n2-1",
          end: "n2-2",
          result: "return",
        },
      ],
    },
  ];
}

describe("a route entered again plays its nested decisions afresh", () => {
  it("Play all routes off: the nested choice shows and re-offers as the first reading did", () => {
    const m = machine(NESTED, nested(), OFF);
    expect(readAll(m, NESTED, [A, N1, N2, A, N1, N2, C])).toEqual([
      "ask",
      "?outer",
      "a-1",
      "n-ask",
      "?inner",
      "n1",
      "?inner",
      "n2-1",
      "n2-2",
      "a-end",
      "?outer",
      // A again: the nested choice fires and re-offers as before.
      "a-1",
      "n-ask",
      "?inner",
      "n1",
      "?inner",
      "n2-1",
      "n2-2",
      "a-end",
      "?outer",
      "c-1",
      "c-2",
      "c-3",
      "after",
      "end",
    ]);
  });

  it("Play all routes on: a manual pick of the route again counts the nested choice down from its shortest route", () => {
    const m = machine(NESTED, nested(), ALL);
    // Play-all's own pass up to the re-offer after A.
    expect(readAll(m, NESTED, [A, N1, N2, STOP])).toEqual([
      "ask",
      "?outer>0",
      "a-1",
      "n-ask",
      "?inner>0",
      "n1",
      "?inner>1",
      "n2-1",
      "n2-2",
      "a-end",
      "?outer>1",
    ]);
    // The reader picks A again over play-all's C.
    m.choose(A);
    expect(where(m, NESTED)).toBe("a-1 [0.0]");
    expect(readAll(m, NESTED)).toEqual([
      "n-ask",
      "?inner>0",
      "n1",
      "?inner>1",
      "n2-1",
      "n2-2",
      "a-end",
      "?outer>1",
      "c-1",
      "c-2",
      "c-3",
      "after",
      "end",
    ]);
  });

  it("the wheel round trip on the nested choice's re-offer screens still holds", () => {
    const m = machine(NESTED, nested(), OFF);
    readAll(m, NESTED, [A, N1, N2, A, N1, STOP]);
    // N1 returns: its choice is drawn over its own `after` (item 12b).
    expect(where(m, NESTED)).toBe("n-ask ?inner [0.0]");
    m.wheelBack();
    const back = where(m, NESTED);
    expect(back).toBe("n1 [0.0,1.0]");
    m.wheelForward();
    expect(where(m, NESTED)).toBe("n-ask ?inner [0.0]");
    m.wheelBack();
    expect(where(m, NESTED)).toBe(back);
  });
});

// intro ask | a-1 | b-1 b-2 | c-1 c-2 c-3 | after end
//   0    1  |  2  |  3   4  |  5   6   7  |   8    9
// `pick` off `ask`: A returns, B is an ending, C continues at `after`.
const ENDING = [
  "intro",
  "ask",
  "a-1",
  "b-1",
  "b-2",
  "c-1",
  "c-2",
  "c-3",
  "after",
  "end",
];
const B = 1;
const LAST = 2;

function ending(): readonly Branch[] {
  return [
    {
      id: "pick",
      after: "ask",
      prompt: "Which?",
      routes: [
        { id: "a", label: "A", start: "a-1", end: "a-1", result: "return" },
        { id: "b", label: "B", start: "b-1", end: "b-2", result: "ending" },
        { id: "c", label: "C", start: "c-1", end: "c-3" },
      ],
      continuingRoute: "c",
      continueAt: "after",
    },
  ];
}

// intro ask | a-1 | b-1 | c-1 c-2 c-3 | s-1 s-2 | after end
//   0    1  |  2  |  3  |  4   5   6  |  7   8  |   9   10
// As above, but B goes on into `scene`, an ending shared span.
const SPAN = [
  "intro",
  "ask",
  "a-1",
  "b-1",
  "c-1",
  "c-2",
  "c-3",
  "s-1",
  "s-2",
  "after",
  "end",
];

function span(): readonly Branch[] {
  return [
    {
      id: "pick",
      after: "ask",
      prompt: "Which?",
      routes: [
        { id: "a", label: "A", start: "a-1", end: "a-1", result: "return" },
        { id: "b", label: "B", start: "b-1", end: "b-1", then: "scene" },
        { id: "c", label: "C", start: "c-1", end: "c-3" },
      ],
      shared: [{ id: "scene", start: "s-1", end: "s-2" }],
      continuingRoute: "c",
      continueAt: "after",
    },
  ];
}

/**
 * Play-all's whole pass, then a chapter jump into A (`enterAt`, which keeps
 * the decision's record: it comes before the item) and a wheel step on
 * from A's end onto the choice screen (drawn over `ask`, A being a
 * `"return"` route: item 12b), every route played this pass; the reader
 * picks B there.
 */
function pickAfterPass(ids: readonly string[], branches: readonly Branch[]) {
  const m = machine(ids, branches, ALL);
  expect(readAll(m, ids).slice(-2)).toEqual(["after", "end"]);
  m.enterAt(ids.indexOf("a-1"));
  m.wheelForward();
  const state = m.getState();
  expect(where(m, ids)).toBe("ask ?pick []");
  expect(state.choice?.walkRoute).toBe(LAST);
  expect(state.choice?.autoPick).toBeUndefined();
  m.choose(B);
  return m;
}

describe("Play all routes: an ending end with every route played this pass", () => {
  it("an ending route's end offers the choice again, the pass afresh, not the join", () => {
    const m = pickAfterPass(ENDING, ending());
    expect(where(m, ENDING)).toBe("b-1 [0.1]");
    m.advance();
    // The walk stops at the ending's last item; so does reading.
    m.wheelForward();
    expect(where(m, ENDING)).toBe("b-2 [0.1]");
    m.advance();
    expect(where(m, ENDING)).toBe("b-2 ?pick []");
    // The pass starts afresh: the countdown takes the shortest route.
    expect(m.getState().choice?.autoPick?.routeIdx).toBe(A);
    expect(m.getState().choice?.continueOption).toBe(true);
    expect(readAll(m, ENDING)).toEqual([
      "?pick>0",
      "a-1",
      "?pick>1",
      "b-1",
      "b-2",
      "?pick>2",
      "c-1",
      "c-2",
      "c-3",
      "after",
      "end",
    ]);
  });

  it("an ending shared span's end offers the choice again, the pass afresh, not the join", () => {
    const m = pickAfterPass(SPAN, span());
    m.advance();
    m.advance();
    expect(where(m, SPAN)).toBe("s-2 [0.1]");
    m.wheelForward();
    expect(where(m, SPAN)).toBe("s-2 [0.1]");
    m.advance();
    expect(where(m, SPAN)).toBe("s-2 ?pick []");
    expect(m.getState().choice?.autoPick?.routeIdx).toBe(A);
  });

  it("Play all routes off: the ending's end offers the choice, waiting", () => {
    const m = machine(ENDING, ending(), OFF);
    readAll(m, ENDING, [A, B, LAST]);
    m.enterAt(ENDING.indexOf("a-1"));
    m.wheelForward();
    m.choose(B);
    m.advance();
    m.advance();
    expect(where(m, ENDING)).toBe("b-2 ?pick []");
    expect(m.getState().choice?.autoPick).toBeUndefined();
  });
});

// intro ask | r1-1 r1-2 | r2-1 r2-2 | mid | s1 | s2 | tail
//   0    1  |  2    3   |  4    5   |  6  |  7 |  8 |  9
// `first` off `ask`: R1 returns, R2 continues at `mid`. `second` off
// `mid` is a pure choice whose close falls through to `tail`.
const LANDING = [
  "intro",
  "ask",
  "r1-1",
  "r1-2",
  "r2-1",
  "r2-2",
  "mid",
  "s1",
  "s2",
  "tail",
];
const R2 = 1;
const B2 = 1;
const S1 = 0;
const S2 = 1;

function landing(): readonly Branch[] {
  return [
    {
      id: "first",
      after: "ask",
      prompt: "First?",
      routes: [
        { id: "r1", label: "R1", start: "r1-1", end: "r1-2", result: "return" },
        { id: "r2", label: "R2", start: "r2-1", end: "r2-2" },
      ],
      continuingRoute: "r2",
      continueAt: "mid",
    },
    {
      id: "second",
      after: "mid",
      prompt: "Second?",
      routes: [
        { id: "s1", label: "S1", start: "s1", end: "s1", result: "return" },
        { id: "s2", label: "S2", start: "s2", end: "s2", result: "return" },
      ],
    },
  ];
}

// intro ask | b1 | b2 | x-1 x-2 | mid | s1 | s2 | tail
//   0    1  |  2 |  3 |  4   5  |  6  |  7 |  8 |  9
// As above, but `first`'s routes B1 (returning) and B2 (continuing) are
// one item each, and B1 goes on into `aside`, a returning shared span.
const SPANNED = [
  "intro",
  "ask",
  "b1",
  "b2",
  "x-1",
  "x-2",
  "mid",
  "s1",
  "s2",
  "tail",
];

function spanned(): readonly Branch[] {
  return [
    {
      id: "first",
      after: "ask",
      prompt: "First?",
      routes: [
        { id: "b1", label: "B1", start: "b1", end: "b1", then: "aside" },
        { id: "b2", label: "B2", start: "b2", end: "b2" },
      ],
      shared: [{ id: "aside", start: "x-1", end: "x-2", result: "return" }],
      continuingRoute: "b2",
      continueAt: "mid",
    },
    landing()[1],
  ];
}

describe("a `u` landing or a map span jump keeps only the records before it, as a chapter jump does", () => {
  it("Play all routes off: `u` into an unread route, then on to a later pure choice played this pass, shows it", () => {
    const m = machine(LANDING, landing(), OFF);
    expect(readAll(m, LANDING, [R2, S1, S2]).slice(-2)).toEqual(["s2", "tail"]);
    m.jumpToUnseen();
    expect(where(m, LANDING)).toBe("r1-1 [0.0]");
    // R1's end offers `first` again; R2 joins at `mid`, where `second`
    // fires as the first reading's did, not closed as played this pass.
    expect(readAll(m, LANDING, [R2, S2, S1])).toEqual([
      "r1-2",
      "?first",
      "r2-1",
      "r2-2",
      "mid",
      "?second",
      "s2",
      "?second",
      "s1",
      "tail",
    ]);
  });

  it("Play all routes on: `u` into an unread route, then on to a later pure choice played this pass, counts it down", () => {
    const m = machine(LANDING, landing(), OFF);
    readAll(m, LANDING, [R2, S1, S2]);
    m.setSettings(ALL);
    m.jumpToUnseen();
    expect(where(m, LANDING)).toBe("r1-1 [0.0]");
    expect(readAll(m, LANDING)).toEqual([
      "r1-2",
      "mid",
      "?second>0",
      "s1",
      "?second>1",
      "s2",
      "tail",
    ]);
  });

  it("the map's span jump: on to a later pure choice played this pass, shows it", () => {
    const m = machine(SPANNED, spanned(), OFF);
    readAll(m, SPANNED, [B2, S1, S2]);
    m.enterSpan(0, 0);
    expect(where(m, SPANNED)).toBe("x-1 [0.0]");
    expect(readAll(m, SPANNED, [B2, S1, S2])).toEqual([
      "x-2",
      "?first",
      "b2",
      "mid",
      "?second",
      "s1",
      "?second",
      "s2",
      "tail",
    ]);
  });

  it("the URL start lands as `u` does", () => {
    const first = machine(LANDING, landing(), OFF);
    readAll(first, LANDING, [R2, S1, S2]);
    const m = createMachine({
      items: LANDING.map(image),
      branches: landing(),
      settings: OFF,
      autoAdvance: false,
      resumeContext: first.exportContext(),
      startAt: LANDING.indexOf("r1-1"),
    });
    first.destroy();
    expect(where(m, LANDING)).toBe("r1-1 [0.0]");
    expect(readAll(m, LANDING, [R2, S1, S2])).toContain("?second");
  });
});
