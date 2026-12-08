import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine, resolveDecisions } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// Between-only spans (docs/content-format.md, "Branches", `between`;
// docs/plan.md Phase 63 item 3): a pure choice's storylines each go on to
// one shared span, played only while another route of the decision is
// unplayed this pass. After the last route it is skipped, the route's own
// end acts and the choice closes past its region.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// intro d | a-1 a-2 | b-1 | c-1 c-2 c-3 | g-1 g-2 | join end
//  0    1 | 2   3   | 4   | 5   6   7   | 8   9   | 10   11
// (two storylines: no C, and g-1 at 5.) `d` off d, a pure choice: A, B
// (and C), each going on to `gap`, the between-only span g-1..g-2.
const THREE = [
  "intro",
  "d",
  "a-1",
  "a-2",
  "b-1",
  "c-1",
  "c-2",
  "c-3",
  "g-1",
  "g-2",
  "join",
  "end",
];
const TWO = THREE.filter((id) => !id.startsWith("c-"));
const A = 0;
const B = 1;
const C = 2;

function branches(routes: 2 | 3, between = true): readonly Branch[] {
  const all = [
    { id: "a", label: "A", start: "a-1", end: "a-2", then: "gap" },
    { id: "b", label: "B", start: "b-1", end: "b-1", then: "gap" },
    { id: "c", label: "C", start: "c-1", end: "c-3", then: "gap" },
  ];
  return [
    {
      id: "d",
      after: "d",
      prompt: "Which path first?",
      routes: all.slice(0, routes),
      shared: [
        {
          id: "gap",
          start: "g-1",
          end: "g-2",
          ...(between ? { between: true } : {}),
        },
      ],
    },
  ];
}

function machine(
  opts: {
    routes?: 2 | 3;
    settings?: MachineSettings;
    between?: boolean;
    resumeContext?: MachineContext;
  } = {},
) {
  const routes = opts.routes ?? 3;
  return createMachine({
    items: (routes === 3 ? THREE : TWO).map(image),
    branches: branches(routes, opts.between ?? true),
    settings: opts.settings ?? OFF,
    resumeContext: opts.resumeContext,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

/** The item ids a run of presses shows, a choice as `?d`. */
function readAll(m: M, ids: readonly string[], picks: number[] = []): string[] {
  const shown: string[] = [];
  for (let n = 0; n < 100; n += 1) {
    const before = m.getState();
    if (before.choice !== undefined) {
      shown.push(`?${before.choice.decisionId}`);
      const pick = picks.shift();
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

/** The completed routes of decision 0. */
function completed(m: M): readonly number[] {
  return (
    m.exportContext().completedRoutes?.find((set) => set.decision === 0)
      ?.routes ?? []
  );
}

describe("resolving `between`", () => {
  it("counts on a pure choice's `shared` span with no `then`", () => {
    const [d] = resolveDecisions(THREE.map(image), branches(3));
    expect(d.shared[0].between).toBe(true);
  });

  it("reads as false with a join, in `sharedHolding`, or with a `then`", () => {
    const joined = branches(3).map((branch) => ({
      ...branch,
      routes: branch.routes.map((route) =>
        route.id === "c" ? { ...route, then: undefined } : route,
      ),
      continuingRoute: "c",
      continueAt: "join",
    }));
    expect(
      resolveDecisions(THREE.map(image), joined)[0].shared[0].between,
    ).toBe(false);
    const holding = branches(3).map((branch) => ({
      ...branch,
      shared: undefined,
      sharedHolding: branch.shared,
    }));
    expect(
      resolveDecisions(THREE.map(image), holding)[0].shared[0].between,
    ).toBe(false);
    const own = branches(3).map((branch) => ({
      ...branch,
      shared: [
        ...(branch.shared ?? []).map((span) => ({ ...span, then: "coda" })),
        { id: "coda", start: "join", end: "join" },
      ],
    }));
    expect(resolveDecisions(THREE.map(image), own)[0].shared[0].between).toBe(
      false,
    );
  });
});

describe("Play all routes off: the scene plays between storylines", () => {
  it("two storylines: once between them, not after the last", () => {
    const m = machine({ routes: 2 });
    expect(readAll(m, TWO, [A, B])).toEqual([
      "d",
      "?d",
      "a-1",
      "a-2",
      "g-1",
      "g-2",
      "?d",
      "b-1",
      "join",
      "end",
    ]);
    // B completed at its own end, as a route without `then`.
    expect([...completed(m)].sort()).toEqual([A, B]);
    m.destroy();
  });

  it("three storylines in the reader's order: between each pair, not after the last", () => {
    const m = machine();
    expect(readAll(m, THREE, [C, A, B])).toEqual([
      "d",
      "?d",
      "c-1",
      "c-2",
      "c-3",
      "g-1",
      "g-2",
      "?d",
      "a-1",
      "a-2",
      "g-1",
      "g-2",
      "?d",
      "b-1",
      "join",
      "end",
    ]);
    m.destroy();
  });

  it("a storyline picked again from the re-offer does not count twice", () => {
    const m = machine({ routes: 2 });
    // A, then A again from the re-offer: B is still unplayed this pass.
    expect(readAll(m, TWO, [A, A, B])).toEqual([
      "d",
      "?d",
      "a-1",
      "a-2",
      "g-1",
      "g-2",
      "?d",
      "a-1",
      "a-2",
      "g-1",
      "g-2",
      "?d",
      "b-1",
      "join",
      "end",
    ]);
    m.destroy();
  });

  it("without `between` the span plays after the last storyline too (an older player)", () => {
    const m = machine({ routes: 2, between: false });
    expect(readAll(m, TWO, [A, B])).toEqual([
      "d",
      "?d",
      "a-1",
      "a-2",
      "g-1",
      "g-2",
      "?d",
      "b-1",
      "g-1",
      "g-2",
      "join",
      "end",
    ]);
    m.destroy();
  });

  it("the scene's last item is no ending: no end card there", () => {
    const m = machine({ routes: 2 });
    m.advance(); // d
    m.advance(); // the choice
    m.choose(A);
    m.advance(); // a-2
    m.advance(); // g-1
    m.advance(); // g-2
    expect(m.getState().cursor).toBe(TWO.indexOf("g-2"));
    expect(m.getState().endCard).toBeUndefined();
    m.destroy();
  });

  it("the story's end: everything seen, the end card says so", () => {
    const m = machine();
    readAll(m, THREE, [A, B, C]);
    expect(m.getState().cursor).toBe(THREE.indexOf("end"));
    expect(m.getState().endCard).toEqual({
      unseenRoutes: 0,
      otherUnseen: false,
      nextUnseen: false,
    });
    m.destroy();
  });
});

describe("Play all routes on: the scene plays between storylines, read each time", () => {
  it("two storylines: B (the shortest), the scene, A, then the join", () => {
    vi.useFakeTimers();
    const m = machine({ routes: 2, settings: ALL });
    expect(readAll(m, TWO)).toEqual([
      "d",
      "?d",
      "b-1",
      "g-1",
      "g-2",
      "?d",
      "a-1",
      "a-2",
      "join",
      "end",
    ]);
    m.destroy();
  });

  it("three storylines: the scene twice, never skipped as read already", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    const flips: boolean[] = [];
    m.onSkipChange((on) => flips.push(on));
    expect(readAll(m, THREE)).toEqual([
      "d",
      "?d",
      "b-1",
      "g-1",
      "g-2",
      "?d",
      "a-1",
      "a-2",
      "g-1",
      "g-2",
      "?d",
      "c-1",
      "c-2",
      "c-3",
      "join",
      "end",
    ]);
    expect(flips).toEqual([]);
    m.destroy();
  });
});

describe("a reload inside the scene", () => {
  for (const settings of [OFF, ALL]) {
    const mode = settings.playAllRoutes ? "on" : "off";
    it(`keeps the storyline that led in, offers the choice at its end, and the last storyline skips it (Play all routes ${mode})`, () => {
      vi.useFakeTimers();
      const m = machine({ routes: 2, settings });
      m.advance(); // d
      m.advance(); // the choice
      m.choose(A);
      m.advance(); // a-2
      m.advance(); // g-1
      expect(m.getState().cursor).toBe(TWO.indexOf("g-1"));
      const saved = m.exportContext();
      expect(saved.stack).toEqual([{ decision: 0, route: A }]);
      m.destroy();
      const again = machine({ routes: 2, settings, resumeContext: saved });
      expect(again.getState().cursor).toBe(TWO.indexOf("g-1"));
      expect(readAll(again, TWO, settings.playAllRoutes ? [] : [B])).toEqual([
        "g-2",
        "?d",
        "b-1",
        "join",
        "end",
      ]);
      again.destroy();
    });
  }

  it("a reload on the last storyline's end skips the scene", () => {
    const m = machine({ routes: 2 });
    readAll(m, TWO, [A]); // stops at the re-offer
    m.choose(B);
    expect(m.getState().cursor).toBe(TWO.indexOf("b-1"));
    const saved = m.exportContext();
    m.destroy();
    const again = machine({ routes: 2, resumeContext: saved });
    expect(readAll(again, TWO)).toEqual(["join", "end"]);
    again.destroy();
  });
});

/** A screen as a round trip compares it: the item, the choice, the frames. */
function screenOf(m: M): string {
  const state = m.getState();
  const frames = m
    .exportContext()
    .stack.map((frame) => `${frame.decision}.${frame.route}`)
    .join(",");
  const choice = state.choice === undefined ? "" : " choice";
  return `item ${state.cursor}${choice} frames [${frames}]`;
}

describe("the wheel across a between span", () => {
  for (const settings of [OFF, ALL]) {
    const mode = settings.playAllRoutes ? "on" : "off";
    it(`a step back then forward comes back at every screen of the reading (Play all routes ${mode})`, () => {
      vi.useFakeTimers();
      const m = machine({ settings });
      const picks = settings.playAllRoutes ? [] : [C, A, B];
      const failures: string[] = [];
      let trips = 0;
      for (let n = 0; n < 100; n += 1) {
        const state = m.getState();
        const here = screenOf(m);
        const reOffer = state.choice?.autoPick?.backFromLabel !== undefined;
        if (!reOffer && state.cursor > 0) {
          m.wheelBack();
          const back = screenOf(m);
          m.wheelForward();
          const again = screenOf(m);
          trips += 1;
          const unread = again === back && state.choice !== undefined;
          if (again !== here && !unread)
            failures.push(`${here} -> back ${back} -> forward ${again}`);
        }
        const before = m.getState();
        if (before.choice !== undefined) {
          const pick = picks.shift();
          if (pick === undefined) m.advance();
          else m.choose(pick);
          continue;
        }
        m.advance();
        const after = m.getState();
        if (after.cursor === before.cursor && after.choice === undefined) break;
      }
      expect(failures).toEqual([]);
      expect(trips).toBeGreaterThan(10);
      m.destroy();
    });
  }

  it("back from the join walks the last storyline, not the scene it skipped, and forward comes back", () => {
    const m = machine({ routes: 2 });
    readAll(m, TWO, [A, B]);
    const join = TWO.indexOf("join");
    for (let n = 0; n < 10 && m.getState().cursor !== join; n += 1)
      m.wheelBack();
    expect(m.getState().cursor).toBe(join);
    m.wheelBack(); // the choice screen past the region, over B's end
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(m.getState().cursor).toBe(TWO.indexOf("b-1"));
    m.wheelBack(); // B's end
    expect(screenOf(m)).toBe(`item ${TWO.indexOf("b-1")} frames [0.${B}]`);
    m.wheelForward();
    m.wheelForward();
    expect(screenOf(m)).toBe(`item ${join} frames []`);
    m.destroy();
  });

  it("mid-pass, the walk forward from a storyline's end goes into the scene", () => {
    const m = machine({ routes: 2 });
    readAll(m, TWO, [A]); // stops at the re-offer over g-2
    m.wheelBack(); // g-2
    m.wheelBack(); // g-1
    m.wheelBack(); // a-2, A's end
    expect(screenOf(m)).toBe(`item ${TWO.indexOf("a-2")} frames [0.${A}]`);
    m.wheelForward();
    expect(m.getState().cursor).toBe(TWO.indexOf("g-1"));
    m.destroy();
  });
});

describe("`u` and a between span never read", () => {
  it("lands on the scene's items once the choice closed without it", () => {
    const m = machine({ routes: 2 });
    m.advance(); // d
    m.advance(); // the choice
    m.choose(A);
    m.jumpToUnseen(); // b-1: B entered, A and B played this pass
    expect(m.getState().cursor).toBe(TWO.indexOf("b-1"));
    m.advance(); // B's end skips the scene: the choice closes
    expect(m.getState().cursor).toBe(TWO.indexOf("join"));
    expect(m.getState().choice).toBeUndefined();
    const landed: number[] = [];
    for (let n = 0; n < 4; n += 1) {
      m.jumpToUnseen();
      landed.push(m.getState().cursor);
    }
    expect(landed).toContain(TWO.indexOf("g-1"));
    m.destroy();
  });

  it("from the scene `u` landed in, a wheel step back and forward comes back", () => {
    const m = machine({ routes: 2 });
    m.advance(); // d
    m.advance(); // the choice
    m.choose(A);
    m.jumpToUnseen(); // b-1
    m.advance(); // the choice closes: join
    for (let n = 0; n < 4 && m.getState().cursor !== 5; n += 1)
      m.jumpToUnseen();
    expect(m.getState().cursor).toBe(TWO.indexOf("g-1"));
    const here = screenOf(m);
    m.wheelBack();
    expect(screenOf(m)).not.toBe(here);
    m.wheelForward();
    expect(screenOf(m)).toBe(here);
    m.advance(); // g-2
    m.advance(); // the span's end: every route played, the choice closes
    expect(m.getState().cursor).toBe(TWO.indexOf("join"));
    expect(m.getState().choice).toBeUndefined();
    m.destroy();
  });
});

/**
 * From the screen on show, the wheel's forward steps up to the next item
 * (a choice screen on the way passed over), as item ids.
 */
function wheelToItem(m: M, ids: readonly string[]): string {
  m.wheelForward();
  if (m.getState().choice !== undefined) m.wheelForward();
  return ids[m.getState().cursor];
}

describe("the wheel after the pass, from a storyline the reader jumped into", () => {
  // Every storyline played this pass, so Space at a storyline's end skips
  // the scene: the wheel forward from there must go the same way.
  for (const how of ["enterAt", "goTo"] as const) {
    for (const settings of [OFF, ALL]) {
      const mode = settings.playAllRoutes ? "on" : "off";
      it(`${how} to the first storyline's end: forward goes past the scene, as Space does (Play all routes ${mode})`, () => {
        vi.useFakeTimers();
        const m = machine({ routes: 2, settings });
        const first = settings.playAllRoutes ? B : A; // play-all: shortest first
        const shown = readAll(m, TWO, settings.playAllRoutes ? [] : [A, B]);
        expect(shown.filter((id) => id === "g-1")).toHaveLength(1);
        const end = TWO.indexOf(first === A ? "a-2" : "b-1");
        if (how === "enterAt") m.enterAt(end);
        else m.goTo(end);
        expect(m.getState().cursor).toBe(end);
        const here = screenOf(m);
        // One notch forward and one back still come back.
        // (`goTo` keeps the frames as they were; the walk back opens the
        // item's own.)
        m.wheelForward();
        const next = screenOf(m);
        m.wheelBack();
        if (how === "enterAt") expect(screenOf(m)).toBe(here);
        else expect(m.getState().cursor).toBe(end);
        m.wheelForward();
        expect(screenOf(m)).toBe(next);
        m.wheelBack();
        expect(wheelToItem(m, TWO)).toBe("join");
        // And Space from the storyline's end, entered as a chapter is,
        // reads on to the join.
        m.enterAt(end);
        m.advance();
        expect(TWO[m.getState().cursor]).toBe("join");
        m.destroy();
      });
    }
  }

  it("after reading on from a scene `u` landed in, a jump to the first storyline's end walks past the scene", () => {
    const m = machine({ routes: 2 });
    m.advance(); // d
    m.advance(); // the choice
    m.choose(A);
    m.jumpToUnseen(); // b-1
    m.advance(); // join: the choice closed without the scene
    for (let n = 0; n < 4 && m.getState().cursor !== TWO.indexOf("g-1"); n += 1)
      m.jumpToUnseen();
    expect(m.getState().cursor).toBe(TWO.indexOf("g-1"));
    m.advance(); // g-2
    m.advance(); // the span's end closes the choice: join
    expect(TWO[m.getState().cursor]).toBe("join");
    const lead = m.exportContext().stack;
    expect(lead).toEqual([]);
    for (const route of [A, B]) {
      const end = TWO.indexOf(route === A ? "a-2" : "b-1");
      m.enterAt(end);
      expect(wheelToItem(m, TWO)).toBe("join");
    }
    m.destroy();
  });

  it("from the join after a scene `u` landed in, every screen the wheel walks back over comes back", () => {
    const m = machine({ routes: 2 });
    m.advance(); // d
    m.advance(); // the choice
    m.choose(A);
    m.jumpToUnseen(); // b-1
    m.advance(); // join
    for (let n = 0; n < 4 && m.getState().cursor !== TWO.indexOf("g-1"); n += 1)
      m.jumpToUnseen();
    m.advance(); // g-2
    m.advance(); // join
    const failures: string[] = [];
    for (let n = 0; n < 12 && m.getState().cursor > 0; n += 1) {
      const here = screenOf(m);
      const state = m.getState();
      m.wheelBack();
      const back = screenOf(m);
      m.wheelForward();
      const again = screenOf(m);
      const unread = again === back && state.choice !== undefined;
      if (again !== here && !unread)
        failures.push(`${here} -> back ${back} -> forward ${again}`);
      m.wheelBack();
      if (screenOf(m) === here) break;
    }
    expect(failures).toEqual([]);
    m.destroy();
  });
});

// intro d | a | n n1 n2 x y | g | end
//   0   1 | 2 | 3 4  5  6 7 | 8 |  9
// `d` off d, a pure choice: A, and B holding `inner` (off n, a pure
// choice: N1 going on to its returning span x, N2; its span y nothing
// names, so never read) whose close past y passes B's end; A and B go on
// to `gap`, the between-only span g.
const NESTED = ["intro", "d", "a", "n", "n1", "n2", "x", "y", "g", "end"];

function nestedClose(): readonly Branch[] {
  return [
    {
      id: "d",
      after: "d",
      prompt: "Which path first?",
      routes: [
        { id: "a", label: "A", start: "a", end: "a", then: "gap" },
        { id: "b", label: "B", start: "n", end: "y", then: "gap" },
      ],
      shared: [{ id: "gap", start: "g", end: "g", between: true }],
    },
    {
      id: "inner",
      after: "n",
      prompt: "Which?",
      routes: [
        { id: "n1", label: "N1", start: "n1", end: "n1", then: "x" },
        { id: "n2", label: "N2", start: "n2", end: "n2" },
      ],
      shared: [
        { id: "x", start: "x", end: "x", result: "return" },
        { id: "y", start: "y", end: "y" },
      ],
    },
  ];
}

describe("a nested pure choice whose close passes the end of the storyline holding it", () => {
  for (const settings of [OFF, ALL]) {
    const mode = settings.playAllRoutes ? "on" : "off";
    it(`reading skips the scene after the last storyline, and the wheel walks back the way reading came, after a reload too (Play all routes ${mode})`, () => {
      vi.useFakeTimers();
      const open = (resumeContext?: MachineContext) =>
        createMachine({
          items: NESTED.map(image),
          branches: nestedClose(),
          settings,
          autoAdvance: false,
          resumeContext,
        });
      const first = open();
      // A, the scene, B and both of its nested routes, the end.
      expect(readAll(first, NESTED, [A, B, 0, 1])).toEqual([
        "d",
        "?d",
        "a",
        "g",
        "?d",
        "n",
        "?inner",
        "n1",
        "x",
        "?inner",
        "n2",
        "end",
      ]);
      const n2 = NESTED.indexOf("n2");
      const end = `item ${NESTED.indexOf("end")} frames []`;
      // Back from the end, twice (the first walk into B makes B the way
      // into the scene), before and after a reload (which keeps no record
      // of how reading came): the choice screens the closes pass, over
      // n2, then n2 itself, never the scene reading skipped; forward comes
      // back.
      let m = first;
      for (let pass = 0; pass < 4; pass += 1) {
        if (pass === 2) {
          m = open(first.exportContext());
          first.destroy();
        }
        m.wheelBack();
        expect(m.getState().choice?.decisionId).toBe("d");
        expect(m.getState().cursor).toBe(n2);
        m.wheelBack();
        expect(m.getState().choice?.decisionId).toBe("inner");
        expect(m.getState().cursor).toBe(n2);
        m.wheelBack();
        expect(screenOf(m)).toBe(`item ${n2} frames [0.${B},1.1]`);
        m.wheelForward();
        m.wheelForward();
        m.wheelForward();
        expect(screenOf(m)).toBe(end);
      }
      m.destroy();
    });
  }
});
