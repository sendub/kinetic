import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A span's end returns through the route that led in (docs/content-format.md,
// "Branches"; docs/plan.md Phase 61 item 13b). A route of a nested decision
// goes on into a span of the decision enclosing it, and that span holds a
// decision whose routes go on into another span of the enclosing decision.
// Under Play all routes the end of that second span walks outwards from the
// inner decision through the route that led into the span holding it, not
// through the span's own decision: the nested decision whose route led in
// is offered again for its unplayed routes before the enclosing decision's
// span acts.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// intro o | a-1 n x-1 y-1 a-2 | b-1 | s-1 h p-1 q-1 | k-1 | end
//  0    1 | 2   3 4   5   6   | 7   | 8   9 10  11  | 12  | 13
// `o` off o, a pure choice: A (holding `n`) and B; spans `scene` (s-1..q-1,
// in `sharedHolding`, holding `h`) and `coda` (k-1, "ending"). `n` off n
// inside A, a pure choice: X (then `scene`, the enclosing decision's span)
// and Y, whose close falls through to a-2. `h` off h inside `scene`, a pure
// choice: P and Q, both then `coda`, so `h` never closes inside `scene`.
const ITEMS = [
  "intro",
  "o",
  "a-1",
  "n",
  "x-1",
  "y-1",
  "a-2",
  "b-1",
  "s-1",
  "h",
  "p-1",
  "q-1",
  "k-1",
  "end",
];
const O = 0;
const N = 1;
const A = 0;
const B = 1;
const X = 0;
const Y = 1;
const K1 = 12;
const END = 13;

/** With `aThen`, A goes on into `scene` at its end too. */
function branches(aThen = false): readonly Branch[] {
  return [
    {
      id: "o",
      after: "o",
      prompt: "Which way?",
      routes: [
        {
          id: "a",
          label: "A",
          start: "a-1",
          end: "a-2",
          ...(aThen ? { then: "scene" } : {}),
        },
        { id: "b", label: "B", start: "b-1", end: "b-1" },
      ],
      sharedHolding: [{ id: "scene", start: "s-1", end: "q-1" }],
      shared: [{ id: "coda", start: "k-1", end: "k-1" }],
    },
    {
      id: "n",
      after: "n",
      prompt: "Which door?",
      routes: [
        { id: "x", label: "X", start: "x-1", end: "x-1", then: "scene" },
        { id: "y", label: "Y", start: "y-1", end: "y-1" },
      ],
    },
    {
      id: "h",
      after: "h",
      prompt: "Which stair?",
      routes: [
        { id: "p", label: "P", start: "p-1", end: "p-1", then: "coda" },
        { id: "q", label: "Q", start: "q-1", end: "q-1", then: "coda" },
      ],
    },
  ];
}

function machine(
  opts: {
    settings?: MachineSettings;
    resumeContext?: MachineContext;
    aThen?: boolean;
  } = {},
) {
  return createMachine({
    items: ITEMS.map(image),
    branches: branches(opts.aThen),
    settings: opts.settings ?? OFF,
    resumeContext: opts.resumeContext,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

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

describe("Play all routes: a span's end returns through the route that led in", () => {
  it("offers the nested decision whose route led into the holding span again", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    expect(playAll(m)).toEqual([
      "o:B",
      "o:A<B",
      "n:X",
      "h:P",
      "h:Q<P",
      "n:Y<Q",
    ]);
    expect(unseen(m)).toEqual([]);
    expect(m.getState().cursor).toBe(END);
    // Y's close fell through to a-2 inside A, which completed at its end.
    expect(completedAt(m, O)).toEqual([A, B]);
    expect(completedAt(m, N)).toContain(Y);
    m.destroy();
  });

  it("the re-offer stands over the span's end with the routes holding it open", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    playAll(m, (offer) => offer === "n:Y<Q");
    const state = m.getState();
    expect(state.choice?.decisionId).toBe("n");
    expect(state.cursor).toBe(K1);
    expect(m.exportContext().stack).toEqual([{ decision: O, route: A }]);
    m.destroy();
  });

  it("walks out through the route that led in this reading, though another route leading in was picked too", () => {
    vi.useFakeTimers();
    // A, the last pick at `o`, leads into `scene` as well; X led in.
    const m = machine({ settings: ALL, aThen: true });
    expect(playAll(m)).toEqual([
      "o:B",
      "o:A<B",
      "n:X",
      "h:P",
      "h:Q<P",
      "n:Y<Q",
    ]);
    expect(unseen(m)).toEqual([]);
    expect(m.getState().cursor).toBe(END);
    m.destroy();
  });

  it("a reload inside the holding span keeps the route that led in, though another leads in too", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, aThen: true });
    playAll(m, (offer) => offer === "h:P");
    const saved = m.exportContext();
    m.destroy();
    expect(saved.stack).toEqual([{ decision: N, route: X }]);
    const again = machine({ settings: ALL, aThen: true, resumeContext: saved });
    expect(playAll(again)).toEqual(["h:P", "h:Q<P", "n:Y<Q"]);
    expect(unseen(again)).toEqual([]);
    again.destroy();
  });

  it("a wheel notch back from that re-offer, though A leads into the holding span too, still goes out through X (item 13c)", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, aThen: true });
    playAll(m, (offer) => offer === "n:Y<Q");
    m.wheelBack(); // k-1, the end of `coda`
    expect(m.getState().cursor).toBe(K1);
    expect(m.getState().choice).toBeUndefined();
    expect(playAll(m)).toEqual(["n:Y<Q"]);
    expect(unseen(m)).toEqual([]);
    expect(m.getState().cursor).toBe(END);
    m.destroy();
  });

  it("the map's jump from that re-offer into the holding span keeps X, though A leads in too (item 13c)", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, aThen: true });
    playAll(m, (offer) => offer === "n:Y<Q");
    m.enterSpan(O, 1); // `scene` (spans resolve `shared` first)
    expect(m.exportContext().stack).toEqual([{ decision: N, route: X }]);
    m.destroy();
  });

  it("after a reload on that re-offer, a wheel notch back still goes out through X (item 13c)", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, aThen: true });
    playAll(m, (offer) => offer === "n:Y<Q");
    const saved = m.exportContext();
    m.destroy();
    const again = machine({ settings: ALL, aThen: true, resumeContext: saved });
    expect(again.getState().choice?.decisionId).toBe("n");
    again.wheelBack(); // k-1
    expect(again.getState().cursor).toBe(K1);
    expect(playAll(again)).toEqual(["n:Y<Q"]);
    expect(unseen(again)).toEqual([]);
    again.destroy();
  });

  it("a reload on that re-offer carries the pass on", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    playAll(m, (offer) => offer === "n:Y<Q");
    const saved = m.exportContext();
    m.destroy();
    expect(saved.choice).toBe(N);
    const again = machine({ settings: ALL, resumeContext: saved });
    expect(again.getState().choice?.decisionId).toBe("n");
    expect(again.getState().cursor).toBe(K1);
    expect(playAll(again)).toEqual(["n:Y"]);
    expect(unseen(again)).toEqual([]);
    expect(completedAt(again, O)).toEqual([A, B]);
    again.destroy();
  });
});

describe("Play all routes off: the span's result acts at once", () => {
  it("the second span's end offers the enclosing decision", () => {
    const m = machine();
    m.advance(); // o
    m.advance(); // fires o
    m.choose(A);
    m.advance(); // n
    m.advance(); // fires n
    m.choose(X);
    m.advance(); // into `scene`
    m.advance(); // h
    m.advance(); // fires h
    m.choose(0); // P
    m.advance(); // into `coda`
    expect(m.getState().cursor).toBe(K1);
    m.advance(); // `coda`'s "ending" acts at `o`
    expect(m.getState().choice?.decisionId).toBe("o");
    expect(completedAt(m, O)).toEqual([]);
    m.destroy();
  });
});
