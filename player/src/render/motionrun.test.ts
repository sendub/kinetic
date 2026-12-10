import { describe, expect, it } from "vitest";

import type { MotionTracks } from "../machine/types";
import {
  APPLIED_CONFIRMATIONS,
  APPLIED_FRAMES,
  type AppliedSample,
  createMotionRun,
  holdApplied,
  startClock,
} from "./motionrun";

// Holding a compositor animation applied (docs/plan.md Phase 65 item 7d):
// WebKit can leave one unapplied, its time running on while the drawn
// value stays frozen at the last seek; seeking again applies it.

/**
 * A fake animation on a fake element, one frame at a time: the pose moves
 * every frame (`still` frames excepted); the drawn value follows it while
 * applied, else stays at the value of the seek that froze it. A seek
 * while the element has no box draws once and freezes (as in WebKit when
 * the stage was hidden); `sticks` false makes every seek freeze.
 */
function fakeAnimation(
  options: {
    hiddenFrames?: number;
    applied?: boolean;
    sticks?: boolean;
    still?: boolean;
    alive?: () => boolean;
  } = {},
) {
  const queue: (() => void)[] = [];
  let frame = 0;
  let applied = options.applied ?? true;
  let frozen = 0;
  const rendered = () => frame > (options.hiddenFrames ?? 0);
  const pose = () => (options.still === true ? 0 : frame);
  const watch = holdApplied({
    frame: (step) => queue.push(step),
    seek: () => {
      frozen = pose();
      applied = rendered() && options.sticks !== false;
    },
    read: (): AppliedSample => ({
      rendered: rendered(),
      drawn: `scale(${applied ? pose() : frozen})`,
      expected: `pose ${pose()}`,
    }),
    alive: options.alive ?? (() => true),
  });
  return {
    watch,
    /** Runs frames until none is asked for or `max`; returns how many. */
    run(max = 1000): number {
      let ran = 0;
      while (queue.length > 0 && ran < max) {
        frame += 1;
        ran += 1;
        const steps = queue.splice(0);
        for (const step of steps) step();
      }
      return ran;
    },
    drawnNow: () => (applied ? pose() : frozen),
    frameNow: () => frame,
  };
}

describe("holdApplied: a new animation sought until it shows applied", () => {
  it("seeks once at the next frame, then ends once two frames have moved", () => {
    const anim = fakeAnimation();
    const frames = anim.run();
    expect(anim.watch.seeks()).toBe(1);
    expect(frames).toBe(1 + APPLIED_CONFIRMATIONS);
  });

  it("seeks again when the drawn value stands still while the pose moves", () => {
    // Made unapplied (WebKit's first-frame case), the first seek fixing it.
    const anim = fakeAnimation({ applied: false });
    anim.run();
    expect(anim.watch.seeks()).toBe(1);
    expect(anim.drawnNow()).toBe(anim.frameNow());
  });

  it("an animation sought while its element was hidden is sought again once it shows, and follows its pose after", () => {
    const anim = fakeAnimation({ hiddenFrames: 3 });
    anim.run();
    // The next frame's seek froze it while hidden; the watch saw the
    // frozen value once the element had a box and sought again.
    expect(anim.watch.seeks()).toBe(2);
    expect(anim.drawnNow()).toBe(anim.frameNow());
  });

  it("gives up after a bounded number of frames when seeks never take", () => {
    const anim = fakeAnimation({ sticks: false });
    const frames = anim.run();
    expect(frames).toBe(APPLIED_FRAMES);
    // One seek a frame: the next frame's, then each frame's after it,
    // every one finding the drawn value frozen.
    expect(anim.watch.seeks()).toBe(APPLIED_FRAMES);
  });

  it("seeks nothing more while the pose holds still, and stops at the bound", () => {
    const anim = fakeAnimation({ still: true });
    expect(anim.run()).toBe(APPLIED_FRAMES);
    expect(anim.watch.seeks()).toBe(1);
  });

  it("stops at once, seeking nothing, when the animation is gone", () => {
    const anim = fakeAnimation({ alive: () => false });
    expect(anim.run()).toBe(1);
    expect(anim.watch.seeks()).toBe(0);
  });
});

describe("a run made under a menu's hold (`paused`)", () => {
  const PUSH: MotionTracks = {
    zoom: { from: 1, steps: [{ to: 1.3, seconds: 6, ease: "linear" }] },
  };

  it("stands at its clock's time until resumed, then plays on from there", () => {
    const clock = startClock(globalThis.performance.now() - 3000);
    const element = {
      style: {} as Record<string, string>,
      offsetWidth: 640,
      ownerDocument: {},
    } as unknown as HTMLElement;
    const run = createMotionRun(element, PUSH, {
      width: 1280,
      height: 720,
      reduced: false,
      clock,
      paused: true,
    });
    expect(clock.pausedAt).not.toBeNull();
    const held = run.pose().zoom;
    expect(held).toBeGreaterThan(1.14);
    expect(held).toBeLessThan(1.16);
    // The pose drawn is the held one.
    const drawn = Number(/scale\(([\d.]+),/.exec(element.style.transform)?.[1]);
    expect(drawn).toBeCloseTo(held, 5);
    run.resume();
    expect(clock.pausedAt).toBeNull();
    expect(run.pose().zoom).toBeGreaterThanOrEqual(held);
    expect(run.pose().zoom).toBeLessThan(held + 0.01);
    run.stop();
  });
});
