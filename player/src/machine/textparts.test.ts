import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMachine } from "./machine";
import type { Branch, Item, MachineSettings, MachineWords } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A line shown in parts (docs/plan.md Phase 66 item 6; docs/content-format
// .md "Text tags" and "Timing"): reading on shows `{w}` and `{p}` parts one
// Space each, `{w=N}` parts move on after N seconds, and a `{nw}` line moves
// on by itself after its hold; every other arrival shows the line whole.

const SETTINGS: MachineSettings = { ...DEFAULT_SETTINGS, playAllRoutes: false };
const MIN = SETTINGS.minHoldMs;
const PER = SETTINGS.msPerChar;

function line(id: string, text: string, extra: Partial<Item> = {}): Item {
  return { id, type: "text", text, ...extra } as Item;
}

const ITEMS: Item[] = [
  { id: "a", type: "image", file: "a.jpg", text: "A room." },
  line("three", "One,{w} two,{w} three."),
  line("timed", "Wait...{w=0.5} now."),
  line("gone", "Gone.{nw}"),
  line("after", "After."),
  line("last", "The end."),
];

function machine(
  items: readonly Item[] = ITEMS,
  opts: {
    auto?: boolean;
    words?: MachineWords;
    branches?: readonly Branch[];
    startAt?: number;
    resumeFrontier?: number;
    audio?: {
      tracks: Record<string, { file: string; durationSeconds: number }>;
    };
  } = {},
) {
  return createMachine({
    items,
    branches: opts.branches,
    settings: SETTINGS,
    autoAdvance: opts.auto === true,
    words: opts.words,
    startAt: opts.startAt,
    resumeFrontier: opts.resumeFrontier,
    audio: opts.audio,
  });
}

type M = ReturnType<typeof createMachine>;
const at = (m: M) => m.getState().cursor;
const part = (m: M) => m.getState().part;

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("reading on shows a line in parts", () => {
  it("shows each {w} part with one Space, the line staying the same arrival", () => {
    const m = machine();
    m.advance(); // a -> three
    expect(at(m)).toBe(1);
    expect(part(m)).toEqual({ index: 0, count: 3 });
    const arrival = m.arrival().number;
    m.advance();
    expect(at(m)).toBe(1);
    expect(part(m)).toEqual({ index: 1, count: 3 });
    expect(m.getState().transition).toBe("advance");
    m.advance();
    expect(part(m)).toEqual({ index: 2, count: 3 });
    expect(m.arrival().number).toBe(arrival);
    // Manual reading: the last part waits.
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(1);
    m.advance();
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("shows a timed part's rest after its seconds in manual reading, sooner on Space", () => {
    const m = machine();
    m.advance();
    m.advance();
    m.advance();
    m.advance(); // -> timed
    expect(at(m)).toBe(2);
    expect(part(m)).toEqual({ index: 0, count: 2 });
    vi.advanceTimersByTime(499);
    expect(part(m)?.index).toBe(0);
    vi.advanceTimersByTime(1);
    expect(part(m)?.index).toBe(1);
    // Its last part waits for the reader.
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(2);

    const n = machine();
    n.advance();
    n.advance();
    n.advance();
    n.advance();
    vi.advanceTimersByTime(100);
    n.advance(); // Space during the half second
    expect(at(n)).toBe(2);
    expect(part(n)?.index).toBe(1);
    vi.advanceTimersByTime(60_000);
    expect(at(n)).toBe(2);
    m.destroy();
    n.destroy();
  });

  it("moves a {nw} line on by itself after its text hold, with no part shown", () => {
    const m = machine(ITEMS, { startAt: 2 }); // timed, whole
    m.advance(); // -> gone
    expect(at(m)).toBe(3);
    expect(part(m)).toBeUndefined(); // one part: nothing to say
    vi.advanceTimersByTime(MIN - 1);
    expect(at(m)).toBe(3);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(4);
    expect(m.getState().transition).toBe("advance");
    expect(m.arrival().kind).toBe("read");
    // The next line waits.
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(4);
    m.destroy();
  });

  it("moves a {nw} line with a timed pause at its end on after those seconds", () => {
    const m = machine([
      line("a", "A."),
      line("b", "Gone.{w=0.4}{nw}"),
      line("c", "C."),
    ]);
    m.advance();
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(399);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("Space on a {nw} line moves on at once", () => {
    const m = machine(ITEMS, { startAt: 2 });
    m.advance();
    expect(at(m)).toBe(3);
    m.advance();
    expect(at(m)).toBe(4);
    m.destroy();
  });

  it("opens the choice after a {nw} line, once its hold is up", () => {
    const items = [
      line("q", "Which way?{nw}"),
      line("r1", "Left."),
      line("r2", "Right."),
    ];
    const branches: Branch[] = [
      {
        id: "pick",
        after: "q",
        prompt: "Which way?",
        routes: [
          { id: "l", label: "Left", start: "r1", end: "r1" },
          { id: "r", label: "Right", start: "r2", end: "r2" },
        ],
      },
    ];
    const m = machine([line("s", "Start."), ...items], { branches });
    m.advance(); // -> q
    expect(at(m)).toBe(1);
    expect(m.getState().choice).toBeUndefined();
    vi.advanceTimersByTime(MIN);
    expect(m.getState().choice?.decisionId).toBe("pick");
    m.destroy();
  });

  it("a route entered from its choice is reading on: its first line shows in parts", () => {
    const branches: Branch[] = [
      {
        id: "pick",
        after: "s",
        prompt: "Which way?",
        routes: [
          { id: "l", label: "Left", start: "r1", end: "r1" },
          { id: "r", label: "Right", start: "r2", end: "r2" },
        ],
      },
    ];
    const m = machine(
      [line("s", "Start."), line("r1", "Le{w}ft."), line("r2", "Right.")],
      {
        branches,
      },
    );
    m.advance(); // the choice opens
    m.choose(0);
    expect(at(m)).toBe(1);
    expect(part(m)).toEqual({ index: 0, count: 2 });
    m.destroy();
  });
});

describe("every other arrival shows the line whole", () => {
  it("the wheel back onto a line shown in parts lands on it whole, and it waits", () => {
    const m = machine();
    m.advance();
    m.advance();
    m.advance();
    m.advance(); // -> timed, its first part
    m.wheelBack();
    expect(at(m)).toBe(1);
    expect(part(m)).toBeUndefined();
    m.wheelForward();
    expect(at(m)).toBe(2);
    expect(part(m)).toBeUndefined();
    vi.advanceTimersByTime(60_000); // a whole line's timed part times nothing
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("the wheel onto a {nw} line lands there and waits, a place to stop", () => {
    const m = machine(ITEMS, { startAt: 2 });
    m.advance(); // -> gone, moving on by itself
    m.advance(); // -> after
    m.wheelBack();
    expect(at(m)).toBe(3);
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(3);
    m.destroy();
  });

  it("a bookmark's goTo, #start and a resume show the line whole", () => {
    const m = machine();
    m.advance();
    m.advance(); // three's second part
    m.advance();
    m.advance(); // -> timed
    m.goTo(1);
    expect(at(m)).toBe(1);
    expect(part(m)).toBeUndefined();
    const s = machine(ITEMS, { startAt: 1 });
    expect(at(s)).toBe(1);
    expect(part(s)).toBeUndefined();
    const r = machine(ITEMS, { resumeFrontier: 2 });
    expect(at(r)).toBe(1);
    expect(part(r)).toBeUndefined();
    m.destroy();
    s.destroy();
    r.destroy();
  });

  it("skip shows no parts, and Space stopping it on a line shows it whole", () => {
    const m = machine();
    for (let k = 0; k < 7; k += 1) m.advance(); // read to "after"
    expect(at(m)).toBe(4);
    m.goTo(0);
    m.toggleSkip();
    expect(m.getState().skipping).toBe(true);
    vi.advanceTimersByTime(SETTINGS.skipDwellMs);
    expect(at(m)).toBeGreaterThan(0);
    expect(part(m)).toBeUndefined();
    m.advance(); // Space stops the burst where it is
    expect(m.getState().skipping).toBe(false);
    expect(part(m)).toBeUndefined();
    m.destroy();
  });
});

describe("auto-forward holds each part", () => {
  it("holds each part for its own text hold", () => {
    const m = machine(ITEMS, { auto: true, startAt: 1 });
    // A landing: the line whole, held as one line.
    expect(part(m)).toBeUndefined();
    m.destroy();

    const r = machine(ITEMS, { auto: true });
    vi.advanceTimersByTime(MIN); // a -> three, part 1
    expect(at(r)).toBe(1);
    expect(part(r)?.index).toBe(0);
    vi.advanceTimersByTime(MIN - 1);
    expect(part(r)?.index).toBe(0);
    vi.advanceTimersByTime(1);
    expect(part(r)?.index).toBe(1);
    vi.advanceTimersByTime(MIN);
    expect(part(r)?.index).toBe(2);
    vi.advanceTimersByTime(MIN);
    expect(at(r)).toBe(2); // -> timed
    vi.advanceTimersByTime(500); // its timed part: its seconds, no hold
    expect(part(r)?.index).toBe(1);
    r.destroy();
  });

  it("counts a timed part's text in the next part's hold", () => {
    const long = "x".repeat(50);
    const m = machine(
      [line("s", "S."), line("l", `${long}{w=0.2} y.`), line("e", "E.")],
      {
        auto: true,
      },
    );
    vi.advanceTimersByTime(MIN);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(200);
    expect(part(m)?.index).toBe(1);
    // 53 code points held since the line began: 50 + " y.".
    vi.advanceTimersByTime(53 * PER - 1);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("Space on a timed part turns auto-forward off and shows the rest", () => {
    const m = machine(ITEMS, { auto: true });
    vi.advanceTimersByTime(MIN * 4); // -> timed
    expect(at(m)).toBe(2);
    expect(part(m)?.index).toBe(0);
    m.advance();
    expect(m.isAutoAdvance()).toBe(false);
    expect(part(m)?.index).toBe(1);
    vi.advanceTimersByTime(60_000);
    expect(at(m)).toBe(2);
    m.destroy();
  });

  it("Space on a key part turns auto-forward off and stays", () => {
    const m = machine(ITEMS, { auto: true });
    vi.advanceTimersByTime(MIN); // -> three
    m.advance();
    expect(m.isAutoAdvance()).toBe(false);
    expect(part(m)?.index).toBe(0);
    m.destroy();
  });

  it("turning auto-forward on mid-line holds the part on screen from when it showed", () => {
    const m = machine();
    m.advance(); // -> three
    vi.advanceTimersByTime(1000);
    m.setAutoAdvance(true);
    vi.advanceTimersByTime(MIN - 1001);
    expect(part(m)?.index).toBe(0);
    vi.advanceTimersByTime(1);
    expect(part(m)?.index).toBe(1);
    m.destroy();
  });

  it("holds the last part for what is left of a voice line the first part started", () => {
    const m = machine(
      [
        line("s", "S."),
        line("v", "A{w}B.", { audio: { voice: "long" } }),
        line("e", "E."),
      ],
      {
        auto: true,
        audio: { tracks: { long: { file: "l.mp3", durationSeconds: 5 } } },
      },
    );
    m.setVoiceAudible(true);
    vi.advanceTimersByTime(MIN); // -> v, part 1: its text hold alone
    expect(at(m)).toBe(1);
    expect(m.targetSound().voice).toBe("long");
    vi.advanceTimersByTime(MIN);
    expect(part(m)?.index).toBe(1);
    expect(m.targetSound().voice).toBe("long");
    vi.advanceTimersByTime(5000 - MIN - 1);
    expect(at(m)).toBe(1);
    vi.advanceTimersByTime(1);
    expect(at(m)).toBe(2);
    m.destroy();
  });
});

describe("the clock of a part that moves on by itself", () => {
  it("stops under the Esc screen and runs the rest after it", () => {
    const m = machine(ITEMS, { startAt: 1 });
    m.advance(); // -> timed
    vi.advanceTimersByTime(300);
    m.pause();
    vi.advanceTimersByTime(10_000);
    expect(part(m)?.index).toBe(0);
    m.resume();
    vi.advanceTimersByTime(199);
    expect(part(m)?.index).toBe(0);
    vi.advanceTimersByTime(1);
    expect(part(m)?.index).toBe(1);
    m.destroy();
  });
});

describe("a translated line shows in its own parts", () => {
  const words = (
    text: (index: number) => string | undefined,
  ): MachineWords => ({
    itemText: (index) => ({ text: text(index), factor: 1 }),
    prompt: (_id, base) => base,
    label: (_d, _r, base) => base,
  });

  it("cuts the language's text, not the manifest's", () => {
    const n = machine(ITEMS, {
      startAt: 3,
      words: words((index) =>
        index === 4 ? "Un{w} deux{w} trois{w} quatre." : ITEMS[index]?.text,
      ),
    });
    n.advance(); // gone -> after
    expect(at(n)).toBe(4);
    expect(part(n)).toEqual({ index: 0, count: 4 });
    n.destroy();
  });

  it("a new language keeps the part reached, or the new text's last", () => {
    const m = machine();
    m.advance(); // -> three
    m.advance();
    m.advance(); // its last part
    m.setWords(
      words((index) => (index === 1 ? "Un{w} deux." : ITEMS[index]?.text)),
    );
    expect(part(m)).toEqual({ index: 1, count: 2 });
    m.setWords(
      words((index) => (index === 1 ? "Un, deux, trois." : ITEMS[index]?.text)),
    );
    expect(part(m)).toBeUndefined();
    m.destroy();
  });
});
