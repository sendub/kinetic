import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine, resolveDecisions } from "./machine";
import type {
  Branch,
  Item,
  MachineContext,
  MachineSettings,
  RouteResult,
} from "./types";
import { DEFAULT_SETTINGS } from "./types";

// Shared spans that hold decisions (docs/content-format.md, "Branches";
// docs/plan.md Phase 61 item 12): a decision inside a span fires as a
// nested decision does, whichever route led into the span, and is ONE
// decision: its seen marks, last pick and played-this-pass state are its
// own. Under Play all routes the first route of a pass to reach the span
// reads it, its decisions' routes included; a later one skips through it,
// passing each decision inside as play-all passes one every route of
// which has played this pass.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// intro d | a-1 | b-1 | c-1 | s-1 n x-1 y-1 s-2 | k-1 | join end
//  0    1 | 2   | 3   | 4   | 5   6 7   8   9   | 10  | 11   12
// `d` off d: A and B going on to `scene`, C (the continuing route,
// joining at `join`); spans `scene` (s-1..s-2, "continue") and `coda`
// (k-1, "return"). `n` off n inside `scene`: X (an ending: the choice
// again), Y (the continuing route, joining at s-2).
const ITEMS = [
  "intro",
  "d",
  "a-1",
  "b-1",
  "c-1",
  "s-1",
  "n",
  "x-1",
  "y-1",
  "s-2",
  "k-1",
  "join",
  "end",
];
const D = 0;
const N = 1;
const A = 0;
const B = 1;
const C = 2;
const X = 0;
const Y = 1;
const S1 = 5;
const NA = 6;
const X1 = 7;
const Y1 = 8;
const S2 = 9;
const K1 = 10;
const JOIN = 11;

interface Shape {
  /** `n`'s `continueAt` (default s-2, inside the span). */
  nJoin?: string;
  /** The end of `scene` (default s-2). */
  sceneEnd?: string;
  /** X's `then`, if any. */
  xThen?: string;
  /** B's `then` (default `scene`). */
  bThen?: string;
  /** `coda`'s own `then`, if any. */
  codaThen?: string;
  /** `coda`'s result (default "return"). */
  coda?: RouteResult;
}

function branches(shape: Shape = {}): Branch[] {
  return [
    {
      id: "d",
      after: "d",
      prompt: "Which way?",
      routes: [
        { id: "a", label: "A", start: "a-1", end: "a-1", then: "scene" },
        {
          id: "b",
          label: "B",
          start: "b-1",
          end: "b-1",
          then: shape.bThen ?? "scene",
        },
        { id: "c", label: "C", start: "c-1", end: "c-1" },
      ],
      continuingRoute: "c",
      continueAt: "join",
      // Both in `sharedHolding` (since 1.16.0): `scene` holds `n`.
      sharedHolding: [
        {
          id: "scene",
          start: "s-1",
          end: shape.sceneEnd ?? "s-2",
          result: "continue",
        },
        {
          id: "coda",
          start: "k-1",
          end: "k-1",
          result: shape.coda ?? "return",
          ...(shape.codaThen === undefined ? {} : { then: shape.codaThen }),
        },
      ],
    },
    {
      id: "n",
      after: "n",
      prompt: "Which door?",
      routes: [
        {
          id: "x",
          label: "X",
          start: "x-1",
          end: "x-1",
          ...(shape.xThen === undefined ? {} : { then: shape.xThen }),
        },
        { id: "y", label: "Y", start: "y-1", end: "y-1" },
      ],
      continuingRoute: "y",
      continueAt: shape.nJoin ?? "s-2",
    },
  ];
}

function machine(
  opts: {
    settings?: MachineSettings;
    shape?: Shape;
    resumeContext?: MachineContext;
  } = {},
) {
  return createMachine({
    items: ITEMS.map(image),
    branches: branches(opts.shape),
    settings: opts.settings ?? OFF,
    resumeContext: opts.resumeContext,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

/** Read from the opening to `d`'s choice. */
function toChoice(m: M): void {
  m.advance(); // intro -> d
  m.advance(); // fires d
  expect(m.getState().choice?.decisionId).toBe("d");
}

/** Pick `route` at `d`, read into `scene` and up to `n`'s choice. */
function toInner(m: M, route: number): void {
  toChoice(m);
  m.choose(route);
  m.advance(); // into `scene`
  expect(m.getState().cursor).toBe(S1);
  m.advance(); // n
  m.advance(); // fires n
  expect(m.getState().choice?.decisionId).toBe("n");
}

function stack(m: M) {
  return m.exportContext().stack;
}

function completedAt(m: M, index: number): readonly number[] {
  return (
    m.exportContext().completedRoutes?.find((set) => set.decision === index)
      ?.routes ?? []
  );
}

/** Wheel back until a choice screen of `decision` is up. */
function wheelToChoice(m: M, decision: string): void {
  for (let n = 0; n < 40 && m.getState().choice?.decisionId !== decision; n++)
    m.wheelBack();
  expect(m.getState().choice?.decisionId).toBe(decision);
}

describe("resolving a span that holds a decision", () => {
  it("the span's decision encloses the decision it holds", () => {
    const [d, n] = resolveDecisions(ITEMS.map(image), branches());
    expect(n.parent).toBe(D);
    expect(n.holderSpan).toBe(0);
    expect(d.parent).toBe(-1);
    expect(d.holderSpan).toBe(-1);
  });

  it("a decision leaving the span holding it is dropped", () => {
    const table = branches({ sceneEnd: "x-1" });
    expect(resolveDecisions(ITEMS.map(image), table).map((d) => d.id)).toEqual([
      "d",
    ]);
  });

  it("a span's `then` names another span; one leading back into its span reads as absent", () => {
    const [d] = resolveDecisions(
      ITEMS.map(image),
      branches({ codaThen: "scene" }),
    );
    expect(d.shared[1].then).toEqual({ decision: D, span: 0 });
    const [, n] = resolveDecisions(
      ITEMS.map(image),
      branches({ xThen: "scene" }),
    );
    expect(n.routes[X].then).toBeUndefined();
    const [, inner] = resolveDecisions(
      ITEMS.map(image),
      branches({ xThen: "coda" }),
    );
    expect(inner.routes[X].then).toEqual({ decision: D, span: 1 });
  });
});

describe("Play all routes off: a decision inside a span", () => {
  it("fires inside the span, the route that led in still open under it", () => {
    const m = machine();
    toInner(m, A);
    expect(stack(m)).toEqual([{ decision: D, route: A }]);
    m.choose(X);
    expect(m.getState().cursor).toBe(X1);
    expect(stack(m)).toEqual([
      { decision: D, route: A },
      { decision: N, route: X },
    ]);
    m.advance(); // X ends: `n` again
    expect(m.getState().choice?.decisionId).toBe("n");
    m.choose(Y);
    m.advance(); // joins at s-2, in the span
    expect(m.getState().cursor).toBe(S2);
    expect(stack(m)).toEqual([{ decision: D, route: A }]);
    expect(completedAt(m, D)).toEqual([]);
    m.advance(); // the span's end, after `n` closed: "continue" joins
    expect(m.getState().cursor).toBe(JOIN);
    expect(completedAt(m, D)).toEqual([A]);
    expect(completedAt(m, N)).toEqual([X, Y]);
    m.destroy();
  });

  it("keeps one pick history whichever route entered the span", () => {
    const m = machine();
    toInner(m, A);
    m.choose(Y);
    m.advance(); // s-2
    m.advance(); // join
    wheelToChoice(m, "d");
    m.choose(B);
    m.advance(); // into `scene` from B
    expect(stack(m)).toEqual([{ decision: D, route: B }]);
    m.advance(); // n
    m.advance(); // fires n: Y's seen mark is the one A's reading left
    const choice = m.getState().choice;
    expect(choice?.decisionId).toBe("n");
    expect(choice?.routes.map((r) => r.seen)).toEqual([false, true]);
    expect(choice?.continueOption).toBe(true); // Y completed via A
    m.destroy();
  });

  it("a join past the span's end ends the span there", () => {
    const m = machine({ shape: { nJoin: "join", sceneEnd: "y-1" } });
    toInner(m, A);
    m.choose(Y);
    m.advance(); // past `scene`'s end: its "continue" acts at `d`
    expect(m.getState().cursor).toBe(JOIN);
    expect(completedAt(m, D)).toEqual([A]);
    expect(stack(m)).toEqual([]);
    m.destroy();
  });

  it("a route inside the span reaches a span of the decision holding it", () => {
    const m = machine({ shape: { xThen: "coda" } });
    toInner(m, A);
    m.choose(X);
    m.advance(); // into `coda`, a span of `d`
    expect(m.getState().cursor).toBe(K1);
    expect(stack(m)).toEqual([{ decision: N, route: X }]);
    m.advance(); // `coda`'s "return" acts at `d`
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(completedAt(m, N)).toEqual([X]);
    expect(completedAt(m, D)).toEqual([]); // A was left, not completed
    m.destroy();
  });

  it("a span's `then` goes on into another span, the route still the reader's", () => {
    const m = machine({ shape: { bThen: "coda", codaThen: "scene" } });
    toChoice(m);
    m.choose(B);
    m.advance(); // into `coda`
    expect(m.getState().cursor).toBe(K1);
    m.advance(); // `coda` goes on into `scene`
    expect(m.getState().cursor).toBe(S1);
    expect(stack(m)).toEqual([{ decision: D, route: B }]);
    m.advance(); // n
    m.advance(); // fires n
    m.choose(Y);
    m.advance(); // s-2
    m.advance(); // `scene` continues
    expect(m.getState().cursor).toBe(JOIN);
    expect(completedAt(m, D)).toEqual([B]);
    m.destroy();
  });
});

describe("the timeline through a span that holds a decision", () => {
  it("the wheel walks back through the inner decision's last pick to the route that led in", () => {
    const m = machine();
    toInner(m, A);
    m.choose(Y);
    m.advance(); // s-2
    m.advance(); // join
    const walked: string[] = [];
    for (let n = 0; n < 8; n += 1) {
      m.wheelBack();
      const state = m.getState();
      walked.push(
        state.choice === undefined
          ? ITEMS[state.cursor]
          : `${state.choice.decisionId}?${state.choice.walkRoute ?? ""}`,
      );
    }
    expect(walked).toEqual([
      "s-2",
      "y-1",
      `n?${Y}`,
      "n",
      "s-1",
      "a-1",
      `d?${A}`,
      "d",
    ]);
    m.destroy();
  });

  it("`u` lands inside the inner decision's unplayed route, the span's way in open", () => {
    const m = machine();
    toChoice(m);
    m.choose(C);
    m.advance(); // join
    wheelToChoice(m, "d");
    m.choose(A);
    m.advance(); // s-1
    m.advance(); // n
    m.advance(); // fires n
    m.choose(Y);
    m.advance(); // s-2
    m.advance(); // join
    m.jumpToUnseen(); // b-1, B never played
    expect(m.getState().cursor).toBe(3);
    m.jumpToUnseen(); // x-1: `n` was reached, so its routes count
    expect(m.getState().cursor).toBe(X1);
    expect(stack(m)).toEqual([
      { decision: D, route: B },
      { decision: N, route: X },
    ]);
    m.destroy();
  });

  it("a reload inside the inner decision's route keeps the way in", () => {
    const m = machine();
    toInner(m, B);
    m.choose(X);
    const saved = m.exportContext();
    m.destroy();
    const again = machine({ resumeContext: saved });
    expect(again.getState().cursor).toBe(X1);
    expect(stack(again)).toEqual([
      { decision: D, route: B },
      { decision: N, route: X },
    ]);
    again.advance(); // X ends: `n` again
    expect(again.getState().choice?.decisionId).toBe("n");
    again.choose(Y);
    again.advance(); // s-2
    again.advance(); // `scene` continues
    expect(again.getState().cursor).toBe(JOIN);
    expect(completedAt(again, D)).toEqual([B]);
    again.destroy();
  });

  it("a reload on the inner decision's choice reopens it", () => {
    const m = machine();
    toInner(m, A);
    const saved = m.exportContext();
    m.destroy();
    expect(saved.choice).toBe(N);
    const again = machine({ resumeContext: saved });
    expect(again.getState().cursor).toBe(NA);
    expect(again.getState().choice?.decisionId).toBe("n");
    again.choose(Y);
    expect(again.getState().cursor).toBe(Y1);
    expect(stack(again)).toEqual([
      { decision: D, route: A },
      { decision: N, route: Y },
    ]);
    again.destroy();
  });

  it("the end card at an inner ending counts the routes still unplayed", () => {
    const m = machine();
    toInner(m, A);
    m.choose(X);
    const card = m.getState().endCard;
    expect(card).toBeDefined();
    expect(card?.unseenRoutes).toBe(3); // B, C and Y
    m.destroy();
  });
});

/** Space through play-all from the opening, recording each offer. */
function playAll(m: M): string[] {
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
      offers.push(
        `${state.choice.decisionId}:${state.choice.routes[auto.routeIdx].label}${back}`,
      );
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

describe("Play all routes on: a decision inside a span", () => {
  it("the first entry plays the inner decision's routes; a later one skips through, passing it", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    expect(playAll(m)).toEqual(["d:A", "n:X", "n:Y<X", "d:B<A", "d:C<B"]);
    expect(completedAt(m, D)).toEqual([A, B, C]);
    expect(completedAt(m, N)).toEqual([X, Y]);
    expect(m.getState().cursor).toBe(12);
    m.destroy();
  });

  it("B's entry skips the span as read, `n` passed without a choice", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    toChoice(m);
    m.advance(); // A
    m.advance(); // s-1
    m.advance(); // n
    m.advance(); // fires n: X
    m.advance(); // x-1
    m.advance(); // `n` again: Y
    m.advance(); // y-1
    m.advance(); // s-2
    m.advance(); // `d` again: B
    expect(m.getState().choice?.autoPick?.routeIdx).toBe(B);
    m.advance(); // b-1
    m.advance(); // into `scene`, read already: skipping
    expect(m.getState().cursor).toBe(S1);
    expect(m.getState().readAgain).toBe(true);
    const cursors: number[] = [];
    for (let n = 0; n < 10 && m.getState().skipping; n += 1) {
      vi.advanceTimersByTime(DEFAULT_SETTINGS.skipDwellMs);
      cursors.push(m.getState().cursor);
      expect(m.getState().choice?.decisionId).not.toBe("n");
    }
    // n, then its join (every route of it played this pass), then the
    // span's end re-offers `d`.
    expect(cursors.slice(0, 2)).toEqual([NA, S2]);
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(m.getState().choice?.autoPick?.routeIdx).toBe(C);
    m.destroy();
  });

  it("a route inside the span naming a span of `d`: its end offers `n` again first", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, shape: { xThen: "coda" } });
    expect(playAll(m)).toEqual(["d:A", "n:X", "n:Y<X", "d:B<A", "d:C<B"]);
    const seen = new Set(m.visitedList());
    expect(ITEMS.map((_, i) => i).filter((i) => !seen.has(i))).toEqual([]);
    m.destroy();
  });

  it("a reload inside the inner route under Play all routes carries on the pass", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    toChoice(m);
    m.advance(); // A
    m.advance(); // s-1
    m.advance(); // n
    m.advance(); // fires n: X
    m.advance(); // x-1
    const saved = m.exportContext();
    m.destroy();
    const again = machine({ settings: ALL, resumeContext: saved });
    expect(again.getState().cursor).toBe(X1);
    expect(playAll(again)).toEqual(["n:Y<X", "d:B<A", "d:C<B"]);
    expect(completedAt(again, D)).toEqual([A, B, C]);
    again.destroy();
  });
});
