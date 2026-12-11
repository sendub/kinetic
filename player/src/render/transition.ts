// When an item's picture comes in through its `transition`, and how
// (docs/content-format.md, "Transitions"; docs/plan.md Phase 57 item 3,
// Phase 65 item 11): the steps as the player plays them (`usableSteps`,
// a kind it does not know a cut) and the keyframes each picture plays
// (`transitionPlan`: opacity, transform and a clip to the stage, a veil
// of a fade's colour, and for the mask and tile kinds a step drawn on
// canvases, render/masks.ts). Pure, so the rules are unit-tested without a
// DOM; the visual layer (render/visual.ts) draws them.
//
// Only reading on brings a transition in: Space, auto-forward, a pick on a
// choice screen entering where it leads, and a join or a pure choice's
// close reached by reading on (the machine's `read` arrival). Everything
// else cuts, as the plan's "Transitions never delay navigation or text"
// says: a skip step (every skip mode), a wheel step either way (going back
// is the wheel), a jump (the branch map, a bookmark, `e`, `u`, `#start`,
// and the load, which a reload and a resume go through), the reader's
// reduced-motion setting, and a menu holding the stage. A re-emit of the
// same arrival (a settle, a settings flip) starts nothing.

import type { Arrival, Item, Transition } from "../machine/types";
import {
  type CanvasStep,
  DEFAULT_RAMP,
  MASK_TILE,
  MAX_PIXELLATE_STEPS,
  MAX_RAMP,
} from "./masks";

/** What `transitionFor` decides from. */
export interface TransitionCue {
  /** The item whose picture is about to be drawn (`visualIndex`). */
  readonly visual: Item | undefined;
  /** The item under the cursor. */
  readonly cursorItem: Item | undefined;
  /** The visual item drawn before this update; null for none. */
  readonly shownId: string | null;
  /** The machine's arrival now; undefined when the caller has none. */
  readonly arrival: Arrival | undefined;
  /** The arrival number the previous update was drawn for. */
  readonly lastArrival: number;
  /** A skip burst runs (`MachineState.skipping`). */
  readonly skipping: boolean;
  /** `prefers-reduced-motion: reduce` matches. */
  readonly reducedMotion: boolean;
  /** A menu holds the stage (`VisualLayer.setPaused`). */
  readonly held: boolean;
}

/**
 * The transition to draw now, or null to cut. It runs only on a fresh
 * `read` arrival at the item that carries it, entering a picture not
 * already on screen: reading onto a `text` item keeps the picture it
 * resolves to, and a re-arrival at the item on show changes no picture.
 * An item whose picture is the same file as the one before still runs
 * its transition (a dissolve between them shows nothing; a fade dips to
 * black and back, as Ren'Py's does).
 */
export function transitionFor(cue: TransitionCue): Transition | null {
  const { visual, arrival } = cue;
  if (visual === undefined || visual.type === "text") return null;
  const transition = visual.transition;
  if (transition === undefined) return null;
  if (arrival === undefined || arrival.number === cue.lastArrival) return null;
  if (arrival.kind !== "read") return null;
  if (cue.skipping || cue.reducedMotion || cue.held) return null;
  if (cue.cursorItem?.id !== visual.id) return null;
  if (cue.shownId === visual.id) return null;
  return transition;
}

// --- the steps as the player plays them -----------------------------------

/** The longest step time (seconds) the content validator allows. */
export const MAX_TRANSITION_SECONDS = 5;
/** The most steps an array of transitions holds. */
export const MAX_TRANSITION_STEPS = 16;

/** A side a picture moves to or is uncovered from. */
export type Side = "left" | "right" | "up" | "down";

/**
 * One step as the player plays it, times in milliseconds. `cut` is a step
 * the player does not know or cannot play (an unknown kind, a time out of
 * range): it takes no time and draws nothing, so alone it is a cut.
 */
export type UsableStep =
  | { readonly kind: "dissolve"; readonly ms: number }
  | {
      readonly kind: "fade";
      readonly outMs: number;
      readonly holdMs: number;
      readonly inMs: number;
      /** `#rrggbb`, or null for black. */
      readonly color: string | null;
    }
  | {
      readonly kind: "wipe" | "slide" | "slideaway" | "push";
      readonly side: Side;
      readonly ms: number;
    }
  | { readonly kind: "iris"; readonly way: "in" | "out"; readonly ms: number }
  | {
      readonly kind: "zoom";
      readonly way: "in" | "out" | "inout";
      readonly ms: number;
      readonly origin: readonly [number, number];
    }
  | CanvasStep
  | { readonly kind: "cut" };

/** The largest tile (stage pixels) a `squares` or `blinds` takes. */
export const MAX_TILE = 4096;

/** Ren'Py's default placement, `xpos 0.5 ypos 1.0`: the bottom centre. */
export const ZOOM_ORIGIN: readonly [number, number] = [0.5, 1];

const CUT: UsableStep = { kind: "cut" };
const SIDES: readonly string[] = ["left", "right", "up", "down"];
const COLOR = /^#[0-9A-Fa-f]{6}$/;

const finite = (value: unknown): value is number =>
  typeof value === "number" && Number.isFinite(value);

/** Seconds in (0, MAX] as milliseconds, or null. */
function stepMs(value: unknown): number | null {
  if (!finite(value) || value <= 0 || value > MAX_TRANSITION_SECONDS) {
    return null;
  }
  return value * 1000;
}

/** A fade's time in [0, MAX] as milliseconds, or null. */
function fadeMs(value: unknown): number | null {
  if (!finite(value) || value < 0 || value > MAX_TRANSITION_SECONDS) {
    return null;
  }
  return value * 1000;
}

function readStep(step: unknown): UsableStep {
  if (typeof step !== "object" || step === null || Array.isArray(step)) {
    return CUT;
  }
  const s = step as Record<string, unknown>;
  switch (s.kind) {
    case "dissolve": {
      const ms = stepMs(s.seconds);
      return ms === null ? CUT : { kind: "dissolve", ms };
    }
    case "fade": {
      const outMs = fadeMs(s.out);
      const holdMs = fadeMs(s.hold);
      const inMs = fadeMs(s.in);
      if (outMs === null || holdMs === null || inMs === null) return CUT;
      if (outMs + inMs <= 0) return CUT;
      const color =
        typeof s.color === "string" &&
        COLOR.test(s.color) &&
        s.color.toLowerCase() !== "#000000"
          ? s.color.toLowerCase()
          : null;
      return { kind: "fade", outMs, holdMs, inMs, color };
    }
    case "wipe":
    case "slide":
    case "slideaway":
    case "push": {
      const ms = stepMs(s.seconds);
      if (ms === null || typeof s.direction !== "string") return CUT;
      if (!SIDES.includes(s.direction)) return CUT;
      return { kind: s.kind, side: s.direction as Side, ms };
    }
    case "iris": {
      const ms = stepMs(s.seconds);
      if (ms === null || (s.direction !== "in" && s.direction !== "out")) {
        return CUT;
      }
      return { kind: "iris", way: s.direction, ms };
    }
    case "zoom": {
      const ms = stepMs(s.seconds);
      const way = s.direction;
      if (ms === null || (way !== "in" && way !== "out" && way !== "inout")) {
        return CUT;
      }
      const o = s.origin;
      const origin =
        Array.isArray(o) &&
        o.length === 2 &&
        o.every((v) => finite(v) && v >= 0 && v <= 1)
          ? ([o[0], o[1]] as const)
          : ZOOM_ORIGIN;
      return { kind: "zoom", way, ms, origin };
    }
    case "imageDissolve": {
      const ms = stepMs(s.seconds);
      const ramp = s.ramp ?? DEFAULT_RAMP;
      const reverse = s.reverse ?? false;
      if (
        ms === null ||
        typeof s.mask !== "string" ||
        s.mask === "" ||
        !Number.isInteger(ramp) ||
        (ramp as number) < 1 ||
        (ramp as number) > MAX_RAMP ||
        typeof reverse !== "boolean"
      ) {
        return CUT;
      }
      return {
        kind: "mask",
        ms,
        mask: { file: s.mask },
        ramp: ramp as number,
        reverse,
      };
    }
    case "squares":
    case "blinds": {
      const ms = stepMs(s.seconds);
      const tile = s.tile ?? MASK_TILE;
      if (ms === null || !finite(tile) || tile < 2 || tile > MAX_TILE) {
        return CUT;
      }
      // Ren'Py's own: ImageDissolve(Tile("squarestile.png"), 1.0, 256)
      // and ImageDissolve(Tile("blindstile.png"), 1.0, 8).
      return {
        kind: "mask",
        ms,
        mask: { pattern: s.kind, tile },
        ramp: s.kind === "squares" ? 256 : 8,
        reverse: false,
      };
    }
    case "pixellate": {
      const ms = stepMs(s.seconds);
      const steps = s.steps;
      if (
        ms === null ||
        !Number.isInteger(steps) ||
        (steps as number) < 1 ||
        (steps as number) > MAX_PIXELLATE_STEPS
      ) {
        return CUT;
      }
      return { kind: "pixellate", ms, steps: steps as number };
    }
    default:
      return CUT; // a kind this player does not know
  }
}

/** How long `step` takes, in milliseconds. */
export function stepTotalMs(step: UsableStep): number {
  switch (step.kind) {
    case "cut":
      return 0;
    case "fade":
      return step.outMs + step.holdMs + step.inMs;
    default:
      return step.ms;
  }
}

/**
 * `transition`'s steps as the player plays them: one for a single
 * transition, each of an array's in turn (at most MAX_TRANSITION_STEPS).
 * A step the player does not know is a `cut`; an array with no step, or
 * anything else, is a single `cut`.
 */
export function usableSteps(transition: unknown): UsableStep[] {
  if (Array.isArray(transition)) {
    const steps = transition.slice(0, MAX_TRANSITION_STEPS).map(readStep);
    return steps.length === 0 ? [CUT] : steps;
  }
  return [readStep(transition)];
}

/**
 * The mask picture `transition`'s first step draws through (an
 * `imageDissolve`'s), as the manifest names it, or null: the visual layer
 * decodes it ahead, as it does the item's own pictures. Later steps draw
 * nothing of their own.
 */
export function transitionMask(transition: unknown): string | null {
  const [first] = usableSteps(transition);
  return first.kind === "mask" && "file" in first.mask ? first.mask.file : null;
}

// --- the plan the visual layer draws --------------------------------------

/**
 * Where a transition draws: the box the pictures fill (the stage element,
 * every picture's element is its size) and the stage inside it, the
 * manifest's `width` x `height` contain-fitted (render/fit.ts
 * `containFit`). Ren'Py's transitions work on its screen, so wipes, slides,
 * irises and zooms work on the stage, clipped to it.
 */
export interface TransitionBox {
  readonly width: number;
  readonly height: number;
  readonly stage: {
    readonly x: number;
    readonly y: number;
    readonly width: number;
    readonly height: number;
  };
}

/** A keyframe: CSS properties as the Web Animations API takes them. */
export type Frame = Readonly<Record<string, string | number>>;

/** One Web Animations call: keyframes and their timing. */
export interface StepAnimation {
  readonly keyframes: readonly Frame[];
  readonly options: {
    readonly delay: number;
    readonly duration: number;
    readonly fill: "none" | "forwards" | "both";
    readonly easing: "linear";
  };
}

/**
 * How a transition plays out. `incoming` animates the new picture (over
 * the old one, unless `outgoingOnTop`), `outgoing` the old one, each a
 * list of animations on that element; `veils` are solid colours laid over
 * both, for a fade through a colour and every fade after the first step,
 * each at opacity 0 outside its animation. `totalMs` is when the last
 * step ends and the outgoing picture can go.
 */
export interface TransitionPlan {
  readonly incoming: readonly StepAnimation[];
  readonly outgoing: readonly StepAnimation[];
  readonly veils: readonly {
    readonly color: string;
    readonly animation: StepAnimation;
  }[];
  readonly outgoingOnTop: boolean;
  /**
   * The first step drawn on canvases over both pictures (render/masks.ts
   * `startCanvasStep`): a mask or tile kind, or a pixellation; null for
   * every other kind. The picture going out is hidden meanwhile: the
   * canvases draw it.
   */
  readonly canvas: CanvasStep | null;
  readonly totalMs: number;
}

/** A length in CSS pixels, to a hundredth. */
const px = (n: number): string => `${Math.round(n * 100) / 100}px`;

const timing = (
  delay: number,
  duration: number,
  fill: StepAnimation["options"]["fill"],
): StepAnimation["options"] => ({ delay, duration, fill, easing: "linear" });

/** The stage's edges as `inset()` distances from the box's sides. */
function edges(box: TransitionBox): {
  t: number;
  r: number;
  b: number;
  l: number;
  w: number;
  h: number;
} {
  const { stage } = box;
  return {
    t: stage.y,
    r: box.width - stage.x - stage.width,
    b: box.height - stage.y - stage.height,
    l: stage.x,
    w: stage.width,
    h: stage.height,
  };
}

const inset = (t: number, r: number, b: number, l: number): string =>
  `inset(${px(t)} ${px(r)} ${px(b)} ${px(l)})`;

/** The clip that shows the stage and nothing past it. */
function frameClip(box: TransitionBox): string {
  const e = edges(box);
  return inset(e.t, e.r, e.b, e.l);
}

/**
 * The clip on a picture moved by (dx, dy) that keeps what shows inside the
 * stage: the clip lies in the picture's own coordinates, so it moves with
 * it, and is cut back by the move.
 */
function movedClip(box: TransitionBox, dx: number, dy: number): string {
  const e = edges(box);
  return inset(
    e.t + Math.max(0, -dy),
    e.r + Math.max(0, dx),
    e.b + Math.max(0, dy),
    e.l + Math.max(0, -dx),
  );
}

/** One stage width or height towards `side`. */
function offsetTo(box: TransitionBox, side: Side): [number, number] {
  const { width: w, height: h } = box.stage;
  switch (side) {
    case "left":
      return [-w, 0];
    case "right":
      return [w, 0];
    case "up":
      return [0, -h];
    case "down":
      return [0, h];
  }
}

const translate = (dx: number, dy: number): string =>
  `translate(${px(dx)}, ${px(dy)})`;

/** Moves a picture from (dx, dy) to its place, clipped to the stage. */
function moveIn(box: TransitionBox, dx: number, dy: number): Frame[] {
  return [
    { transform: translate(dx, dy), clipPath: movedClip(box, dx, dy) },
    { transform: translate(0, 0), clipPath: frameClip(box) },
  ];
}

/** Moves a picture from its place to (dx, dy), clipped to the stage. */
function moveOut(box: TransitionBox, dx: number, dy: number): Frame[] {
  return [
    { transform: translate(0, 0), clipPath: frameClip(box) },
    { transform: translate(dx, dy), clipPath: movedClip(box, dx, dy) },
  ];
}

/** A wipe's first clip: none of the stage, at the edge it starts from. */
function wipeStart(box: TransitionBox, side: Side): string {
  const e = edges(box);
  switch (side) {
    case "right": // uncovers from the left edge rightwards
      return inset(e.t, e.r + e.w, e.b, e.l);
    case "left":
      return inset(e.t, e.r, e.b, e.l + e.w);
    case "down":
      return inset(e.t, e.r, e.b + e.h, e.l);
    case "up":
      return inset(e.t + e.h, e.r, e.b, e.l);
  }
}

/** The iris's point: none of the stage, at its centre. */
function irisPoint(box: TransitionBox): string {
  const e = edges(box);
  return inset(e.t + e.h / 2, e.r + e.w / 2, e.b + e.h / 2, e.l + e.w / 2);
}

/** The keyframes of a fade's veil: to its colour, hold, back. */
function veilFrames(step: UsableStep & { kind: "fade" }): Frame[] {
  const total = step.outMs + step.holdMs + step.inMs;
  const up = step.outMs / total;
  const down = (step.outMs + step.holdMs) / total;
  return [
    { opacity: 0, offset: 0 },
    { opacity: 1, offset: up },
    { opacity: 1, offset: down },
    { opacity: 0, offset: 1 },
  ];
}

const BLACK = "#000000";
const HIDDEN: readonly Frame[] = [{ opacity: 0 }, { opacity: 0 }];

/**
 * The plan of `transition` drawn in `box`. The first step goes from the
 * picture before to the new one: a dissolve ramps the new one in over the
 * old, which stays whole; a fade to black ramps the old out over the black
 * stage, holds, and ramps the new in; a fade through a colour lays a veil
 * of it over the old, holds, and lifts it off the new; a wipe uncovers the
 * new from an edge; a slide moves the new in over the old, a slideaway
 * moves the old off the new, and a push moves both, each one stage width
 * or height, clipped to the stage; an iris opens the new from the centre
 * (`out`) or closes the old to it (`in`), as a rectangle, as Ren'Py's
 * `CropMove` does; a zoom grows the new from `origin` at a hundredth of its
 * size with the old gone at once (`in`), shrinks the old to it over the
 * new (`out`), or both, the new over the old (`inout`); a mask or tile
 * kind and a pixellation are drawn on canvases (`canvas`), the old
 * picture hidden under them. Each later step
 * goes from the new picture to itself: a fade dips to its colour and back
 * under a veil, and any other step takes its time and draws nothing (the
 * same picture on both sides), the picture before hidden from the end of
 * the first step on. Everything runs at an even pace, as Ren'Py's
 * built-ins do.
 */
export function transitionPlan(
  transition: Transition,
  box: TransitionBox,
): TransitionPlan {
  const steps = usableSteps(transition);
  const incoming: StepAnimation[] = [];
  const outgoing: StepAnimation[] = [];
  const veils: { color: string; animation: StepAnimation }[] = [];
  let outgoingOnTop = false;
  let canvas: CanvasStep | null = null;
  const first = steps[0];
  const firstMs = stepTotalMs(first);
  const e = edges(box);
  switch (first.kind) {
    case "cut":
      break;
    case "mask":
    case "pixellate":
      canvas = first;
      outgoing.push({
        keyframes: HIDDEN,
        options: timing(0, first.ms, "forwards"),
      });
      break;
    case "dissolve":
      incoming.push({
        keyframes: [{ opacity: 0 }, { opacity: 1 }],
        options: timing(0, first.ms, "both"),
      });
      break;
    case "fade":
      if (first.color === null) {
        incoming.push({
          keyframes: [{ opacity: 0 }, { opacity: 1 }],
          options: timing(first.outMs + first.holdMs, first.inMs, "both"),
        });
        outgoing.push({
          keyframes: [{ opacity: 1 }, { opacity: 0 }],
          options: timing(0, first.outMs, "forwards"),
        });
      } else {
        veils.push({
          color: first.color,
          animation: {
            keyframes: veilFrames(first),
            options: timing(0, firstMs, "none"),
          },
        });
        if (first.outMs + first.holdMs > 0) {
          incoming.push({
            keyframes: HIDDEN,
            options: timing(0, first.outMs + first.holdMs, "none"),
          });
        }
      }
      break;
    case "wipe":
      incoming.push({
        keyframes: [
          { clipPath: wipeStart(box, first.side) },
          { clipPath: frameClip(box) },
        ],
        options: timing(0, first.ms, "both"),
      });
      break;
    case "slide": {
      const [dx, dy] = offsetTo(box, first.side);
      incoming.push({
        keyframes: moveIn(box, -dx, -dy),
        options: timing(0, first.ms, "both"),
      });
      break;
    }
    case "slideaway": {
      const [dx, dy] = offsetTo(box, first.side);
      outgoing.push({
        keyframes: moveOut(box, dx, dy),
        options: timing(0, first.ms, "forwards"),
      });
      outgoingOnTop = true;
      break;
    }
    case "push": {
      const [dx, dy] = offsetTo(box, first.side);
      incoming.push({
        keyframes: moveIn(box, -dx, -dy),
        options: timing(0, first.ms, "both"),
      });
      outgoing.push({
        keyframes: moveOut(box, dx, dy),
        options: timing(0, first.ms, "forwards"),
      });
      break;
    }
    case "iris":
      if (first.way === "out") {
        incoming.push({
          keyframes: [
            { clipPath: irisPoint(box) },
            { clipPath: frameClip(box) },
          ],
          options: timing(0, first.ms, "both"),
        });
      } else {
        outgoing.push({
          keyframes: [
            { clipPath: frameClip(box) },
            { clipPath: irisPoint(box) },
          ],
          options: timing(0, first.ms, "forwards"),
        });
        outgoingOnTop = true;
      }
      break;
    case "zoom": {
      const transformOrigin = `${px(e.l + first.origin[0] * e.w)} ${px(
        e.t + first.origin[1] * e.h,
      )}`;
      const grow: Frame[] = [
        { transform: "scale(0.01)", transformOrigin },
        { transform: "scale(1)", transformOrigin },
      ];
      const shrink: Frame[] = [grow[1], grow[0]];
      if (first.way === "out") {
        outgoing.push({
          keyframes: shrink,
          options: timing(0, first.ms, "forwards"),
        });
        outgoingOnTop = true;
      } else {
        incoming.push({
          keyframes: grow,
          options: timing(0, first.ms, "both"),
        });
        outgoing.push(
          first.way === "in"
            ? { keyframes: HIDDEN, options: timing(0, first.ms, "forwards") }
            : { keyframes: shrink, options: timing(0, first.ms, "forwards") },
        );
      }
      break;
    }
  }
  let at = firstMs;
  for (const step of steps.slice(1)) {
    if (step.kind === "fade") {
      veils.push({
        color: step.color ?? BLACK,
        animation: {
          keyframes: veilFrames(step),
          options: timing(at, stepTotalMs(step), "none"),
        },
      });
    }
    at += stepTotalMs(step);
  }
  if (at > firstMs) {
    // The picture before is gone once the first step ends.
    outgoing.push({
      keyframes: HIDDEN,
      options: timing(firstMs, at - firstMs, "forwards"),
    });
  }
  return { incoming, outgoing, veils, outgoingOnTop, canvas, totalMs: at };
}
