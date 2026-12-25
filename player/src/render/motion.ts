// Motion (docs/content-format.md, "Motion"; docs/plan.md Phase 65 item
// 6): a picture's or a layer's property tracks, as Ren'Py's ATL moves a
// displayable. Pure: the track maths (easings, sampled curves, steps,
// pauses, repeats), where a pose puts the picture in its box, the
// keyframes the compositor plays, and the clock rules (what goes on from
// the item before and what starts again). render/motionrun.ts plays them
// on the page; render/visual.ts decides when.

import type {
  Arrival,
  Item,
  Layer,
  Motion,
  MotionProperty,
  MotionStep,
  MotionTrack,
  MotionTracks,
} from "../machine/types";
import { readOn, sameMedia } from "./carryon";

/** Every property a track may move, in the format's order. */
export const MOTION_PROPERTIES: readonly MotionProperty[] = [
  "zoom",
  "xzoom",
  "yzoom",
  "xalign",
  "yalign",
  "xoffset",
  "yoffset",
  "rotate",
  "alpha",
  "blur",
  "color",
];

/** The identity colour matrix: every colour as it is. */
export const IDENTITY_COLOR: readonly number[] = [
  1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0,
];

const COLOR_LENGTH = 20;

type Ease = NonNullable<MotionStep["ease"]>;
type Value = number | readonly number[];

const finite = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

// --- easing --------------------------------------------------------------

/**
 * Ren'Py's warpers (`_warper` in renpy/common/000atl.rpy), `x` the
 * fraction of the step done, clamped to 0..1: `linear` is x; `ease` is
 * .5 - cos(pi x) / 2; `easein` is cos((1 - x) pi / 2), fast then slow;
 * `easeout` is 1 - cos(x pi / 2), slow then fast (Ren'Py's names, the
 * reverse of CSS's). An array is a curve's samples at even steps from 0
 * to 1, read between them linearly.
 */
export function warp(ease: Ease | undefined, x: number): number {
  const t = Math.min(Math.max(x, 0), 1);
  if (Array.isArray(ease)) {
    const samples = ease as readonly number[];
    const last = samples.length - 1;
    if (last < 1) return t;
    const at = t * last;
    const i = Math.floor(at);
    if (i >= last) return samples[last];
    return samples[i] + (samples[i + 1] - samples[i]) * (at - i);
  }
  switch (ease) {
    case "ease":
      return 0.5 - Math.cos(Math.PI * t) / 2;
    case "easein":
      return Math.cos(((1 - t) * Math.PI) / 2);
    case "easeout":
      return 1 - Math.cos((t * Math.PI) / 2);
    default:
      return t;
  }
}

// --- reading a motion ----------------------------------------------------

const isColor = (value: unknown): value is readonly number[] =>
  Array.isArray(value) && value.length === COLOR_LENGTH && value.every(finite);

/** Whether `value` is a value `property` takes. */
function isValue(property: MotionProperty, value: unknown): value is Value {
  if (property === "color") return isColor(value);
  if (!finite(value)) return false;
  if (property === "alpha") return value >= 0 && value <= 1;
  if (property === "zoom" || property === "blur") return value >= 0;
  return true;
}

function isEase(value: unknown): value is Ease | undefined {
  if (value === undefined) return true;
  if (typeof value === "string") {
    return ["linear", "ease", "easein", "easeout"].includes(value);
  }
  return (
    Array.isArray(value) &&
    value.length >= 2 &&
    value.every(finite) &&
    value[0] === 0 &&
    value[value.length - 1] === 1
  );
}

/** Whether `track` is a track of `property` the player can play. */
function isTrack(property: MotionProperty, track: unknown): boolean {
  if (typeof track !== "object" || track === null) return false;
  const { from, steps, repeat, loopFrom } = track as Partial<MotionTrack>;
  if (!isValue(property, from)) return false;
  if (steps !== undefined) {
    if (!Array.isArray(steps)) return false;
    for (const step of steps as unknown[]) {
      if (typeof step !== "object" || step === null) return false;
      const { to, seconds, ease } = step as Partial<MotionStep>;
      if (!finite(seconds) || seconds < 0) return false;
      if (to !== undefined && !isValue(property, to)) return false;
      if (!isEase(ease)) return false;
    }
  }
  if (repeat === undefined) return loopFrom === undefined;
  const all = steps ?? [];
  if (
    loopFrom !== undefined &&
    !(Number.isInteger(loopFrom) && loopFrom >= 0 && loopFrom < all.length)
  ) {
    return false;
  }
  const total = all
    .slice(loopFrom ?? 0)
    .reduce((sum, step) => sum + step.seconds, 0);
  if (!(total > 0)) return false;
  return repeat === true || (Number.isInteger(repeat) && repeat >= 1);
}

/** `tracks`' well-formed tracks of known properties; null for none. */
function usableTracks(tracks: unknown): MotionTracks | null {
  if (typeof tracks !== "object" || tracks === null) return null;
  const out: MotionTracks = {};
  let any = false;
  for (const property of MOTION_PROPERTIES) {
    const track = (tracks as Record<string, unknown>)[property];
    if (track !== undefined && isTrack(property, track)) {
      out[property] = track as MotionTrack;
      any = true;
    }
  }
  return any ? out : null;
}

/** A motion as the player plays it: its tracks and its leave tracks. */
export interface UsableMotion {
  readonly tracks: MotionTracks;
  readonly leave: MotionTracks | null;
}

const usable = new WeakMap<object, UsableMotion | null>();

/**
 * `motion`'s well-formed parts (docs/content-format.md, "Motion"): its
 * tracks of known properties whose values, steps and repeat the player can
 * play, and its leave tracks with a finite end; null when nothing is left
 * (no motion, or a folder the validator refuses). A bad track is left out
 * on its own.
 */
export function usableMotion(motion: unknown): UsableMotion | null {
  if (typeof motion !== "object" || motion === null) return null;
  const known = usable.get(motion);
  if (known !== undefined) return known;
  const { tracks, leave } = motion as Partial<Motion>;
  const main = usableTracks(tracks) ?? {};
  const out = usableTracks(leave?.tracks);
  const gone =
    out === null || motionSeconds(out) === Number.POSITIVE_INFINITY
      ? null
      : out;
  const result =
    Object.keys(main).length === 0 && gone === null
      ? null
      : { tracks: main, leave: gone };
  usable.set(motion, result);
  return result;
}

/** `item`'s own motion as the player plays it: none for a text item. */
export function itemMotion(item: Item | undefined): UsableMotion | null {
  if (item === undefined || item.type === "text") return null;
  return usableMotion(item.motion);
}

/** `layer`'s motion as the player plays it. */
export function layerMotion(layer: Layer): UsableMotion | null {
  return usableMotion(layer.motion);
}

// --- one track over time -------------------------------------------------

interface Segment {
  readonly start: number;
  readonly end: number;
  readonly from: Value;
  readonly to: Value;
  readonly ease: Ease | undefined;
}

interface Plan {
  readonly from: Value;
  /** The steps before `loopFrom`, played once from `from`. */
  readonly lead: readonly Segment[];
  readonly leadSeconds: number;
  /** The value the repeated steps start from: the lead-in's end. */
  readonly loopStart: Value;
  /** The first pass of the repeated steps, from `loopStart`. */
  readonly first: readonly Segment[];
  /** Every later pass, from where the pass before ended. */
  readonly later: readonly Segment[];
  readonly passSeconds: number;
  /** How many passes: Infinity for ever. */
  readonly passes: number;
  /** The value a pass ends at, and so the track's end. */
  readonly end: Value;
}

const plans = new WeakMap<MotionTrack, Plan>();

function segmentsFrom(
  start: Value,
  steps: readonly MotionStep[],
): { segments: Segment[]; end: Value } {
  const segments: Segment[] = [];
  let at = 0;
  let value = start;
  for (const step of steps) {
    const to = step.to ?? value;
    segments.push({
      start: at,
      end: at + step.seconds,
      from: value,
      to,
      ease: step.to === undefined ? undefined : step.ease,
    });
    at += step.seconds;
    value = to;
  }
  return { segments, end: value };
}

function planOf(track: MotionTrack): Plan {
  const known = plans.get(track);
  if (known !== undefined) return known;
  const all = track.steps ?? [];
  // A lead-in only under a repeat (`usableMotion` refuses one without).
  const split = track.repeat === undefined ? 0 : (track.loopFrom ?? 0);
  const lead = segmentsFrom(track.from, all.slice(0, split));
  const steps = all.slice(split);
  const first = segmentsFrom(lead.end, steps);
  const later = segmentsFrom(first.end, steps);
  const passSeconds = steps.reduce((sum, step) => sum + step.seconds, 0);
  const passes =
    all.length === 0
      ? 0
      : track.repeat === true
        ? Number.POSITIVE_INFINITY
        : (track.repeat ?? 1);
  const plan: Plan = {
    from: track.from,
    lead: lead.segments,
    leadSeconds: lead.segments.reduce(
      (sum, segment) => sum + (segment.end - segment.start),
      0,
    ),
    loopStart: lead.end,
    first: first.segments,
    later: later.segments,
    passSeconds,
    passes,
    end: first.end,
  };
  plans.set(track, plan);
  return plan;
}

function lerp(a: Value, b: Value, f: number): Value {
  if (typeof a === "number" && typeof b === "number") return a + (b - a) * f;
  const left = a as readonly number[];
  const right = b as readonly number[];
  return left.map((n, i) => n + ((right[i] ?? n) - n) * f);
}

/**
 * How long `track` runs, in seconds: its lead-in's seconds (the steps
 * before `loopFrom`) and its repeated steps' seconds times its passes;
 * Infinity for one that repeats for ever; 0 for a still value.
 */
export function trackSeconds(track: MotionTrack): number {
  const plan = planOf(track);
  return plan.passes === 0
    ? 0
    : plan.leadSeconds + plan.passSeconds * plan.passes;
}

/** How long `tracks` run: the longest track's seconds. */
export function motionSeconds(tracks: MotionTracks): number {
  let longest = 0;
  for (const property of MOTION_PROPERTIES) {
    const track = tracks[property];
    if (track !== undefined) longest = Math.max(longest, trackSeconds(track));
  }
  return longest;
}

/** The value `into` seconds into `segments`; `after` past their end. */
function segmentsValue(
  segments: readonly Segment[],
  into: number,
  after: Value,
): Value {
  for (const segment of segments) {
    if (into < segment.end) {
      const length = segment.end - segment.start;
      const done = length > 0 ? (into - segment.start) / length : 1;
      return lerp(segment.from, segment.to, warp(segment.ease, done));
    }
  }
  return after;
}

/**
 * `track`'s value `seconds` after its clock started: `from` before its
 * first step and for a still value; within a step, its eased way from the
 * value before it to its `to` (a pause holds the value); the lead-in (the
 * steps before `loopFrom`) once, then the repeated steps, each later pass
 * from where the pass before ended (Ren'Py's `repeat` runs the block again
 * from the values it left); after its last pass, where that pass ended. A
 * 0-second step jumps: the value at its time is the one after it.
 */
export function trackValue(track: MotionTrack, seconds: number): Value {
  const plan = planOf(track);
  if (plan.passes === 0 || seconds <= 0) return plan.from;
  if (seconds >= plan.leadSeconds + plan.passSeconds * plan.passes) {
    return plan.end;
  }
  if (seconds < plan.leadSeconds) {
    return segmentsValue(plan.lead, seconds, plan.loopStart);
  }
  const looped = seconds - plan.leadSeconds;
  const pass = plan.passSeconds > 0 ? Math.floor(looped / plan.passSeconds) : 0;
  const into = looped - pass * plan.passSeconds;
  return segmentsValue(pass === 0 ? plan.first : plan.later, into, plan.end);
}

/**
 * The value `track` shows under the reader's reduced-motion setting: a
 * track that ends shows its end, one that repeats for ever the value its
 * loop starts from (after its lead-in, the steps before `loopFrom`; `from`
 * without one), and a still value itself.
 */
export function reducedValue(track: MotionTrack): Value {
  const plan = planOf(track);
  return plan.passes === Number.POSITIVE_INFINITY ? plan.loopStart : plan.end;
}

/**
 * The times in (`from`, `to`) where a step of `track` begins or ends: the
 * corners a sampled curve must keep.
 */
export function trackBreaks(
  track: MotionTrack,
  from: number,
  to: number,
): number[] {
  const plan = planOf(track);
  const breaks = new Set<number>();
  if (plan.passes === 0) return [];
  const lead = plan.leadSeconds;
  const last = Math.min(to, lead + plan.passSeconds * plan.passes);
  const keep = (at: number): void => {
    if (at > from && at < to && at <= last) breaks.add(at);
  };
  if (from < lead) for (const s of plan.lead) keep(s.end);
  if (plan.passSeconds > 0) {
    let pass = Math.max(0, Math.floor((from - lead) / plan.passSeconds));
    for (; lead + pass * plan.passSeconds <= last; pass += 1) {
      const base = lead + pass * plan.passSeconds;
      const segments = pass === 0 ? plan.first : plan.later;
      for (const at of [base, ...segments.map((s) => base + s.end)]) keep(at);
      if (breaks.size > 20000) break; // a guard; windows are short
    }
  }
  return [...breaks].sort((a, b) => a - b);
}

// --- a pose --------------------------------------------------------------

/**
 * Every property's value at a moment: what a picture or a layer looks like
 * then. `xalign` and `yalign` are null without a track: the picture keeps
 * its own place, zooming and turning about its centre.
 */
export interface Pose {
  readonly zoom: number;
  readonly xzoom: number;
  readonly yzoom: number;
  readonly xalign: number | null;
  readonly yalign: number | null;
  readonly xoffset: number;
  readonly yoffset: number;
  readonly rotate: number;
  readonly alpha: number;
  readonly blur: number;
  readonly color: readonly number[] | null;
}

/** The pose of a picture with no motion: as placed, whole, unfiltered. */
export const STILL_POSE: Pose = {
  zoom: 1,
  xzoom: 1,
  yzoom: 1,
  xalign: null,
  yalign: null,
  xoffset: 0,
  yoffset: 0,
  rotate: 0,
  alpha: 1,
  blur: 0,
  color: null,
};

function poseFrom(
  tracks: MotionTracks,
  value: (track: MotionTrack) => Value,
  base: Pose,
): Pose {
  const pose: Record<string, unknown> = { ...base };
  for (const property of MOTION_PROPERTIES) {
    const track = tracks[property];
    if (track !== undefined) pose[property] = value(track);
  }
  return pose as unknown as Pose;
}

/**
 * The pose `seconds` after the clock of `tracks` started; a property with
 * no track takes `base`'s value (by default the still pose's).
 */
export function poseAt(
  tracks: MotionTracks,
  seconds: number,
  base: Pose = STILL_POSE,
): Pose {
  return poseFrom(tracks, (track) => trackValue(track, seconds), base);
}

/** The pose under the reader's reduced-motion setting (`reducedValue`). */
export function reducedPose(
  tracks: MotionTracks,
  base: Pose = STILL_POSE,
): Pose {
  return poseFrom(tracks, reducedValue, base);
}

/** How much of a picture `pose` shows: 0 nothing, 1 all, as it is. */
function shownBy(pose: Pose): number {
  const size =
    Math.min(1, Math.abs(pose.zoom * pose.xzoom)) *
    Math.min(1, Math.abs(pose.zoom * pose.yzoom));
  const tint = (pose.color ?? IDENTITY_COLOR).reduce(
    (sum, n, i) => sum + Math.abs(n - IDENTITY_COLOR[i]),
    0,
  );
  return (pose.alpha * size) / (1 + pose.blur) / (1 + tint);
}

/** Whether `pose` shows nothing of a picture on black. */
function showsNothing(pose: Pose): boolean {
  const [r, g, b, a] = applyColor(pose.color ?? IDENTITY_COLOR, [1, 1, 1, 1]);
  const size = Math.abs(pose.zoom) * Math.min(1, Math.abs(pose.xzoom));
  return pose.alpha * a * Math.max(r, g, b) * size < 0.05;
}

/** The first time in [`from`, `to`] where `tracks` show most. */
function mostShown(tracks: MotionTracks, from: number, to: number): number {
  const corners = new Set<number>([from, to]);
  for (const property of MOTION_PROPERTIES) {
    const track = tracks[property];
    if (track === undefined) continue;
    for (const at of trackBreaks(track, from, to)) corners.add(at);
  }
  // Between two corners too: a jump's old value ends at its corner.
  const times = [...corners]
    .sort((a, b) => a - b)
    .flatMap((at, i, all) =>
      i + 1 < all.length ? [at, (at + all[i + 1]) / 2] : [at],
    );
  let best = from;
  let most = -1;
  for (const at of times) {
    const shown = shownBy(poseAt(tracks, at));
    if (shown > most + 1e-6) {
      most = shown;
      best = at;
    }
  }
  return best;
}

/**
 * The time on the clock of `tracks` where a skip shows their picture
 * (docs/plan.md Phase 69 item 4): the end of a motion that ends; for one
 * that repeats for ever, once its lead-ins and every track that ends are
 * over, the first moment that shows most of it. `picture`: the motion of an
 * item's own picture, which shows nothing but black where it ends unseen (a
 * fade-out), so it stands where it shows most; a layer that goes is gone.
 */
export function wholeSeconds(tracks: MotionTracks, picture = false): number {
  const end = motionSeconds(tracks);
  if (end !== Number.POSITIVE_INFINITY) {
    return picture && showsNothing(poseAt(tracks, end))
      ? mostShown(tracks, 0, end)
      : end;
  }
  let settled = 0;
  let pass = 0;
  for (const property of MOTION_PROPERTIES) {
    const track = tracks[property];
    if (track === undefined) continue;
    const plan = planOf(track);
    if (plan.passes === Number.POSITIVE_INFINITY) {
      settled = Math.max(settled, plan.leadSeconds);
      pass = Math.max(pass, plan.passSeconds);
    } else {
      settled = Math.max(settled, trackSeconds(track));
    }
  }
  return mostShown(tracks, settled, settled + pass);
}

/**
 * Where a pose puts a picture in its box, as CSS draws it about the box's
 * centre: `tx` and `ty` a translation in fractions of the box's width and
 * height, then `rotate` degrees, then a scale of `sx` and `sy`; and its
 * opacity, `alpha`.
 */
export interface Placement {
  readonly tx: number;
  readonly ty: number;
  readonly rotate: number;
  readonly sx: number;
  readonly sy: number;
  readonly alpha: number;
}

/**
 * Where `pose` puts a picture whose box is `width` x `height` stage
 * pixels (the stage for an item's picture, the layer's box for a layer),
 * as Ren'Py places a displayable: zoomed to `zoom * xzoom` by `zoom *
 * yzoom` of the box (a negative zoom mirrors it), turned `rotate` degrees
 * about its centre, and with an align its point at that fraction of its
 * zoomed size placed at the same fraction of the box (xpos = xanchor =
 * xalign), so its left edge lies at `xalign * (width - |sx| * width)`;
 * then moved by `xoffset` and `yoffset` stage pixels. With no align the
 * picture keeps its centre where the box puts it.
 */
export function placement(
  pose: Pose,
  width: number,
  height: number,
): Placement {
  const sx = pose.zoom * pose.xzoom;
  const sy = pose.zoom * pose.yzoom;
  const ax = pose.xalign ?? 0.5;
  const ay = pose.yalign ?? 0.5;
  return {
    tx:
      (width > 0 ? pose.xoffset / width : 0) + (ax - 0.5) * (1 - Math.abs(sx)),
    ty:
      (height > 0 ? pose.yoffset / height : 0) +
      (ay - 0.5) * (1 - Math.abs(sy)),
    rotate: pose.rotate,
    sx,
    sy,
    alpha: pose.alpha,
  };
}

const num = (n: number): string => {
  const rounded = Math.round(n * 1e6) / 1e6;
  return Object.is(rounded, -0) ? "0" : String(rounded);
};

/** `placement` as a CSS `transform` about the box's centre. */
export function cssTransform(at: Placement): string {
  return `translate(${num(at.tx * 100)}%, ${num(at.ty * 100)}%) rotate(${num(at.rotate)}deg) scale(${num(at.sx)}, ${num(at.sy)})`;
}

/** Whether `tracks` move a picture's place or its opacity. */
export function movesPlace(tracks: MotionTracks): boolean {
  return MOTION_PROPERTIES.some(
    (p) => p !== "blur" && p !== "color" && tracks[p] !== undefined,
  );
}

/** Whether `tracks` filter a picture (`blur`, `color`). */
export function filters(tracks: MotionTracks): boolean {
  return tracks.blur !== undefined || tracks.color !== undefined;
}

/** Whether every track of `tracks` is a still value. */
export function isStill(tracks: MotionTracks): boolean {
  return motionSeconds(tracks) === 0;
}

/** One keyframe of the compositor's animation of a picture. */
export interface MotionKeyframe {
  readonly offset: number;
  readonly transform: string;
  readonly opacity: number;
}

/** Samples per second of the compositor's keyframes. */
export const KEYFRAME_RATE = 30;

/**
 * The keyframes of `tracks`' transform and opacity from `from` to `to`
 * seconds on their clock (`to` > `from`), for a picture whose box is
 * `width` x `height` stage pixels: the pose sampled `rate` times a second
 * and at every step's start and end, both sides of a jump, read linearly
 * between (Ren'Py's curves are smooth at that rate). Properties without a
 * track take `base`'s values.
 */
export function motionKeyframes(
  tracks: MotionTracks,
  from: number,
  to: number,
  width: number,
  height: number,
  base: Pose = STILL_POSE,
  rate = KEYFRAME_RATE,
): MotionKeyframe[] {
  const span = to - from;
  const times = new Set<number>([from, to]);
  const count = Math.max(1, Math.ceil(span * rate));
  for (let i = 1; i < count; i += 1) times.add(from + (span * i) / count);
  const breaks = new Set<number>();
  for (const property of MOTION_PROPERTIES) {
    const track = tracks[property];
    if (track === undefined) continue;
    for (const at of trackBreaks(track, from, to)) {
      times.add(at);
      breaks.add(at);
    }
  }
  const frame = (at: number, seconds: number): MotionKeyframe => {
    const where = placement(poseAt(tracks, seconds, base), width, height);
    return {
      offset: span > 0 ? Math.min(1, Math.max(0, (at - from) / span)) : 1,
      transform: cssTransform(where),
      opacity: where.alpha,
    };
  };
  const frames: MotionKeyframe[] = [];
  for (const at of [...times].sort((a, b) => a - b)) {
    // Just before a step's corner too, so a jump stays a jump.
    if (breaks.has(at)) frames.push(frame(at, Math.max(from, at - 1e-6)));
    frames.push(frame(at, at));
  }
  return frames;
}

/**
 * A 4x5 colour matrix (rows R, G, B, A; columns r, g, b, a, 1) applied to
 * one straight (not premultiplied) sRGB colour of 0..1 channels, each
 * result clamped to 0..1: what an SVG `feColorMatrix` does per pixel.
 */
export function applyColor(
  matrix: readonly number[],
  [r, g, b, a]: readonly [number, number, number, number],
): [number, number, number, number] {
  const row = (i: number): number => {
    const v =
      matrix[i * 5] * r +
      matrix[i * 5 + 1] * g +
      matrix[i * 5 + 2] * b +
      matrix[i * 5 + 3] * a +
      matrix[i * 5 + 4];
    return Math.min(Math.max(v, 0), 1);
  };
  return [row(0), row(1), row(2), row(3)];
}

// --- the clock -----------------------------------------------------------

/** Deep equality of two motions as written; both absent is equal. */
export function sameMotion(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (
    typeof a !== typeof b ||
    typeof a !== "object" ||
    a === null ||
    b === null
  ) {
    return typeof a === "number" && typeof b === "number" && a === b;
  }
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  if (Array.isArray(a)) {
    const right = b as unknown[];
    return (
      a.length === right.length && a.every((v, i) => sameMotion(v, right[i]))
    );
  }
  const left = a as Record<string, unknown>;
  const right = b as Record<string, unknown>;
  const keys = Object.keys(left).filter((k) => left[k] !== undefined);
  const others = Object.keys(right).filter((k) => right[k] !== undefined);
  return (
    keys.length === others.length &&
    keys.every((k) => sameMotion(left[k], right[k]))
  );
}

/** What the clock rules decide from. */
export interface MotionCue {
  /** The visual item about to be drawn (a text item's stack included). */
  readonly visual: Item | undefined;
  /** The visual item drawn before this update; undefined for none. */
  readonly shown: Item | undefined;
  /** The machine's arrival now; undefined when the caller has none. */
  readonly arrival: Arrival | undefined;
  /** The arrival number the previous update was drawn for. */
  readonly lastArrival: number;
  /** A skip burst runs. */
  readonly skipping: boolean;
}

/**
 * Whether the picture's motion goes on from the item before rather than
 * starting again (docs/content-format.md, "Motion"): the reader read on
 * (render/carryon.ts `readOn`), and the item before shows the same media
 * (`sameMedia`) with the same motion (`sameMotion`), or the item sets
 * `motionContinues` and both pictures move (`pictureClockGoesOn`).
 */
export function motionGoesOn(cue: MotionCue): boolean {
  const { visual, shown } = cue;
  if (visual === undefined || shown === undefined) return false;
  if (!readOn(cue.arrival, cue.lastArrival, cue.skipping)) return false;
  return pictureClockGoesOn(shown, visual);
}

/**
 * Whether `visual`'s picture takes the clock of `shown`'s, the picture
 * drawn before it, once reading on brought it: the same media with the
 * same motion, or, with `motionContinues` on `visual`, any picture whose
 * motion is under way (Ren'Py keeps a tag's transform running when a
 * `show` changes only its picture).
 */
export function pictureClockGoesOn(
  shown: Item | undefined,
  visual: Item | undefined,
): boolean {
  if (visual === undefined || shown === undefined) return false;
  if (visual.type === "text" || shown.type === "text") return false;
  if (sameMedia(shown, visual) && sameMotion(shown.motion, visual.motion)) {
    return true;
  }
  return (
    visual.motionContinues === true &&
    itemMotion(visual) !== null &&
    itemMotion(shown) !== null
  );
}

/**
 * Whether the motion on screen starts again where the picture itself
 * stays: a fresh arrival that is not reading on (a wheel step either way,
 * going back, a jump, a skip step), as a Ren'Py rollback restarts it.
 */
export function motionRestarts(
  arrival: Arrival | undefined,
  lastArrival: number,
  skipping: boolean,
): boolean {
  if (arrival === undefined || arrival.number === lastArrival) return false;
  return !readOn(arrival, lastArrival, skipping);
}

type ClockLayer = Pick<
  Layer,
  "file" | "x" | "y" | "width" | "height" | "motion" | "motionContinues"
>;

const sameBox = (
  a: Pick<Layer, "x" | "y" | "width" | "height">,
  b: Pick<Layer, "x" | "y" | "width" | "height">,
): boolean =>
  a.x === b.x && a.y === b.y && a.width === b.width && a.height === b.height;

/**
 * Which layer of `before` (the layers drawn before, in order) each layer
 * of `after` takes its clock from when the motion goes on; -1 for none (it
 * starts, or it does not move). First each moving layer takes the first
 * layer before not yet taken with the same picture and the same motion;
 * then each moving layer with `motionContinues` still unmatched takes the
 * first moving layer before not yet taken in its box, else the first
 * moving one not yet taken: the sprite whose picture changed under its
 * running transform. `plays` and `same` widen the first pass (render/
 * layers.ts `layerPlays` and `sameLayer`: an animated layer, or one
 * holding layers that play, matched by everything it draws).
 */
export function layerClocks(
  after: readonly ClockLayer[],
  before: readonly ClockLayer[],
  plays: (layer: ClockLayer) => boolean = (layer) =>
    usableMotion(layer.motion) !== null,
  same: (a: ClockLayer, b: ClockLayer) => boolean = (a, b) =>
    a.file === b.file && sameMotion(a.motion, b.motion),
): number[] {
  const taken = new Set<number>();
  const moving = (layer: ClockLayer) => usableMotion(layer.motion) !== null;
  const out = after.map((layer) => {
    if (!plays(layer)) return -1;
    const j = before.findIndex(
      (other, i) => !taken.has(i) && same(other, layer),
    );
    if (j >= 0) taken.add(j);
    return j;
  });
  after.forEach((layer, k) => {
    if (out[k] >= 0 || layer.motionContinues !== true || !moving(layer)) {
      return;
    }
    const free = (other: ClockLayer, i: number) =>
      !taken.has(i) && moving(other);
    let j = before.findIndex(
      (other, i) => free(other, i) && sameBox(other, layer),
    );
    if (j < 0) j = before.findIndex(free);
    if (j >= 0) {
      taken.add(j);
      out[k] = j;
    }
  });
  return out;
}

/**
 * Whether `layer` goes from the stage when `next` (the layers of the
 * picture drawn next) replaces its picture: none of them shows the same
 * picture or stands in the same box. A changed expression in the same box
 * or the same picture moved stays.
 */
export function layerLeaves(
  layer: Pick<Layer, "file" | "x" | "y" | "width" | "height">,
  next: readonly Pick<Layer, "file" | "x" | "y" | "width" | "height">[],
): boolean {
  return !next.some(
    (other) => other.file === layer.file || sameBox(other, layer),
  );
}
