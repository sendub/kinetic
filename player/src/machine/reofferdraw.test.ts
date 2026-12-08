import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine, type Machine } from "./machine";
import type {
  Branch,
  Item,
  ItemAudio,
  MachineContext,
  MachineSettings,
} from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A choice offered again at the end of a `"return"` route is drawn as when
// the reader first came to it (docs/content-format.md, "Branches", `result`;
// docs/plan.md Phase 63 item 12b): over the decision's `after` item, as the
// wheel's walked-to choice screen draws it, not over the route's last item.
// The screen still stands at the route's end for the walk: a notch back
// returns into the route, and a reload resumes the same screen. The
// re-offers after an `"ending"` route and after a `"continue"` route under
// Play all routes stay over the route's last item.

const OFF: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const ALL: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: true };

afterEach(() => {
  vi.useRealTimers();
});

function image(id: string, audio?: ItemAudio): Item {
  return audio === undefined
    ? { id, type: "image", file: `${id}.jpg` }
    : { id, type: "image", file: `${id}.jpg`, audio };
}

// intro ask | a-1 a-2 | b-1 | join end
//   0    1  |  2   3  |  4  |  5    6
// `ask` is a line over the intro's picture. Route `a` returns, `b` is the
// continuing route joining at `join`; `a-2` changes the music.
const ITEMS: readonly Item[] = [
  image("intro", { music: "theme" }),
  { id: "ask", type: "text", text: "Which way?" },
  image("a-1"),
  image("a-2", { music: "tense" }),
  image("b-1"),
  image("join"),
  image("end"),
];
const INTRO = 0;
const ASK = 1;
const A_2 = 3;

function branches(result: "return" | "ending" | "continue"): Branch[] {
  return [
    {
      id: "d",
      after: "ask",
      prompt: "Which way?",
      routes: [
        { id: "a", label: "A", start: "a-1", end: "a-2", result },
        { id: "b", label: "B", start: "b-1", end: "b-1" },
      ],
      continuingRoute: "b",
      continueAt: "join",
    },
  ];
}

function machine(
  opts: {
    result?: "return" | "ending" | "continue";
    settings?: MachineSettings;
    resumeContext?: MachineContext;
  } = {},
): Machine {
  return createMachine({
    items: ITEMS,
    branches: branches(opts.result ?? "return"),
    settings: opts.settings ?? OFF,
    resumeContext: opts.resumeContext,
    autoAdvance: false,
  });
}

/** Ask, route A picked, read to its end and off it: the re-offer. */
function backFromA(m: Machine): void {
  m.advance(); // ask
  m.advance(); // the choice
  expect(m.getState().choice?.decisionId).toBe("d");
  m.choose(0);
  m.advance(); // a-2
  expect(m.getState().cursor).toBe(A_2);
  m.advance(); // off a-2's end
}

function music(m: Machine): string | null {
  return m.targetSound().music;
}

describe("a plain return route's end offers its choice again as first offered", () => {
  it("is drawn over the decision's after item: its line, picture and sound", () => {
    const m = machine();
    m.advance(); // ask
    m.advance(); // the first offer
    const first = {
      cursor: m.getState().cursor,
      visual: m.visualIndex(),
      music: music(m),
    };
    expect(first).toEqual({ cursor: ASK, visual: INTRO, music: "theme" });
    m.choose(0);
    m.advance();
    expect(music(m)).toBe("tense");
    m.advance(); // off a-2: the re-offer
    const state = m.getState();
    expect(state.choice?.decisionId).toBe("d");
    expect({
      cursor: state.cursor,
      visual: m.visualIndex(),
      music: music(m),
    }).toEqual(first);
    // Reached as a walked-to screen is: a still, no reading on.
    expect(state.transition).toBe("nav");
    expect(m.arrival().kind).toBe("walk");
    expect(state.settled).toBe(true);
  });

  it("a notch back returns into the route's last item, one forward comes back", () => {
    const m = machine();
    // B read first, so the walk forward from the screen (along B, the
    // continuing route) goes over seen content.
    m.advance();
    m.advance();
    m.choose(1); // b-1
    m.advance(); // join
    m.wheelBack(); // b-1
    m.wheelBack(); // the choice screen
    expect(m.getState().choice?.decisionId).toBe("d");
    m.choose(0);
    m.advance(); // a-2
    m.advance(); // off its end: the re-offer
    expect(m.getState().cursor).toBe(ASK);
    m.wheelBack();
    expect(m.getState().cursor).toBe(A_2);
    expect(m.getState().choice).toBeUndefined();
    expect(m.exportContext().stack).toEqual([{ decision: 0, route: 0 }]);
    m.wheelForward();
    expect(m.getState().cursor).toBe(ASK);
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(m.visualIndex()).toBe(INTRO);
  });

  it("a reload resumes the same screen: the walk still stands at the route's end", () => {
    const m = machine();
    backFromA(m);
    const saved = JSON.parse(JSON.stringify(m.exportContext()));
    // The saved place is the route's last item, as before 1.18.0, so an
    // older save on a re-offer loads the same way.
    expect(saved.lastShown).toBe(A_2);
    expect(saved.choice).toBe(0);
    m.destroy();
    const r = machine({ resumeContext: saved as MachineContext });
    expect(r.getState().cursor).toBe(ASK);
    expect(r.getState().choice?.decisionId).toBe("d");
    expect(r.visualIndex()).toBe(INTRO);
    r.wheelBack();
    expect(r.getState().cursor).toBe(A_2);
    expect(r.exportContext().stack).toEqual([{ decision: 0, route: 0 }]);
    r.destroy();
  });

  it("under Play all routes counts down to the next route, naming the route it came back from", () => {
    vi.useFakeTimers();
    const m = machine({ settings: ALL });
    m.advance();
    m.advance(); // the first offer: A first, the continuing route last
    m.advance(); // Space takes the pick
    m.advance();
    m.advance(); // off a-2's end
    const state = m.getState();
    expect(state.cursor).toBe(ASK);
    expect(state.choice?.autoPick?.routeIdx).toBe(1);
    expect(state.choice?.autoPick?.backFromLabel).toBe("A");
    m.destroy();
  });
});

describe("re-offers that stay over the route's last item", () => {
  it("an ending route's end keeps the ending under the choice", () => {
    const m = machine({ result: "ending" });
    m.advance();
    m.advance();
    m.choose(0);
    m.advance(); // a-2, the ending
    m.advance(); // off it: the re-offer
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(m.getState().cursor).toBe(A_2);
  });

  it("a continue route's end under Play all routes stays over it", () => {
    vi.useFakeTimers();
    const m = machine({ result: "continue", settings: ALL });
    m.advance();
    m.advance();
    m.advance(); // A
    m.advance();
    m.advance(); // off a-2: offered again, B unplayed this pass
    expect(m.getState().choice?.decisionId).toBe("d");
    expect(m.getState().cursor).toBe(A_2);
    m.destroy();
  });
});
