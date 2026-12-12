import { describe, expect, it } from "vitest";
import type { Item } from "../machine/types";
import type { SavedContext } from "../storage/types";
import { bookmarkSubject } from "./bookmarks";
import {
  playbackModeFor,
  TIMED_RUN_CAP,
  timedRunAfter,
  upcomingVisualFiles,
} from "./visual";

// The render side of timed items (`moveOn`, docs/content-format.md
// "Timing"; docs/plan.md Phase 66 item 1): a picture that moves on when its
// loops end plays them out, the preload warms a whole run of timed items
// and the stop after it, and a bookmark taken on one names the stop before.

const frame = (id: string, moveOn?: number): Item => ({
  id,
  type: "image",
  file: `${id}.jpg`,
  ...(moveOn === undefined ? {} : { moveOn }),
});

const flipBook: Item = {
  id: "flip",
  type: "animation",
  frames: ["flip.f0.jpg", "flip.f1.jpg"],
  fps: 25,
  loopCount: 1,
  holdLastFrame: true,
  moveOn: "media",
};

describe("playbackModeFor a timed picture", () => {
  const line: Item = { id: "l", type: "text", text: "After the frames." };

  it("plays a media-timed picture's counted loops though a line follows", () => {
    expect(playbackModeFor(flipBook, line, false, "advance", 1, 2)).toBe(
      "loop-once",
    );
  });

  it("keeps the chain for a picture timed in seconds, and the still on a skip", () => {
    const timed: Item = { ...flipBook, moveOn: 0.5 };
    expect(playbackModeFor(timed, line, false, "advance", 1, 2)).toBe(
      "loop-forever",
    );
    expect(playbackModeFor(flipBook, line, true, "nav", 1, 2)).toBe("still");
  });
});

describe("the preload past a run of timed items", () => {
  const items: Item[] = [
    { id: "s0", type: "image", file: "s0.jpg", text: "Look." },
    ...Array.from({ length: 6 }, (_, n) => frame(`t${n + 1}`, 0.04)),
    { id: "s7", type: "image", file: "s7.jpg", text: "There." },
    frame("s8"),
    frame("s9"),
    frame("s10"),
  ];

  it("counts the timed items that follow, up to the cap", () => {
    expect(timedRunAfter(items, 0)).toBe(6);
    expect(timedRunAfter(items, 3)).toBe(3);
    expect(timedRunAfter(items, 7)).toBe(0);
    const long = Array.from({ length: TIMED_RUN_CAP + 5 }, (_, n) =>
      frame(`f${n}`, 0.04),
    );
    expect(timedRunAfter(long, -1)).toBe(TIMED_RUN_CAP);
  });

  it("warms every frame of the run and the stops after it from the item before", () => {
    const files = upcomingVisualFiles(items, 0, 3 + timedRunAfter(items, 0));
    expect(files).toEqual([
      "t1.jpg",
      "t2.jpg",
      "t3.jpg",
      "t4.jpg",
      "t5.jpg",
      "t6.jpg",
      "s7.jpg",
      "s8.jpg",
      "s9.jpg",
    ]);
  });
});

describe("a bookmark taken on a timed item", () => {
  const saved = (lastShown: string): SavedContext =>
    ({ lastShown, stack: [], playedRoutes: [] }) as unknown as SavedContext;

  it("names the stop before it, with that stop's own still", () => {
    expect(bookmarkSubject(frame("t2", 0.04), saved("s0"))).toEqual({
      itemId: "s0",
      thumb: false,
    });
  });

  it("names the item on screen elsewhere, its picture the thumbnail", () => {
    expect(bookmarkSubject(frame("s7"), saved("s7"))).toEqual({
      itemId: "s7",
      thumb: true,
    });
    // A choice offered again is drawn over another item than its place.
    expect(bookmarkSubject(frame("after"), saved("end"))).toEqual({
      itemId: "after",
      thumb: true,
    });
  });
});
