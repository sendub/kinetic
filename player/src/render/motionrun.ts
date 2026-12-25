// Motion on the page (docs/content-format.md, "Motion"; docs/plan.md
// Phase 65 item 6): one run per moving picture or layer, playing its
// tracks (render/motion.ts) on its element.
//
// Its place and its opacity run on the compositor: a Web Animations API
// animation of `transform` and `opacity`, its keyframes the pose sampled
// 30 times a second and at every step's corner (`motionKeyframes`), so a
// busy main thread never stutters a push-in. A motion of a few seconds is
// one animation; a long or endless one is played in windows of
// `WINDOW_SECONDS`, each made a second before the one before ends and
// waiting at a negative time until then, so the seam shows nothing. A
// window samples the tracks wherever it falls, so a loop after a lead-in
// (`loopFrom`, Phase 65 item 7c) needs nothing of its own: the lead-in,
// the loop's start and its passes are corners like any other. Blur
// and a colour matrix cannot be composited: they are set each frame (a
// CSS `blur()` in screen pixels, scaled from stage pixels, and an SVG
// `feColorMatrix` filter beside the picture), or once when they are still.
//
// A run's clock is shared with what plays the same motion on: a stack
// drawn anew for the next item takes the clock of the picture before it
// (render/visual.ts decides, render/motion.ts `motionGoesOn`), so its
// first window starts where the old one stood. Reduced motion draws the
// still pose of `reducedPose` and runs nothing. A menu's hold pauses the
// clock; its release plays on from there.

import type { MotionTracks } from "../machine/types";
import {
  cssTransform,
  filters,
  isStill,
  motionKeyframes,
  motionSeconds,
  movesPlace,
  type Placement,
  type Pose,
  placement,
  poseAt,
  reducedPose,
  STILL_POSE,
} from "./motion";

/** A motion's clock: its start, and the moment a hold paused it. */
export interface MotionClock {
  /** `performance.now()` at the clock's start, moved on by holds. */
  origin: number;
  /** `performance.now()` when a hold paused it; null while it runs. */
  pausedAt: number | null;
}

const now = (): number => globalThis.performance.now();

/** A fresh clock, started now. */
export function startClock(at: number = now()): MotionClock {
  return { origin: at, pausedAt: null };
}

/** Seconds on `clock` at `at`. */
export function clockSeconds(clock: MotionClock, at: number = now()): number {
  return ((clock.pausedAt ?? at) - clock.origin) / 1000;
}

/** How long one compositor animation of an endless motion runs. */
export const WINDOW_SECONDS = 20;
// The next window is made this long before the one before ends.
const LEAD_SECONDS = 1;

/** One picture's motion playing on its element. */
export interface MotionRun {
  readonly element: HTMLElement;
  readonly tracks: MotionTracks;
  readonly clock: MotionClock;
  /** The pose now (for the `b` capture). */
  pose(): Pose;
  /** Starts the clock again from now. */
  restart(): void;
  /** Moves the clock to `seconds` from its start, standing there or not. */
  moveTo(seconds: number, still: boolean): void;
  /** A menu's hold: the clock stops where it is. */
  pause(): void;
  /** The hold's end: the clock goes on from where it stopped. */
  resume(): void;
  /** Stops it and leaves the element as it is drawn now. */
  freeze(): Pose;
  /** Stops it; the element keeps no motion. */
  stop(): void;
}

export interface MotionRunOptions {
  /** The box's size in stage pixels (the stage, or the layer's box). */
  readonly width: number;
  readonly height: number;
  /** The clock to play on; absent, a fresh one from now. */
  readonly clock?: MotionClock;
  /** The reader's reduced-motion setting: the still reduced pose. */
  readonly reduced: boolean;
  /** Values for properties with no track (a leave's frozen pose). */
  readonly base?: Pose;
  /**
   * Made under a menu's hold: the clock stands where it is, the pose drawn
   * still, until `resume()`.
   */
  readonly paused?: boolean;
}

// --- holding an animation applied (Phase 65 item 7d) ------------------------
//
// WebKit can leave a compositor animation unapplied: its time runs on
// while the picture stays as it was drawn when it was made or last sought
// (getComputedStyle reads that frozen value too, and the screen stands
// still). Seeking it again applies it. It happened to an animation made
// before the page's first frame, and to one made while the stage was
// hidden and sought before the stage showed (the WebKit driver, macOS
// 27.2, 2026-12-10: 8 loads in 30 under load, the drawn zoom frozen at
// its value of the seek before the stage showed). So the animation is
// sought at the next frame, then watched while its picture is laid out:
// a frame where the pose should have moved since the frame before but
// the drawn value has not is sought again; two frames that moved end the
// watch. It ends too after `APPLIED_FRAMES` frames, or once the
// animation is gone.

/** At most this many frames watch a new animation. */
export const APPLIED_FRAMES = 120;
/** This many frames that moved in a row show the animation applied. */
export const APPLIED_CONFIRMATIONS = 2;

/** One frame's look at an animation, for `holdApplied`. */
export interface AppliedSample {
  /** Whether its element is laid out (has a box). */
  readonly rendered: boolean;
  /** The drawn value as getComputedStyle gives it. */
  readonly drawn: string;
  /** The pose the animation's time asks for, rounded; null with no time. */
  readonly expected: string | null;
}

export interface AppliedWatch {
  /** Calls `step` at the next frame. */
  readonly frame: (step: () => void) => void;
  /** Seeks the animation to the clock's time. */
  readonly seek: () => void;
  /** The animation and its element now. */
  readonly read: () => AppliedSample;
  /** Whether the animation still plays (not cancelled, paused or stopped). */
  readonly alive: () => boolean;
}

/**
 * Seeks a new animation at the next frame and again at any later frame
 * where it shows unapplied, as above. Returns how many seeks it made, so
 * far, through `seeks()` (for tests).
 */
export function holdApplied(watch: AppliedWatch): { seeks(): number } {
  let frames = 0;
  let confirmed = 0;
  let seeks = 0;
  let last: AppliedSample | null = null;
  const seek = (): AppliedSample => {
    seeks += 1;
    watch.seek();
    return watch.read();
  };
  const step = (): void => {
    if (!watch.alive()) return;
    frames += 1;
    if (frames === 1) {
      last = seek();
    } else {
      const now = watch.read();
      if (
        now.rendered &&
        last?.rendered === true &&
        now.expected !== null &&
        last.expected !== null &&
        now.expected !== last.expected
      ) {
        if (now.drawn === last.drawn) {
          confirmed = 0;
          last = seek();
        } else {
          confirmed += 1;
          last = now;
        }
      } else {
        last = now;
      }
    }
    if (confirmed >= APPLIED_CONFIRMATIONS || frames >= APPLIED_FRAMES) return;
    watch.frame(step);
  };
  watch.frame(step);
  return { seeks: () => seeks };
}

/** `at` rounded finer than a frame's move shows, coarser than noise. */
function placementKey(at: Placement): string {
  const r = (n: number, digits: number): string => n.toFixed(digits);
  return [
    r(at.tx, 3),
    r(at.ty, 3),
    r(at.rotate, 1),
    r(at.sx, 3),
    r(at.sy, 3),
    r(at.alpha, 3),
  ].join(" ");
}

// --- per-frame filters -----------------------------------------------------

const framed = new Set<() => void>();
let frameHandle: number | null = null;

function frameLoop(): void {
  frameHandle = null;
  if (framed.size === 0) return;
  for (const paint of framed) paint();
  const raf = globalThis.requestAnimationFrame;
  if (typeof raf === "function") frameHandle = raf(frameLoop);
}

function onEveryFrame(paint: () => void): void {
  framed.add(paint);
  const raf = globalThis.requestAnimationFrame;
  if (frameHandle === null && typeof raf === "function") {
    frameHandle = raf(frameLoop);
  }
}

let filterCount = 0;
const SVG = "http://www.w3.org/2000/svg";

/**
 * Plays `tracks` on `element`, in a box of `options.width` x
 * `options.height` stage pixels, scaled to the screen by the element's
 * own laid-out width (the box as drawn).
 */
export function createMotionRun(
  element: HTMLElement,
  tracks: MotionTracks,
  options: MotionRunOptions,
): MotionRun {
  const { width, height, reduced } = options;
  const base = options.base ?? STILL_POSE;
  const clock = options.clock ?? startClock();
  if (options.paused === true && clock.pausedAt === null) {
    clock.pausedAt = now();
  }
  const end = motionSeconds(tracks);
  const place = movesPlace(tracks) || base !== STILL_POSE;
  const filtered = filters(tracks) || base.blur > 0 || base.color !== null;
  const doc = element.ownerDocument;
  let animations: Animation[] = [];
  let timer: ReturnType<typeof setTimeout> | null = null;
  let stopped = false;
  let colorFilter: { svg: SVGSVGElement; matrix: Element; id: string } | null =
    null;

  const poseNow = (): Pose =>
    reduced
      ? reducedPose(tracks, base)
      : poseAt(tracks, clockSeconds(clock), base);

  function setStatic(pose: Pose): void {
    if (place) {
      const at = placement(pose, width, height);
      element.style.transform = cssTransform(at);
      element.style.opacity = at.alpha === 1 ? "" : String(at.alpha);
    }
    if (filtered) paintFilter(pose);
  }

  function ensureColorFilter(): { matrix: Element; id: string } | null {
    if (colorFilter !== null) return colorFilter;
    if (typeof doc.createElementNS !== "function") return null;
    filterCount += 1;
    const id = `k-motion-color-${filterCount}`;
    const svg = doc.createElementNS(SVG, "svg") as SVGSVGElement;
    svg.setAttribute("width", "0");
    svg.setAttribute("height", "0");
    svg.setAttribute("aria-hidden", "true");
    svg.style.position = "absolute";
    const filter = doc.createElementNS(SVG, "filter");
    filter.setAttribute("id", id);
    filter.setAttribute("color-interpolation-filters", "sRGB");
    const matrix = doc.createElementNS(SVG, "feColorMatrix");
    matrix.setAttribute("type", "matrix");
    filter.append(matrix);
    svg.append(filter);
    element.after(svg);
    colorFilter = { svg, matrix, id };
    return colorFilter;
  }

  function paintFilter(pose: Pose): void {
    const parts: string[] = [];
    if (pose.blur > 0) {
      // Stage pixels to screen pixels: the box as laid out, untransformed.
      const scale = width > 0 ? element.offsetWidth / width : 1;
      parts.push(`blur(${Math.round(pose.blur * scale * 100) / 100}px)`);
    }
    if (pose.color !== null) {
      const color = ensureColorFilter();
      if (color !== null) {
        color.matrix.setAttribute("values", pose.color.join(" "));
        parts.push(`url(#${color.id})`);
      }
    }
    element.style.filter = parts.join(" ");
  }

  const paintFrame = (): void => {
    if (!stopped) paintFilter(poseNow());
  };

  function clear(): void {
    if (timer !== null) clearTimeout(timer);
    timer = null;
    for (const animation of animations) animation.cancel();
    animations = [];
    framed.delete(paintFrame);
  }

  /** The compositor's animation of the window from `from` seconds. */
  function window(from: number): void {
    timer = null;
    if (stopped || clock.pausedAt !== null) return;
    const to = Math.min(end, from + WINDOW_SECONDS);
    const frames = motionKeyframes(tracks, from, to, width, height, base);
    const animation = element.animate(
      frames.map(({ offset, transform, opacity }) => ({
        offset,
        transform,
        opacity,
      })),
      { duration: (to - from) * 1000, fill: "forwards", easing: "linear" },
    );
    const seek = (): void => {
      animation.currentTime = (clockSeconds(clock) - from) * 1000;
    };
    seek();
    // WebKit can leave it unapplied: sought again until it shows applied
    // (holdApplied, above).
    const raf = globalThis.requestAnimationFrame;
    if (typeof raf === "function") {
      const view = doc.defaultView;
      holdApplied({
        frame: (step) => raf(step),
        seek,
        read: () => {
          const style = view?.getComputedStyle(element);
          const time = animation.currentTime;
          const seconds = typeof time === "number" ? from + time / 1000 : null;
          return {
            rendered:
              style !== undefined && element.getClientRects().length > 0,
            drawn:
              style === undefined ? "" : `${style.transform} ${style.opacity}`,
            expected:
              seconds === null
                ? null
                : placementKey(
                    placement(poseAt(tracks, seconds, base), width, height),
                  ),
          };
        },
        alive: () =>
          !stopped && clock.pausedAt === null && animations.includes(animation),
      });
    }
    // The window before goes once this one has taken over.
    if (animations.length > 1) animations.shift()?.cancel();
    animations.push(animation);
    if (to < end) {
      const due = (to - clockSeconds(clock) - LEAD_SECONDS) * 1000;
      timer = setTimeout(() => window(to), Math.max(0, due));
    }
  }

  function play(): void {
    clear();
    const seconds = clockSeconds(clock);
    const animates =
      !reduced &&
      !isStill(tracks) &&
      seconds < end &&
      typeof element.animate === "function";
    // The pose now as plain style: under the animation, and what stays
    // when nothing animates.
    setStatic(poseNow());
    if (!animates) {
      if (!reduced && filtered && seconds < end) onEveryFrame(paintFrame);
      return;
    }
    if (place) window(seconds);
    if (filtered) onEveryFrame(paintFrame);
  }

  play();

  return {
    element,
    tracks,
    clock,
    pose: poseNow,
    restart() {
      if (stopped) return;
      clock.origin = now();
      if (clock.pausedAt !== null) clock.pausedAt = clock.origin;
      play();
    },
    moveTo(seconds, still) {
      if (stopped) return;
      const at = now();
      clock.origin = at - seconds * 1000;
      clock.pausedAt = still ? at : null;
      play();
    },
    pause() {
      if (stopped || clock.pausedAt !== null) return;
      clock.pausedAt = now();
      for (const animation of animations) animation.pause();
      if (timer !== null) clearTimeout(timer);
      timer = null;
      framed.delete(paintFrame);
    },
    resume() {
      if (stopped || clock.pausedAt === null) return;
      clock.origin += now() - clock.pausedAt;
      clock.pausedAt = null;
      play();
    },
    freeze() {
      const pose = poseNow();
      clear();
      stopped = true;
      setStatic(pose);
      return pose;
    },
    stop() {
      clear();
      stopped = true;
      colorFilter?.svg.remove();
      colorFilter = null;
    },
  };
}
