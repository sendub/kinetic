// Screen shakes (docs/content-format.md, "Shakes"; docs/plan.md Phase 65
// item 10): an item's `shake` moves the stage (its picture, layers and
// video, a transition under way included) for a moment as the item comes
// in, or `delay` seconds after (Phase 67 item 10: Ren'Py's punch after
// the item's dissolve), while the text box and the band stay still.
//
// Pure maths first: the offset at a time (`shakeOffset`) and the
// keyframes the compositor plays (`shakeKeyframes`), both deterministic,
// so the same shake looks the same every time (a `random` wave draws from
// a seeded generator). Then the rule of when one plays (`shakeFor`): a
// fresh arrival by reading on or by a jump, not the load (a reload or a
// resume), nor the wheel either way, nor a skip, nor under a menu's hold,
// nor with the reader's reduced-motion setting; Ren'Py runs no
// transition (its punches are transitions) after a rollback, a roll
// forward or a load, nor while skipping. Last the stage's run
// (`createShakeStage`): the shake plays on the stage's own `translate`
// property, apart from its `transform` (the choice screen's scale), on
// the compositor; any fresh arrival, a skip or a menu's hold ends it, the
// stage back in place at once. Captures and bookmark pictures draw the
// stage's pictures themselves, never the stage's box, so they are
// unshaken.

import type { Arrival, Item, Shake } from "../machine/types";
import { containFit } from "./fit";

/** A shake as the player plays it: every field filled in. */
export interface UsableShake {
  readonly seconds: number;
  readonly period: number;
  /** The path of one period, `[x, y]` stage pixels at even times. */
  readonly path: readonly (readonly [number, number])[] | null;
  readonly amplitude: number;
  readonly axis: "x" | "y" | "both";
  readonly wave: "triangle" | "random";
  readonly seed: number;
  readonly decay: "none" | "linear";
  /** Seconds from the item showing to the shake's start (since 1.22.0). */
  readonly delay: number;
}

/** The longest shake (seconds), as the content validator allows. */
export const MAX_SHAKE_SECONDS = 10;
/** The shortest period (seconds), as the content validator allows. */
export const MIN_SHAKE_PERIOD = 0.01;
/** The most points a `path` holds. */
export const MAX_SHAKE_POINTS = 64;

const finite = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

const usable = new WeakMap<object, UsableShake | null>();

/**
 * `shake` as the player plays it, or null when it is none the player can
 * play (the validator rejects those; the player draws no shake for them).
 */
export function usableShake(shake: unknown): UsableShake | null {
  if (typeof shake !== "object" || shake === null) return null;
  const known = usable.get(shake);
  if (known !== undefined) return known;
  const result = readShake(shake as Partial<Shake>);
  usable.set(shake, result);
  return result;
}

function readShake(shake: Partial<Shake>): UsableShake | null {
  const { seconds, period, amplitude, path } = shake;
  if (!finite(seconds) || seconds <= 0 || seconds > MAX_SHAKE_SECONDS) {
    return null;
  }
  if (!finite(period) || period < MIN_SHAKE_PERIOD) return null;
  const decay = shake.decay ?? "none";
  if (decay !== "none" && decay !== "linear") return null;
  const delay = shake.delay ?? 0;
  if (!finite(delay) || delay < 0) return null;
  if (path !== undefined) {
    if (amplitude !== undefined) return null;
    if (
      !Array.isArray(path) ||
      path.length < 2 ||
      path.length > MAX_SHAKE_POINTS ||
      !path.every(
        (point) =>
          Array.isArray(point) &&
          point.length === 2 &&
          finite(point[0]) &&
          finite(point[1]),
      )
    ) {
      return null;
    }
    return {
      seconds,
      period,
      path,
      amplitude: 0,
      axis: "both",
      wave: "triangle",
      seed: 0,
      decay,
      delay,
    };
  }
  if (!finite(amplitude) || amplitude <= 0) return null;
  const axis = shake.axis ?? "both";
  if (axis !== "x" && axis !== "y" && axis !== "both") return null;
  const wave = shake.wave ?? "triangle";
  if (wave !== "triangle" && wave !== "random") return null;
  const seed = shake.seed ?? 0;
  if (!Number.isInteger(seed) || seed < 0) return null;
  return {
    seconds,
    period,
    path: null,
    amplitude,
    axis,
    wave,
    seed,
    decay,
    delay,
  };
}

/** `item`'s shake as the player plays it, or null. */
export function itemShake(item: Item | undefined): UsableShake | null {
  return item === undefined ? null : usableShake(item.shake);
}

// --- the maths -------------------------------------------------------------

/** An offset of the stage in stage pixels. */
export interface ShakeOffset {
  readonly x: number;
  readonly y: number;
}

/**
 * The format's generator for a `random` wave: mulberry32, seeded with
 * `seed`, each call a number in [0, 1).
 */
export function shakeRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** How many offsets a `random` wave draws: one per period begun. */
function draws(shake: UsableShake): number {
  return Math.max(1, Math.ceil(shake.seconds / shake.period - 1e-9));
}

const randoms = new WeakMap<UsableShake, readonly ShakeOffset[]>();

/**
 * A `random` wave's offsets before decay, one per period: x then y drawn
 * in turn (one draw a period on one axis), each `2 r - 1` times
 * `amplitude`, so in [-amplitude, amplitude).
 */
function randomOffsets(shake: UsableShake): readonly ShakeOffset[] {
  const known = randoms.get(shake);
  if (known !== undefined) return known;
  const next = shakeRandom(shake.seed);
  const draw = (): number => (2 * next() - 1) * shake.amplitude;
  const offsets: ShakeOffset[] = [];
  for (let k = 0; k < draws(shake); k += 1) {
    const x = shake.axis === "y" ? 0 : draw();
    const y = shake.axis === "x" ? 0 : draw();
    offsets.push({ x, y });
  }
  randoms.set(shake, offsets);
  return offsets;
}

/** The decay's scale at `t` seconds: 1, or falling to 0 at the end. */
function decayAt(shake: UsableShake, t: number): number {
  return shake.decay === "linear" ? Math.max(0, 1 - t / shake.seconds) : 1;
}

/** Whether `shake` holds each period's offset: a `random` wave. */
const holds = (shake: UsableShake): boolean =>
  shake.wave === "random" && shake.path === null;

/** The period `t` seconds fall in, from 0. */
const cycleAt = (shake: UsableShake, t: number): number =>
  Math.floor(t / shake.period + 1e-9);

/**
 * A wave's or path's offset at `phase` (0 to 1) of a period, before its
 * decay: Ren'Py's punch (+amplitude at 0 and 1, -amplitude at a half, in
 * straight lines), or the path's points at even phases from 0 to 1.
 */
function shapeAt(shake: UsableShake, phase: number): ShakeOffset {
  if (shake.path !== null) {
    const path = shake.path;
    const at = phase * (path.length - 1);
    const i = Math.min(path.length - 2, Math.floor(at));
    const f = at - i;
    const [x0, y0] = path[i];
    const [x1, y1] = path[i + 1];
    return { x: x0 + (x1 - x0) * f, y: y0 + (y1 - y0) * f };
  }
  const value =
    shake.amplitude * (phase <= 0.5 ? 1 - 4 * phase : 4 * phase - 3);
  return {
    x: shake.axis === "y" ? 0 : value,
    y: shake.axis === "x" ? 0 : value,
  };
}

/** A `random` wave's offset in period `cycle`, decayed from its start. */
function heldAt(shake: UsableShake, cycle: number): ShakeOffset {
  const offsets = randomOffsets(shake);
  const k = Math.min(offsets.length - 1, Math.max(0, cycle));
  const scale = decayAt(shake, k * shake.period);
  return { x: offsets[k].x * scale, y: offsets[k].y * scale };
}

const scaled = (at: ShakeOffset, by: number): ShakeOffset => ({
  x: at.x * by,
  y: at.y * by,
});

/**
 * The stage's offset in stage pixels at `t` seconds into `shake`: the
 * wave or path at that time, times the decay; none before 0 or from
 * `seconds` on, where the stage stands in place again. A `random` wave
 * holds each period's offset, its decay taken at the period's start.
 */
export function shakeOffset(shake: UsableShake, t: number): ShakeOffset {
  if (!(t >= 0) || t >= shake.seconds) return { x: 0, y: 0 };
  const cycle = cycleAt(shake, t);
  if (holds(shake)) return heldAt(shake, cycle);
  const phase = Math.min(1, Math.max(0, t / shake.period - cycle));
  return scaled(shapeAt(shake, phase), decayAt(shake, t));
}

/** One keyframe of a shake: its offset (0 to 1) and the stage's move. */
export interface ShakeKeyframe {
  readonly offset: number;
  /** The CSS `translate` value, in screen pixels. */
  readonly translate: string;
  /** `steps(1, end)` where the move holds until the next keyframe. */
  readonly easing: string;
}

/** Keyframes a second where a decay bends the lines between corners. */
export const SHAKE_KEYFRAME_RATE = 60;

const px = (n: number): string => `${Math.round(n * 100) / 100 + 0}px`;

/**
 * The times (seconds) the compositor's keyframes stand at: the start, the
 * end, every corner of the wave or path, and with a linear decay on a
 * wave or path that moves between corners, 60 a second besides.
 */
export function shakeTimes(shake: UsableShake): number[] {
  const times = new Set<number>([0, shake.seconds]);
  const corners =
    shake.path !== null ? shake.path.length - 1 : holds(shake) ? 1 : 2;
  const step = shake.period / corners;
  const count = Math.ceil(shake.seconds / step - 1e-9);
  for (let k = 1; k < count; k += 1) times.add(k * step);
  if (!holds(shake) && shake.decay === "linear") {
    const frames = Math.ceil(shake.seconds * SHAKE_KEYFRAME_RATE - 1e-9);
    for (let k = 1; k < frames; k += 1) {
      times.add(k / SHAKE_KEYFRAME_RATE);
    }
  }
  return [...times]
    .filter((t) => t >= 0 && t <= shake.seconds)
    .sort((a, b) => a - b);
}

/**
 * The keyframes of `shake` for the Web Animations API, its stage pixels
 * drawn at `scale` screen pixels each: straight lines between corners
 * (the wave's or path's own, and the decay's samples), each held until
 * the next for a `random` wave. Where a period ends and the next starts
 * at another offset (a path that does not end where it starts) two
 * keyframes share the moment, the line in and the jump. The last
 * keyframe is the line's end; once the animation ends the stage stands
 * in place.
 */
export function shakeKeyframes(
  shake: UsableShake,
  scale: number,
): ShakeKeyframe[] {
  const held = holds(shake);
  const easing = held ? "steps(1, end)" : "linear";
  const frames: ShakeKeyframe[] = [];
  const push = (t: number, at: ShakeOffset): void => {
    frames.push({
      offset: Math.min(1, t / shake.seconds),
      translate: `${px(at.x * scale)} ${px(at.y * scale)}`,
      easing,
    });
  };
  for (const t of shakeTimes(shake)) {
    if (held) {
      push(t, heldAt(shake, cycleAt(shake, t)));
      continue;
    }
    const cycles = t / shake.period;
    const boundary = Math.round(cycles);
    const decay = decayAt(shake, t);
    if (t > 0 && Math.abs(cycles - boundary) < 1e-9) {
      // The period before ends here; the next starts here, if any.
      const into = scaled(shapeAt(shake, 1), decay);
      push(t, into);
      if (t < shake.seconds) {
        const next = scaled(shapeAt(shake, 0), decay);
        if (next.x !== into.x || next.y !== into.y) push(t, next);
      }
      continue;
    }
    const phase = Math.min(1, Math.max(0, cycles - cycleAt(shake, t)));
    push(t, scaled(shapeAt(shake, phase), decay));
  }
  return frames;
}

// --- when one plays ----------------------------------------------------------

/** What `shakeFor` decides from. */
export interface ShakeCue {
  /** The item under the cursor, whose shake it is. */
  readonly item: Item | undefined;
  /** The machine's arrival now; undefined when the caller has none. */
  readonly arrival: Arrival | undefined;
  /** The arrival number the previous update was drawn for. */
  readonly lastArrival: number;
  /** A skip burst runs (`MachineState.skipping`). */
  readonly skipping: boolean;
  /** `prefers-reduced-motion: reduce` matches. */
  readonly reducedMotion: boolean;
  /** A menu holds the stage (the Esc screen, the branch map). */
  readonly held: boolean;
}

/**
 * The shake to play now, or null: the cursor item's, on a fresh arrival by
 * reading on (Space, auto-forward, a pick) or by a jump (the branch map, a
 * bookmark, `e`, `u`), never on the load (arrival 1: a reload, a resume,
 * `#start`), a wheel step either way, a skip, under a menu's hold or with
 * reduced motion. A re-emit of the same arrival starts nothing.
 */
export function shakeFor(cue: ShakeCue): UsableShake | null {
  const { arrival } = cue;
  if (arrival === undefined || arrival.number === cue.lastArrival) return null;
  if (arrival.kind !== "read" && arrival.kind !== "jump") return null;
  if (arrival.kind === "jump" && arrival.number <= 1) return null;
  if (cue.skipping || cue.reducedMotion || cue.held) return null;
  return itemShake(cue.item);
}

// --- the stage's run ---------------------------------------------------------

/** The element a shake moves: the stage. */
export interface ShakeTarget {
  readonly clientWidth: number;
  readonly clientHeight: number;
  animate?(keyframes: Keyframe[], options: KeyframeAnimationOptions): Animation;
}

export interface ShakeStage {
  /**
   * An update of the screen: a fresh arrival or a skip ends the shake
   * under way, and a fresh arrival that plays one (`shakeFor`) makes it
   * due, to start at the next `paint`.
   */
  update(
    item: Item | undefined,
    arrival: Arrival | undefined,
    skipping: boolean,
  ): void;
  /** The screen went in: a due shake starts now, or after its delay. */
  paint(): void;
  /** A menu's hold ends a shake under way and starts none meanwhile. */
  setHeld(held: boolean): void;
  /** Whether a shake plays now (for tests). */
  running(): boolean;
  destroy(): void;
}

export interface ShakeStageOptions {
  /** The manifest's stage size, which a shake's pixels are counted in. */
  readonly width: number;
  readonly height: number;
  /** Whether the reader asks for reduced motion, read at each arrival. */
  readonly reducedMotion: () => boolean;
}

/** Plays items' shakes on `stage` (render/app.ts). */
export function createShakeStage(
  stage: ShakeTarget,
  options: ShakeStageOptions,
): ShakeStage {
  let lastArrival = 0;
  let held = false;
  let due: UsableShake | null = null;
  let animation: Animation | null = null;

  function end(): void {
    due = null;
    const playing = animation;
    animation = null;
    playing?.cancel();
  }

  return {
    update(item, arrival, skipping) {
      const fresh = arrival !== undefined && arrival.number !== lastArrival;
      if (fresh || skipping) end();
      const shake = shakeFor({
        item,
        arrival,
        lastArrival,
        skipping,
        reducedMotion: options.reducedMotion(),
        held,
      });
      if (arrival !== undefined) lastArrival = arrival.number;
      if (shake !== null) due = shake;
    },
    paint() {
      const shake = due;
      due = null;
      if (shake === null || typeof stage.animate !== "function") return;
      const fit = containFit(
        options.width,
        options.height,
        stage.clientWidth,
        stage.clientHeight,
      );
      const scale = options.width > 0 ? fit.width / options.width : 0;
      if (!(scale > 0)) return;
      const playing = stage.animate(
        shakeKeyframes(shake, scale).map(({ offset, translate, easing }) => ({
          offset,
          translate,
          easing,
        })),
        {
          // A shake after the item's transition (`delay`) waits on the
          // compositor; `fill: "none"` leaves the stage in place until then.
          delay: shake.delay * 1000,
          duration: shake.seconds * 1000,
          fill: "none",
          easing: "linear",
        },
      );
      playing.id = "shake";
      animation = playing;
      playing.onfinish = () => {
        if (animation === playing) animation = null;
      };
    },
    setHeld(next) {
      held = next;
      if (next) end();
    },
    running() {
      return animation !== null;
    },
    destroy() {
      end();
    },
  };
}
