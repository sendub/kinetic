import { describe, expect, it } from "vitest";

import { createMachine } from "../machine/machine";
import type {
  AnimationItem,
  Arrival,
  ImageItem,
  Item,
  VideoItem,
} from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import { playsOn, readOn, sameMedia } from "./carryon";

// Playing on (docs/content-format.md, "Playing on"; docs/plan.md Phase 65
// item 3b): the pure rules.

const video = (fields: Partial<VideoItem> = {}): VideoItem => ({
  id: "v-1",
  type: "video",
  file: "loop.mp4",
  poster: "loop.poster.jpg",
  durationSeconds: 6,
  ...fields,
});

const animation = (fields: Partial<AnimationItem> = {}): AnimationItem => ({
  id: "a-1",
  type: "animation",
  frames: ["a.f000.jpg", "a.f001.jpg"],
  fps: 4,
  loopCount: 1,
  ...fields,
});

const image = (fields: Partial<ImageItem> = {}): ImageItem => ({
  id: "i-1",
  type: "image",
  file: "room.jpg",
  ...fields,
});

const arrival = (kind: Arrival["kind"], number = 2): Arrival => ({
  kind,
  number,
});

describe("readOn", () => {
  it("is a fresh read arrival with no skip", () => {
    expect(readOn(arrival("read"), 1, false)).toBe(true);
  });

  it.each([
    ["a re-emit of the same arrival", arrival("read", 1), false],
    ["a skip burst", arrival("read"), true],
    ["a skip step", arrival("skip"), false],
    ["a wheel step", arrival("walk"), false],
    ["a jump (the map, a bookmark, the load)", arrival("jump"), false],
    ["no arrival", undefined, false],
  ] as const)("is not %s", (_what, got, skipping) => {
    expect(readOn(got, 1, skipping)).toBe(false);
  });
});

describe("sameMedia", () => {
  it("two videos of one file and range, whatever their layers, lines and passes", () => {
    expect(
      sameMedia(
        video({ layers: [], loopCount: 2 }),
        video({ id: "v-2", text: "A line.", holdSeconds: 9 }),
      ),
    ).toBe(true);
  });

  it("defaults each end of the range as the player plays it", () => {
    expect(
      sameMedia(
        video(),
        video({ startSeconds: 0, endSeconds: 6, loopStartSeconds: 0 }),
      ),
    ).toBe(true);
    expect(
      sameMedia(
        video({ startSeconds: 1 }),
        video({ startSeconds: 1, loopStartSeconds: 1 }),
      ),
    ).toBe(true);
  });

  it.each([
    ["another file", { file: "other.mp4" }],
    ["another start", { startSeconds: 1 }],
    ["another end", { endSeconds: 5 }],
    ["another loop start", { loopStartSeconds: 2 }],
  ])("not a video with %s", (_what, fields) => {
    expect(sameMedia(video(), video(fields))).toBe(false);
  });

  it("two animations of the same frames at the same pace, whatever their loops", () => {
    expect(sameMedia(animation(), animation({ id: "a-2", loopCount: 9 }))).toBe(
      true,
    );
    expect(
      sameMedia(
        animation({ frameSeconds: [0.1, 0.2] }),
        animation({ frameSeconds: [0.1, 0.2] }),
      ),
    ).toBe(true);
  });

  it.each([
    ["other frames", { frames: ["a.f001.jpg", "a.f000.jpg"] }],
    ["a frame more", { frames: ["a.f000.jpg", "a.f001.jpg", "a.f002.jpg"] }],
    ["another fps", { fps: 5 }],
    ["other frame times", { frameSeconds: [0.1, 0.3] }],
  ])("not an animation with %s", (_what, fields) => {
    expect(
      sameMedia(animation({ frameSeconds: [0.1, 0.2] }), animation(fields)),
    ).toBe(false);
  });

  it("two images of one file; never across types", () => {
    expect(sameMedia(image(), image({ id: "i-2" }))).toBe(true);
    expect(sameMedia(image(), image({ file: "hall.jpg" }))).toBe(false);
    expect(sameMedia(video(), animation())).toBe(false);
    expect(sameMedia(undefined, video())).toBe(false);
  });
});

describe("playsOn", () => {
  const shown = video({ id: "v-1" });
  const next = video({ id: "v-2", continues: true });
  const cue = (fields: Partial<Parameters<typeof playsOn>[0]> = {}) => ({
    visual: next as Item,
    shown: shown as Item,
    arrival: arrival("read"),
    lastArrival: 1,
    skipping: false,
    ...fields,
  });

  it("an item with continues read on to from one showing the same media", () => {
    expect(playsOn(cue())).toBe(true);
    expect(
      playsOn(
        cue({
          visual: animation({ id: "a-2", continues: true }),
          shown: animation(),
        }),
      ),
    ).toBe(true);
  });

  it.each([
    ["without continues", { visual: video({ id: "v-2" }) }],
    ["reached by the wheel", { arrival: arrival("walk") }],
    ["reached by a jump", { arrival: arrival("jump") }],
    ["under skip", { skipping: true }],
    ["after other media", { shown: video({ file: "other.mp4" }) }],
    ["after nothing", { shown: undefined }],
    ["after itself", { shown: next }],
    [
      "on an image",
      { visual: image({ id: "i-2" }), shown: image() } as Partial<
        Parameters<typeof playsOn>[0]
      >,
    ],
  ])("not %s", (_what, fields) => {
    expect(playsOn(cue(fields))).toBe(false);
  });
});

// A route's first item repeating the looping video on screen at the menu
// (docs/plan.md Phase 65 item 3c): the pick entering the route reads on
// from the menu's item, so the repeat plays on; the wheel back onto it
// does not.
describe("a pick entering a route that repeats the video", () => {
  const items: Item[] = [
    video({ id: "street" }),
    { id: "ask", type: "text", text: "Which way?" },
    image({ id: "hall", file: "hall.jpg", text: "The hall." }),
    video({ id: "street-again", continues: true, text: "Still here." }),
    image({ id: "after", file: "after.jpg" }),
  ];
  const branches = [
    {
      id: "way",
      after: "ask",
      prompt: "Which way?",
      routes: [
        { id: "hall", label: "Hall", start: "hall", end: "hall" },
        {
          id: "stay",
          label: "Stay",
          start: "street-again",
          end: "street-again",
        },
      ],
      continuingRoute: "stay",
      continueAt: "after",
    },
  ];

  it("plays on at the pick, and not when the wheel comes back onto it", () => {
    const m = createMachine({
      items,
      branches,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
      autoAdvance: false,
    });
    const cue = (shownIndex: number, lastArrival: number) => ({
      visual: items[m.visualIndex()],
      shown: items[shownIndex],
      arrival: m.arrival(),
      lastArrival,
      skipping: m.getState().skipping,
    });
    m.advance(); // the line under the video
    const atMenu = m.visualIndex();
    expect(items[atMenu].id).toBe("street");
    m.advance(); // the choice opens over the video
    expect(m.getState().choice).toBeTruthy();
    const before = m.arrival().number;
    m.choose(1);
    expect(m.getState().cursor).toBe(3);
    expect(playsOn(cue(atMenu, before))).toBe(true);
    m.advance(); // the join
    const joined = m.arrival().number;
    m.wheelBack();
    expect(m.getState().cursor).toBe(3);
    expect(playsOn(cue(4, joined))).toBe(false);
    m.destroy();
  });
});
