import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine, resolveDecisions } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// Routes that go back (docs/content-format.md, "Branches", `returnTo`;
// docs/plan.md Phase 63 item 8): an outer choice of doors whose routes
// each open with a confirmation, "Go on" reading on and "Choose again"
// going back to the doors. The confirmation's "Choose again" route names
// the doors decision in `returnTo` (its `result` "return"): at its end the
// reader leaves the confirmation and the door, and the doors are offered
// again, drawn over their own item as first offered (item 12b) while the
// walk stands at Choose again's line. Unless a test says otherwise each
// "Choose again" is marked `filler` (Phase 64 item 3), which keeps the
// 1.18.0 rules: Play all routes never picks it, `u` and the end card
// leave it alone. The tests at the end leave the mark off.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// intro doors | red-ask red-go-1 red-go-2 red-back | blue-ask blue-go
//   0     1   |   2       3        4        5      |    6       7
// blue-back | green-1 green-2 | after end
//     8     |    9       10   |  11    12
// `doors` off item 1: red, blue and green; green the continuing route,
// red and blue "continue" there. Red and blue each open with a
// confirmation (a pure choice): "go" reads on to the door's end, "back"
// (one item) goes back to the doors.
const ONE = [
  "intro",
  "doors",
  "red-ask",
  "red-go-1",
  "red-go-2",
  "red-back",
  "blue-ask",
  "blue-go",
  "blue-back",
  "green-1",
  "green-2",
  "after",
  "end",
];
const at = (id: string) => ONE.indexOf(id);
const RED = 0;
const BLUE = 1;
const GREEN = 2;
const GO = 0;
const BACK = 1;

function confirm(
  door: string,
  go: [string, string],
  back: string,
  filler = true,
): Branch {
  return {
    id: `${door}-sure`,
    after: `${door}-ask`,
    prompt: "Open it?",
    routes: [
      { id: "go", label: "Go on", start: go[0], end: go[1] },
      {
        id: "back",
        label: "Choose again",
        start: back,
        end: back,
        result: "return",
        returnTo: "doors",
        ...(filler ? { filler: true } : {}),
      },
    ],
  };
}

function oneLevel(pure = false, filler = true): readonly Branch[] {
  return [
    {
      id: "doors",
      after: "doors",
      prompt: "Which door?",
      routes: [
        {
          id: "red",
          label: "Red door",
          start: "red-ask",
          end: "red-back",
          result: pure ? "return" : "continue",
        },
        {
          id: "blue",
          label: "Blue door",
          start: "blue-ask",
          end: "blue-back",
          result: pure ? "return" : "continue",
        },
        {
          id: "green",
          label: "Green door",
          start: "green-1",
          end: "green-2",
          ...(pure ? { result: "return" as const } : {}),
        },
      ],
      ...(pure ? {} : { continuingRoute: "green", continueAt: "after" }),
    },
    confirm("red", ["red-go-1", "red-go-2"], "red-back", filler),
    confirm("blue", ["blue-go", "blue-go"], "blue-back", filler),
  ];
}

// Two levels: the red door's "go" holds a second question (a path) whose
// "back" also goes back to the doors.
// intro doors | red-ask red-go-1 path-ask deep-1 deep-back red-back |
//   0     1   |   2       3        4        5        6        7     |
// green-1 | after end
//    8    |   9   10
const TWO = [
  "intro",
  "doors",
  "red-ask",
  "red-go-1",
  "path-ask",
  "deep-1",
  "deep-back",
  "red-back",
  "green-1",
  "after",
  "end",
];

function twoLevels(filler = true): readonly Branch[] {
  return [
    {
      id: "doors",
      after: "doors",
      prompt: "Which door?",
      routes: [
        {
          id: "red",
          label: "Red door",
          start: "red-ask",
          end: "red-back",
          result: "continue",
        },
        { id: "green", label: "Green door", start: "green-1", end: "green-1" },
      ],
      continuingRoute: "green",
      continueAt: "after",
    },
    confirm("red", ["red-go-1", "deep-back"], "red-back", filler),
    {
      id: "path",
      after: "path-ask",
      prompt: "Which path?",
      routes: [
        { id: "on", label: "Walk on", start: "deep-1", end: "deep-1" },
        {
          id: "back",
          label: "Choose again",
          start: "deep-back",
          end: "deep-back",
          result: "return",
          returnTo: "doors",
          ...(filler ? { filler: true } : {}),
        },
      ],
    },
  ];
}

function machine(
  opts: {
    items?: readonly string[];
    branches?: readonly Branch[];
    settings?: MachineSettings;
    resumeContext?: MachineContext;
  } = {},
) {
  return createMachine({
    items: (opts.items ?? ONE).map(image),
    branches: opts.branches ?? oneLevel(),
    settings: opts.settings ?? OFF,
    resumeContext: opts.resumeContext,
    autoAdvance: false, // manual: one press is one step
  });
}

type M = ReturnType<typeof machine>;

/** Presses forward until a choice opens (or nothing moves). */
function toChoice(m: M): void {
  for (let n = 0; n < 50 && m.getState().choice === undefined; n += 1) {
    const before = m.getState().cursor;
    m.advance();
    if (m.getState().cursor === before && m.getState().choice === undefined)
      return;
  }
}

/** The open frames as `decision.route`. */
function frames(m: M): string {
  return m
    .exportContext()
    .stack.map((frame) => `${frame.decision}.${frame.route}`)
    .join(",");
}

/** Where the reader stands: the item, the choice, the frames. */
function where(m: M, ids: readonly string[] = ONE): string {
  const state = m.getState();
  const choice =
    state.choice === undefined ? "" : ` ?${state.choice.decisionId}`;
  return `${ids[state.cursor]}${choice} [${frames(m)}]`;
}

/** The item ids a run of presses shows, a choice as `?d`. */
function readAll(m: M, ids: readonly string[], picks: number[] = []): string[] {
  const shown: string[] = [];
  for (let n = 0; n < 200; n += 1) {
    const before = m.getState();
    if (before.choice !== undefined) {
      shown.push(`?${before.choice.decisionId}`);
      const pick = picks.shift();
      if (pick === undefined && before.choice.autoPick === undefined) break;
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

/** Red door, then "Choose again": the doors offered again. */
function chooseAgain(m: M): void {
  toChoice(m); // the doors
  m.choose(RED);
  toChoice(m); // the confirmation
  m.choose(BACK);
  toChoice(m); // red-back, then the doors again
}

describe("resolving `returnTo`", () => {
  it("names the enclosing decision, one level and two levels out", () => {
    const one = resolveDecisions(ONE.map(image), oneLevel());
    expect(one[1].routes[BACK].returnTo).toBe(0);
    expect(one[1].routes[GO].returnTo).toBeUndefined();
    const two = resolveDecisions(TWO.map(image), twoLevels());
    expect(two[2].parent).toBe(1);
    expect(two[2].routes[1].returnTo).toBe(0);
  });

  it("reads as absent on a route whose result is not return, on a decision not enclosing it, or when every route goes back", () => {
    const bad = oneLevel().map((branch, b) =>
      b === 1
        ? {
            ...branch,
            routes: branch.routes.map((route) =>
              route.id === "back"
                ? { ...route, result: "ending" as const }
                : route,
            ),
          }
        : b === 2
          ? {
              ...branch,
              routes: branch.routes.map((route) =>
                route.id === "back"
                  ? { ...route, returnTo: "red-sure" }
                  : route,
              ),
            }
          : branch,
    );
    const table = resolveDecisions(ONE.map(image), bad);
    expect(table[1].routes[BACK].returnTo).toBeUndefined();
    expect(table[2].routes[BACK].returnTo).toBeUndefined();
    const allBack = oneLevel().map((branch, b) =>
      b === 1
        ? {
            ...branch,
            routes: branch.routes.map((route) => ({
              ...route,
              result: "return" as const,
              returnTo: "doors",
            })),
          }
        : branch,
    );
    const back = resolveDecisions(ONE.map(image), allBack)[1];
    expect(back.routes.map((route) => route.returnTo)).toEqual([
      undefined,
      undefined,
    ]);
  });
});

describe("the doors offered again are drawn as first offered", () => {
  // docs/plan.md Phase 63 item 12b: over the doors' own `after` item, as
  // the walked-to doors screen draws them, never over Choose again's line;
  // the walk still stands at that line, so a notch back returns into it.
  it("one level in: over the doors' item, a notch back into the confirmation's route", () => {
    const m = machine();
    chooseAgain(m);
    const state = m.getState();
    expect(state.cursor).toBe(at("doors"));
    expect(state.choice?.decisionId).toBe("doors");
    expect(m.visualIndex()).toBe(at("doors"));
    expect(state.transition).toBe("nav");
    m.wheelBack();
    expect(where(m)).toBe("red-back [0.0,1.1]");
    m.wheelForward();
    expect(where(m)).toBe("doors ?doors []");
  });

  it("two levels in: over the doors' item, a notch back into the path's route", () => {
    const m = machine({ items: TWO, branches: twoLevels() });
    toChoice(m);
    m.choose(RED);
    toChoice(m);
    m.choose(GO);
    toChoice(m);
    m.choose(1);
    toChoice(m);
    expect(m.getState().cursor).toBe(TWO.indexOf("doors"));
    expect(where(m, TWO)).toBe("doors ?doors []");
    m.wheelBack();
    expect(where(m, TWO)).toBe("deep-back [0.0,1.0,2.1]");
    m.wheelForward();
    expect(where(m, TWO)).toBe("doors ?doors []");
  });

  it("a reload resumes the doors over their own item, the save still at Choose again's line", () => {
    const m = machine({ items: TWO, branches: twoLevels() });
    toChoice(m);
    m.choose(RED);
    toChoice(m);
    m.choose(GO);
    toChoice(m);
    m.choose(1);
    toChoice(m);
    const saved = m.exportContext();
    expect(saved.lastShown).toBe(TWO.indexOf("deep-back"));
    const r = machine({
      items: TWO,
      branches: twoLevels(),
      resumeContext: saved,
    });
    expect(where(r, TWO)).toBe("doors ?doors []");
    r.wheelBack();
    expect(where(r, TWO)).toBe("deep-back [0.0,1.0,2.1]");
  });
});

describe("a route going back, Play all routes off", () => {
  it("offers the doors again over their own item, the door and the confirmation left", () => {
    const m = machine();
    chooseAgain(m);
    expect(where(m)).toBe("doors ?doors []");
    const state = m.getState();
    expect(state.choice?.continueOption).toBeUndefined();
    // Played when entered, as any route: the door and both routes taken.
    expect(state.choice?.routes.map((route) => route.seen)).toEqual([
      true,
      false,
      false,
    ]);
    expect(m.exportContext().playedRoutes).toEqual([
      { decision: 0, routes: [RED] },
      { decision: 1, routes: [BACK] },
    ]);
    // The door was left, not completed.
    expect(
      m.exportContext().completedRoutes?.find((set) => set.decision === 0),
    ).toBeUndefined();
    m.choose(BLUE);
    expect(where(m)).toBe("blue-ask [0.1]");
    m.advance();
    expect(where(m)).toBe("blue-ask ?blue-sure [0.1]");
  });

  it("reads on after the second door picked", () => {
    const m = machine();
    expect(readAll(m, ONE, [RED, BACK, BLUE, GO, GREEN])).toEqual([
      "doors",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-back",
      "?doors",
      "blue-ask",
      "?blue-sure",
      "blue-go",
      // blue's "continue" end re-offers nothing with Play all off: it joins.
      "after",
      "end",
    ]);
  });

  it("goes back from two levels in", () => {
    const m = machine({ items: TWO, branches: twoLevels() });
    toChoice(m);
    m.choose(RED);
    toChoice(m);
    m.choose(GO);
    toChoice(m);
    expect(where(m, TWO)).toBe("path-ask ?path [0.0,1.0]");
    m.choose(1);
    toChoice(m);
    expect(where(m, TWO)).toBe("doors ?doors []");
    m.choose(1);
    expect(where(m, TWO)).toBe("green-1 [0.1]");
  });

  it("offers a pure choice again when every route has played this pass", () => {
    const m = machine({ branches: oneLevel(true) });
    // Green, then blue read through, then red's "Choose again".
    expect(readAll(m, ONE, [GREEN, BLUE, GO, RED, BACK]).slice(-3)).toEqual([
      "?red-sure",
      "red-back",
      "?doors",
    ]);
    expect(where(m)).toBe("doors ?doors []");
    // Picking red again and going on closes the choice past its region.
    m.choose(RED);
    toChoice(m);
    m.choose(GO);
    m.advance();
    m.advance();
    expect(where(m)).toBe("after []");
  });

  it("does not offer the confirmation again after Go on", () => {
    const m = machine({ branches: oneLevel(true) });
    expect(readAll(m, ONE, [RED, GO]).slice(0, 7)).toEqual([
      "doors",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "red-go-2",
      "?doors",
    ]);
  });
});

describe("a route going back, Play all routes on", () => {
  it("is never picked: each confirmation goes on, every door plays once", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    expect(readAll(m, ONE)).toEqual([
      "doors",
      "?doors",
      // Blue is the shortest door, green the continuing one last.
      "blue-ask",
      "?blue-sure",
      "blue-go",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "red-go-2",
      "?doors",
      "green-1",
      "green-2",
      "after",
      "end",
    ]);
    // The end: "Choose again" is not unseen content, and nothing is left.
    const state = m.getState();
    expect(state.endCard).toEqual({
      unseenRoutes: 0,
      otherUnseen: false,
      nextUnseen: false,
    });
    m.destroy();
  });

  it("counts down to the next door after a manual Choose again", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    toChoice(m);
    m.choose(RED);
    toChoice(m);
    expect(m.getState().choice?.autoPick?.routeIdx).toBe(GO);
    m.choose(BACK);
    toChoice(m);
    expect(where(m)).toBe("doors ?doors []");
    const auto = m.getState().choice?.autoPick;
    expect(auto?.routeIdx).toBe(BLUE);
    expect(auto?.backFromLabel).toBe("Choose again");
    m.destroy();
  });

  it("starts the doors' pass afresh when every door has played this pass", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, branches: oneLevel(true) });
    // The reader picks blue (go), green and then red, whose Choose again
    // comes with every door played this pass.
    toChoice(m);
    m.choose(BLUE);
    toChoice(m);
    m.choose(GO);
    toChoice(m);
    m.choose(GREEN);
    toChoice(m);
    m.choose(RED);
    toChoice(m);
    m.choose(BACK);
    toChoice(m);
    expect(where(m)).toBe("doors ?doors []");
    // As walking back to the doors would: the shortest door again.
    expect(m.getState().choice?.autoPick?.routeIdx).toBe(GREEN);
    expect(m.exportContext().passRoutes).toEqual([]);
    m.destroy();
  });
});

describe("u and the end card", () => {
  it("never land in or count a route going back", () => {
    const m = machine();
    // Every door read through with Play all off: green (continuing) last.
    readAll(m, ONE, [RED, GO]);
    const state = m.getState();
    expect(where(m)).toBe("end []");
    // Unplayed with unseen items: the blue and green doors and blue's Go
    // on; red's and blue's Choose again do not count.
    expect(state.endCard?.unseenRoutes).toBe(3);
    m.jumpToUnseen();
    expect(where(m)).toBe("blue-ask [0.1]");
    readAll(m, ONE, [GO]);
    expect(where(m)).toBe("end []");
    expect(m.getState().endCard?.unseenRoutes).toBe(1);
    // Green's door, never entered, is still main-line content.
    m.jumpToUnseen();
    expect(where(m)).toBe("green-1 [0.2]");
    readAll(m, ONE);
    expect(m.getState().endCard).toEqual({
      unseenRoutes: 0,
      otherUnseen: false,
      nextUnseen: false,
    });
  });

  it("a pure confirmation passed by Go on lets u reach what follows it", () => {
    const m = machine({ branches: oneLevel(true) });
    readAll(m, ONE, [GREEN, BLUE, GO, RED, GO]);
    expect(m.getState().endCard?.nextUnseen).toBe(false);
  });
});

describe("the wheel and a reload on the doors offered again", () => {
  it("a notch back steps onto Choose again's line, one forward comes back", () => {
    const m = machine();
    chooseAgain(m);
    const here = where(m);
    m.wheelBack();
    expect(where(m)).toBe("red-back [0.0,1.1]");
    m.wheelForward();
    expect(where(m)).toBe(here);
    // Its walk goes on by the door last picked there.
    expect(m.getState().choice?.walkRoute).toBe(RED);
    // A pick from the walked screen is a real pick.
    m.choose(BLUE);
    expect(where(m)).toBe("blue-ask [0.1]");
  });

  it("two levels in, back and forward return to the same screen", () => {
    const m = machine({ items: TWO, branches: twoLevels() });
    toChoice(m);
    m.choose(RED);
    toChoice(m);
    m.choose(GO);
    toChoice(m);
    m.choose(1);
    toChoice(m);
    const here = where(m, TWO);
    m.wheelBack();
    expect(where(m, TWO)).toBe("deep-back [0.0,1.0,2.1]");
    m.wheelForward();
    expect(where(m, TWO)).toBe(here);
  });

  it("a reload restores the doors open, drawn over their own item", () => {
    const m = machine();
    chooseAgain(m);
    const saved = m.exportContext();
    expect(saved.choice).toBe(0);
    m.destroy();
    const r = machine({ resumeContext: saved });
    expect(where(r)).toBe("doors ?doors []");
    r.wheelBack();
    expect(where(r)).toBe("red-back [0.0,1.1]");
    r.wheelForward();
    expect(where(r)).toBe("doors ?doors []");
    r.wheelBack();
    r.wheelBack();
    // Back through the confirmation's screen to its question.
    expect(where(r)).toBe("red-ask ?red-sure [0.0]");
  });

  it("a reload counts down again under Play all routes", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    chooseAgain(m);
    const saved = m.exportContext();
    m.destroy();
    const r = machine({ settings: ALL, resumeContext: saved });
    expect(where(r)).toBe("doors ?doors []");
    expect(r.getState().choice?.autoPick?.routeIdx).toBe(BLUE);
    r.destroy();
  });

  it("a reload where Choose again's line ends the door too stands over it", () => {
    // Red's "back" is the last item of the red door either way; with the
    // door ending there the re-offer must not read as red's own end.
    const m = machine();
    chooseAgain(m);
    const saved = m.exportContext();
    const r = machine({ resumeContext: saved });
    r.wheelBack();
    expect(r.getState().cursor).toBe(at("red-back"));
    expect(frames(r)).toBe("0.0,1.1");
  });
});

// Routes going back with content (docs/plan.md Phase 64 item 3): the same
// doors with `filler` left off the confirmations' "Choose again", which
// then counts as any route does. Play all routes takes it once a pass,
// first at its confirmation; going back leaves the door unplayed this
// pass, so the countdown comes back through the door to "Go on", and the
// "Choose again" taken this pass is not taken again: no loop.
describe("a route going back with content, Play all routes on", () => {
  it("is taken first, then the door again to Go on, one level in, every door read", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, branches: oneLevel(false, false) });
    expect(readAll(m, ONE)).toEqual([
      "doors",
      "?doors",
      // Blue is the shortest door; its Choose again comes first.
      "blue-ask",
      "?blue-sure",
      "blue-back",
      "?doors",
      // Blue is unplayed this pass again: the countdown takes it, and its
      // confirmation goes on, Choose again played already.
      "blue-ask",
      "?blue-sure",
      "blue-go",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-back",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "red-go-2",
      "?doors",
      "green-1",
      "green-2",
      "after",
      "end",
    ]);
    expect(m.getState().endCard).toEqual({
      unseenRoutes: 0,
      otherUnseen: false,
      nextUnseen: false,
    });
    m.destroy();
  });

  it("does the same at a pure choice of doors", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, branches: oneLevel(true, false) });
    expect(readAll(m, ONE)).toEqual([
      "doors",
      "?doors",
      "green-1",
      "green-2",
      "?doors",
      "blue-ask",
      "?blue-sure",
      "blue-back",
      "?doors",
      "blue-ask",
      "?blue-sure",
      "blue-go",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-back",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "red-go-2",
      // Every door played this pass: the doors close past their region.
      "after",
      "end",
    ]);
    expect(m.visitedList()).toHaveLength(ONE.length);
    expect(m.getState().endCard?.unseenRoutes).toBe(0);
    m.destroy();
  });

  it("two levels in: each Choose again once, the door read through after them", () => {
    vi.useFakeTimers();
    const m = machine({
      items: TWO,
      branches: twoLevels(false),
      settings: ALL,
    });
    expect(readAll(m, TWO)).toEqual([
      "doors",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-back",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "path-ask",
      "?path",
      "deep-back",
      "?doors",
      // The door entered again plays its questions afresh, but for the
      // routes going back taken this pass of the doors.
      "red-ask",
      "?red-sure",
      "red-go-1",
      "path-ask",
      "?path",
      "deep-1",
      "?doors",
      "green-1",
      "after",
      "end",
    ]);
    expect(m.visitedList()).toHaveLength(TWO.length);
    expect(m.getState().endCard).toEqual({
      unseenRoutes: 0,
      otherUnseen: false,
      nextUnseen: false,
    });
    m.destroy();
  });

  it("leaves the door unplayed this pass and keeps Choose again's record with the doors", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, branches: oneLevel(false, false) });
    toChoice(m);
    m.advance(); // blue
    toChoice(m);
    m.advance(); // blue's Choose again
    toChoice(m);
    expect(where(m)).toBe("doors ?doors []");
    expect(m.exportContext().passRoutes).toEqual([
      { decision: 2, routes: [BACK] },
    ]);
    const auto = m.getState().choice?.autoPick;
    expect(auto?.routeIdx).toBe(BLUE);
    expect(auto?.backFromLabel).toBe("Choose again");
    // A notch back and forward keeps the record reading left.
    m.wheelBack();
    expect(where(m)).toBe("blue-back [0.1,2.1]");
    m.wheelForward();
    expect(where(m)).toBe("doors ?doors []");
    expect(m.exportContext().passRoutes).toEqual([
      { decision: 2, routes: [BACK] },
    ]);
    m.destroy();
  });

  it("a reload on the doors offered again counts down to the door again, then Go on", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, branches: oneLevel(false, false) });
    toChoice(m);
    m.advance();
    toChoice(m);
    m.advance();
    toChoice(m);
    const saved = m.exportContext();
    m.destroy();
    const r = machine({
      settings: ALL,
      branches: oneLevel(false, false),
      resumeContext: saved,
    });
    expect(where(r)).toBe("doors ?doors []");
    expect(r.getState().choice?.autoPick?.routeIdx).toBe(BLUE);
    r.advance();
    toChoice(r);
    expect(r.getState().choice?.autoPick?.routeIdx).toBe(GO);
    r.destroy();
  });

  it("a manual Go on first still comes back for Choose again, then reads the door to its end", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL, branches: oneLevel(false, false) });
    const shown = readAll(m, ONE, [RED, GO]);
    // Go on read, the confirmation offers Choose again, which goes back;
    // the red door's countdown comes back to Go on.
    expect(shown.slice(0, 11)).toEqual([
      "doors",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "red-go-2",
      "?red-sure",
      "red-back",
      "?doors",
      "blue-ask",
      "?blue-sure",
    ]);
    expect(m.visitedList()).toHaveLength(ONE.length);
    m.destroy();
  });
});

describe("a route going back with content, Play all routes off", () => {
  it("Go on closes the confirmation, as a filler route would", () => {
    const m = machine({ branches: oneLevel(true, false) });
    expect(readAll(m, ONE, [RED, GO]).slice(0, 7)).toEqual([
      "doors",
      "?doors",
      "red-ask",
      "?red-sure",
      "red-go-1",
      "red-go-2",
      "?doors",
    ]);
  });

  it("Choose again offers the doors again, the door kept as played this pass", () => {
    const m = machine({ branches: oneLevel(false, false) });
    chooseAgain(m);
    expect(where(m)).toBe("doors ?doors []");
    expect(m.exportContext().passRoutes).toEqual([
      { decision: 0, routes: [RED] },
      { decision: 1, routes: [BACK] },
    ]);
  });

  it("u and the end card count its items", () => {
    const m = machine({ branches: oneLevel(false, false) });
    readAll(m, ONE, [RED, GO]);
    expect(where(m)).toBe("end []");
    // The blue and green doors, blue's Go on, and both Choose agains.
    expect(m.getState().endCard?.unseenRoutes).toBe(5);
    m.jumpToUnseen();
    expect(where(m)).toBe("red-back [0.0,1.1]");
    m.advance();
    expect(where(m)).toBe("doors ?doors []");
  });
});
