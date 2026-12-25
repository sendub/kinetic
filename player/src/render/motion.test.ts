import { describe, expect, it, onTestFinished, vi } from "vitest";

import type {
  Arrival,
  ImageItem,
  Layer,
  MotionTrack,
  VideoItem,
} from "../machine/types";
import {
  applyColor,
  cssTransform,
  IDENTITY_COLOR,
  isStill,
  layerClocks,
  layerLeaves,
  motionGoesOn,
  motionKeyframes,
  motionRestarts,
  motionSeconds,
  pictureClockGoesOn,
  placement,
  poseAt,
  reducedPose,
  reducedValue,
  STILL_POSE,
  sameMotion,
  trackBreaks,
  trackSeconds,
  trackValue,
  usableMotion,
  warp,
  wholeSeconds,
} from "./motion";
import { clockSeconds, createMotionRun, startClock } from "./motionrun";

// Motion (docs/content-format.md, "Motion"; docs/plan.md Phase 65 item
// 6): the track maths and the clock rules.

const close = (got: number, want: number, digits = 9) =>
  expect(got).toBeCloseTo(want, digits);

describe("warp: Ren'Py's warpers (renpy/common/000atl.rpy, _warper)", () => {
  it.each([0, 0.1, 0.25, 0.5, 0.75, 0.9, 1])("at %s", (x) => {
    close(warp("linear", x), x);
    close(warp(undefined, x), x);
    close(warp("ease", x), 0.5 - Math.cos(Math.PI * x) / 2);
    close(warp("easein", x), Math.cos(((1 - x) * Math.PI) / 2));
    close(warp("easeout", x), 1 - Math.cos((x * Math.PI) / 2));
  });

  it("names easein fast-then-slow and easeout slow-then-fast, as Ren'Py does", () => {
    close(warp("easein", 0.5), Math.SQRT1_2);
    close(warp("easeout", 0.5), 1 - Math.SQRT1_2);
    close(warp("ease", 0.5), 0.5);
  });

  it("clamps the fraction done to 0..1", () => {
    expect(warp("ease", -1)).toBe(0);
    close(warp("ease", 2), 1);
  });

  it("reads a sampled curve linearly between its even samples", () => {
    const curve = [0, 0.8, 0.9, 1];
    close(warp(curve, 0), 0);
    close(warp(curve, 1 / 3), 0.8);
    close(warp(curve, 1 / 6), 0.4);
    close(warp(curve, 0.5), 0.85);
    close(warp(curve, 1), 1);
    // A game's warper may overshoot between its ends.
    close(warp([0, 1.2, 1], 0.5), 1.2);
  });
});

describe("trackValue", () => {
  const pushIn: MotionTrack = {
    from: 1,
    steps: [{ to: 1.2, seconds: 25, ease: "linear" }],
  };

  it("is `from` before its first step and the end after its last", () => {
    expect(trackValue(pushIn, -1)).toBe(1);
    expect(trackValue(pushIn, 0)).toBe(1);
    close(trackValue(pushIn, 12.5) as number, 1.1);
    expect(trackValue(pushIn, 25)).toBe(1.2);
    expect(trackValue(pushIn, 100)).toBe(1.2);
    expect(trackSeconds(pushIn)).toBe(25);
  });

  it("eases each step from the value before it", () => {
    const track: MotionTrack = {
      from: 0.5,
      steps: [
        { to: 0, seconds: 8, ease: "ease" },
        { to: 1, seconds: 8, ease: "easein" },
      ],
    };
    close(trackValue(track, 2) as number, 0.5 - 0.5 * warp("ease", 0.25));
    close(trackValue(track, 12) as number, warp("easein", 0.5));
  });

  it("holds the value through a pause (a step with no to)", () => {
    const track: MotionTrack = {
      from: 0,
      steps: [{ to: 1, seconds: 1 }, { seconds: 2 }, { to: 0, seconds: 1 }],
    };
    expect(trackValue(track, 1.5)).toBe(1);
    expect(trackValue(track, 2.99)).toBe(1);
    close(trackValue(track, 3.5) as number, 0.5);
    expect(trackSeconds(track)).toBe(4);
  });

  it("jumps at a 0-second step: the value at its time is the one after", () => {
    const track: MotionTrack = {
      from: 0,
      steps: [
        { to: 1, seconds: 1 },
        { to: 0, seconds: 0 },
        { to: 1, seconds: 1 },
      ],
    };
    close(trackValue(track, 0.999) as number, 0.999);
    expect(trackValue(track, 1)).toBe(0);
    close(trackValue(track, 1.5) as number, 0.5);
  });

  it("repeats a count of passes, each later one from where the last ended", () => {
    const track: MotionTrack = {
      from: 0.5,
      steps: [
        { to: 0, seconds: 1 },
        { to: 1, seconds: 1 },
      ],
      repeat: 3,
    };
    expect(trackSeconds(track)).toBe(6);
    close(trackValue(track, 0.5) as number, 0.25); // 0.5 -> 0, first pass
    close(trackValue(track, 2.5) as number, 0.5); // 1 -> 0, a later pass
    close(trackValue(track, 3.5) as number, 0.5); // 0 -> 1
    expect(trackValue(track, 6)).toBe(1);
    expect(trackValue(track, 60)).toBe(1);
  });

  it("repeats for ever with `repeat: true`", () => {
    const track: MotionTrack = {
      from: 0,
      steps: [
        { to: 1, seconds: 0.5 },
        { to: 0, seconds: 0.5 },
      ],
      repeat: true,
    };
    expect(trackSeconds(track)).toBe(Number.POSITIVE_INFINITY);
    close(trackValue(track, 1000.25) as number, 0.5);
    close(trackValue(track, 1000.75) as number, 0.5);
    close(trackValue(track, 1000.5) as number, 1);
  });

  it("is a still value with no steps", () => {
    const track: MotionTrack = { from: 0.4 };
    expect(trackValue(track, 0)).toBe(0.4);
    expect(trackValue(track, 99)).toBe(0.4);
    expect(trackSeconds(track)).toBe(0);
    expect(isStill({ alpha: track })).toBe(true);
  });

  it("interpolates a colour matrix entry by entry", () => {
    const grey = [
      0.3, 0.59, 0.11, 0, 0, 0.3, 0.59, 0.11, 0, 0, 0.3, 0.59, 0.11, 0, 0, 0, 0,
      0, 1, 0,
    ];
    const track: MotionTrack = {
      from: IDENTITY_COLOR,
      steps: [{ to: grey, seconds: 2 }],
    };
    const half = trackValue(track, 1) as number[];
    expect(half).toHaveLength(20);
    half.forEach((n, i) => {
      close(n, (IDENTITY_COLOR[i] + grey[i]) / 2);
    });
  });

  it("lists every step's corner in a span", () => {
    const track: MotionTrack = {
      from: 0,
      steps: [
        { to: 1, seconds: 1 },
        { to: 0, seconds: 2 },
      ],
      repeat: 2,
    };
    expect(trackBreaks(track, 0, 10)).toEqual([1, 3, 4, 6]);
    expect(trackBreaks(track, 2, 5)).toEqual([3, 4]);
  });
});

describe("a loop after a lead-in (`loopFrom`, Phase 65 item 7c)", () => {
  // Ren'Py's `alpha 0`, `linear 2 alpha 1`, then a block swaying
  // `linear 4 xalign 0.4`, `linear 4 xalign 0.6` and repeating.
  const sway: MotionTrack = {
    from: 0.5,
    steps: [{ seconds: 2 }, { to: 0.4, seconds: 4 }, { to: 0.6, seconds: 4 }],
    repeat: true,
    loopFrom: 1,
  };
  const lead: MotionTrack = {
    from: 0,
    steps: [
      { to: 1, seconds: 2 },
      { to: 0.5, seconds: 1 },
      { to: 1, seconds: 1 },
    ],
    repeat: 2,
    loopFrom: 1,
  };

  it("plays the steps before loopFrom once, then repeats the rest", () => {
    expect(trackValue(sway, 1)).toBe(0.5); // the lead-in's pause
    expect(trackValue(sway, 2)).toBe(0.5); // the loop's start
    close(trackValue(sway, 4) as number, 0.45);
    close(trackValue(sway, 6) as number, 0.4);
    close(trackValue(sway, 8) as number, 0.5);
    // Later passes start where the one before ended: 0.6 -> 0.4 -> 0.6.
    close(trackValue(sway, 10) as number, 0.6);
    close(trackValue(sway, 12) as number, 0.5);
    close(trackValue(sway, 2 + 8 * 100 + 4) as number, 0.4);
    expect(trackSeconds(sway)).toBe(Number.POSITIVE_INFINITY);
  });

  it("counts the passes after the lead-in, then ends where the last ended", () => {
    expect(trackSeconds(lead)).toBe(2 + 2 * 2);
    close(trackValue(lead, 1) as number, 0.5); // 0 -> 1 over the lead-in
    expect(trackValue(lead, 2)).toBe(1);
    close(trackValue(lead, 2.5) as number, 0.75); // 1 -> 0.5
    close(trackValue(lead, 3.5) as number, 0.75); // 0.5 -> 1
    close(trackValue(lead, 4.5) as number, 0.75); // the second pass
    expect(trackValue(lead, 6)).toBe(1);
    expect(trackValue(lead, 60)).toBe(1);
  });

  it("lists the lead-in's corners and each pass's after it", () => {
    expect(trackBreaks(lead, 0, 10)).toEqual([2, 3, 4, 5, 6]);
    expect(trackBreaks(sway, 0, 19)).toEqual([2, 6, 10, 14, 18]);
    expect(trackBreaks(sway, 7, 15)).toEqual([10, 14]);
  });

  it("shows under reduced motion a loop for ever at its start, after the lead-in", () => {
    const fadeThenSway: MotionTrack = {
      from: 0,
      steps: [
        { to: 1, seconds: 2 },
        { to: 0.4, seconds: 4 },
        { to: 0.6, seconds: 4 },
      ],
      repeat: true,
      loopFrom: 1,
    };
    expect(reducedValue(fadeThenSway)).toBe(1);
    expect(reducedValue(sway)).toBe(0.5);
    // A counted loop ends: its end.
    expect(reducedValue(lead)).toBe(1);
    expect(reducedPose({ alpha: fadeThenSway }).alpha).toBe(1);
  });

  it("is a plain repeat at loopFrom 0", () => {
    const plain: MotionTrack = {
      from: 0,
      steps: [
        { to: 1, seconds: 1 },
        { to: 0, seconds: 1 },
      ],
      repeat: 2,
    };
    const zero = { ...plain, loopFrom: 0 };
    for (const at of [0, 0.5, 1.5, 2.5, 3.5, 4]) {
      expect(trackValue(zero, at)).toBe(trackValue(plain, at));
    }
    expect(trackSeconds(zero)).toBe(4);
  });

  it("keyframes a window across the loop's start", () => {
    const tracks = {
      xoffset: {
        ...sway,
        from: 0,
        steps: [
          { to: 20, seconds: 2 },
          { to: 0, seconds: 1 },
          { to: 20, seconds: 1 },
        ],
      },
    };
    const frames = motionKeyframes(tracks, 1, 5, 100, 100);
    const at = (offset: number) =>
      frames.filter((f) => Math.abs(f.offset - offset) < 1e-9);
    const lastOf = <T>(list: T[]): T => list[list.length - 1];
    // xoffset 10 at 1 s, 20 at the loop's start (2 s), 0 at 3 s, 20 at 4 s
    // (the second pass from where the first ended) and 0 at 5 s: a
    // percentage of the 100-pixel box.
    expect(at(0)[0].transform).toContain("translate(10%");
    expect(lastOf(at(0.25)).transform).toContain("translate(20%");
    expect(lastOf(at(0.5)).transform).toContain("translate(0%");
    expect(lastOf(at(0.75)).transform).toContain("translate(20%");
    expect(lastOf(at(1)).transform).toContain("translate(0%");
  });

  it("is left out without a repeat, or with an index no step has", () => {
    const steps = [
      { to: 1, seconds: 1 },
      { to: 0, seconds: 1 },
    ];
    const kept = (track: unknown) =>
      Object.keys(usableMotion({ tracks: { alpha: track } })?.tracks ?? {});
    expect(kept({ from: 0, steps, repeat: true, loopFrom: 1 })).toEqual([
      "alpha",
    ]);
    expect(kept({ from: 0, steps, loopFrom: 1 })).toEqual([]);
    expect(kept({ from: 0, steps, repeat: true, loopFrom: 2 })).toEqual([]);
    expect(kept({ from: 0, steps, repeat: true, loopFrom: -1 })).toEqual([]);
    expect(kept({ from: 0, steps, repeat: true, loopFrom: 0.5 })).toEqual([]);
    // The repeated steps must take time.
    expect(
      kept({
        from: 0,
        steps: [
          { to: 1, seconds: 1 },
          { to: 0, seconds: 0 },
        ],
        repeat: true,
        loopFrom: 1,
      }),
    ).toEqual([]);
  });
});

describe("reduced motion", () => {
  it("shows a motion that ends at its end, a loop at its start", () => {
    const fadeIn: MotionTrack = {
      from: 0,
      steps: [{ to: 1, seconds: 1 }],
    };
    const flash: MotionTrack = {
      from: 1,
      steps: [{ to: 0, seconds: 0.3 }],
      repeat: 3,
    };
    const loop: MotionTrack = {
      from: 0.5,
      steps: [
        { to: 0, seconds: 8 },
        { to: 1, seconds: 8 },
      ],
      repeat: true,
    };
    expect(reducedValue(fadeIn)).toBe(1);
    expect(reducedValue(flash)).toBe(0);
    expect(reducedValue(loop)).toBe(0.5);
    expect(reducedValue({ from: 0.3 })).toBe(0.3);
    const pose = reducedPose({ alpha: fadeIn, xalign: loop });
    expect(pose.alpha).toBe(1);
    expect(pose.xalign).toBe(0.5);
    expect(pose.zoom).toBe(1);
  });
});

describe("placement: as Ren'Py's align places a displayable", () => {
  // The stage-pixel edges of a picture placed in a box of w x h at (x, y).
  const edges = (
    pose: Parameters<typeof placement>[0],
    box: { x: number; y: number; width: number; height: number },
  ) => {
    const at = placement(pose, box.width, box.height);
    const cx = box.x + box.width / 2 + at.tx * box.width;
    const cy = box.y + box.height / 2 + at.ty * box.height;
    const w = Math.abs(at.sx) * box.width;
    const h = Math.abs(at.sy) * box.height;
    return {
      left: cx - w / 2,
      right: cx + w / 2,
      top: cy - h / 2,
      bottom: cy + h / 2,
    };
  };
  const stage = { x: 0, y: 0, width: 1280, height: 720 };

  it("puts the picture's point at xalign at that fraction of the stage", () => {
    for (const xalign of [0, 0.25, 0.5, 1]) {
      const got = edges({ ...STILL_POSE, zoom: 1.2, xalign }, stage);
      // Ren'Py: xpos = xalign * 1280, xanchor = xalign * 1536.
      close(got.left, xalign * 1280 - xalign * 1536, 6);
      close(got.right - got.left, 1536, 6);
    }
  });

  it("zooms about the centre with no align: the picture keeps its place", () => {
    const got = edges({ ...STILL_POSE, zoom: 1.5 }, stage);
    close((got.left + got.right) / 2, 640, 6);
    close((got.top + got.bottom) / 2, 360, 6);
  });

  it("adds xoffset and yoffset in stage pixels", () => {
    const got = edges({ ...STILL_POSE, xoffset: 30, yoffset: -12 }, stage);
    close(got.left, 30, 6);
    close(got.top, -12, 6);
  });

  it("places a layer in its own box: yalign 1 keeps its feet on the box's bottom", () => {
    const box = { x: 600, y: 100, width: 220, height: 420 };
    const got = edges({ ...STILL_POSE, zoom: 2, xalign: 0.5, yalign: 1 }, box);
    close(got.bottom, 520, 6);
    close((got.left + got.right) / 2, 710, 6);
    close(got.bottom - got.top, 840, 6);
    const left = edges({ ...STILL_POSE, zoom: 0.5, xalign: 0 }, box);
    close(left.left, 600, 6);
  });

  it("mirrors with a negative zoom, its size as without", () => {
    const at = placement({ ...STILL_POSE, xzoom: -1, xalign: 0 }, 1280, 720);
    expect(at.sx).toBe(-1);
    close(at.tx, 0);
  });

  it("writes CSS turning about the centre after the move", () => {
    const at = placement(
      { ...STILL_POSE, zoom: 1.2, xalign: 0, rotate: 5 },
      1280,
      720,
    );
    expect(cssTransform(at)).toBe(
      "translate(10%, 0%) rotate(5deg) scale(1.2, 1.2)",
    );
  });
});

describe("applyColor", () => {
  it("applies a 4x5 matrix to straight sRGB, clamped", () => {
    expect(applyColor(IDENTITY_COLOR, [0.2, 0.4, 0.6, 1])).toEqual([
      0.2, 0.4, 0.6, 1,
    ]);
    const brighter = [...IDENTITY_COLOR];
    brighter[4] = 0.5;
    expect(applyColor(brighter, [0.7, 0, 0, 1])[0]).toBe(1);
  });
});

describe("motionKeyframes", () => {
  it("samples transform and opacity, offsets from 0 to 1, a jump kept as one", () => {
    const frames = motionKeyframes(
      {
        alpha: {
          from: 1,
          steps: [
            { to: 0, seconds: 0.5 },
            { to: 1, seconds: 0 },
            { to: 0, seconds: 0.5 },
          ],
        },
      },
      0,
      1,
      1280,
      720,
    );
    expect(frames[0].offset).toBe(0);
    expect(frames[frames.length - 1]?.offset).toBe(1);
    for (let i = 1; i < frames.length; i += 1) {
      expect(frames[i].offset).toBeGreaterThanOrEqual(frames[i - 1].offset);
    }
    const atJump = frames.filter((f) => f.offset === 0.5);
    expect(atJump.map((f) => Math.round(f.opacity * 1000) / 1000)).toEqual([
      0, 1,
    ]);
    expect(frames.length).toBeGreaterThanOrEqual(30);
  });
});

describe("usableMotion", () => {
  it("keeps well-formed tracks and leaves a bad one out on its own", () => {
    const got = usableMotion({
      tracks: {
        zoom: { from: 1, steps: [{ to: 1.2, seconds: 25 }] },
        alpha: { from: 2 },
        spin: { from: 0 },
        xalign: { from: 0, steps: [{ to: 1, seconds: 1, ease: "bounce" }] },
      },
    });
    expect(Object.keys(got?.tracks ?? {})).toEqual(["zoom"]);
  });

  it("drops a leave that never ends and a repeat with no time", () => {
    expect(
      usableMotion({
        leave: {
          tracks: {
            alpha: { from: 1, steps: [{ to: 0, seconds: 1 }], repeat: true },
          },
        },
      }),
    ).toBeNull();
    expect(
      usableMotion({ tracks: { zoom: { from: 1, repeat: true } } }),
    ).toBeNull();
  });

  it("is null for no motion", () => {
    expect(usableMotion(undefined)).toBeNull();
    expect(usableMotion({})).toBeNull();
  });

  it("times a motion by its longest track", () => {
    expect(
      motionSeconds({
        zoom: { from: 1, steps: [{ to: 2, seconds: 3 }] },
        alpha: { from: 1, steps: [{ to: 0, seconds: 1 }], repeat: 2 },
      }),
    ).toBe(3);
  });
});

// --- the clock -------------------------------------------------------------

const PUSH = {
  tracks: { zoom: { from: 1, steps: [{ to: 1.2, seconds: 25 }] } },
};
const image = (fields: Partial<ImageItem> = {}): ImageItem => ({
  id: "i-1",
  type: "image",
  file: "room.jpg",
  motion: PUSH,
  ...fields,
});
const arrival = (kind: Arrival["kind"], number = 2): Arrival => ({
  kind,
  number,
});
const cue = (
  shown: ImageItem | VideoItem | undefined,
  visual: ImageItem | VideoItem | undefined,
  got: Arrival | undefined,
  skipping = false,
) => ({ visual, shown, arrival: got, lastArrival: 1, skipping });

describe("motionGoesOn", () => {
  it("goes on reading on to the same picture with the same motion", () => {
    const next = image({ id: "i-2", motion: structuredClone(PUSH) });
    expect(motionGoesOn(cue(image(), next, arrival("read")))).toBe(true);
  });

  it.each([
    ["a wheel step", arrival("walk")],
    ["a jump (the map, a bookmark, a reload)", arrival("jump")],
    ["a skip step", arrival("skip")],
    ["no arrival", undefined],
  ] as const)("starts again on %s", (_what, got) => {
    expect(motionGoesOn(cue(image(), image({ id: "i-2" }), got))).toBe(false);
  });

  it("starts again under a skip burst", () => {
    expect(
      motionGoesOn(cue(image(), image({ id: "i-2" }), arrival("read"), true)),
    ).toBe(false);
  });

  it("starts again for a different motion or a different picture", () => {
    const faster = image({
      id: "i-2",
      motion: {
        tracks: { zoom: { from: 1, steps: [{ to: 1.2, seconds: 20 }] } },
      },
    });
    expect(motionGoesOn(cue(image(), faster, arrival("read")))).toBe(false);
    expect(
      motionGoesOn(
        cue(image(), image({ id: "i-2", file: "hall.jpg" }), arrival("read")),
      ),
    ).toBe(false);
    expect(motionGoesOn(cue(undefined, image(), arrival("read")))).toBe(false);
  });

  it("goes on to another picture or motion with motionContinues, reading on only", () => {
    const night = image({
      id: "i-2",
      file: "night.jpg",
      motion: {
        tracks: { zoom: { from: 1, steps: [{ to: 1.2, seconds: 20 }] } },
      },
      motionContinues: true,
    });
    expect(motionGoesOn(cue(image(), night, arrival("read")))).toBe(true);
    expect(motionGoesOn(cue(image(), night, arrival("walk")))).toBe(false);
    expect(motionGoesOn(cue(image(), night, arrival("read"), true))).toBe(
      false,
    );
  });

  it("starts with motionContinues when either picture does not move", () => {
    const night = image({
      id: "i-2",
      file: "night.jpg",
      motionContinues: true,
    });
    expect(
      motionGoesOn(cue(image({ motion: undefined }), night, arrival("read"))),
    ).toBe(false);
    expect(pictureClockGoesOn(image(), { ...night, motion: undefined })).toBe(
      false,
    );
    expect(pictureClockGoesOn(image(), night)).toBe(true);
    expect(
      pictureClockGoesOn(image(), { id: "t", type: "text", text: "Hi." }),
    ).toBe(false);
  });
});

describe("motionRestarts", () => {
  it("restarts the motion on screen on any fresh arrival but reading on", () => {
    expect(motionRestarts(arrival("walk"), 1, false)).toBe(true);
    expect(motionRestarts(arrival("jump"), 1, false)).toBe(true);
    expect(motionRestarts(arrival("skip"), 1, false)).toBe(true);
    expect(motionRestarts(arrival("read"), 1, true)).toBe(true);
    expect(motionRestarts(arrival("read"), 1, false)).toBe(false);
    expect(motionRestarts(arrival("walk", 1), 1, false)).toBe(false);
    expect(motionRestarts(undefined, 1, false)).toBe(false);
  });
});

describe("sameMotion", () => {
  it("is deep equality, absent fields equal to missing ones", () => {
    expect(sameMotion(PUSH, structuredClone(PUSH))).toBe(true);
    expect(sameMotion(undefined, undefined)).toBe(true);
    expect(sameMotion(PUSH, undefined)).toBe(false);
    expect(
      sameMotion(
        { tracks: { zoom: { from: 1 } } },
        { tracks: { zoom: { from: 1, steps: undefined } } },
      ),
    ).toBe(true);
    expect(
      sameMotion(
        { tracks: { zoom: { from: 1 } } },
        { tracks: { zoom: { from: 2 } } },
      ),
    ).toBe(false);
  });
});

describe("a layer's clock and its leaving", () => {
  const flash = {
    tracks: { alpha: { from: 1, steps: [{ to: 0, seconds: 0.2 }] } },
  };
  const layer = (fields: Partial<Layer>): Layer => ({
    file: "eve.png",
    x: 100,
    y: 50,
    width: 200,
    height: 400,
    ...fields,
  });

  it("takes the clock of the first untaken layer with its picture and motion", () => {
    const before = [
      layer({ file: "ben.png", motion: flash }),
      layer({ motion: flash }),
    ];
    expect(layerClocks([layer({ motion: flash })], before)).toEqual([1]);
    expect(
      layerClocks([layer({ motion: flash }), layer({ motion: flash })], before),
    ).toEqual([1, -1]);
    expect(
      layerClocks([layer({ file: "eve-happy.png", motion: flash })], before),
    ).toEqual([-1]);
    expect(layerClocks([layer({})], before)).toEqual([-1]);
  });

  it("with motionContinues takes a moving layer's clock whatever its picture", () => {
    const bob = {
      tracks: { yoffset: { from: 0, steps: [{ to: -4, seconds: 1 }] } },
    };
    const sad = layer({
      file: "eve-sad.png",
      width: 210,
      motion: bob,
      motionContinues: true,
    });
    // Ben keeps his own clock first; Eve's new picture takes her old one.
    expect(
      layerClocks(
        [layer({ file: "ben.png", x: 600, motion: flash }), sad],
        [
          layer({ file: "ben.png", x: 600, motion: flash }),
          layer({ motion: flash }),
        ],
      ),
    ).toEqual([0, 1]);
    // In its own box before another moving layer, else the first free one.
    expect(
      layerClocks(
        [{ ...sad, width: 200 }],
        [
          layer({ file: "ann.png", x: 600, motion: bob }),
          layer({ motion: bob }),
        ],
      ),
    ).toEqual([1]);
    expect(
      layerClocks(
        [sad],
        [
          layer({ file: "still.png" }),
          layer({ file: "ann.png", x: 600, motion: bob }),
        ],
      ),
    ).toEqual([1]);
    // Never a still layer's, nor one already taken, nor without the flag.
    expect(layerClocks([sad], [layer({})])).toEqual([-1]);
    expect(
      layerClocks(
        [{ ...sad, motionContinues: undefined }],
        [layer({ motion: bob })],
      ),
    ).toEqual([-1]);
  });

  it("leaves when no layer next shows its picture or stands in its box", () => {
    expect(layerLeaves(layer({}), [])).toBe(true);
    expect(layerLeaves(layer({}), [layer({ file: "eve-happy.png" })])).toBe(
      false,
    );
    expect(layerLeaves(layer({}), [layer({ x: 600 })])).toBe(false);
    expect(layerLeaves(layer({}), [layer({ file: "ben.png", x: 600 })])).toBe(
      true,
    );
  });
});

describe("a run's clock", () => {
  const element = () => {
    const style: Record<string, string> = {};
    return {
      style,
      offsetWidth: 640,
      ownerDocument: {},
    } as unknown as HTMLElement;
  };

  it("plays on a clock started earlier: its pose is the clock's time", () => {
    const clock = startClock(globalThis.performance.now() - 12_500);
    const run = createMotionRun(element(), PUSH.tracks, {
      width: 1280,
      height: 720,
      reduced: false,
      clock,
    });
    expect(clockSeconds(clock)).toBeGreaterThanOrEqual(12.5);
    expect(run.pose().zoom).toBeGreaterThan(1.099);
    expect(run.pose().zoom).toBeLessThan(1.11);
    run.restart();
    expect(run.pose().zoom).toBeLessThan(1.01);
    run.stop();
  });

  it("holds the pose while paused and plays on after", () => {
    const clock = startClock(globalThis.performance.now() - 5000);
    const run = createMotionRun(element(), PUSH.tracks, {
      width: 1280,
      height: 720,
      reduced: false,
      clock,
    });
    run.pause();
    const held = run.pose().zoom;
    expect(clock.pausedAt).not.toBeNull();
    run.resume();
    expect(clock.pausedAt).toBeNull();
    expect(run.pose().zoom).toBeGreaterThanOrEqual(held);
    expect(run.pose().zoom).toBeLessThan(held + 0.01);
    run.stop();
  });

  it("draws the reduced pose still under reduced motion", () => {
    const el = element();
    const run = createMotionRun(
      el,
      {
        zoom: PUSH.tracks.zoom,
        alpha: { from: 0, steps: [{ to: 1, seconds: 1 }] },
      },
      { width: 1280, height: 720, reduced: true },
    );
    expect(run.pose().zoom).toBe(1.2);
    expect(el.style.transform).toBe(
      "translate(0%, 0%) rotate(0deg) scale(1.2, 1.2)",
    );
    expect(el.style.opacity).toBe("");
    run.stop();
  });

  it("starts a still pose with a static style", () => {
    const el = element();
    createMotionRun(
      el,
      { alpha: { from: 0.5 } },
      {
        width: 1280,
        height: 720,
        reduced: false,
      },
    );
    expect(el.style.opacity).toBe("0.5");
  });

  it("plays a loop after a lead-in in windows, and poses it for `b`", () => {
    const made: { frames: Keyframe[]; currentTime: number | null }[] = [];
    const el = {
      ...element(),
      animate(frames: Keyframe[]) {
        const animation = {
          frames,
          currentTime: null as number | null,
          cancel() {},
          pause() {},
        };
        made.push(animation);
        return animation;
      },
    } as unknown as HTMLElement;
    const tracks = {
      alpha: { from: 0, steps: [{ to: 1, seconds: 2 }] },
      xoffset: {
        from: 0,
        steps: [{ seconds: 2 }, { to: 64, seconds: 4 }, { to: 0, seconds: 4 }],
        repeat: true as const,
        loopFrom: 1,
      },
    };
    // Six seconds on: the fade-in done, the sway at its far end. The page's
    // time stands still meanwhile: the sway turns there at 16 px a second,
    // and at load average 30 the wall clock moved on 88 ms between the
    // clock's start and the pose (docs/plan.md Phase 65 item 7f).
    const at = globalThis.performance.now();
    const stopped = vi.spyOn(globalThis.performance, "now");
    stopped.mockReturnValue(at);
    onTestFinished(() => stopped.mockRestore());
    const clock = startClock(at - 6000);
    const run = createMotionRun(el, tracks, {
      width: 1280,
      height: 720,
      reduced: false,
      clock,
    });
    expect(run.pose().alpha).toBe(1);
    close(run.pose().xoffset, 64, 0);
    // One window from the clock's time, seeked to it, its first frame the
    // pose then and its last the pose WINDOW_SECONDS on.
    expect(made).toHaveLength(1);
    const frames = made[0].frames;
    expect(made[0].currentTime).toBeLessThan(100);
    expect(frames[0].opacity).toBe(1);
    const tx = (frame: Keyframe | undefined) =>
      Number(/^translate\(([-\d.]+)%/.exec(String(frame?.transform))?.[1]);
    close(tx(frames[0]), 5, 2); // 64 of 1280 stage pixels
    // 26 s on is 24 s into the loop, three passes: back at 0.
    close(tx(frames[frames.length - 1]), 0, 2);
    run.stop();
    // Reduced motion: the loop's start after the lead-in, the picture
    // whole.
    const still = element();
    const reduced = createMotionRun(still, tracks, {
      width: 1280,
      height: 720,
      reduced: true,
    });
    expect(reduced.pose().alpha).toBe(1);
    expect(reduced.pose().xoffset).toBe(0);
    expect(still.style.opacity).toBe("");
    reduced.stop();
  });

  it("poses with poseAt for a leave from a frozen base", () => {
    const base = { ...STILL_POSE, zoom: 1.2 };
    const pose = poseAt(
      { alpha: { from: 1, steps: [{ to: 0, seconds: 1 }] } },
      0.5,
      base,
    );
    expect(pose.zoom).toBe(1.2);
    close(pose.alpha, 0.5);
  });
});

describe("wholeSeconds: where a skip shows a motion (Phase 69 item 4)", () => {
  const track = (
    from: number,
    steps: MotionTrack["steps"],
    more: Partial<MotionTrack> = {},
  ): MotionTrack => ({ from, steps, ...more }) as MotionTrack;

  it("is the end of one that ends", () => {
    close(wholeSeconds({ alpha: track(0, [{ to: 1, seconds: 2 }]) }), 2);
    close(
      wholeSeconds({
        alpha: track(0, [{ to: 1, seconds: 2 }]),
        zoom: track(1, [{ to: 1.2, seconds: 30 }]),
      }),
      30,
    );
  });

  it("is where one that repeats shows most, its lead-ins over", () => {
    const pulse = track(
      0,
      [
        { to: 1, seconds: 1 },
        { to: 0, seconds: 1 },
      ],
      { repeat: true },
    );
    close(wholeSeconds({ alpha: pulse }), 1);
    const sway = track(
      0,
      [
        { to: 20, seconds: 2 },
        { to: 0, seconds: 2 },
      ],
      { repeat: true },
    );
    const at = wholeSeconds({
      alpha: track(0, [{ to: 1, seconds: 3 }]),
      xoffset: sway,
    });
    close(at, 3);
  });

  it("is where a picture showed most when it ends unseen; a layer that goes is gone", () => {
    const flash = {
      alpha: track(0, [
        { to: 1, seconds: 1 },
        { to: 0, seconds: 2 },
      ]),
    };
    close(wholeSeconds(flash, true), 1);
    close(wholeSeconds(flash), 3);
  });
});
