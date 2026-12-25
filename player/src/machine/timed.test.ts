import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMachine, isTimed, moveOnMs } from "./machine";
import type { Branch, Item, MachineContext, MachineSettings } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// Timed items (docs/content-format.md "Items" and "Timing", `moveOn`;
// docs/plan.md Phase 66 item 1): reading on plays one for its time and
// steps on as Space would; Space ends it at once; skip shows one of a run
// of them (Phase 69 item 4); and no landing stops on one: the wheel, `e`, `u`, bookmarks, a
// map jump, `#start`, a resume and a reload go to the stop before it.

const SETTINGS: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };

function picture(id: string, extra: Partial<Item> = {}): Item {
  return { id, type: "image", file: `${id}.jpg`, ...extra } as Item;
}

function line(id: string, words: string): Item {
  return { id, type: "text", text: words };
}

// s0 (a line) | t1 t2 t3 (timed pictures) | s4 (a line) | s5 (a picture)
const RUN: Item[] = [
  picture("s0", { text: "Lamps lit." }), // holds minHoldMs
  picture("t1", { moveOn: 0.5 }),
  picture("t2", { moveOn: 0.04 }),
  picture("t3", { moveOn: 0.04 }),
  line("s4", "Then the street went quiet."),
  picture("s5", { text: "Morning." }),
];

function machine(
  items: readonly Item[],
  opts: {
    branches?: readonly Branch[];
    auto?: boolean;
    resumeContext?: MachineContext;
    resumeFrontier?: number;
    startAt?: number;
    settings?: MachineSettings;
  } = {},
) {
  return createMachine({
    items,
    branches: opts.branches,
    settings: opts.settings ?? SETTINGS,
    autoAdvance: opts.auto === true,
    resumeContext: opts.resumeContext,
    resumeFrontier: opts.resumeFrontier,
    startAt: opts.startAt,
  });
}

const at = (m: ReturnType<typeof createMachine>) => m.getState().cursor;

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("moveOnMs", () => {
  it("reads seconds, and an animation's loops or a video's passes for media", () => {
    expect(moveOnMs(picture("a", { moveOn: 0.04 }))).toBeCloseTo(40);
    expect(moveOnMs(picture("a", { moveOn: 0 }))).toBe(0);
    expect(
      moveOnMs({
        id: "a",
        type: "animation",
        frames: ["a.f0.jpg", "a.f1.jpg"],
        fps: 10,
        frameSeconds: [0.04, 0.06],
        loopCount: 2,
        moveOn: "media",
      }),
    ).toBeCloseTo(200);
    expect(
      moveOnMs({
        id: "v",
        type: "video",
        file: "v.mp4",
        poster: "v.jpg",
        durationSeconds: 3,
        loopCount: 2,
        moveOn: "media",
      }),
    ).toBe(6000);
  });

  it("is null for no moveOn, a line with text, media on a picture, and a bad number", () => {
    expect(moveOnMs(picture("a"))).toBeNull();
    expect(moveOnMs(picture("a", { moveOn: 1, text: "Words." }))).toBeNull();
    expect(isTimed(picture("a", { moveOn: 1, text: "  " }))).toBe(true);
    expect(moveOnMs(picture("a", { moveOn: "media" }))).toBeNull();
    expect(moveOnMs(picture("a", { moveOn: -1 }))).toBeNull();
    expect(moveOnMs(undefined)).toBeNull();
  });
});

describe("reading on plays a timed item for its time", () => {
  it("manual reading moves on by itself, each step an advance, and marks each seen", () => {
    const m = machine(RUN);
    m.advance(); // s0 -> t1
    expect(at(m)).toBe(1);
    expect(m.getState().transition).toBe("advance");
    vi.advanceTimersByTime(499);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    expect(m.getState().transition).toBe("advance");
    expect(m.arrival().kind).toBe("read");
    vi.advanceTimersByTime(40);
    expect(at(m)).toBe(3);
    vi.advanceTimersByTime(40);
    expect(at(m)).toBe(4);
    // A line waits for the reader in manual mode.
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(4);
    expect(m.visitedList()).toEqual([0, 1, 2, 3, 4]);
    m.destroy();
  });

  it("Space ends a timed item at once and goes to the next", () => {
    const m = machine(RUN);
    m.advance();
    vi.advanceTimersByTime(100);
    m.advance();
    expect(at(m)).toBe(2);
    expect(m.getState().transition).toBe("advance");
    m.destroy();
  });

  it("auto-forward uses the item's own time, no minimum text hold", () => {
    const m = machine(RUN, { auto: true });
    vi.advanceTimersByTime(1500); // s0's text hold (short line: minHoldMs)
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(499);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("Space in auto-forward ends the timed item and turns auto-forward off", () => {
    const m = machine(RUN, { auto: true });
    const flips: boolean[] = [];
    m.onAutoAdvanceChange((on) => flips.push(on));
    vi.advanceTimersByTime(1500);
    expect(at(m)).toBe(1);
    m.advance();
    expect(at(m)).toBe(2);
    expect(m.isAutoAdvance()).toBe(false);
    expect(flips).toEqual([false]);
    // The next timed item still moves on by itself in manual mode.
    vi.advanceTimersByTime(40);
    expect(at(m)).toBe(3);
    m.destroy();
  });

  it("turning auto-forward off keeps a timed item's clock running", () => {
    const m = machine(RUN, { auto: true });
    vi.advanceTimersByTime(1500);
    m.setAutoAdvance(false);
    vi.advanceTimersByTime(500);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("the Esc screen and the map pause the clock; closing them runs the rest", () => {
    const m = machine(RUN);
    m.advance();
    vi.advanceTimersByTime(300);
    m.pause();
    vi.advanceTimersByTime(5000);
    expect(at(m)).toBe(1);
    m.resume();
    vi.advanceTimersByTime(199);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("skip shows the first of a run of timed items and passes the rest in no time, marking them seen", () => {
    const m = machine(RUN, { resumeFrontier: RUN.length });
    m.goTo(0);
    m.toggleSkip();
    vi.advanceTimersByTime(SETTINGS.skipDwellMs);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(SETTINGS.skipDwellMs);
    // t2, t3 and the line s4 take no time: the burst is on s5.
    expect(at(m)).toBe(5);
    expect(m.visitedList()).toEqual([0, 1, 2, 3, 4, 5]);
    m.destroy();
  });

  it("a story's end on a timed item settles there", () => {
    const m = machine([
      picture("s0", { text: "Last words." }),
      picture("t1", { moveOn: 0.1 }),
    ]);
    m.advance();
    vi.advanceTimersByTime(100);
    expect(at(m)).toBe(1);
    expect(m.getState().settled).toBe(true);
    m.destroy();
  });

  it("a media animation moves on when its counted loops end, a line after it or not", () => {
    const m = machine([
      picture("s0", { text: "Watch." }),
      {
        id: "flip",
        type: "animation",
        frames: ["f0.jpg", "f1.jpg", "f2.jpg", "f3.jpg"],
        fps: 10,
        loopCount: 2,
        holdLastFrame: true,
        moveOn: "media",
      },
      line("after", "It stopped."),
    ]);
    m.advance();
    vi.advanceTimersByTime(799);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("a media video at the seen edge waits for its passes, a line after it or not", () => {
    const m = machine([
      picture("s0", { text: "Watch." }),
      {
        id: "clip",
        type: "video",
        file: "clip.mp4",
        poster: "clip.jpg",
        durationSeconds: 1,
        loopCount: 2,
        moveOn: "media",
      },
      line("after", "It stopped."),
    ]);
    m.advance();
    vi.advanceTimersByTime(2000);
    expect(at(m)).toBe(1); // the bound is up; one pass owed
    m.mediaEnded();
    expect(at(m)).toBe(1);
    m.mediaEnded();
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("a video timed in seconds moves on at its time, its passes counting for nothing", () => {
    const m = machine([
      picture("s0", { text: "Watch." }),
      {
        id: "clip",
        type: "video",
        file: "clip.mp4",
        poster: "clip.jpg",
        durationSeconds: 10,
        moveOn: 0.5,
      },
      picture("s2", { text: "Done." }),
    ]);
    m.advance();
    vi.advanceTimersByTime(500);
    expect(at(m)).toBe(2);
    m.destroy();
  });
});

describe("no landing stops on a timed item: the stop before it", () => {
  function readRun(): ReturnType<typeof createMachine> {
    const m = machine(RUN);
    m.advance();
    vi.advanceTimersByTime(580); // t1 t2 t3 played: on s4
    expect(at(m)).toBe(4);
    return m;
  }

  it("the wheel back passes over them, and forward too", () => {
    const m = readRun();
    m.wheelBack();
    expect(at(m)).toBe(0);
    m.wheelForward();
    expect(at(m)).toBe(4);
    m.destroy();
  });

  it("the wheel back from a timed item goes to the stop before it", () => {
    const m = machine(RUN);
    m.advance();
    vi.advanceTimersByTime(500); // on t2
    expect(at(m)).toBe(2);
    m.wheelBack();
    expect(at(m)).toBe(0);
    // A wheel landing is no reading on: nothing moves by itself.
    vi.advanceTimersByTime(10_000);
    expect(at(m)).toBe(0);
    m.destroy();
  });

  it("the wheel forward stays when only unseen content lies past the timed items", () => {
    const m = machine(RUN);
    m.advance();
    vi.advanceTimersByTime(500); // on t2; t3 unseen
    m.wheelBack();
    m.wheelForward();
    expect(at(m)).toBe(0);
    m.destroy();
  });

  it("a bookmark click (goTo) on a timed item lands on the stop before", () => {
    const m = readRun();
    m.goTo(2);
    expect(at(m)).toBe(0);
    expect(m.getState().transition).toBe("nav");
    m.destroy();
  });

  it("the saved place on a timed item names the stop before; the live frames stay", () => {
    const m = machine(RUN);
    m.advance();
    vi.advanceTimersByTime(520); // on t2
    expect(at(m)).toBe(2);
    expect(m.exportPlace().lastShown).toBe(0);
    expect(m.exportContext().lastShown).toBe(0);
    expect(m.openFrames()).toEqual([]);
    m.destroy();
  });

  it("a reload and a bookmark restore of a timed item land on the stop before", () => {
    const context: MachineContext = {
      lastShown: 2,
      visited: [0, 1, 2],
      stack: [],
      playedRoutes: [],
    };
    const reload = machine(RUN, { resumeContext: context });
    expect(at(reload)).toBe(0);
    reload.destroy();
    const m = readRun();
    m.importContext(context);
    expect(at(m)).toBe(0);
    m.destroy();
  });

  it("a frontier resume on a timed item lands on the stop before", () => {
    const m = machine(RUN, { resumeFrontier: 3 });
    expect(at(m)).toBe(0);
    m.destroy();
  });

  it("#start on a timed item lands on the stop before, which reads on into it", () => {
    const m = machine(RUN, { startAt: 2 });
    expect(at(m)).toBe(0);
    m.advance();
    expect(at(m)).toBe(1);
    m.destroy();
  });

  it("e goes to the stop before a timed furthest item", () => {
    const items: Item[] = [
      picture("s0", { text: "One." }),
      line("s1", "Two."),
      picture("t2", { moveOn: 5 }),
      picture("t3", { moveOn: 5 }),
    ];
    const m = machine(items);
    m.advance();
    m.advance(); // on t2, the furthest read
    m.wheelBack(); // s1
    m.wheelBack(); // s0
    expect(at(m)).toBe(0);
    m.jumpToEnd();
    expect(at(m)).toBe(1);
    m.jumpToEnd(); // already there
    expect(at(m)).toBe(1);
    m.destroy();
  });

  it("a story opening on timed items lands on the first stop after them", () => {
    const items: Item[] = [
      picture("t0", { moveOn: 1 }),
      picture("t1", { moveOn: 1 }),
      picture("s2", { text: "Here we are." }),
    ];
    const first = machine(items);
    // A first load is reading on: the opening plays.
    expect(at(first)).toBe(0);
    vi.advanceTimersByTime(2000);
    expect(at(first)).toBe(2);
    first.destroy();
    const reload = machine(items, {
      resumeContext: {
        lastShown: 1,
        visited: [0, 1],
        stack: [],
        playedRoutes: [],
      },
    });
    expect(at(reload)).toBe(2);
    expect(reload.visitedList()).toEqual([0, 1, 2]);
    reload.destroy();
  });
});

describe("timed items in routes", () => {
  // lead decide | a-1 (timed) a-2 | b-1 b-2 | after (timed) end
  //  0    1     | 2           3   | 4   5   | 6             7
  const ITEMS: Item[] = [
    picture("lead", { text: "It begins." }),
    picture("decide", { text: "Left or right?" }),
    picture("a-1", { moveOn: 0.3 }),
    picture("a-2", { text: "Left it is." }),
    picture("b-1", { text: "Right it is." }),
    picture("b-2", { text: "Still right." }),
    picture("after", { moveOn: 0.3 }),
    picture("end", { text: "Together again." }),
  ];
  const BRANCHES: Branch[] = [
    {
      id: "d1",
      after: "decide",
      prompt: "Which way?",
      routes: [
        {
          id: "r-a",
          label: "Left",
          start: "a-1",
          end: "a-2",
          result: "continue",
        },
        { id: "r-b", label: "Right", start: "b-1", end: "b-2" },
      ],
      continuingRoute: "r-b",
      continueAt: "after",
    },
  ];

  it("a route picked on its choice reads on into its timed opening", () => {
    const m = machine(ITEMS, { branches: BRANCHES });
    m.advance();
    m.advance(); // the choice opens
    m.choose(0);
    expect(at(m)).toBe(2);
    vi.advanceTimersByTime(300);
    expect(at(m)).toBe(3);
    m.destroy();
  });

  it("u to a route's timed opening lands on the first stop after it, the opening seen", () => {
    const m = machine(ITEMS, { branches: BRANCHES });
    m.advance();
    m.advance();
    m.choose(1); // b-1
    m.advance(); // b-2
    m.advance(); // the join: after (timed)
    vi.advanceTimersByTime(300);
    expect(at(m)).toBe(7);
    m.jumpToUnseen();
    expect(at(m)).toBe(3);
    expect(m.openFrames()).toEqual([{ decision: 0, route: 0 }]);
    expect(m.visitedList()).toContain(2);
    m.destroy();
  });

  it("a map jump to a chapter on a timed route opening lands on the stop after", () => {
    const m = machine(ITEMS, { branches: BRANCHES });
    m.enterAt(2);
    expect(at(m)).toBe(3);
    m.destroy();
  });

  it("a timed join's saved place is the route's last item, its frame open", () => {
    const m = machine(ITEMS, { branches: BRANCHES });
    m.advance();
    m.advance();
    m.choose(1);
    m.advance();
    m.advance(); // after (timed), the route closed
    expect(at(m)).toBe(6);
    expect(m.openFrames()).toEqual([]);
    const place = m.exportPlace();
    expect(place.lastShown).toBe(5);
    expect(place.stack).toEqual([{ decision: 0, route: 1 }]);
    m.destroy();
    // Reloading there reads on through the join into the timed item.
    const back = machine(ITEMS, {
      branches: BRANCHES,
      resumeContext: { ...place, visited: [0, 1, 4, 5, 6] },
    });
    expect(at(back)).toBe(5);
    back.advance();
    expect(at(back)).toBe(6);
    back.destroy();
  });

  it("an old save on a timed join lands on the route's last item with its frame", () => {
    const m = machine(ITEMS, {
      branches: BRANCHES,
      resumeContext: {
        lastShown: 6,
        visited: [0, 1, 4, 5, 6],
        stack: [],
        playedRoutes: [{ decision: 0, routes: [1] }],
        lastPicks: [{ decision: 0, route: 1 }],
      },
    });
    expect(at(m)).toBe(5);
    expect(m.openFrames()).toEqual([{ decision: 0, route: 1 }]);
    m.advance();
    expect(at(m)).toBe(6);
    m.destroy();
  });
});
