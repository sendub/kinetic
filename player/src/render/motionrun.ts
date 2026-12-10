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
    // WebKit leaves an animation made before the page's first frame (a
    // load or reload onto a moving picture) unapplied, its time running
    // on with the picture still: seeking it again at the next frame
    // applies it (seen in the WebKit driver, 2026-12-09).
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(() => {
        if (
          !stopped &&
          clock.pausedAt === null &&
          animations.includes(animation)
        )
          seek();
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
