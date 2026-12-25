import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMachine, SKIP_PICTURE_WAIT_MS } from "./machine";
import type { Item } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// A skip burst and the stage (docs/plan.md Phase 69 item 4): each picture
// is shown for a dwell counted from when it was drawn, waited for at most
// SKIP_PICTURE_WAIT_MS, and what shows nothing is passed in no time.

const DWELL = DEFAULT_SETTINGS.skipDwellMs;

const picture = (id: string, extra: Partial<Item> = {}): Item =>
  ({ id, type: "image", file: `${id}.jpg`, ...extra }) as Item;
const line = (id: string, extra: Partial<Item> = {}): Item =>
  ({ id, type: "text", text: "Rain on the quay.", ...extra }) as Item;

function burst(items: readonly Item[], blank: readonly string[] = []) {
  const m = createMachine({
    items,
    settings: { ...DEFAULT_SETTINGS, skipAll: true, playAllRoutes: false },
    autoAdvance: false,
  });
  const stage = { coming: false };
  m.setSkipStage({
    coming: () => stage.coming,
    blank: (index) => blank.includes(items[index].id),
  });
  const at = () => items[m.getState().cursor].id;
  return { m, stage, at };
}

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("a picture on its way", () => {
  const ITEMS = [picture("a"), picture("b"), picture("c"), picture("d")];

  it("is waited for, and its dwell counted from when it was drawn", () => {
    const { m, stage, at } = burst(ITEMS);
    m.toggleSkip();
    vi.advanceTimersByTime(DWELL);
    expect(at()).toBe("b");
    stage.coming = true;
    vi.advanceTimersByTime(200);
    expect(at()).toBe("b");
    stage.coming = false;
    m.skipPainted(Date.now() - 5); // drawn 5 ms ago, painted now
    vi.advanceTimersByTime(DWELL - 6);
    expect(at()).toBe("b");
    vi.advanceTimersByTime(1);
    expect(at()).toBe("c");
    m.destroy();
  });

  it("painted late, stays a moment longer all the same", () => {
    const { m, stage, at } = burst(ITEMS);
    m.toggleSkip();
    vi.advanceTimersByTime(DWELL);
    stage.coming = true;
    vi.advanceTimersByTime(200);
    stage.coming = false;
    m.skipPainted(Date.now() - 100);
    vi.advanceTimersByTime(7);
    expect(at()).toBe("b");
    vi.advanceTimersByTime(1);
    expect(at()).toBe("c");
    m.destroy();
  });

  it("whose drawing took longer than its dwell is still painted before the next", () => {
    const m = createMachine({
      items: ITEMS,
      settings: { ...DEFAULT_SETTINGS, skipAll: true, playAllRoutes: false },
      autoAdvance: false,
    });
    let coming = false;
    m.setSkipStage({
      coming: () => coming,
      blank: (index) => {
        if (index !== 1) return false;
        coming = true;
        vi.setSystemTime(Date.now() + 100); // slow to say
        return false;
      },
    });
    m.toggleSkip();
    vi.advanceTimersByTime(DWELL + 1);
    expect(m.getState().cursor).toBe(1);
    m.destroy();
  });

  it("is given up on after SKIP_PICTURE_WAIT_MS, seen all the same", () => {
    const { m, stage, at } = burst(ITEMS);
    m.toggleSkip();
    vi.advanceTimersByTime(DWELL);
    stage.coming = true;
    vi.advanceTimersByTime(SKIP_PICTURE_WAIT_MS - 1);
    expect(at()).toBe("b");
    vi.advanceTimersByTime(1);
    expect(at()).toBe("c");
    expect(m.visitedList()).toEqual([0, 1, 2]);
    m.destroy();
  });

  it("holds nothing outside a burst: Space ends it there and reads on", () => {
    const { m, stage, at } = burst(ITEMS);
    m.toggleSkip();
    vi.advanceTimersByTime(DWELL);
    stage.coming = true;
    m.toggleSkip(); // off
    m.skipPainted(Date.now());
    vi.advanceTimersByTime(10_000);
    expect(at()).toBe("b");
    m.advance();
    expect(at()).toBe("c");
    m.destroy();
  });
});

describe("what a burst passes in no time", () => {
  /** The ids the burst stands on, one dwell apart, and those it passes. */
  function walk(items: readonly Item[], blank: readonly string[] = []) {
    const { m, at } = burst(items, blank);
    const passed: string[] = [];
    m.subscribe((state) => {
      if (state.passed === true) passed.push(items[state.cursor].id);
    });
    const stood = [at()];
    m.toggleSkip();
    while (m.getState().skipping) {
      vi.advanceTimersByTime(DWELL);
      stood.push(at());
    }
    const seen = m.visitedList();
    m.destroy();
    return { stood, passed, seen };
  }

  it("a plain line, a blank picture and a timed item of no time, each marked seen", () => {
    const items = [
      picture("a"),
      line("a-1"),
      picture("black"),
      picture("flash", { moveOn: 0 }),
      picture("b"),
      picture("c"),
    ];
    const { stood, passed, seen } = walk(items, ["black"]);
    expect(stood).toEqual(["a", "b", "c"]);
    expect(passed).toEqual(["a-1", "black", "flash"]);
    expect(seen).toEqual([0, 1, 2, 3, 4, 5]);
  });

  it("a line with sprites of its own is a picture", () => {
    const eve = { file: "eve.png", x: 0, y: 0, width: 10, height: 10 };
    const items = [
      picture("a"),
      line("a-1", { layers: [eve] } as Partial<Item>),
      picture("b"),
    ];
    expect(walk(items).stood).toEqual(["a", "a-1", "b"]);
  });

  it("a flip-book after its first frame that is not blank; the next one shows its own", () => {
    const items = [
      picture("a"),
      picture("f0", { moveOn: 0.1 }),
      picture("f1", { moveOn: 0.1 }),
      picture("f2", { moveOn: 0.1 }),
      line("f-line"),
      picture("g0", { moveOn: 0.1 }),
      picture("g1", { moveOn: 0.1 }),
      picture("b"),
    ];
    expect(walk(items, ["f0"]).stood).toEqual(["a", "f1", "g0", "b"]);
  });
});
