import { describe, expect, it } from "vitest";
import type { Arrival, Item, Shake } from "../machine/types";
import {
  createShakeStage,
  shakeFor,
  shakeKeyframes,
  shakeOffset,
  shakeRandom,
  shakeTimes,
  type UsableShake,
  usableShake,
} from "./shake";

// Screen shakes (docs/content-format.md, "Shakes"; docs/plan.md Phase 65
// item 10): the maths of each wave and path against Ren'Py's own
// definitions, the keyframes the compositor plays, when a shake plays, and
// the stage's run.

const HPUNCH: Shake = { axis: "x", amplitude: 15, seconds: 0.275, period: 0.1 };
const VPUNCH: Shake = { axis: "y", amplitude: 10, seconds: 0.275, period: 0.1 };

const use = (shake: Shake): UsableShake => {
  const usable = usableShake(shake);
  if (usable === null) throw new Error("not usable");
  return usable;
};

/**
 * Ren'Py's `Move((x1, y1), (x2, y2), period, bounce=, repeat=True,
 * delay=seconds)` as renpy/display/motion.py's Motion draws it: the time
 * over the period, its fraction (repeat), folded back with bounce, then
 * straight from the first position to the second.
 */
function renpyMove(
  from: [number, number],
  to: [number, number],
  period: number,
  bounce: boolean,
  st: number,
): { x: number; y: number } {
  let t = (st / period) % 1;
  if (bounce) {
    t *= 2;
    if (t > 1) t = 2 - t;
  }
  return {
    x: from[0] + (to[0] - from[0]) * t,
    y: from[1] + (to[1] - from[1]) * t,
  };
}

const at = (n: number) => Math.round(n * 1e6) / 1e6;

describe("usableShake: what the player plays", () => {
  it("fills in the defaults: both axes, a triangle wave, no decay", () => {
    expect(usableShake({ amplitude: 4, seconds: 1, period: 0.2 })).toEqual({
      seconds: 1,
      period: 0.2,
      path: null,
      amplitude: 4,
      axis: "both",
      wave: "triangle",
      seed: 0,
      decay: "none",
      delay: 0,
    });
  });

  it("keeps a delay: the seconds from the item showing to the shake (Phase 67 item 10)", () => {
    expect(usableShake({ ...HPUNCH, delay: 0.5 })?.delay).toBe(0.5);
    expect(usableShake({ ...HPUNCH, delay: 0 })?.delay).toBe(0);
  });

  it("takes a path in place of an amplitude", () => {
    const path = [
      [15, 0],
      [-15, 0],
    ];
    expect(usableShake({ path, seconds: 0.5, period: 0.1 })?.path).toBe(path);
  });

  it.each([
    ["no seconds", { amplitude: 4, period: 0.1 }],
    ["seconds 0", { amplitude: 4, seconds: 0, period: 0.1 }],
    ["seconds past 10", { amplitude: 4, seconds: 10.5, period: 0.1 }],
    ["a period under 0.01", { amplitude: 4, seconds: 1, period: 0.005 }],
    ["no amplitude or path", { seconds: 1, period: 0.1 }],
    ["amplitude 0", { amplitude: 0, seconds: 1, period: 0.1 }],
    [
      "both amplitude and path",
      {
        amplitude: 4,
        path: [
          [1, 0],
          [0, 1],
        ],
        seconds: 1,
        period: 0.1,
      },
    ],
    ["a path of one point", { path: [[1, 0]], seconds: 1, period: 0.1 }],
    ["an unknown axis", { amplitude: 4, axis: "z", seconds: 1, period: 0.1 }],
    [
      "an unknown wave",
      { amplitude: 4, wave: "sine", seconds: 1, period: 0.1 },
    ],
    ["a negative seed", { amplitude: 4, seed: -1, seconds: 1, period: 0.1 }],
    [
      "an unknown decay",
      { amplitude: 4, decay: "fast", seconds: 1, period: 0.1 },
    ],
    ["not an object", 7],
    ["a negative delay", { ...HPUNCH, delay: -0.5 }],
    ["a delay that is no number", { ...HPUNCH, delay: "0.5" }],
    ["an endless delay", { ...HPUNCH, delay: Number.POSITIVE_INFINITY }],
  ])("plays none for %s", (_name, shake) => {
    expect(usableShake(shake)).toBeNull();
  });
});

describe("shakeOffset: Ren'Py's shakes exactly", () => {
  it("hpunch is Move((15, 0), (-15, 0), .10, bounce=True, repeat=True, delay=.275)", () => {
    const shake = use(HPUNCH);
    for (let ms = 0; ms < 275; ms += 1) {
      const t = ms / 1000;
      const want = renpyMove([15, 0], [-15, 0], 0.1, true, t);
      const got = shakeOffset(shake, t);
      expect([at(got.x), at(got.y)]).toEqual([at(want.x), at(want.y)]);
    }
    expect(shakeOffset(shake, 0)).toEqual({ x: 15, y: 0 });
    expect(at(shakeOffset(shake, 0.05).x)).toBe(-15);
    // At its end the stage stands in place, where Ren'Py's move reaches 0.
    expect(at(renpyMove([15, 0], [-15, 0], 0.1, true, 0.275).x)).toBe(0);
    expect(shakeOffset(shake, 0.275)).toEqual({ x: 0, y: 0 });
    expect(shakeOffset(shake, 1)).toEqual({ x: 0, y: 0 });
  });

  it("vpunch is Move((0, 10), (0, -10), .10, bounce=True, repeat=True, delay=.275)", () => {
    const shake = use(VPUNCH);
    for (let ms = 0; ms < 275; ms += 1) {
      const t = ms / 1000;
      const want = renpyMove([0, 10], [0, -10], 0.1, true, t);
      const got = shakeOffset(shake, t);
      expect([at(got.x), at(got.y)]).toEqual([at(want.x), at(want.y)]);
    }
  });

  it("a path is any Move: [a, b, a] bounces and [a, b] jumps back each period", () => {
    const bounce = use({
      path: [
        [6, -4],
        [-2, 8],
        [6, -4],
      ],
      seconds: 0.9,
      period: 0.2,
    });
    const saw = use({
      path: [
        [6, -4],
        [-2, 8],
      ],
      seconds: 0.9,
      period: 0.2,
    });
    for (let ms = 0; ms < 900; ms += 1) {
      const t = ms / 1000;
      const up = renpyMove([6, -4], [-2, 8], 0.2, true, t);
      const once = renpyMove([6, -4], [-2, 8], 0.2, false, t);
      const b = shakeOffset(bounce, t);
      const s = shakeOffset(saw, t);
      expect([at(b.x), at(b.y)]).toEqual([at(up.x), at(up.y)]);
      // The jump itself: the reference's float time may fall either side.
      const nearJump = Math.abs(t / 0.2 - Math.round(t / 0.2)) < 1e-6;
      if (!nearJump) {
        expect([at(s.x), at(s.y)]).toEqual([at(once.x), at(once.y)]);
      }
    }
  });

  it("a path of more points spreads them evenly over the period", () => {
    const shake = use({
      path: [
        [0, 0],
        [10, 0],
        [10, 10],
        [0, 10],
        [0, 0],
      ],
      seconds: 1,
      period: 0.4,
    });
    const read = (t: number) => {
      const { x, y } = shakeOffset(shake, t);
      return [at(x), at(y)];
    };
    expect(read(0.1)).toEqual([10, 0]);
    expect(read(0.15)).toEqual([10, 5]);
    expect(read(0.3)).toEqual([0, 10]);
    expect(read(0.5)).toEqual([10, 0]);
  });

  it("a linear decay scales the wave down to 0 over its seconds", () => {
    const shake = use({ ...HPUNCH, seconds: 1, decay: "linear" });
    expect(shakeOffset(shake, 0)).toEqual({ x: 15, y: 0 });
    expect(at(shakeOffset(shake, 0.5).x)).toBe(7.5);
    expect(at(shakeOffset(shake, 0.9).x)).toBe(at(15 * 0.1));
  });

  it("both axes move together on a triangle wave", () => {
    const shake = use({ amplitude: 5, seconds: 1, period: 0.2 });
    expect(shakeOffset(shake, 0.1)).toEqual({ x: -5, y: -5 });
  });
});

describe("shakeOffset: the cookbook Shake, a seeded random wave", () => {
  // `Shake((0, 0, 0, 0), 1.0, dist=15)`: each frame a random offset up
  // to dist on both axes, times (1 - t), the fraction of its time done.
  const COOKBOOK: Shake = {
    amplitude: 15,
    axis: "both",
    wave: "random",
    seed: 7,
    decay: "linear",
    seconds: 1,
    period: 1 / 60,
  };

  it("is the same every time: the generator is seeded", () => {
    const a = use(COOKBOOK);
    const b = use({ ...COOKBOOK });
    for (let t = 0; t < 1; t += 0.01) {
      expect(shakeOffset(a, t)).toEqual(shakeOffset(b, t));
    }
    const other = use({ ...COOKBOOK, seed: 8 });
    expect(shakeOffset(other, 0)).not.toEqual(shakeOffset(a, 0));
  });

  it("draws mulberry32: x then y each period, 2 r - 1 times the amplitude", () => {
    const next = shakeRandom(7);
    const x0 = (2 * next() - 1) * 15;
    const y0 = (2 * next() - 1) * 15;
    const x1 = (2 * next() - 1) * 15;
    const y1 = (2 * next() - 1) * 15;
    const shake = use(COOKBOOK);
    expect(shakeOffset(shake, 0)).toEqual({ x: x0, y: y0 });
    // The second period's draw, decayed from its start.
    const decay = 1 - 1 / 60;
    const second = shakeOffset(shake, 1.5 / 60);
    expect(at(second.x)).toBe(at(x1 * decay));
    expect(at(second.y)).toBe(at(y1 * decay));
    // Held for the period.
    expect(shakeOffset(shake, 1.9 / 60)).toEqual(second);
  });

  it("stays inside the decaying amplitude, spread over it, on one axis when asked", () => {
    const shake = use(COOKBOOK);
    const xs: number[] = [];
    for (let k = 0; k < 60; k += 1) {
      const t = k / 60;
      const { x, y } = shakeOffset(shake, t + 0.001);
      const room = 15 * (1 - t) + 1e-9;
      expect(Math.abs(x)).toBeLessThanOrEqual(room);
      expect(Math.abs(y)).toBeLessThanOrEqual(room);
      xs.push(x);
    }
    expect(xs.some((x) => x > 3)).toBe(true);
    expect(xs.some((x) => x < -3)).toBe(true);
    const flat = use({ ...COOKBOOK, axis: "x" });
    expect(shakeOffset(flat, 0.2).y).toBe(0);
    expect(shakeOffset(flat, 0.2).x).not.toBe(0);
  });

  it("the generator's first numbers are fixed", () => {
    const next = shakeRandom(1);
    expect([next(), next(), next()].map((n) => Math.round(n * 1e8))).toEqual([
      62707394, 273572, 52744704,
    ]);
  });
});

describe("shakeKeyframes: what the compositor plays", () => {
  it("hpunch at 2 screen pixels a stage pixel: its corners, in straight lines, ending in place", () => {
    const frames = shakeKeyframes(use(HPUNCH), 2);
    expect(frames.map((f) => [at(f.offset), f.translate, f.easing])).toEqual([
      [0, "30px 0px", "linear"],
      [at(0.05 / 0.275), "-30px 0px", "linear"],
      [at(0.1 / 0.275), "30px 0px", "linear"],
      [at(0.15 / 0.275), "-30px 0px", "linear"],
      [at(0.2 / 0.275), "30px 0px", "linear"],
      [at(0.25 / 0.275), "-30px 0px", "linear"],
      [1, "0px 0px", "linear"],
    ]);
  });

  it("a path that jumps back has two keyframes at each period's end", () => {
    const frames = shakeKeyframes(
      use({
        path: [
          [10, 0],
          [-10, 0],
        ],
        seconds: 0.25,
        period: 0.1,
      }),
      1,
    );
    expect(frames.map((f) => [at(f.offset), f.translate])).toEqual([
      [0, "10px 0px"],
      [0.4, "-10px 0px"],
      [0.4, "10px 0px"],
      [0.8, "-10px 0px"],
      [0.8, "10px 0px"],
      [1, "0px 0px"],
    ]);
  });

  it("a decayed wave is sampled 60 times a second besides its corners, each on the curve", () => {
    const shake = use({ ...HPUNCH, seconds: 0.5, decay: "linear" });
    const times = shakeTimes(shake);
    expect(times.length).toBeGreaterThanOrEqual(30);
    const frames = shakeKeyframes(shake, 1);
    frames.slice(0, -1).forEach((frame, i) => {
      const { x } = shakeOffset(shake, times[i]);
      expect(frame.translate).toBe(`${Math.round(x * 100) / 100 + 0}px 0px`);
    });
  });

  it("a random wave holds each offset until the next keyframe", () => {
    const shake = use({
      amplitude: 8,
      wave: "random",
      seconds: 0.3,
      period: 0.1,
    });
    const frames = shakeKeyframes(shake, 1);
    expect(frames.map((f) => at(f.offset))).toEqual([
      0,
      at(1 / 3),
      at(2 / 3),
      1,
    ]);
    expect(frames.every((f) => f.easing === "steps(1, end)")).toBe(true);
    const first = shakeOffset(shake, 0);
    expect(frames[0].translate).toBe(
      `${Math.round(first.x * 100) / 100 + 0}px ${Math.round(first.y * 100) / 100 + 0}px`,
    );
  });
});

const arrival = (kind: Arrival["kind"], number: number): Arrival => ({
  kind,
  number,
});
const shaken: Item = { id: "ouch", type: "text", text: "Ouch!", shake: HPUNCH };

describe("shakeFor: when a shake plays", () => {
  const cue = {
    item: shaken,
    arrival: arrival("read", 5),
    lastArrival: 4,
    skipping: false,
    reducedMotion: false,
    held: false,
  };

  it("plays reading on, and on a jump after the load", () => {
    expect(shakeFor(cue)).not.toBeNull();
    expect(shakeFor({ ...cue, arrival: arrival("jump", 5) })).not.toBeNull();
  });

  it("plays on every item type, a line with no picture change among them", () => {
    for (const item of [
      shaken,
      { id: "a", type: "image", file: "a.png", shake: VPUNCH },
      {
        id: "v",
        type: "video",
        file: "v.mp4",
        poster: "v.jpg",
        durationSeconds: 2,
        shake: VPUNCH,
      },
    ] as Item[]) {
      expect(shakeFor({ ...cue, item })).not.toBeNull();
    }
  });

  it.each([
    [
      "the load (a reload, a resume)",
      { arrival: arrival("jump", 1), lastArrival: 0 },
    ],
    ["a wheel step either way", { arrival: arrival("walk", 5) }],
    ["a skip step", { arrival: arrival("skip", 5) }],
    ["a re-emit of the same arrival", { lastArrival: 5 }],
    ["no arrival", { arrival: undefined }],
    ["a skip under way", { skipping: true }],
    ["reduced motion", { reducedMotion: true }],
    ["a menu's hold", { held: true }],
    ["an item with no shake", { item: { id: "x", type: "text" } as Item }],
  ])("plays none on %s", (_name, change) => {
    expect(shakeFor({ ...cue, ...change })).toBeNull();
  });
});

interface Played {
  keyframes: Keyframe[];
  options: KeyframeAnimationOptions;
  cancelled: boolean;
  id: string;
  onfinish: (() => void) | null;
}

function fakeStage(width = 1920, height = 1080) {
  const played: Played[] = [];
  const stage = {
    clientWidth: width,
    clientHeight: height,
    animate(keyframes: Keyframe[], options: KeyframeAnimationOptions) {
      const run: Played = {
        keyframes,
        options,
        cancelled: false,
        id: "",
        onfinish: null,
      };
      played.push(run);
      return {
        set id(value: string) {
          run.id = value;
        },
        set onfinish(f: () => void) {
          run.onfinish = f;
        },
        cancel() {
          run.cancelled = true;
        },
      } as unknown as Animation;
    },
  };
  return { stage, played };
}

describe("createShakeStage: the stage's run", () => {
  const options = { width: 960, height: 540, reducedMotion: () => false };

  it("starts the shake as the screen goes in, scaled to the stage as drawn", () => {
    const { stage, played } = fakeStage(1920, 1200);
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    expect(played).toHaveLength(0); // waits for the screen
    shakes.paint();
    expect(played).toHaveLength(1);
    expect(played[0].id).toBe("shake");
    expect(played[0].options).toMatchObject({ duration: 275, fill: "none" });
    // 1920 wide over a 960-wide stage: 2 screen pixels a stage pixel.
    expect(played[0].keyframes[0]).toMatchObject({ translate: "30px 0px" });
    expect(shakes.running()).toBe(true);
    played[0].onfinish?.();
    expect(shakes.running()).toBe(false);
  });

  it("a delayed shake starts its delay after the screen goes in, the stage in place meanwhile", () => {
    const { stage, played } = fakeStage(1920, 1080);
    const shakes = createShakeStage(stage, options);
    const after: Item = { ...shaken, shake: { ...HPUNCH, delay: 0.5 } };
    shakes.update(after, arrival("read", 2), false);
    shakes.paint();
    expect(played).toHaveLength(1);
    // The compositor holds it for the delay; `fill: none` draws nothing
    // before it starts, so the stage stands in place.
    expect(played[0].options).toMatchObject({
      delay: 500,
      duration: 275,
      fill: "none",
    });
    expect(played[0].keyframes[0]).toMatchObject({ translate: "30px 0px" });
    expect(shakes.running()).toBe(true);
  });

  it("a shake with no delay starts at once", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    expect(played[0].options.delay ?? 0).toBe(0);
  });

  it("an item reached during the delay ends it before it moves the stage", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    const after: Item = { ...shaken, shake: { ...HPUNCH, delay: 0.5 } };
    shakes.update(after, arrival("read", 2), false);
    shakes.paint();
    shakes.update({ id: "next", type: "text" }, arrival("read", 3), false);
    expect(played[0].cancelled).toBe(true);
    expect(shakes.running()).toBe(false);
  });

  it.each([
    ["the load", arrival("jump", 1), false],
    ["the wheel", arrival("walk", 3), false],
    ["a skip step", arrival("skip", 3), false],
    ["a skip under way", arrival("read", 3), true],
  ] as const)(
    "landing on a delayed shake by %s plays none",
    (_name, how, skipping) => {
      const { stage, played } = fakeStage();
      const shakes = createShakeStage(stage, options);
      const after: Item = { ...shaken, shake: { ...HPUNCH, delay: 0.5 } };
      shakes.update(after, how, skipping);
      shakes.paint();
      expect(played).toHaveLength(0);
    },
  );

  it("a re-emit or a second paint starts nothing more", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    expect(played).toHaveLength(1);
    expect(played[0].cancelled).toBe(false);
  });

  it("an item reached while it runs ends it, and plays its own", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    shakes.update({ id: "next", type: "text" }, arrival("read", 3), false);
    expect(played[0].cancelled).toBe(true);
    shakes.paint();
    expect(played).toHaveLength(1);
    shakes.update({ ...shaken, id: "again" }, arrival("read", 4), false);
    shakes.paint();
    expect(played).toHaveLength(2);
  });

  it("stepping back onto it with the wheel ends the one running and plays none", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    shakes.update(shaken, arrival("walk", 3), false);
    shakes.paint();
    expect(played).toHaveLength(1);
    expect(played[0].cancelled).toBe(true);
  });

  it("a skip starting ends it", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    shakes.update(shaken, arrival("read", 2), true);
    expect(played[0].cancelled).toBe(true);
  });

  it("a menu's hold ends it and starts none while it holds", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, options);
    shakes.update(shaken, arrival("read", 2), false);
    shakes.setHeld(true);
    shakes.paint();
    expect(played).toHaveLength(0);
    shakes.update(shaken, arrival("jump", 3), false);
    shakes.paint();
    expect(played).toHaveLength(0);
    shakes.setHeld(false);
    shakes.update(shaken, arrival("read", 4), false);
    shakes.paint();
    shakes.setHeld(true);
    expect(played[0].cancelled).toBe(true);
  });

  it("with reduced motion plays none", () => {
    const { stage, played } = fakeStage();
    const shakes = createShakeStage(stage, {
      ...options,
      reducedMotion: () => true,
    });
    shakes.update(shaken, arrival("read", 2), false);
    shakes.paint();
    expect(played).toHaveLength(0);
  });

  it("a stage that cannot animate, or has no size, shakes nothing", () => {
    const shakes = createShakeStage(
      { clientWidth: 100, clientHeight: 100 },
      options,
    );
    shakes.update(shaken, arrival("read", 2), false);
    expect(() => shakes.paint()).not.toThrow();
    const { stage, played } = fakeStage(0, 0);
    const flat = createShakeStage(stage, options);
    flat.update(shaken, arrival("read", 2), false);
    flat.paint();
    expect(played).toHaveLength(0);
  });
});
