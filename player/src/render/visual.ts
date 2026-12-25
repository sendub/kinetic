// The visual surface (docs/plan.md Phases 5-6). Draws `items[machine
// .visualIndex()]`: a media item draws its own visual, a `text` item draws the
// visual of the latest media-bearing item on the reader's path that carries
// on, which keeps playing underneath the chain (docs/content-format.md,
// "Text items"), with a text item's sprites over it when one applies
// (render/layers.ts `stackItem`: a picture of its own, by that item's id).
//
// Playback is derived from machine state alone:
//   playing = !skipping && (cursor >= frontier - 1 || the step that arrived
//   was a forward advance). Skip and a NAV arrival below the seen edge — the
//   wheel scrub, a bookmark, an `e` landing, a branch-map jump — show stills
//   (animation `frames[0]`, or its last frame on the lines after an
//   animation that holds it, `holdLastFrame`; video poster, or its
//   `lastFrame` on the lines after a video that holds it); an ADVANCE
//   (space or the auto timer) replays its media wherever the cursor sits,
//   so content read once plays again when the reader advances back over
//   it. The `skipPlaysVideos`
//   setting's `skipVideo` state flag overrides skip's still: the video (and
//   its chain) plays as an advance would (docs/plan.md Phase 18).
//   In a chain — the cursor item is `text`, or the next manifest item is
//   `text` and the cursor item carries on — the visual loops continuously and media end gates nothing,
//   except an animation or a video that holds its last frame: it plays its
//   loops or passes from its own item on beneath its lines and stops there.
//   A standalone animation cycles its frames, each for its `frameSeconds`
//   or evenly at `fps`, for `loopCount` loops and stops on the final frame.
//   A standalone video plays its passes
//   manually: the renderer reports every pass complete to the machine and
//   seeks back to the loop restart point (`loopStartSeconds`, defaulting to
//   the range start) until `loopCount` passes have been reported; a
//   `holdSeconds` video is background — free looping, nothing reported
//   (docs/plan.md Phase 9b). No video uses the element's own `loop`: it
//   never fires `ended`, and in WebKit it sticks at a Matroska or WebM
//   file's end (docs/plan.md Phase 50), so every loop is the renderer's.
//
//   A video may play a sub-range of its file (`startSeconds`/`endSeconds`,
//   docs/content-format.md "Video playback ranges"): the renderer seeks to
//   `startSeconds` when the item is freshly entered (a chain advance stays
//   on the SAME item and never re-seeks), and a pass completes when
//   playback reaches `endSeconds` — detected per presented frame with
//   `requestVideoFrameCallback` (exact per frame), falling back to
//   `timeupdate` where rVFC is absent (Firefox pre-133; ~4-250 ms coarse,
//   noted once). Reaching the file's end ends any pass (`endFile`): it
//   bounds a range that runs to the file's end (`endSeconds` absent or at
//   least `durationSeconds`), and one whose end lies past the last frame,
//   which no presented frame reaches. The file's end is whichever comes
//   first of the frame callback presenting the last frame (one frame
//   interval later), a `timeupdate` at the end while the element plays on,
//   and the native `ended`: WebKit sends `ended` only at a Matroska or WebM
//   file's first end, and at every later end only its periodic
//   `timeupdate`, holding on the last frame (docs/plan.md Phase 50). A
//   pass that completes while passes remain restarts at
//   `loopStartSeconds` (default `startSeconds`), so an intro plays once and
//   the loop-backs skip it; only a fresh item entry starts at
//   `startSeconds` again (docs/plan.md Phase 9d).
//
//   An active segment (`state.segment`, docs/plan.md Phase 49,
//   docs/content-format.md "Video segments") replaces the item's range on
//   the same item: the step seeks ONCE to the segment's `startSeconds` (the
//   one deliberate seek on an item already shown), plays to its
//   `endSeconds` and loops back to its `loopStartSeconds`, bounded as a
//   range is and counting no passes. The machine clears it on every
//   arrival, so leaving, re-entering, a reload or skip plays the item's own
//   range again; a menu's pause and resume keep it.
//
// One `<img>` serves images and animation frames. One `<video>` serves one
// source file: advancing within a chain changes only its plan and keeps the
// same element playing, never re-creating or reloading it, and so do ranges
// of the same file, loop passes, replays and seeks. A new file gets a fresh
// element and the old one is released (see `retireVideo` for why).
//
// Sizing is not this module's business: `.visual` (index.html) is a box the
// size of the viewport whose paint is `object-fit: contain`, so whatever the
// player gets fills it maximally with the aspect ratio kept, and the manifest's
// width/height are used for nothing at render time (docs/plan.md Phase 7b).

import { t } from "../i18n/catalogue.ts";
import {
  animationFrameSeconds,
  animationStillFrame,
  isTimed,
  type SkipStage,
  videoStillFrame,
} from "../machine/machine";
import type {
  AnimationItem,
  Arrival,
  Branch,
  Item,
  Layer,
  MachineState,
  Manifest,
  MotionTracks,
  Transition,
  TransitionKind,
  VideoItem,
  VideoSegment,
} from "../machine/types";
import { frameSoundTracks } from "./audiorules";
import { playsOn, readOn, sameMedia } from "./carryon";
import { rowPicture } from "./choice";
import { containFit } from "./fit";
import {
  childLayers,
  drawStack,
  isLayered,
  type LayeredPicture,
  layerBox,
  layeredFiles,
  layeredKey,
  layerFiles,
  layerFrames,
  layerParts,
  layerPlays,
  layerStill,
  overLayers,
  paintable,
  type StackPart,
  sameLayer,
  treeFiles,
  usableLayers,
} from "./layers";
import { type CanvasRun, type Painter, startCanvasStep } from "./masks";
import {
  itemMotion,
  layerClocks,
  layerLeaves,
  layerMotion,
  motionRestarts,
  motionSeconds,
  type Pose,
  pictureClockGoesOn,
  STILL_POSE,
  wholeSeconds,
} from "./motion";
import { createMotionRun, type MotionClock, type MotionRun } from "./motionrun";
import { BASE_PICTURES, type PictureResolver } from "./pictures";
import {
  type BlankPicture,
  isBlack,
  mayPass,
  skipFiles,
  skipStill,
  upcomingSkipFiles,
} from "./skipstill";
import {
  type StepAnimation,
  type TransitionBox,
  transitionFor,
  transitionMask,
  transitionPlan,
} from "./transition";

/**
 * What a frame's sounds are read from (`watchFrames`): an animation item,
 * or an animated layer's frames and `frameSounds` (docs/content-format.md,
 * "Layered pictures").
 */
export type FrameSounds = Pick<AnimationItem, "frames" | "frameSounds">;

/** How the current visual plays, per docs/content-format.md "Timing". */
export type PlaybackMode = "still" | "loop-once" | "loop-forever";

/**
 * Pure chain/still decision. The visual plays while skip mode is off, and
 * either the cursor is at the frontier (`cursor >= frontier - 1`) or the step
 * that made it current was a forward `advance`: a `nav` arrival below the
 * seen edge — the wheel scrub, a bookmark, an `e` landing, a branch-map
 * jump — shows stills, while reading forward over already-seen content
 * (a step, a join, a route entered by a pick) plays it
 * again (docs/content-format.md, "Timing"). It plays continuously —
 * `loop-forever`, media end ignored — while the cursor item is `text` or the
 * next manifest item is (unless the cursor item does not carry on,
 * `carries: false`): the chain's visual loops under the whole chain.
 * Otherwise a media visual runs its fixed cycle once (for a video, its
 * declared passes — see `videoPlanFor`). `skipVideo` (the machine state's
 * flag, the `skipPlaysVideos` setting — docs/plan.md Phase 18) means skip is
 * PLAYING the video: it plays as a forward advance would, so neither skip
 * nor a nav arrival below the edge holds it to its poster.
 */
export function playbackModeFor(
  cursorItem: Item | undefined,
  nextItem: Item | undefined,
  skipping: boolean,
  transition: TransitionKind,
  cursor: number,
  frontier: number,
  skipVideo = false,
): PlaybackMode {
  if (cursorItem === undefined) return "still";
  const held = skipping || (cursor < frontier - 1 && transition === "nav");
  if (held && !skipVideo) return "still";
  if (cursorItem.type === "text") return "loop-forever";
  // A picture that moves on when its loops or passes end (`moveOn:
  // "media"`) plays them out, a line after it or not: the machine waits
  // for them.
  if (cursorItem.moveOn === "media" && isTimed(cursorItem)) return "loop-once";
  // A picture that does not carry on (`carries: false`) starts no chain:
  // the line after it shows another picture.
  if (nextItem?.type === "text" && cursorItem.carries !== false) {
    return "loop-forever";
  }
  return "loop-once";
}

/**
 * The manifest path of the picture a plain `item` (one with no layers) goes
 * in with, playing in `mode`: an image's file, an animation's first frame or
 * its still, a video's poster or, where it holds its last frame, that.
 * `onText`: on a line after it. Null for a text item.
 */
export function entryPicture(
  item: Item,
  mode: PlaybackMode,
  onText: boolean,
): string | null {
  switch (item.type) {
    case "image":
      return item.file;
    case "animation":
      return mode === "still" || (onText && item.holdLastFrame === true)
        ? animationStillFrame(item, onText)
        : (item.frames[0] ?? null);
    case "video":
      return onText && holdsLastFrame(item)
        ? videoStillFrame(item, true)
        : item.poster;
    default:
      return null;
  }
}

/** How the reused `<video>` element must play out a `PlaybackMode`. */
export interface VideoPlan {
  /**
   * How many pass-completes to report to `machine.mediaEnded()` before
   * the element holds on its final frame; 0 means the element's ends gate
   * nothing (background, chain, or still).
   */
  reportEnds: number;
  /** Where the FIRST pass begins: the seek target on a fresh entry. */
  startSeconds: number;
  /**
   * Where every pass AFTER the first begins: the seek target at a
   * loop-back while passes remain, defaulting to `startSeconds`
   * (docs/plan.md Phase 9d) — an intro plays once and the loop skips it.
   */
  loopStartSeconds: number;
  /** Where a pass ends; null means the file's end (no `endSeconds`). */
  endSeconds: number | null;
  /**
   * Which signal bounds a pass (docs/content-format.md, "Video playback
   * ranges"): the file's end ("fileEnd", `endFile`) when the range runs to
   * the file's end; otherwise one presented frame per
   * `requestVideoFrameCallback` ("rvfc"), or `timeupdate` where rVFC is
   * unavailable (~4-250 ms coarse). Reaching the file's end ends a pass
   * whatever its boundary: a range ending past the last frame ends there.
   */
  boundary: "fileEnd" | "rvfc" | "timeupdate";
  /**
   * Present only on a video that holds its last frame (`holdLastFrame`)
   * and reports nothing (under a chain, or a `holdSeconds` background):
   * the passes it plays, `loopCount`, before it holds paused at the end
   * of the last instead of looping on (docs/content-format.md, "Text
   * items"). A counted video holds after its `reportEnds` passes anyway.
   */
  holdAfter?: number;
}

/**
 * Pure element-plan decision for a video (docs/content-format.md,
 * "Timing"). Standalone (`loop-once`): a `holdSeconds` video is background,
 * so it loops freely and reports nothing — the machine gates on the clock
 * alone and ignores its ends; any other video must have its pass-completes
 * counted, each pass reporting one `mediaEnded()` up to `loopCount`
 * (default 1). A chain (`loop-forever`) loops beneath the whole chain and
 * reports nothing; a still plays nothing.
 *
 * The renderer seeks back itself at each pass boundary, never the
 * element's own `loop` (docs/plan.md Phase 50) — to `startSeconds` on a
 * fresh entry and to `loopStartSeconds` (default `startSeconds`) on every
 * loop-back (docs/plan.md Phases 9c and 9d).
 * `hasRVFC` is the runtime capability of the `<video>` element, passed in
 * so this decision stays pure and testable.
 *
 * An active `segment` (docs/plan.md Phase 49, docs/content-format.md
 * "Video segments") replaces the item's range while the video plays: the
 * segment's start is the seek target, its end bounds each pass (the
 * file's end when it ends there) and every pass after the first restarts
 * at its `loopStartSeconds` (default its start), with nothing reported,
 * whatever the item's own passes. It may lie outside the item's range. A
 * still ignores it: the poster is the frame at the item's own start.
 */
export function videoPlanFor(
  item: VideoItem,
  mode: PlaybackMode,
  hasRVFC: boolean,
  segment?: VideoSegment,
): VideoPlan {
  const boundaryAt = (end: number | null): VideoPlan["boundary"] =>
    end === null || end >= item.durationSeconds
      ? "fileEnd"
      : hasRVFC
        ? "rvfc"
        : "timeupdate";
  if (segment !== undefined && mode !== "still") {
    return {
      reportEnds: 0,
      startSeconds: segment.startSeconds,
      loopStartSeconds: segment.loopStartSeconds ?? segment.startSeconds,
      endSeconds: segment.endSeconds,
      boundary: boundaryAt(segment.endSeconds),
    };
  }
  const startSeconds = item.startSeconds ?? 0;
  const loopStartSeconds = item.loopStartSeconds ?? startSeconds;
  const endSeconds = item.endSeconds ?? null;
  const boundary = boundaryAt(endSeconds);
  // A chain or a background video loops, reporting nothing; a still plays
  // nothing; any other video counts its passes.
  const counted = mode === "loop-once" && item.holdSeconds === undefined;
  const plan: VideoPlan = {
    reportEnds: counted ? (item.loopCount ?? 1) : 0,
    startSeconds,
    loopStartSeconds,
    endSeconds,
    boundary,
  };
  // One that holds its last frame plays its passes and stops there, chain
  // or background; with segments (which the validator refuses with it) it
  // loops as any other.
  if (mode !== "still" && !counted && holdsLastFrame(item)) {
    plan.holdAfter = item.loopCount ?? 1;
  }
  return plan;
}

/**
 * The video holds its last frame (`holdLastFrame`, docs/content-format.md
 * "Text items"): an item with `segments`, which the validator refuses
 * with it, plays as one that loops.
 */
function holdsLastFrame(item: VideoItem): boolean {
  return item.holdLastFrame === true && item.segments === undefined;
}

/**
 * Pure frame-sequence math: which frame index to show `elapsedMs` after the
 * cycle started, cycling at `fps`. With `loopCount === Infinity` (chain
 * mode) it cycles forever; otherwise, once `loopCount` cycles have elapsed
 * it stops on the final frame (`frameCount - 1`).
 */
export function animationFrameAt(
  frameCount: number,
  fps: number,
  loopCount: number,
  elapsedMs: number,
): number {
  const frames = Array.from({ length: Math.max(0, frameCount) }, () => "");
  return animationStepAt({ frames, fps }, loopCount, elapsedMs).frame;
}

/** Where an animation run stands: its frame and when that frame ends. */
export interface AnimationStep {
  frame: number;
  /** The loop it is in, from 0 (the last once it has stopped). */
  loop: number;
  /** Elapsed ms at which this frame began showing. */
  startMs: number;
  /** Elapsed ms at which the next frame shows; null once it has stopped. */
  nextMs: number | null;
}

/**
 * Pure frame-sequence math (docs/content-format.md, "Timing"): the frame
 * index `elapsedMs` after the run started, the loop it is in, when it
 * began and when it changes next. Each frame shows for its
 * `frameSeconds` when they fit the frames (`animationFrameSeconds`), else
 * `1000 / fps` ms. With `loopCount === Infinity` (a chain's looping
 * visual) it cycles forever; otherwise, once `loopCount` loops have
 * elapsed, it stops on the final frame.
 */
export function animationStepAt(
  item: Pick<AnimationItem, "frames" | "fps" | "frameSeconds">,
  loopCount: number,
  elapsedMs: number,
): AnimationStep {
  const count = item.frames.length;
  const seconds = animationFrameSeconds(item);
  const none = { frame: 0, loop: 0, startMs: 0, nextMs: null };
  if (count <= 0 || elapsedMs < 0 || (seconds === null && !(item.fps > 0))) {
    return none;
  }
  if (seconds === null) {
    // Even timing: the original step math, exact at every boundary.
    const frameMs = 1000 / item.fps;
    const step = Math.floor(elapsedMs / frameMs);
    const total = loopCount === Infinity ? Infinity : count * loopCount;
    if (step >= total) {
      return {
        frame: count - 1,
        loop: Math.max(0, loopCount - 1),
        startMs: (total - 1) * frameMs,
        nextMs: null,
      };
    }
    return {
      frame: step % count,
      loop: Math.floor(step / count),
      startMs: step * frameMs,
      nextMs: (step + 1) * frameMs,
    };
  }
  const ends: number[] = [];
  let sum = 0;
  for (const s of seconds) {
    sum += s * 1000;
    ends.push(sum);
  }
  const loop = Math.floor(elapsedMs / sum);
  if (loop >= loopCount) {
    const last = Math.max(0, loopCount - 1);
    return {
      frame: count - 1,
      loop: last,
      startMs: last * sum + (count > 1 ? ends[count - 2] : 0),
      nextMs: null,
    };
  }
  const into = elapsedMs - loop * sum;
  let frame = 0;
  while (frame < count - 1 && into >= ends[frame]) frame += 1;
  return {
    frame,
    loop,
    startMs: loop * sum + (frame > 0 ? ends[frame - 1] : 0),
    nextMs: loop * sum + ends[frame],
  };
}

/**
 * How long after it began a frame a late tick passed over may still sound
 * (`passedSoundFrame`), in ms: a timer late by this much is a busy page,
 * not a page that was away.
 */
export const PASSED_FRAME_SOUND_MS = 1000;

/**
 * The frame whose sounds play for the frames a late tick passed over
 * (docs/plan.md Phase 65 item 9). A timer delayed past a whole frame (a
 * busy page) moves a run on by more than one step, so the steps between
 * never show. When the frame shown now has no sounds, the latest step
 * passed over whose frame has some, begun within `PASSED_FRAME_SOUND_MS`
 * and within the last loop, sounds late, as Ren'Py runs every `function`
 * it passes and a sound channel keeps the last one played; else null.
 * `shown` and `index` count steps (loop × frames + frame): the step shown
 * last (-1 for none) and the one shown now.
 */
export function passedSoundFrame(
  item: Pick<AnimationItem, "frames" | "fps" | "frameSeconds" | "frameSounds">,
  shown: number,
  index: number,
  elapsedMs: number,
): number | null {
  const count = item.frames.length;
  if (count <= 0 || frameSoundTracks(item, index % count).length > 0) {
    return null;
  }
  const seconds = animationFrameSeconds(item);
  const loopMs =
    seconds === null
      ? (count * 1000) / item.fps
      : seconds.reduce((sum, s) => sum + s * 1000, 0);
  const startMs = (step: number): number => {
    const frame = step % count;
    const into =
      seconds === null
        ? (frame * 1000) / item.fps
        : seconds.slice(0, frame).reduce((sum, s) => sum + s * 1000, 0);
    return Math.floor(step / count) * loopMs + into;
  };
  for (let step = index - 1; step > Math.max(shown, index - count); step -= 1) {
    if (!(elapsedMs - startMs(step) <= PASSED_FRAME_SOUND_MS)) return null;
    if (frameSoundTracks(item, step % count).length > 0) return step % count;
  }
  return null;
}

/**
 * An animation's `frameDissolveSeconds` when they fit its frames
 * (docs/content-format.md, "Items"): one finite number per frame, at least
 * 0 and at most that frame's own time (its `frameSeconds` entry when they
 * fit, else `1 / fps`); else null, every frame a cut, as a folder the
 * validator refuses plays.
 */
export function animationFrameDissolves(
  item: Pick<
    AnimationItem,
    "frames" | "fps" | "frameSeconds" | "frameDissolveSeconds"
  >,
): readonly number[] | null {
  const dissolves = item.frameDissolveSeconds;
  if (!Array.isArray(dissolves) || dissolves.length !== item.frames.length) {
    return null;
  }
  const seconds = animationFrameSeconds(item);
  const even = item.fps > 0 ? 1 / item.fps : 0;
  return dissolves.every(
    (d, i) =>
      typeof d === "number" &&
      Number.isFinite(d) &&
      d >= 0 &&
      d <= (seconds === null ? even : seconds[i]),
  )
    ? dissolves
    : null;
}

/**
 * How long, in ms, frame `frame` dissolves in from the frame before it
 * when it shows (docs/content-format.md, "Items"): its
 * `frameDissolveSeconds` entry, from the start of its time. `first`: the
 * run's first showing, frame 0 as the animation comes on screen, which
 * cuts (the item's own `transition` brings it in); frame 0 at a loop
 * restart dissolves from the last frame.
 */
export function frameDissolveMs(
  item: Pick<
    AnimationItem,
    "frames" | "fps" | "frameSeconds" | "frameDissolveSeconds"
  >,
  frame: number,
  first: boolean,
): number {
  if (first) return 0;
  const dissolves = animationFrameDissolves(item);
  return dissolves === null ? 0 : (dissolves[frame] ?? 0) * 1000;
}

/**
 * The files to warm so the next `ahead` MEDIA items paint instantly
 * (docs/plan.md Phase 12, docs/perf.md). Array order only: v1 follows the
 * manifest order ahead of `cursor` and does not walk route spans — an
 * upcoming decision's routes are not trivially derivable without the
 * reader's answer, and a wrong guess costs one wasted warm, never a miss
 * (the real render path still loads whatever it shows). A `text` item
 * contributes nothing: it keeps an earlier item's visual, which is either
 * already on screen or already among the media picked below. An animation
 * contributes all its frames (the entry cycles through them), a video
 * contributes ONLY its poster — the first paint of a video item is the
 * poster through the same img decode path (docs/verify-player.md step 9);
 * the file itself is the element's `preload=auto` business, never a gate.
 * Each picture is the one the shown language draws (`picture`,
 * render/pictures.ts). A layered item contributes every layer after its
 * own pictures (render/layers.ts), still counting as one media item: it
 * is drawn only once all of them have decoded. A text item with `layers`
 * (sprites over the reader's picture) contributes them, as one media item.
 */
export function upcomingVisualFiles(
  items: readonly Item[],
  cursor: number,
  ahead: number,
  picture: PictureResolver = BASE_PICTURES,
): string[] {
  const files: string[] = [];
  let media = 0;
  for (let i = cursor + 1; i < items.length && media < ahead; i += 1) {
    const item = items[i];
    switch (item.type) {
      case "image": {
        media += 1;
        const stack = layeredFiles(item, picture);
        if (stack.length > 0) files.push(...stack);
        else files.push(picture(item.file));
        break;
      }
      case "animation":
        media += 1;
        files.push(...item.frames.map(picture), ...layerFiles(item, picture));
        break;
      case "video":
        media += 1;
        files.push(picture(item.poster));
        // The still its lines show once it holds its last frame.
        if (item.holdLastFrame === true && item.lastFrame !== undefined) {
          files.push(picture(item.lastFrame));
        }
        files.push(...layerFiles(item, picture));
        break;
      case "text": {
        // Its sprites over the picture on screen (docs/content-format.md,
        // "Sprites over the reader's picture"); a plain line shows no new
        // visual of its own.
        const over = overLayers(item);
        if (over !== null) {
          media += 1;
          files.push(...treeFiles(over, picture));
        }
        break;
      }
    }
  }
  return files;
}

/**
 * How many timed items (`moveOn`, docs/content-format.md "Timing") follow
 * item `cursor` in array order, at most TIMED_RUN_CAP: the preload looks
 * that much further ahead, so a run of short frames, and the stop after
 * it, are decoded before the run starts.
 */
export function timedRunAfter(items: readonly Item[], cursor: number): number {
  let run = 0;
  for (let i = cursor + 1; i < items.length && run < TIMED_RUN_CAP; i += 1) {
    if (!isTimed(items[i])) break;
    run += 1;
  }
  return run;
}

/** The most timed items `timedRunAfter` counts. */
export const TIMED_RUN_CAP = 64;

/**
 * The mask pictures the transitions of the next `ahead` items draw
 * through (`imageDissolve`, render/masks.ts), as the manifest names them
 * (a mask is no picture a language replaces), each once: the visual layer
 * decodes them as soon as the item before is reached, so a transition
 * read on to at once still has its mask.
 */
export function upcomingMasks(
  items: readonly Item[],
  cursor: number,
  ahead: number,
): string[] {
  const masks: string[] = [];
  const end = Math.min(items.length, cursor + 1 + ahead);
  for (let i = Math.max(0, cursor + 1); i < end; i += 1) {
    const mask = transitionMask(
      (items[i] as { transition?: unknown }).transition,
    );
    if (mask !== null && !masks.includes(mask)) masks.push(mask);
  }
  return masks;
}

/**
 * A decision whose routes draw pictures on its choice rows (docs/plan.md
 * Phase 61 item 7), by item index: its `after` item, its route spans, and
 * the pictures as the manifest names them (each once, usable ones only,
 * render/choice.ts `rowPicture`).
 */
export interface RoutePictureStop {
  readonly after: number;
  readonly spans: readonly (readonly [number, number])[];
  readonly pictures: readonly string[];
}

/**
 * The decisions of `branches` with route pictures, resolved to item indices
 * once (a decision naming an item the manifest lacks is left out: it never
 * fires).
 */
export function routePictureStops(
  items: readonly Item[],
  branches: readonly Branch[] | undefined,
): RoutePictureStop[] {
  const stops: RoutePictureStop[] = [];
  if (branches === undefined || branches.length === 0) return stops;
  const pictured = branches.filter((branch) =>
    branch.routes.some((route) => rowPicture(route.picture) !== null),
  );
  if (pictured.length === 0) return stops;
  const index = new Map(items.map((item, i) => [item.id, i]));
  for (const branch of pictured) {
    const after = index.get(branch.after);
    if (after === undefined) continue;
    const spans: (readonly [number, number])[] = [];
    for (const route of branch.routes) {
      const start = index.get(route.start);
      const end = index.get(route.end);
      if (start !== undefined && end !== undefined) spans.push([start, end]);
    }
    const pictures = [
      ...new Set(
        branch.routes
          .map((route) => rowPicture(route.picture))
          .filter((path): path is string => path !== null),
      ),
    ];
    stops.push({ after, spans, pictures });
  }
  return stops;
}

/**
 * The route pictures to warm at `cursor` (docs/plan.md Phase 61 item 7), so
 * a choice screen's rows paint with it: those of each decision whose choice
 * may open within the next `ahead` items, where its `after` item lies
 * (`cursor` itself included: the next press fires it) or where a route of
 * it that holds the cursor ends (its end re-offers the choice). Each in the
 * shown language (`picture`), each once.
 */
export function upcomingRoutePictures(
  stops: readonly RoutePictureStop[],
  cursor: number,
  ahead: number,
  picture: PictureResolver = BASE_PICTURES,
): string[] {
  const files = new Set<string>();
  const near = (index: number) => index >= cursor && index <= cursor + ahead;
  for (const stop of stops) {
    const opens =
      near(stop.after) ||
      stop.spans.some(([start, end]) => start <= cursor && near(end));
    if (opens) for (const path of stop.pictures) files.add(picture(path));
  }
  return [...files];
}

/** The stage's video as `VisualLayer.watchVideo` reports it. */
export interface StageVideo {
  /** The `<video>` element: a fresh one per file (`retireVideo`). */
  readonly element: HTMLVideoElement;
  /**
   * The stage plays it (false: it holds its poster, under skip or a walk
   * back over seen content). A menu's hold (`setPaused`) leaves this true:
   * the element itself pauses.
   */
  readonly plays: boolean;
  /**
   * The pass under way, read when asked (passes are counted as they end):
   * where it ends, and where the video plays from next if it wraps there
   * (the loop restart point); `restart` is null when the video holds at
   * the end. Null while it plays nothing.
   */
  pass(): { end: number; restart: number | null } | null;
  /**
   * Ends the pass under way now, as reaching its end would, and plays on
   * from its restart point: a counted pass is reported. Its sound
   * (render/audio.ts, docs/plan.md Phase 47 item 19) asks for it a seek's
   * landing before the sound wraps, so the video's restart lands with the
   * sound's. Nothing on a pass that holds at its end, or while it plays
   * nothing.
   */
  restart(): void;
}

export interface VisualLayer {
  /**
   * Draw the item under `machine.visualIndex()` (with the sprites of the
   * text item under `machine.layersIndex()`, render/layers.ts
   * `stackItem`) with the playback mode that
   * `state` implies. `skipping` holds media to stills, and so does a nav
   * arrival with the cursor below the frontier; an advance arriving there
   * replays the media (docs/content-format.md, "Timing"). `arrival`, the
   * machine's (`Machine.arrival`), lets a `read` arrival at an item with a
   * `transition` bring its picture in through it (render/transition.ts);
   * without one every change cuts.
   */
  update(item: Item | undefined, state: MachineState, arrival?: Arrival): void;
  /**
   * Warm the decode path for the next media items (see
   * `upcomingVisualFiles`): fetch + decode behind a hidden `Image` per
   * file, kept in an LRU so the browser's decoded bitmap stays alive until
   * the item is entered. Idempotent and cheap; call it on idle moments.
   */
  preloadUpcoming(cursor: number): void;
  /**
   * The same for a skip burst (render/skipstill.ts `upcomingSkipFiles`):
   * only the one picture it will show of each of the next few items.
   */
  preloadSkip(cursor: number): void;
  /** What a skip burst asks of the stage (`Machine.setSkipStage`). */
  readonly skipStage: SkipStage;
  /**
   * The `<img>` or `<video>` currently painted, or the layered picture's
   * stack (render/layers.ts), for thumbnail capture (render/capture.ts).
   * Null while a notice is on screen — nothing is drawable then, and the
   * caller falls back or skips — and while the picture `update` last asked
   * for decodes, when the one on screen is the item before's.
   */
  currentVisual(): HTMLImageElement | HTMLVideoElement | LayeredPicture | null;
  /**
   * Hold (true) or release (false) a playing video in place — the Esc
   * screen and the branch map pause the timeline (docs/plan.md Phase 18). While held a video
   * never starts; release resumes it from where it stopped, if its mode
   * still plays. A hold ends a transition under way. Idempotent.
   */
  setPaused(paused: boolean): void;
  /**
   * The video's sound follows the stage's video (docs/plan.md Phase 47,
   * item 6): `listener` hears the video now, then on every entry and mode
   * change of a video, and null once no video shows. One listener; a new
   * one replaces it.
   */
  watchVideo(listener: (video: StageVideo | null) => void): void;
  /**
   * Asked each time a video is about to start from paused (an entry, a
   * menu's resume; never a wrap), after `watchVideo` heard it: how long
   * (ms) the start waits. The video's sound (render/audio.ts) starts at
   * once and is heard only after the audio output's latency (docs/plan.md
   * Phase 47, item 19), so the two begin together. Null: no wait.
   */
  setStartDelay(delay: ((element: HTMLVideoElement) => number) | null): void;
  /**
   * The stage video's current time while the stage plays `item`'s video
   * (a video a menu holds paused counts), for the machine's segment step
   * (`Machine.setVideoClock`, docs/plan.md Phase 49); null while it holds
   * its poster as a still, shows another item, or shows no video.
   */
  videoTime(item: Item | undefined): number | null;
  /**
   * Frame sounds follow the frames shown (docs/content-format.md, "Items",
   * `frameSounds`): `listener` hears each frame of an animation as it
   * shows while the animation plays, its first frame as the run starts and
   * every frame of every loop after, under the lines of its chain too;
   * never a still (skip, rewind, a held last frame reached with no run),
   * never a frame shown while a menu holds the stage (`setPaused`), and
   * nothing once fixed loops have stopped. A frame a late timer passed
   * over is heard just before the frame shown, when `passedSoundFrame`
   * names it. One listener; a new one replaces it.
   */
  watchFrames(listener: (item: FrameSounds, frame: number) => void): void;
  /**
   * The pictures of a language switched to (render/pictures.ts): every
   * picture drawn from now on resolves through `pictures`, and the one on
   * screen that `update` would not redraw changes at once (a running
   * animation's frame, a video's poster); the caller then calls `update`
   * for the rest (an image, a still).
   */
  setPictures(pictures: PictureResolver): void;
  /**
   * Whether the picture `update` last drew is a layered stack still
   * decoding off the page, the picture before it on screen meanwhile
   * (render/layers.ts). The shell holds the item's line and `data-item`
   * back while it is, and puts them in when `onStackDrawn` says the stack
   * went in, so no frame pairs one item's screen with another's id. So too
   * for a plain picture not decoded yet, and a blank one a skip passes.
   */
  stackPending(): boolean;
  /** Stop all playback and drop the video element. Idempotent. */
  destroy(): void;
}

export interface VisualLayerOptions {
  /**
   * One reported pass of a standalone video: wired to `machine.mediaEnded()`,
   * which counts to `loopCount` (or ignores ends for background videos).
   */
  onVideoEnded(): void;
  /**
   * The pictures drawn, by manifest path (render/pictures.ts): the shown
   * language's replacements; absent, the manifest's own.
   */
  pictures?: PictureResolver;
  /**
   * A picture that was decoding (`stackPending`) has just gone in,
   * in this task: the shell draws the rest of the screen now, before the
   * frame paints. Never called for a picture drawn within `update`.
   */
  onStackDrawn?: () => void;
  /**
   * During a skip: the picture that went in at `at` (`Date.now()`) has been
   * painted, or the item under the cursor proved blank
   * (`Machine.skipPainted`).
   */
  onSkipPainted?: (at: number) => void;
}

/**
 * How long a layered stack waits for its pictures to decode before it goes
 * in as it stands (docs/content-format.md, "Layered pictures"): a picture
 * whose file stalls then draws when it arrives, as a plain picture's does,
 * and the item's line, held back with the stack, shows meanwhile.
 */
export const STACK_WAIT_MS = 2000;

/**
 * How long the screen waits outside a skip for a plain picture to decode
 * before one goes in as it stands (docs/content-format.md, "Timing"). 4K
 * pictures took up to 0.8 s on a Mac at background priority, 0.2 s at
 * ordinary priority.
 */
export const PICTURE_WAIT_MS = 1000;

interface AnimationRun {
  id: string;
  mode: PlaybackMode;
  item: AnimationItem;
  /** Loops it plays: Infinity for a chain's looping visual. */
  loops: number;
  startedAt: number;
  /** The step last come to, `loop * frames + frame`; -1 before the first. */
  shown: number;
  /** The frame on screen: an earlier one while that step's decodes. */
  drawn: number;
}

/** A picture held decoded (`warmFile`). */
interface WarmPicture {
  img: HTMLImageElement;
  /** Its decode is over, done or failed: drawn now, it paints at once. */
  whole: boolean;
  /** Whole, and looked at where a skip asks whether it is black (`lookAt`). */
  ready: boolean;
  /** Waited for as long as a picture may be: it draws as it stands. */
  late: boolean;
  /** Resolves when `ready` turns true; null where nothing is waited for. */
  decoded: Promise<void> | null;
}

const now = (): number => globalThis.performance.now();

/**
 * The notice text when no item can produce a visual: an empty manifest
 * (a folder whose visuals all failed to resolve — docs/extracting.md
 * BUG 1 — ships zero items) reads differently from a folder that has
 * items but nothing drawable at the cursor. Pure so the empty-state
 * wording is unit-tested without a DOM.
 */
export function emptyStateNoticeText(itemCount: number): string {
  return itemCount === 0 ? t("visual.empty") : t("visual.nothing");
}

export function createVisualLayer(
  stage: HTMLElement,
  manifest: Manifest,
  options: VisualLayerOptions,
): VisualLayer {
  const doc = stage.ownerDocument;
  let image: HTMLImageElement | null = null;
  let notice: HTMLElement | null = null;
  // Last drawn values, so re-showing an item leaves the painted surface alone
  // instead of blanking it for a frame.
  let drawnFile: string | null = null;
  let drawnNotice: string | null = null;
  // The manifest path to the picture drawn (`setPictures`).
  let picture = options.pictures ?? BASE_PICTURES;

  // The current <video> (one per source file, see `retireVideo`).
  // `drawnVideoSrc` is the file it loads and `drawnVideoItem` the item it
  // was entered with — two items can share one file at different ranges,
  // and a fresh item entry (whatever the file) re-seeks to that item's
  // range start. `videoMode` its current playback mode; `videoSegment` the
  // active segment it plays (an index into the item's `segments`, null for
  // the item's own range); `videoPlan` how that mode plays out on the
  // element (see `videoPlanFor`);
  // `videoEndedCount` the pass-completes already reported for the current
  // playback; `videoGeneration` bumps whenever the source changes so a late
  // autoplay rejection cannot report an end for a video that is no longer
  // on screen.
  let video: HTMLVideoElement | null = null;
  let drawnVideoSrc: string | null = null;
  let drawnVideoItem: string | null = null;
  // The poster that item names (a manifest path), repainted on a switch.
  let drawnVideoPoster: string | null = null;
  let videoMode: PlaybackMode | null = null;
  let videoSegment: number | null = null;
  let videoPlan: VideoPlan | null = null;
  let videoEndedCount = 0;
  // Passes played by a plan that holds after them (`VideoPlan.holdAfter`).
  let videoPasses = 0;
  let videoGeneration = 0;
  let rangeFallbackNoted = false;
  // `setPaused(true)`: the menus' timeline pause (docs/plan.md Phase 18).
  let held = false;
  // `watchVideo`: what the listener last heard.
  let stageVideo: StageVideo | null = null;
  let videoListener: ((video: StageVideo | null) => void) | null = null;
  // `setStartDelay`, and the start it put off: `startToken` changes with
  // every start asked for since, so a later one wins.
  let startDelay: ((element: HTMLVideoElement) => number) | null = null;
  let startToken = 0;

  function tellVideo(next: StageVideo | null): void {
    if (next === null && stageVideo === null) return;
    stageVideo = next;
    videoListener?.(next);
  }

  let animation: AnimationRun | null = null;
  let animationTimer: ReturnType<typeof setTimeout> | null = null;
  // `watchFrames`: told each frame an animation run shows.
  let frameListener: ((item: FrameSounds, frame: number) => void) | null = null;
  // A frame dissolve under way (`startFrameDissolve`).
  let frameFade: {
    element: HTMLImageElement;
    animation: Animation;
    timer: ReturnType<typeof setTimeout>;
    /** The frame's motion, on the copy too (docs/content-format.md, "Motion"). */
    run: MotionRun | null;
  } | null = null;

  // --- playing on (docs/content-format.md, "Playing on") -----------------
  //
  // An item with `continues: true` reached by reading on from an item
  // showing the same media (render/carryon.ts `playsOn`) plays on from
  // where that media is. A video plays on in its own element: the playing
  // `<video>` is lifted out of the picture it plays in (`liftVideo`; the
  // stage, or a stack's background) and put in the new one's place
  // (`showVideo`, `commitLayered`) in the same task, which neither engine
  // pauses, so its time, its sound and its decoded frames carry over;
  // under a transition a still of its frame (`frameStill`) stands in the
  // picture going out. An animation plays on with its run's clock
  // (`carriedRun`), the frame on screen staying. Each is checked again as
  // the new picture goes in (a stack goes in once decoded): media that no
  // longer plays (a still, a counted video held at its end, fixed loops
  // stopped, a view of its `segments`) starts as before.
  //
  // The video lifted out, between `liftVideo` and its new place: `video`
  // is null meanwhile, so what drops the old picture leaves it alone.
  let carried: HTMLVideoElement | null = null;
  // A still of the lifted video's frame standing in the stage (not in a
  // stack) for a transition's outgoing picture (`takeOutgoing`).
  let liftedStill: HTMLCanvasElement | null = null;
  // The animation run the next `showAnimation` plays on from.
  let carriedRun: AnimationRun | null = null;

  /**
   * The stage's video, while it plays the media of `from` (an item id) on:
   * playing (not a still), in the item's own range (no view of its
   * `segments`), not held at the end of its last pass. Null otherwise.
   */
  function videoPlayingFrom(from: string): HTMLVideoElement | null {
    if (
      video === null ||
      drawnVideoItem !== from ||
      videoPlan === null ||
      videoMode === null ||
      videoMode === "still" ||
      videoSegment !== null ||
      passesDone(videoPlan)
    ) {
      return null;
    }
    return video;
  }

  /** The animation run of `from` (an item id), while it plays: not stopped. */
  function runPlayingFrom(from: string): AnimationRun | null {
    const anim = animation;
    if (anim === null || anim.id !== from) return null;
    const step = animationStepAt(anim.item, anim.loops, now() - anim.startedAt);
    return step.nextMs === null ? null : anim;
  }

  /**
   * A canvas holding the frame `from` shows, for a transition's picture
   * going out while the video plays on in the new one; null when it has no
   * frame to copy or the engine draws none.
   */
  function frameStill(from: HTMLVideoElement): HTMLCanvasElement | null {
    const width = from.videoWidth;
    const height = from.videoHeight;
    if (!(width > 0 && height > 0) || from.readyState < 2) return null;
    const canvas = doc.createElement("canvas");
    const ctx =
      typeof canvas.getContext === "function" ? canvas.getContext("2d") : null;
    if (ctx === null) return null;
    canvas.width = width;
    canvas.height = height;
    try {
      ctx.drawImage(from, 0, 0, width, height);
    } catch {
      return null;
    }
    canvas.className = from.className;
    return canvas;
  }

  /**
   * Lifts `kept`, the stage's playing video, out of the picture it plays
   * in, leaving a still of its frame in its place when `withStill` asks
   * (a transition takes that picture out). It goes on playing, held in
   * `carried` until its new place takes it in this same task. False when
   * a still was asked and none could be made: the change then cuts.
   */
  function liftVideo(kept: HTMLVideoElement, withStill: boolean): boolean {
    const still = withStill ? frameStill(kept) : null;
    if (still !== null) kept.replaceWith(still);
    else kept.remove();
    if (layered !== null && layered.background === kept) {
      if (still !== null) layered.background = still;
    } else if (still !== null) {
      liftedStill = still;
    }
    video = null;
    carried = kept;
    return still !== null || !withStill;
  }

  /**
   * The lifted video, if no new place took it (the new item turned out
   * not to play): released as `retireVideo` does, its playback forgotten.
   */
  function dropCarried(): void {
    const kept = carried;
    if (kept === null) return;
    carried = null;
    if (video === null) {
      video = kept;
      hideVideo();
      retireVideo();
      return;
    }
    kept.pause();
    kept.removeEventListener("ended", onVideoEnded);
    kept.removeEventListener("timeupdate", onTimeUpdate);
    kept.removeAttribute("src");
    kept.load();
    kept.remove();
  }

  /**
   * Readies a plain picture's playing on from `from`, before what it
   * replaces is taken down: the video lifted out (`liftVideo`), or the
   * animation's run kept (`carriedRun`). False when `withStill` asked for
   * a still of the video's frame and none could be made.
   */
  function liftFor(item: Item, from: string, withStill: boolean): boolean {
    if (item.type === "animation") {
      carriedRun = runPlayingFrom(from);
      return true;
    }
    const kept = videoPlayingFrom(from);
    return kept === null || liftVideo(kept, withStill);
  }

  /** After a draw: whatever was readied to play on and not taken goes. */
  function settleCarry(): void {
    dropCarried();
    liftedStill?.remove();
    liftedStill = null;
    carriedRun = null;
  }

  // --- decode preload (docs/plan.md Phase 12, docs/perf.md) ---------------
  //
  // MEASURED (docs/perf.md, headless Chrome 156, file://): a cold
  // navigation — keypress to the first rAF frame whose image is decoded —
  // ran 2-4 frames WITHOUT preload (demo p50 27.9 / p95 36.7; extract-demo
  // p50 13.9 / p95 32.2) because the fetch + decode land on the navigation
  // itself, while a file this run already painted navigates in ~0-1
  // frames. The capability probe says `img.decode()` and
  // `createImageBitmap(img)` both work on file:// images in this Chrome,
  // but the presenter is an `<img>` element: an ImageBitmap only pays off
  // by replacing it with a canvas draw (a full presenter refactor the
  // budget does not need). A hidden `Image` per file goes through the SAME
  // resource + decode path the `<img>` will use on entry, so holding it
  // alive is the smallest variant that removes the cold cost — CHOSEN.
  // WITH this preload both folders navigate inside one frame (demo p95
  // 16-16.8 ms, extract p95 10.2-18.6 ms across runs): under the 41 ms
  // budget, and the canvas/ImageBitmap refactor stays unmade.
  //
  // `PRELOAD_AHEAD` media items (docs/stack.md "cursor +/- a few items";
  // v1 looks forward in array order only — see `upcomingVisualFiles`),
  // capped at `PRELOAD_CAP` live files; eviction drops the reference and
  // the browser reclaims (an ImageBitmap map would `close()` here instead).
  const PRELOAD_AHEAD = 3;
  const PRELOAD_CAP = 8;
  // A layered picture is several files (render/layers.ts): the cap grows
  // to hold the files ahead and those on screen, every frame of a flip-book
  // included, so warming the next items never evicts what they or the stage
  // need.
  let warmCap = PRELOAD_CAP;
  const warm = new Map<string, WarmPicture>();
  // Route pictures (docs/plan.md Phase 61 item 7): the rows of a choice
  // that may open within ROUTE_PICTURES_AHEAD items, warmed apart from the
  // stage's LRU so a many-row choice evicts no upcoming stage picture, and
  // held only while that choice is near.
  const ROUTE_PICTURES_AHEAD = 8;
  const routeStops = routePictureStops(manifest.items, manifest.branches);
  let rowWarm = new Map<string, HTMLImageElement>();

  /** An off-DOM image fetching and decoding `file` (see `warmFile`). */
  function decodeAhead(file: string): HTMLImageElement {
    const img = doc.createElement("img");
    img.src = file;
    if (typeof img.decode === "function") img.decode().catch(() => undefined);
    return img;
  }

  /** Holds the route pictures near `cursor`, dropping the rest. */
  function warmRoutePictures(cursor: number): void {
    if (routeStops.length === 0) return;
    const next = new Map<string, HTMLImageElement>();
    for (const file of upcomingRoutePictures(
      routeStops,
      cursor,
      ROUTE_PICTURES_AHEAD,
      picture,
    )) {
      next.set(file, rowWarm.get(file) ?? decodeAhead(file));
    }
    rowWarm = next;
  }

  /** Fetch+decode `file` (or touch it if already warm) and mark it newest. */
  function warmFile(file: string): WarmPicture {
    const held = warm.get(file);
    if (held !== undefined) {
      warm.delete(file); // Map iteration order is insertion order: a
      warm.set(file, held); // delete+set re-places the file at the newest end.
      return held;
    }
    const img = doc.createElement("img"); // off-DOM: fetches + decodes, paints nowhere
    img.src = file;
    // WebKit only fetches an off-DOM image and decodes it on first paint, on
    // the main thread (106-126 ms per 1080p JPEG XL in WKWebView), which
    // stalls a skip burst at every such picture. `decode()` decodes off the
    // main thread and the `<img>` that later shows this URL reuses the
    // result; Chrome keeps the same contract (docs/plan.md Phase 43). The
    // promise is caught, so a failed decode is left to that `<img>`, and an
    // entry evicted mid-decode needs nothing more than dropping its ref.
    const entry: WarmPicture = {
      img,
      whole: true,
      ready: true,
      late: false,
      decoded: null,
    };
    if (typeof img.decode === "function") {
      entry.whole = false;
      entry.ready = false;
      const over = (): void | Promise<void> => {
        entry.whole = true;
        entry.ready = true;
        if (blanks.has(file)) return lookAt(file, entry);
      };
      entry.decoded = img.decode().then(over, over);
    }
    warm.set(file, entry);
    while (warm.size > warmCap) {
      const oldest = warm.keys().next().value;
      if (oldest === undefined) break;
      warm.delete(oldest); // drop the ref; GC frees the decoded bitmap
    }
    return entry;
  }

  /** What the picture on screen plays from: each frame, and its layers'. */
  function stageFiles(): string[] {
    return [
      ...(animation?.item.frames ?? []).map(picture),
      ...(layered === null ? [] : treeFiles(layered.layerDefs, picture)),
    ];
  }

  /** Warms what a flip-book is about to play from, no frame evicting another. */
  function warmFrames(files: readonly string[]): void {
    const layers = layered === null ? [] : treeFiles(layered.layerDefs);
    warmCap = Math.max(warmCap, files.length + layers.length);
    for (const file of files) warmFile(file);
  }

  /**
   * Draws (`draw`) a flip-book's frame, `file`, once it has decoded: now, or,
   * the frame before staying on screen until then, as soon as it has, if it
   * is still the one `due`. The flip-book's clock and sounds do not wait
   * (docs/content-format.md, "Timing").
   */
  function whenWhole(file: string, due: () => boolean, draw: () => void): void {
    const { whole, decoded } = warmFile(file);
    if (whole) draw();
    else {
      void decoded?.then(() => {
        if (due()) draw();
      });
    }
  }

  /**
   * Draws `file` on `img`, on the stage. WebKit throws a decoded picture
   * away when many large ones are held, and then paints nothing while it
   * decodes it again; `decoding: sync` has it decode as it paints. Not for a
   * picture not decoded yet, which would hold the page up.
   */
  function putPicture(img: HTMLImageElement, file: string): void {
    img.decoding = warmFile(file).whole ? "sync" : "auto";
    img.src = file;
  }

  /** Finds out whether `file`, decoded in `entry`, is black (`isBlank`). */
  function lookAt(file: string, entry: WarmPicture): Promise<void> | undefined {
    if (unreadable || blanks.get(file) !== undefined) return undefined;
    if (entry.img.naturalWidth === 0) {
      blanks.set(file, null); // it failed to load
      return undefined;
    }
    entry.ready = false;
    entry.decoded = isBlack(entry.img, doc).then((black) => {
      if (black === null) unreadable = true;
      blanks.set(file, black);
      entry.ready = true;
    });
    return entry.decoded;
  }

  function dropImage(): void {
    image?.remove();
    image = null;
    drawnFile = null;
  }

  function dropNotice(): void {
    notice?.remove();
    notice = null;
    drawnNotice = null;
  }

  function showNotice(id: string, text: string): void {
    stopAnimation();
    hideVideo();
    dropImage();
    dropLayered(false);
    if (notice === null || drawnNotice !== text) {
      notice?.remove();
      notice = doc.createElement("div");
      notice.id = id;
      notice.className = "notice";
      notice.textContent = text;
      drawnNotice = text;
      stage.append(notice);
    }
  }

  /** The shared <img>, created on first use and un-hidden. */
  function ensureImage(): HTMLImageElement {
    if (image === null) {
      image = doc.createElement("img");
      image.id = "visual-image";
      image.className = "visual";
      image.alt = "";
      image.draggable = false;
      // No size is taken from the manifest: its width/height are the asset's
      // intrinsic size, and `.visual` (index.html) is a viewport-sized box
      // with `object-fit: contain`, so the media fills whatever screen it
      // gets, aspect kept. Setting the attributes here would letterbox the
      // content to the manifest instead (docs/plan.md Phase 7b).
      stage.append(image);
    }
    image.style.display = "";
    return image;
  }

  function hideImage(): void {
    if (image !== null) image.style.display = "none";
  }

  function showImage(file: string): void {
    stopAnimation();
    hideVideo();
    dropNotice();
    dropLayered();
    const img = ensureImage();
    if (drawnFile === file) {
      warmFile(file); // hold the on-screen file's decode, LRU-fresh
      return;
    }
    putPicture(img, file);
    drawnFile = file;
  }

  // --- layered pictures (docs/content-format.md, "Layered pictures") ------
  //
  // An item with `layers` draws a stage (render/layers.ts): a wrapper the
  // size of the `<img>` box (`.visual.visual-layered`, a size container)
  // holding a box of the manifest's aspect, contain-fitted in it by CSS
  // (`.visual-layers` in index.html; render/fit.ts `layerRect` is the same
  // rule as arithmetic), with the item's picture filling the box and each
  // layer an `<img>` placed by percentages of it (`layerBox`), so the stack
  // stays registered at any window size, fullscreen and letterboxed. The
  // picture under the layers is an image's `file` (a still stack), an
  // animation's frames on the shared `<img>`, which the stack hosts while
  // it is on screen, or a video's `<video>`, made with the stack and the
  // stage's video from the moment it goes in (docs/plan.md Phase 65 item
  // 2); a still of either (a skip, the wheel, a held last frame reached
  // with no run under way) is a still stack of that frame. Its pictures
  // are built off the page and the stack goes in only once every one of
  // them has decoded (`decode()`; a video's poster stands for the video),
  // so no half-built scene ever shows: the picture before it stays on
  // screen meanwhile, and pictures the memory cache holds whole go in at
  // once. The shell holds the item's line and `data-item` back with it
  // (`stackPending`, `onStackDrawn`), so the item goes in as a plain
  // picture does: id, line and picture in one frame. A picture that fails
  // to load is left out and the rest drawn, as a failed `<img>` draws
  // nothing; one still loading after `STACK_WAIT_MS` no longer holds the
  // stack back. The background carries `#visual-image` (or a video's
  // `#visual-video`), so what reads the stage's picture reads the scene's.
  // A transition takes the whole stack as one picture, old stack to new
  // (`takeOutgoing`, `startTransition`): the layers both share are the
  // same pixels, so only what changed appears to change.

  /** What a stack draws under its layers. */
  type StackMedia = "still" | "animation" | "video";

  /**
   * One layer of a stack as drawn, at any depth (docs/content-format.md,
   * "Layered pictures"). A plain picture is its `<img>`, placed by
   * percentages of the stage; an animated layer, or one holding layers
   * (since 1.20.0), is a box (`.visual-layer-box`) placed so, holding its
   * picture (`.visual-layer-picture`, filling the box) and its own layers
   * placed by percentages of the box, so its motion moves them with it.
   */
  interface DrawnLayer {
    def: Layer;
    /** 1 for an item's own layer, 2 for one inside it, and so on. */
    depth: number;
    /** What moves: the `<img>` of a plain picture, else the box. */
    element: HTMLElement;
    /** The `<img>` drawing its file or frame; null for layers only. */
    picture: HTMLImageElement | null;
    /** The manifest path a still picture draws; null for frames or none. */
    file: string | null;
    children: DrawnLayer[];
    /** A nested layer's motion (an item's layer's is the stack's `runs`). */
    run: MotionRun | null;
    /** Its frames playing, once the stack is on screen. */
    play: LayerPlay | null;
  }

  /**
   * An animated layer's frames playing (docs/content-format.md, "Layered
   * pictures"), timed from `origin` as an animation item's run is, so a
   * late timer never drifts it.
   */
  interface LayerPlay {
    node: DrawnLayer;
    frames: readonly string[];
    /** What its frame sounds are read from (`watchFrames`). */
    sounds: FrameSounds;
    loops: number;
    origin: number;
    /** The step it has come to (loop x frames + frame); -1 before the first. */
    shown: number;
    /** The manifest frame its picture shows: an earlier one while that decodes. */
    drawn: string | null;
    timer: ReturnType<typeof setTimeout> | null;
    fade: {
      element: HTMLImageElement;
      timer: ReturnType<typeof setTimeout>;
    } | null;
  }

  /**
   * The clocks of a layer and the layers inside it, as a stack that goes
   * leaves them, for the layer that goes on from it.
   */
  interface LayerClocks {
    motion: MotionClock | null;
    frames: { origin: number; shown: number; drawn: string | null } | null;
    children: LayerClocks[];
  }

  /** A picture a stack draws from the start, and the file it loads. */
  interface StackPicture {
    img: HTMLImageElement;
    file: string;
  }

  /**
   * A skip's picture (`standWhole`): `still` while the burst runs, `on` once
   * it has stopped there.
   */
  type Whole = "still" | "on";

  interface LayeredStage {
    /** What it draws (`layeredKey` for a still; the item for media). */
    key: string;
    itemId: string;
    /** The visual item it draws (a text item's stack included). */
    item: Item;
    /** Its layers as the manifest gives them, in drawing order. */
    layerDefs: readonly Layer[];
    /**
     * The motion playing on each part (`parts` order: the background,
     * then each layer), null for a part that does not move
     * (docs/content-format.md, "Motion").
     */
    runs: (MotionRun | null)[];
    media: StackMedia;
    /** The wrapper: the `.visual` box. */
    element: HTMLElement;
    /**
     * The picture under the layers: an `<img>`, or a video's `<video>`;
     * a still of its frame once the video played on in the next picture
     * (`liftVideo`).
     */
    background: HTMLImageElement | HTMLVideoElement | HTMLCanvasElement;
    /** The file the background was built with (a frame, a poster). */
    backgroundFile: string;
    /** Its pictures in drawing order, the background first. */
    parts: StackPart[];
    /** Each of its layers as drawn, the layers inside them within. */
    layers: DrawnLayer[];
    /** The pictures it waits for before it goes in. */
    waitFor: StackPicture[];
    /** A media stack's key under the pictures drawn now (`setPictures`). */
    rekey: (() => string) | null;
    /** It stands whole, or plays on from there (`standWhole`). */
    whole: Whole | null;
  }

  // The stack on screen, and one decoding before it goes in, with the
  // transition it brings in once it does (null: a cut), what to do once it
  // is in (`then`: start a media stack's frames or video) and the
  // `STACK_WAIT_MS` timer that brings it in if its pictures are slow.
  let layered: LayeredStage | null = null;
  let pending: {
    stage: LayeredStage;
    transition: Transition | null;
    then: (() => void) | null;
    /** The item whose media it plays on (`playsOn`); null: from its start. */
    carry: string | null;
    /** Reading on brought it: its motion may go on from the stack before. */
    motionOn: boolean;
    /** The stack before it may play its leave tracks as it goes. */
    leave: boolean;
    /** A skip brought it (`standWhole`). */
    whole: Whole | null;
    timer: ReturnType<typeof setTimeout>;
  } | null = null;
  // Each stack by its wrapper, so a transition's outgoing picture stops
  // its motion when it goes (`releaseOutgoing`).
  const stackOf = new WeakMap<HTMLElement, LayeredStage>();

  /**
   * The stage a layered picture's layers are placed in: the manifest's
   * size. The one place the visual layer reads it; a plain picture fits
   * by its own aspect alone (docs/plan.md Phase 7b).
   */
  function stageSize(): { width: number; height: number } {
    return { width: manifest.width, height: manifest.height };
  }

  function stagePicture(file: string, className: string): HTMLImageElement {
    const img = doc.createElement("img");
    img.className = className;
    img.alt = "";
    img.draggable = false;
    img.src = file;
    return img;
  }

  /** A muted, inline `<video>` that loads ahead, as the stage plays it. */
  function makeVideo(): HTMLVideoElement {
    const element = doc.createElement("video");
    element.muted = true;
    element.playsInline = true;
    // The classic attribute too: iOS Safari honours only this spelling.
    element.setAttribute("playsinline", "");
    element.preload = "auto";
    return element;
  }

  /**
   * A stack off the page: `background` (a resolved picture: an image's
   * file, an animation's frame, a video's poster) under `layers`. A video
   * stack's background is a fresh `<video>` showing that poster, which it
   * waits for in its place; the video's file is set only once it goes in.
   */
  function buildStack(
    item: Item,
    key: string,
    media: StackMedia,
    background: string,
    layers: readonly Layer[],
  ): LayeredStage {
    const itemId = item.id;
    const { width, height } = stageSize();
    const element = doc.createElement("div");
    element.className = "visual visual-layered";
    const box = doc.createElement("div");
    box.className = "visual-layers";
    box.style.setProperty("--k-stage-w", String(width));
    box.style.setProperty("--k-stage-h", String(height));
    const waitFor: StackPicture[] = [];
    let under: HTMLImageElement | HTMLVideoElement;
    if (media === "video") {
      const v = makeVideo();
      v.className = "visual-layer-background";
      paintPoster(v, background);
      fillPoster(v);
      under = v;
      waitFor.push({
        img: stagePicture(background, "visual-layer-poster"),
        file: background,
      });
    } else {
      const img = stagePicture(background, "visual-layer-background");
      under = img;
      waitFor.push({ img, file: background });
    }
    const parts: StackPart[] = [{ element: under, x: 0, y: 0, width, height }];
    const drawn: DrawnLayer[] = [];
    for (const layer of layers) {
      const node = buildLayer(layer, 1, { width, height }, waitFor);
      parts.push(layerPart(node));
      drawn.push(node);
    }
    box.append(under, ...drawn.map((node) => node.element));
    element.append(box);
    return {
      key,
      itemId,
      item,
      layerDefs: layers,
      runs: parts.map(() => null),
      media,
      element,
      background: under,
      backgroundFile: background,
      parts,
      layers: drawn,
      waitFor,
      rekey: null,
      whole: null,
    };
  }

  /**
   * `layer` drawn in a box of `outer` stage pixels (the stage, or the
   * layer holding it), at `depth`; the pictures it shows first go in
   * `waitFor`.
   */
  function buildLayer(
    layer: Layer,
    depth: number,
    outer: { width: number; height: number },
    waitFor: StackPicture[],
  ): DrawnLayer {
    const frames = layerFrames(layer);
    const inner = childLayers(layer, depth);
    const first =
      (wholeOn === "still" ? layerStill(layer) : null) ??
      layer.file ??
      frames?.[0] ??
      null;
    let element: HTMLElement;
    let img: HTMLImageElement | null = null;
    if (frames === null && inner.length === 0 && first !== null) {
      img = stagePicture(picture(first), "visual-layer");
      element = img;
    } else {
      element = doc.createElement("div");
      element.className = "visual-layer-box";
      if (first !== null) {
        img = stagePicture(picture(first), "visual-layer-picture");
        element.append(img);
      }
    }
    const at = layerBox(layer, outer.width, outer.height);
    element.style.left = `${at.left}%`;
    element.style.top = `${at.top}%`;
    element.style.width = `${at.width}%`;
    element.style.height = `${at.height}%`;
    if (img !== null && first !== null) {
      waitFor.push({ img, file: picture(first) });
    }
    const children = inner.map((child) =>
      buildLayer(child, depth + 1, layer, waitFor),
    );
    if (children.length > 0) {
      element.append(...children.map((child) => child.element));
    }
    return {
      def: layer,
      depth,
      element,
      picture: img,
      file: frames === null ? (layer.file ?? null) : null,
      children,
      run: null,
      play: null,
    };
  }

  /**
   * What capture draws of `node`: its picture in its box, and the layers
   * inside it; a nested layer's pose is its run's (read when drawn).
   */
  function layerPart(node: DrawnLayer): StackPart {
    const { x, y, width, height } = node.def;
    const children = node.children.map((child) => ({
      ...layerPart(child),
      pose: () => child.run?.pose() ?? STILL_POSE,
    }));
    return {
      element: node.picture,
      x,
      y,
      width,
      height,
      ...(children.length === 0 ? {} : { children }),
    };
  }

  /**
   * Null when `built`'s pictures can be drawn now (each already loaded and
   * decoded, `warmFile`, or an engine without `decode()`, which draws as a
   * plain `<img>` does); else a promise that settles once each has decoded
   * or failed, a failed one hidden. One only loaded is not enough: WebKit
   * paints nothing for it until it has decoded.
   */
  function stageDecoded(built: LayeredStage): Promise<void> | null {
    const pictures = built.waitFor;
    if (
      pictures.every(
        ({ img, file }) =>
          img.complete &&
          img.naturalWidth > 0 &&
          warm.get(file)?.whole === true,
      )
    ) {
      for (const { img } of pictures) img.decoding = "sync"; // `putPicture`
      return null;
    }
    if (pictures.some(({ img }) => typeof img.decode !== "function")) {
      return null;
    }
    return Promise.all(
      pictures.map(({ img }) =>
        img.decode().then(
          () => {
            img.decoding = "sync";
          },
          () => {
            img.style.visibility = "hidden";
          },
        ),
      ),
    ).then(() => undefined);
  }

  function cancelPending(): void {
    if (pending !== null) clearTimeout(pending.timer);
    pending = null;
  }

  /**
   * Takes the stack on screen off the stage, with the frames or the video
   * it hosts: an animation it shows stops and the shared `<img>` goes with
   * it, a video it plays is released as `retireVideo` does.
   */
  function removeLayered(next: Item | undefined, leave: boolean): void {
    if (layered === null) return;
    const gone = layered;
    layered = null;
    const leaving = leave ? leavingParts(gone, next) : null;
    if (image !== null && image === gone.background) {
      stopAnimation();
      image = null;
      drawnFile = null;
    }
    if (video !== null && video === gone.background) {
      // A video that leaves goes as a still of its frame.
      const still = leaving?.[0] === true ? frameStill(video) : null;
      if (still !== null) {
        video.replaceWith(still);
        gone.background = still as unknown as HTMLImageElement;
      }
      hideVideo();
      retireVideo();
    }
    if (leaving !== null && startLeave(gone, leaving, false)) return;
    stopRuns(gone);
    gone.element.remove();
  }

  /**
   * Takes the stack off the stage, and forgets one still decoding; with
   * `leave` (by default when reading on brought the picture `update`
   * draws), its parts that go play their leave tracks first.
   */
  function dropLayered(leave = leaveOn): void {
    cancelPending();
    removeLayered(drawing, leave);
  }

  // --- motion (docs/content-format.md, "Motion") ---------------------------
  //
  // A part of a stack with motion (its picture, a layer) plays it from the
  // moment the stack goes in (`startRuns`, render/motionrun.ts), on a fresh
  // clock or, when reading on brought it (`motionOn`), on the clock of the
  // stack before where that showed the same picture with the same motion
  // (render/motion.ts `motionGoesOn`, `layerClockFrom`). A stack that
  // stays on screen keeps its clocks while the reader reads on, and starts
  // them again on any other arrival (`motionRestarts`). Reduced motion
  // draws each part still at its reduced pose.
  //
  // Leaving (`startLeave`): when reading on replaces a stack, a part whose
  // motion has `leave` tracks and that the next picture does not show (the
  // picture: not the same media; a layer: no layer with its picture or its
  // box, `layerLeaves`) plays them from where its motion stood. The old
  // stack stays on the stage over the new picture (`leavingStacks`,
  // raised over whatever is drawn after it), every part that does not
  // leave hidden, until the longest leave ends; under a transition the
  // leave plays on the picture going out instead, until the transition
  // ends. Leaves never hold anything back: any arrival but reading on, a
  // skip or a menu's hold ends them.

  // Set by `update` for what it draws: reading on brought it, and its
  // stack before may leave.
  let motionOn = false;
  let leaveOn = false;
  // Set too: a skip brought it, so it stands whole (`standWhole`).
  let wholeOn: Whole | null = null;
  let drawing: Item | undefined;
  // Stacks committed so far: `update` restarts the clocks of a stack that
  // stayed.
  let commits = 0;
  const leavingStacks: {
    stage: LayeredStage;
    timer: ReturnType<typeof setTimeout>;
  }[] = [];

  function stopRuns(stack: LayeredStage | undefined): void {
    if (stack === undefined) return;
    for (const run of stack.runs) run?.stop();
    stack.runs = stack.runs.map(() => null);
    for (const node of nodesOf(stack.layers)) {
      node.run?.stop();
      node.run = null;
      stopPlay(node);
    }
  }

  /** Every layer of `layers` and inside them, in drawing order. */
  function nodesOf(layers: readonly DrawnLayer[]): DrawnLayer[] {
    return layers.flatMap((node) => [node, ...nodesOf(node.children)]);
  }

  /** The motion runs of the layers inside `stack`'s layers. */
  function innerRuns(stack: LayeredStage): MotionRun[] {
    return nodesOf(stack.layers).flatMap((node) =>
      node.run === null ? [] : [node.run],
    );
  }

  // --- animated layers (docs/content-format.md, "Layered pictures") -------
  //
  // An animated layer's frames play on its picture from the moment its
  // stack goes in, timed from an origin as an animation item's run is
  // (`animationStepAt`), looping for as long as the layer shows or, with
  // a `loopCount`, that many times and then holding the last frame. Each
  // frame as it shows plays its `frameSounds` (`watchFrames`, as an
  // animation's frame does) unless a menu holds the stage, and dissolves
  // in from the frame before (`frameDissolveSeconds`) through a copy of
  // that frame fading out over it, in the box, except under reduced
  // motion or while a transition runs. Reading on to a stack whose layer
  // shows the same layer (render/layers.ts `sameLayer`) plays it on from
  // where it was, its clock and frame kept, the frame on screen sounding
  // no frame sound again; any other arrival starts it from its first
  // frame, as motion starts again.

  /** Starts `node`'s frames, on `from`'s clock when it goes on from one. */
  function startPlay(
    node: DrawnLayer,
    from: LayerClocks["frames"] | null,
  ): void {
    const frames = layerFrames(node.def);
    if (frames === null || node.picture === null) return;
    const def = node.def;
    node.play = {
      node,
      frames,
      sounds: { frames, frameSounds: def.frameSounds },
      loops: def.loopCount ?? Infinity,
      origin: from?.origin ?? now(),
      shown: from?.shown ?? -1,
      // Set by the first tick: the picture may show another frame (a
      // stack that stayed, started again).
      drawn: null,
      timer: null,
      fade: null,
    };
    // Played on while its frame decodes: the one on screen stays.
    if (from != null && from.drawn !== null) {
      putPicture(node.picture, picture(from.drawn));
      node.play.drawn = from.drawn;
    }
    playTick(node.play);
  }

  function stopPlay(node: DrawnLayer): void {
    const play = node.play;
    if (play === null) return;
    node.play = null;
    if (play.timer !== null) clearTimeout(play.timer);
    play.timer = null;
    endLayerFade(play);
  }

  function endLayerFade(play: LayerPlay): void {
    if (play.fade === null) return;
    clearTimeout(play.fade.timer);
    play.fade.element.remove();
    play.fade = null;
  }

  /** The pace `animationStepAt` reads of an animated layer. */
  function layerPace(play: LayerPlay): {
    frames: readonly string[];
    fps: number;
    frameSeconds?: readonly number[];
    frameDissolveSeconds?: readonly number[];
  } {
    const { fps, frameSeconds, frameDissolveSeconds } = play.node.def;
    return {
      frames: play.frames,
      fps: fps ?? 0,
      ...(frameSeconds === undefined ? {} : { frameSeconds }),
      ...(frameDissolveSeconds === undefined ? {} : { frameDissolveSeconds }),
    };
  }

  /**
   * Shows the frame `play` is at (with its dissolve and sounds when it is
   * a step not shown before) and times the next.
   */
  function playTick(play: LayerPlay): void {
    play.timer = null;
    if (play.node.picture === null || play.node.play !== play) return;
    const pace = layerPace(play);
    const elapsed = now() - play.origin;
    const step = animationStepAt(pace, play.loops, elapsed);
    const index = step.loop * play.frames.length + step.frame;
    if (index !== play.shown) {
      const first = play.shown < 0;
      const passed = passedSoundFrame(
        { ...pace, frameSounds: play.sounds.frameSounds },
        play.shown,
        index,
        elapsed,
      );
      play.shown = index;
      const fadeMs = frameDissolveMs(pace, step.frame, first);
      showLayerFrame(play, fadeMs, step.startMs);
      if (!held) {
        if (passed !== null) frameListener?.(play.sounds, passed);
        frameListener?.(play.sounds, step.frame);
      }
    } else if (play.frames[step.frame] !== play.drawn) {
      showLayerFrame(play, 0, step.startMs);
    } else warmFile(picture(play.frames[step.frame]));
    if (step.nextMs === null) return;
    const due = play.origin + step.nextMs;
    play.timer = setTimeout(() => playTick(play), Math.max(0, due - now()));
  }

  /**
   * Draws the frame `play` has come to, once it has decoded (`whenWhole`),
   * dissolving in over `fadeMs` from `startMs`, when its time began.
   */
  function showLayerFrame(
    play: LayerPlay,
    fadeMs: number,
    startMs: number,
  ): void {
    const { node, shown } = play;
    const frame = play.frames[shown % play.frames.length];
    const file = picture(frame);
    const draw = (): void => {
      const from = play.drawn;
      const img = node.picture;
      if (img === null) return;
      if (frame !== from || img.getAttribute("src") !== file) {
        putPicture(img, file);
        play.drawn = frame;
      }
      if (
        fadeMs > 0 &&
        from !== null &&
        from !== frame &&
        run === null &&
        !reducedMotion()
      ) {
        const late = now() - play.origin - startMs;
        startLayerFade(play, picture(from), fadeMs, late);
      } else {
        endLayerFade(play);
      }
    };
    const due = (): boolean =>
      node.play === play && play.shown === shown && picture(frame) === file;
    whenWhole(file, due, draw);
  }

  /** A copy of the frame going out laid over `play`'s picture, fading out. */
  function startLayerFade(
    play: LayerPlay,
    from: string,
    durationMs: number,
    lateMs: number,
  ): void {
    endLayerFade(play);
    const img = play.node.picture;
    const late = Math.max(0, lateMs);
    if (img === null || late >= durationMs) return;
    const element = stagePicture(from, "visual-layer-picture");
    if (typeof element.animate !== "function") return; // no ramps: a cut
    img.after(element);
    element.animate([{ opacity: 1 }, { opacity: 0 }], {
      delay: -late,
      duration: durationMs,
      fill: "both",
      easing: "linear",
    });
    play.fade = {
      element,
      timer: setTimeout(
        () => endLayerFade(play),
        durationMs - late + TRANSITION_END_SLACK_MS,
      ),
    };
  }

  /** The clocks of `node` and the layers inside it, copied. */
  function clocksOf(node: DrawnLayer, run: MotionRun | null): LayerClocks {
    return {
      motion: run === null ? null : { ...run.clock },
      frames:
        node.play === null
          ? null
          : {
              origin: node.play.origin,
              shown: node.play.shown,
              drawn: node.play.drawn,
            },
      children: node.children.map((child) => clocksOf(child, child.run)),
    };
  }

  /**
   * Starts the frames of `node` and the motion and frames of the layers
   * inside it, each on the clock `from` holds for it (the layer it goes on
   * from, the same layer before) or else a fresh one.
   */
  function startInside(
    node: DrawnLayer,
    from: LayerClocks | null,
    reduced: boolean,
  ): void {
    startPlay(node, from?.frames ?? null);
    node.children.forEach((child, k) => {
      const clocks = from?.children[k] ?? null;
      const motion = layerMotion(child.def);
      if (motion !== null && Object.keys(motion.tracks).length > 0) {
        child.run = createMotionRun(child.element, motion.tracks, {
          width: child.def.width,
          height: child.def.height,
          reduced,
          ...(clocks?.motion == null ? {} : { clock: clocks.motion }),
          paused: held,
        });
      }
      startInside(child, clocks, reduced);
    });
  }

  /** The element of part `i` of `stack` (0 the background). */
  function partElement(stack: LayeredStage, i: number): HTMLElement {
    return i === 0
      ? (stack.background as HTMLElement)
      : stack.layers[i - 1].element;
  }

  /** The tracks part `i` of `stack` plays, or its leave tracks. */
  function partMotion(
    stack: LayeredStage,
    i: number,
  ): { tracks: MotionTracks; leave: MotionTracks | null } | null {
    const motion =
      i === 0 ? itemMotion(stack.item) : layerMotion(stack.layerDefs[i - 1]);
    return motion;
  }

  /** Part `i`'s box in stage pixels. */
  function partBox(
    stack: LayeredStage,
    i: number,
  ): { width: number; height: number } {
    if (i === 0) return stageSize();
    const layer = stack.layerDefs[i - 1];
    return { width: layer.width, height: layer.height };
  }

  /**
   * Starts the motion of every moving part of `built`, just gone in: on
   * the clock of the part of `from` (the stack before) it goes on from
   * when `goesOn` (reading on brought it), else on a fresh clock. `clocks`
   * are copies of `from`'s parts' clocks, taken before it went.
   */
  function startRuns(
    built: LayeredStage,
    from: LayeredStage | null,
    goesOn: boolean,
    clocks: readonly (MotionRun["clock"] | null)[],
    inner: readonly LayerClocks[] = [],
  ): void {
    const reduced = reducedMotion();
    const before = goesOn ? from : null;
    const layerFrom =
      before === null
        ? []
        : layerClocks(built.layerDefs, before.layerDefs, layerPlays, sameLayer);
    const clockOf = (i: number): MotionRun["clock"] | undefined => {
      if (before === null) return undefined;
      if (i === 0) {
        return pictureClockGoesOn(before.item, built.item)
          ? (clocks[0] ?? undefined)
          : undefined;
      }
      const j = layerFrom[i - 1];
      return j < 0 ? undefined : (clocks[j + 1] ?? undefined);
    };
    built.runs = built.parts.map((_part, i) => {
      const motion = partMotion(built, i);
      if (motion === null || Object.keys(motion.tracks).length === 0) {
        return null;
      }
      const clock = clockOf(i);
      return createMotionRun(partElement(built, i), motion.tracks, {
        ...partBox(built, i),
        reduced,
        ...(clock === undefined ? {} : { clock }),
        // Drawn under a menu (the first load's help screen hides the
        // stage): its clock waits for `setPaused(false)`, as a video does.
        paused: held,
      });
    });
    built.parts = built.parts.map((part, i) => {
      const run = built.runs[i];
      return run === null ? part : { ...part, pose: () => run.pose() };
    });
    // The frames and the layers inside each layer: on the clocks of the
    // same layer before, read on from (`sameLayer`), else fresh.
    built.layers.forEach((node, k) => {
      const j = layerFrom[k] ?? -1;
      const same =
        before !== null && j >= 0 && sameLayer(node.def, before.layerDefs[j]);
      startInside(node, same ? (inner[j] ?? null) : null, reduced);
    });
  }

  /**
   * Stands every part of `stack` where a skip shows it (docs/plan.md Phase
   * 69 item 4): each motion where it is all in view (render/motion.ts
   * `wholeSeconds`), an animated layer at its still (`layerStill`). `still`
   * keeps them there; `on`, the burst stopped, plays them on from there: a
   * motion that ends and frames that play a counted time stay as they are.
   */
  function standWhole(stack: LayeredStage, whole: Whole): void {
    if (stack.whole === whole) return;
    stack.whole = whole;
    const still = whole === "still" || held;
    stack.runs.forEach((run, i) => {
      run?.moveTo(wholeSeconds(run.tracks, i === 0), still);
    });
    for (const node of nodesOf(stack.layers)) {
      node.run?.moveTo(wholeSeconds(node.run.tracks), still);
      if (layerFrames(node.def) === null) continue;
      stopPlay(node);
      const rest = layerStill(node.def);
      if (whole === "still") {
        if (node.picture !== null && rest !== null) {
          putPicture(node.picture, picture(rest));
        }
        continue;
      }
      startPlay(node, playedOut(node.def));
    }
  }

  /** The clock of `layer`'s frames once a counted run of them is over. */
  function playedOut(layer: Layer): LayerClocks["frames"] {
    const frames = layerFrames(layer);
    if (frames === null || layer.loopCount === undefined) return null;
    const loopMs =
      layer.frameSeconds?.reduce((sum, s) => sum + s * 1000, 0) ??
      (frames.length * 1000) / (layer.fps ?? 1);
    return {
      origin: now() - loopMs * layer.loopCount - 1,
      shown: frames.length * layer.loopCount - 1,
      drawn: null,
    };
  }

  /**
   * Which parts of `gone` leave as `next` replaces it: a part with leave
   * tracks that `next` does not show; null when none does.
   */
  function leavingParts(
    gone: LayeredStage,
    next: Item | undefined,
  ): boolean[] | null {
    if (reducedMotion() || held) return null;
    const nextLayers = usableLayers(next);
    // A layer whose clock a layer next takes (`motionContinues`) stays, as
    // a picture the next item's motion goes on from does.
    const continued = new Set(
      layerClocks(nextLayers, gone.layerDefs, layerPlays, sameLayer),
    );
    const parts = gone.parts.map((_part, i) => {
      if (partMotion(gone, i)?.leave == null) return false;
      if (i === 0) {
        return (
          next === undefined ||
          (!sameMedia(gone.item, next) &&
            !(next.type !== "text" && next.motionContinues === true))
        );
      }
      return (
        layerLeaves(gone.layerDefs[i - 1], nextLayers) && !continued.has(i - 1)
      );
    });
    return parts.some(Boolean) ? parts : null;
  }

  /**
   * Plays the leave tracks of `gone`'s parts that leave (`parts`), each
   * from the pose its motion stood at. `inPlace`: the stack is a
   * transition's picture going out and stays where it is; else it stays
   * on the stage over what comes next, its other parts hidden, until the
   * longest leave ends. False when nothing could leave.
   */
  function startLeave(
    gone: LayeredStage,
    parts: readonly boolean[],
    inPlace: boolean,
  ): boolean {
    let longest = 0;
    gone.runs = gone.runs.map((run, i) => {
      const element = partElement(gone, i);
      const motion = partMotion(gone, i);
      if (!parts[i] || motion?.leave == null) {
        if (!inPlace) {
          run?.stop();
          element.style.visibility = "hidden";
          return null;
        }
        return run;
      }
      const base: Pose = run?.freeze() ?? STILL_POSE;
      run?.stop();
      // The layers inside it stand where they are and go with it.
      if (i > 0) {
        for (const node of nodesOf(gone.layers[i - 1].children)) {
          node.run?.freeze();
        }
      }
      longest = Math.max(longest, motionSeconds(motion.leave));
      return createMotionRun(element, motion.leave, {
        ...partBox(gone, i),
        reduced: false,
        base,
      });
    });
    if (inPlace) return true;
    if (!(longest > 0)) return false;
    const element = gone.element;
    element.id = "";
    gone.background.id = "";
    element.classList.add("visual-leaving");
    element.style.position = "absolute";
    element.style.inset = "0";
    stage.append(element);
    const entry = {
      stage: gone,
      timer: setTimeout(
        () => endLeave(entry),
        longest * 1000 + TRANSITION_END_SLACK_MS,
      ),
    };
    leavingStacks.push(entry);
    return true;
  }

  function endLeave(entry: (typeof leavingStacks)[number]): void {
    const at = leavingStacks.indexOf(entry);
    if (at >= 0) leavingStacks.splice(at, 1);
    clearTimeout(entry.timer);
    stopRuns(entry.stage);
    entry.stage.element.remove();
  }

  /** Ends every leave under way: their stacks go at once. */
  function endLeaving(): void {
    for (const entry of [...leavingStacks]) endLeave(entry);
  }

  /** Keeps the leaving stacks over whatever was drawn since. */
  function raiseLeaving(): void {
    for (const entry of leavingStacks) {
      if (stage.lastElementChild !== entry.stage.element) {
        stage.append(entry.stage.element);
      }
    }
  }

  /**
   * Puts `built` on screen, through `transition` when there is one. With
   * `carry` (the item whose media it plays on, `playsOn`) a video stack
   * takes in the playing `<video>` in place of its own, and an animation
   * stack's run plays on (`carriedRun`), while that media still plays.
   */
  function commitLayered(
    built: LayeredStage,
    transition: Transition | null,
    carry: string | null = null,
    goesOn = false,
    leave = false,
    whole: Whole | null = null,
  ): void {
    const before = layered;
    // Copies: the stack before keeps its own while it goes.
    const clocks = (before?.runs ?? []).map((run) =>
      run === null ? null : { ...run.clock },
    );
    const inner = (before?.layers ?? []).map((node, k) =>
      clocksOf(node, before?.runs[k + 1] ?? null),
    );
    const kept =
      carry !== null && built.media === "video"
        ? videoPlayingFrom(carry)
        : null;
    if (carry !== null && built.media === "animation") {
      carriedRun = runPlayingFrom(carry);
    }
    let through = transition;
    if (kept !== null && !liftVideo(kept, through !== null)) through = null;
    const outgoing = through === null ? null : takeOutgoing(built.item, leave);
    stopAnimation();
    hideVideo();
    // A video stack brings its own element: the one before it goes now.
    if (built.media === "video") retireVideo();
    dropImage();
    dropNotice();
    removeLayered(built.item, leave);
    if (kept !== null) {
      // The video playing on takes the place of the stack's own.
      const own = built.background;
      own.replaceWith(kept);
      kept.className = own.className;
      paintPoster(kept, built.backgroundFile);
      fillPoster(kept);
      built.background = kept;
      built.parts[0] = { ...built.parts[0], element: kept };
      video = kept;
      carried = null;
    }
    built.element.id = "visual-layers";
    built.background.id =
      built.media === "video" ? "visual-video" : "visual-image";
    stage.append(built.element);
    stackOf.set(built.element, built);
    layered = built;
    commits += 1;
    startRuns(built, before, goesOn, clocks, inner);
    if (whole !== null) standWhole(built, whole);
    raiseLeaving();
    if (built.media === "animation") {
      // The frames are drawn on the stack's background from now on.
      image = built.background as HTMLImageElement;
      drawnFile = built.backgroundFile;
    }
    if (through !== null) startTransition(built.itemId, through, outgoing);
    else releaseOutgoing(outgoing);
  }

  /**
   * Draws the stack `key` (`build` makes it), through `transition` when
   * there is one; `then` runs once it is on screen (at once when it is
   * already), in the task that draws it: a media stack starts its frames
   * or its video there.
   */
  function showStack(
    key: string,
    build: () => LayeredStage,
    transition: Transition | null,
    then: (() => void) | null,
    carry: string | null = null,
  ): void {
    if (transition === null) {
      if (pending?.stage.key === key) {
        pending.then = then; // still decoding: it goes in as now asked
        return;
      }
      cancelPending();
      if (layered?.key === key) {
        then?.(); // on screen already
        return;
      }
    } else {
      cancelPending();
    }
    const next = build();
    const decoded = stageDecoded(next);
    if (decoded === null) {
      commitLayered(next, transition, carry, motionOn, leaveOn, wholeOn);
      then?.();
      carriedRun = null;
      return;
    }
    const goIn = (): void => {
      if (pending !== entry) return; // something else was drawn meanwhile
      cancelPending();
      commitLayered(
        next,
        entry.transition,
        entry.carry,
        entry.motionOn,
        entry.leave,
        entry.whole,
      );
      entry.then?.();
      carriedRun = null;
      if (entry.whole === "still") notePainted();
      options.onStackDrawn?.();
    };
    const entry = {
      stage: next,
      transition,
      then,
      carry,
      motionOn,
      leave: leaveOn,
      whole: wholeOn,
      timer: setTimeout(goIn, STACK_WAIT_MS),
    };
    pending = entry;
    decoded.then(goIn);
  }

  /**
   * A still stack: `background` (a manifest path: an image's file, a
   * frame, a poster, a held `lastFrame`) under `item`'s layers.
   */
  function showStillStack(
    item: Item,
    layers: readonly Layer[],
    background: string,
    transition: Transition | null,
  ): void {
    const key = layeredKey(item, picture, background);
    for (const file of layeredFiles(item, picture, background)) {
      warmFile(file); // LRU-fresh while shown
    }
    showStack(
      key,
      () => buildStack(item, key, "still", picture(background), layers),
      transition,
      null,
    );
  }

  /** A media stack's key: its item and its layers under the pictures shown. */
  function mediaStackKey(
    media: "animation" | "video",
    item: Item,
    layers: readonly Layer[],
  ): string {
    return JSON.stringify([media, item.id, ...layerParts(layers, picture)]);
  }

  /** An animation playing under its layers (`showAnimation`, `stacked`). */
  function showStackedAnimation(
    item: AnimationItem,
    layers: readonly Layer[],
    mode: PlaybackMode,
    onText: boolean,
    transition: Transition | null,
    carry: string | null,
  ): void {
    const held = item.holdLastFrame === true;
    const still = mode === "still" || (held && onText);
    // Its first paint, as `showAnimation` would draw it: playing on, the
    // frame on screen now.
    const from = carry === null || still ? null : runPlayingFrom(carry);
    const first = picture(
      still ? animationStillFrame(item, onText) : item.frames[from?.drawn ?? 0],
    );
    for (const file of [first, ...layerFiles(item, picture)]) warmFile(file);
    const key = mediaStackKey("animation", item, layers);
    showStack(
      key,
      () => {
        const built = buildStack(item, key, "animation", first, layers);
        built.rekey = () => mediaStackKey("animation", item, layers);
        return built;
      },
      transition,
      () => showAnimation(item, mode, onText, true),
      still ? null : carry,
    );
  }

  /** A video playing under its layers (`showVideo`). */
  function showStackedVideo(
    item: VideoItem,
    layers: readonly Layer[],
    mode: PlaybackMode,
    segment: number | null,
    transition: Transition | null,
    carry: string | null,
  ): void {
    const poster = picture(item.poster);
    for (const file of [poster, ...layerFiles(item, picture)]) warmFile(file);
    const key = mediaStackKey("video", item, layers);
    showStack(
      key,
      () => {
        const built = buildStack(item, key, "video", poster, layers);
        built.rekey = () => mediaStackKey("video", item, layers);
        return built;
      },
      transition,
      () => playStackedVideo(item, mode, segment),
      mode === "still" ? null : carry,
    );
  }

  /**
   * The stack on screen plays `item`'s video: on its first call its
   * `<video>` becomes the stage's video, entered as a fresh item (its
   * file, its poster, the seek to its start), or, the video before played
   * on into it (`commitLayered`), takes `item`'s plan where it is; after
   * that only a change of mode or segment reaches the element, as on a
   * plain video.
   */
  function playStackedVideo(
    item: VideoItem,
    mode: PlaybackMode,
    segment: number | null,
  ): void {
    const stack = layered;
    if (stack === null || stack.media !== "video") return;
    const element = stack.background as HTMLVideoElement;
    if (video !== element) {
      hideVideo();
      retireVideo();
      video = element;
      element.addEventListener("ended", onVideoEnded);
      element.addEventListener("timeupdate", onTimeUpdate);
      videoGeneration += 1;
      element.src = item.file;
      drawnVideoSrc = item.file;
      drawnVideoItem = item.id;
      drawnVideoPoster = item.poster;
      paintPoster(element, picture(item.poster));
      fillPoster(element);
      applyVideoMode(element, item, mode, true, segment);
      return;
    }
    if (drawnVideoItem !== null && drawnVideoItem !== item.id) {
      // Played on from the item before: its passes count afresh from here.
      drawnVideoItem = item.id;
      drawnVideoPoster = item.poster;
      applyVideoMode(element, item, mode, false, segment, true);
      return;
    }
    if (videoMode !== mode || videoSegment !== segment) {
      applyVideoMode(element, item, mode, false, segment);
    }
  }

  // --- animation ---------------------------------------------------------

  function stopAnimation(): void {
    if (animationTimer !== null) {
      clearTimeout(animationTimer);
      animationTimer = null;
    }
    endFrameDissolve();
    animation = null;
  }

  function setFrame(file: string): void {
    const img = ensureImage();
    if (drawnFile === file) {
      warmFile(file); // the cycling frames stay at the LRU's fresh end
      return;
    }
    putPicture(img, file);
    drawnFile = file;
  }

  // --- frame dissolves (docs/content-format.md "Items") -------------------
  //
  // A frame with a `frameDissolveSeconds` entry dissolves in from the frame
  // before it: the shared `<img>` takes the new frame at once, as a cut
  // would, and a copy of the old frame laid over it (absolute, in the same
  // box, later in the stage) ramps its opacity from 1 to 0 with the Web
  // Animations API, so the old frame fades out over the new one. Both are
  // whole frames of one size, so this is the new one fading in over the old.
  // The `<img>` always shows the frame the run is on: a thumbnail, a
  // transition's outgoing picture or a still taken mid-dissolve is that
  // frame, and ending a dissolve early only drops the copy. A dissolve
  // cuts under the reader's reduced-motion setting and while the item's
  // own transition runs (the copy would sit over its ramp); a dissolve not
  // finished when the next frame shows ends there.

  function endFrameDissolve(): void {
    if (frameFade === null) return;
    const ending = frameFade;
    frameFade = null;
    clearTimeout(ending.timer);
    ending.animation.cancel();
    ending.run?.stop();
    ending.element.remove();
  }

  /**
   * Lays `from`, the frame going out, over the shared `<img>` and fades it
   * out over `durationMs`, `lateMs` of which have passed already (the
   * timer came late).
   */
  function startFrameDissolve(
    from: string,
    durationMs: number,
    lateMs: number,
  ): void {
    endFrameDissolve();
    const late = Math.max(0, lateMs);
    if (late >= durationMs) return;
    const element = doc.createElement("img");
    if (typeof element.animate !== "function") return; // no ramps: a cut
    element.id = "visual-frame-out";
    element.alt = "";
    element.draggable = false;
    element.src = from;
    let run: MotionRun | null = null;
    if (image !== null && layered?.background === image) {
      // Over the frame of a stack's animation, under its layers, moving
      // with it.
      element.className = "visual-layer-background";
      image.after(element);
      const moving = layered.runs[0];
      if (moving != null) {
        run = createMotionRun(element, moving.tracks, {
          ...stageSize(),
          reduced: reducedMotion(),
          clock: { ...moving.clock },
        });
      }
    } else {
      element.className = "visual";
      element.style.position = "absolute";
      element.style.top = "0";
      element.style.left = "0";
      stage.append(element);
    }
    frameFade = {
      element,
      animation: element.animate([{ opacity: 1 }, { opacity: 0 }], {
        delay: -late,
        duration: durationMs,
        fill: "both",
        easing: "linear",
      }),
      timer: setTimeout(
        endFrameDissolve,
        durationMs - late + TRANSITION_END_SLACK_MS,
      ),
      run,
    };
  }

  /**
   * Per-callback self-rescheduling timer: each tick computes the frame from
   * elapsed time via the pure `animationStepAt` (not from a tick count), so
   * timing never drifts with callback delay, and schedules the next tick for
   * the exact frame boundary. A run of fixed loops stops the timer on the
   * final frame. A step not shown before shows: with its dissolve
   * (`frameDissolveMs`) from the frame on screen, and told to
   * `watchFrames`'s listener, unless a menu holds the stage.
   */
  function animationTick(): void {
    animationTimer = null;
    const anim = animation;
    if (anim === null) return;
    const elapsed = now() - anim.startedAt;
    const step = animationStepAt(anim.item, anim.loops, elapsed);
    const index = step.loop * anim.item.frames.length + step.frame;
    if (index !== anim.shown) {
      const first = anim.shown < 0;
      const passed = passedSoundFrame(anim.item, anim.shown, index, elapsed);
      anim.shown = index;
      const fadeMs = frameDissolveMs(anim.item, step.frame, first);
      showFrame(anim, fadeMs, step.startMs);
      if (!held) {
        // A frame a late timer passed over still sounds (passedSoundFrame).
        if (passed !== null) frameListener?.(anim.item, passed);
        frameListener?.(anim.item, step.frame);
      }
    }
    if (step.nextMs === null) return; // stopped on the final frame
    const due = anim.startedAt + step.nextMs;
    animationTimer = setTimeout(animationTick, Math.max(0, due - now()));
  }

  /**
   * Draws the frame `anim` has come to, once it has decoded (`whenWhole`),
   * dissolving in over `fadeMs` from `startMs`, when its time began.
   */
  function showFrame(
    anim: AnimationRun,
    fadeMs: number,
    startMs: number,
  ): void {
    const { shown } = anim;
    const frame = shown % anim.item.frames.length;
    const file = picture(anim.item.frames[frame]);
    const draw = (): void => {
      const from = drawnFile;
      setFrame(file);
      anim.drawn = frame;
      if (
        fadeMs > 0 &&
        from !== null &&
        from !== file &&
        run === null &&
        !reducedMotion()
      ) {
        startFrameDissolve(from, fadeMs, now() - anim.startedAt - startMs);
      } else {
        endFrameDissolve();
      }
    };
    const due = (): boolean =>
      animation === anim &&
      anim.shown === shown &&
      picture(anim.item.frames[frame]) === file;
    whenWhole(file, due, draw);
  }

  /**
   * `onText`: the cursor is on a `text` item after the animation. A chain
   * (`loop-forever`) loops it on beneath its lines, unless it holds its last
   * frame (`holdLastFrame`): then it plays its `loopCount` loops and stops
   * there, and a line reached with no run of it under way (a still before,
   * a reload, a route entry) shows that last frame and plays nothing, as
   * the loops have long played out (docs/content-format.md, "Text items").
   * `stacked`: the stack on screen hosts the frames under its layers
   * (`showStackedAnimation`), so it stays. A run to play on from
   * (`carriedRun`, docs/content-format.md "Playing on") keeps its frame
   * and its clock: the loop under way is this run's first, and the frame
   * on screen sounds no frame sound again.
   */
  function showAnimation(
    item: AnimationItem,
    mode: PlaybackMode,
    onText: boolean,
    stacked = false,
  ): void {
    if (!stacked) {
      hideVideo();
      dropNotice();
      dropLayered();
    }
    const held = item.holdLastFrame === true;
    // A held animation's run goes on from its own item onto its lines.
    const runMode = held && mode === "loop-forever" ? "loop-once" : mode;
    const key = `${item.id}\u0000${runMode}`;
    const from = carriedRun;
    carriedRun = null;
    if (animation !== null && animationKey() === key) return; // same run
    stopAnimation();
    const still = animationStillFrame(item, onText);
    if (mode === "still" || (held && onText)) {
      setFrame(picture(still)); // rewind/skip: a still, never play
      return;
    }
    // Warm the decode cache so looped swaps never wait on the file (the
    // same LRU the Phase 12 preload uses).
    warmFrames(item.frames.map(picture));
    const at =
      from !== null && sameMedia(from.item, item) ? playOnAt(from) : null;
    // A run's first paint is frame 0; playing on, the frame on screen.
    const drawn = at === null ? 0 : (from?.drawn ?? 0);
    setFrame(picture(item.frames[drawn]));
    animation = {
      id: item.id,
      mode: runMode,
      item,
      loops: runMode === "loop-forever" ? Infinity : item.loopCount,
      startedAt: now() - (at?.intoLoopMs ?? 0),
      shown: at?.frame ?? -1,
      drawn,
    };
    if (at !== null) showFrame(animation, 0, 0);
    animationTick();
  }

  /**
   * Where `from`, a run still playing, stands now: its frame and how far
   * into the loop under way it is; null once it has stopped.
   */
  function playOnAt(
    from: AnimationRun,
  ): { frame: number; intoLoopMs: number } | null {
    const elapsed = now() - from.startedAt;
    const step = animationStepAt(from.item, from.loops, elapsed);
    if (step.nextMs === null) return null;
    const seconds = animationFrameSeconds(from.item);
    const loopMs =
      seconds === null
        ? (from.item.frames.length * 1000) / from.item.fps
        : seconds.reduce((sum, s) => sum + s * 1000, 0);
    return { frame: step.frame, intoLoopMs: elapsed - step.loop * loopMs };
  }

  function animationKey(): string | null {
    return animation === null ? null : `${animation.id}\u0000${animation.mode}`;
  }

  // --- video -------------------------------------------------------------

  // Range-pass watch state: `rangeWatchToken` bumps whenever a watch is
  // retired (mode change, hide, destroy, pass boundary), so a queued
  // `requestVideoFrameCallback` cannot fire against a stale plan;
  // `rvfcHandle` cancels a pending callback. The `timeupdate` fallback
  // listener stays attached for the element's life and gates itself on
  // `videoPlan.boundary` (it fires only every ~4-250 ms — coarse by
  // design; docs/content-format.md, "Video playback ranges").
  let rangeWatchToken = 0;
  let rvfcHandle: number | null = null;
  // The file's end of the pass under way has been handled (`endFile`).
  let fileEndDone = false;
  // A step between presented frames longer than this is no frame interval
  // (a jump); a frame this close to the duration's last interval is last.
  const MAX_FRAME_STEP_S = 0.5;
  const END_EPS_S = 1e-3;

  function hasRVFC(element: HTMLVideoElement): boolean {
    return typeof element.requestVideoFrameCallback === "function";
  }

  /**
   * Release the current `<video>`, if any: paused, its listeners off, its
   * source removed and `load()`ed empty (so the engine drops the media
   * player, its decoder and its video layer) and out of the stage. The
   * next `ensureVideo()` makes a fresh one, so only one is ever in the DOM.
   *
   * A fresh element per source file (docs/plan.md Phase 46 item 6). The
   * user saw videos play smaller than the stage, an earlier still showing
   * around them, in Safari and the macOS app, fullscreen, after many
   * pictures and videos; wheeling back and pressing Space fixed it. It was
   * not reproduced headless: WebKit draws a playing video in its GPU
   * process, which the off-screen test window never renders, and both
   * engines' screenshots and the DOM showed the video filling its box on
   * every path. The still around it is this element's own poster
   * background, so WebKit was drawing the frames smaller than the box.
   * WebKit sizes that video layer through state it keeps per `<video>`
   * element (in the UI process, a layer that resends a size only when its
   * own cached view of the video changes; each new media player starts
   * from the element's last layer size), and one element used to serve
   * every file of a session. A fresh element starts that state over for
   * each file, as the reader's wheel-back-and-Space did. WebKit has open
   * bugs of this kind: https://bugs.webkit.org/show_bug.cgi?id=241789
   * (a video first renders small) and
   * https://bugs.webkit.org/show_bug.cgi?id=240604 (the wrong fit at
   * playback start).
   */
  function retireVideo(): void {
    if (video === null) return;
    tellVideo(null);
    stopRangeWatch();
    startToken += 1;
    video.pause();
    video.removeEventListener("ended", onVideoEnded);
    video.removeEventListener("timeupdate", onTimeUpdate);
    video.removeAttribute("src");
    video.load();
    video.remove();
    video = null;
  }

  function ensureVideo(): HTMLVideoElement {
    if (video === null) {
      video = makeVideo();
      video.id = "visual-video";
      video.className = "visual";
      video.addEventListener("ended", onVideoEnded);
      video.addEventListener("timeupdate", onTimeUpdate);
    }
    if (!video.isConnected) stage.append(video);
    return video;
  }

  function stopRangeWatch(): void {
    rangeWatchToken += 1;
    if (video !== null && rvfcHandle !== null) {
      video.cancelVideoFrameCallback(rvfcHandle);
    }
    rvfcHandle = null;
  }

  /**
   * Arm the per-pass watch of presented frames for the current plan, where
   * rVFC is available (its `mediaTime` is exact per presented frame): a
   * range ending inside the file ends its pass on the first frame at or
   * past its end, and the last frame of the file ends the pass one frame
   * interval after it is presented (`endFile`), the interval being the
   * shortest step between the frames seen. Without rVFC the documented
   * `timeupdate` fallback bounds a range (`onTimeUpdate`).
   */
  function startRangeWatch(element: HTMLVideoElement): void {
    stopRangeWatch();
    const plan = videoPlan;
    if (plan === null) return;
    if (!hasRVFC(element)) {
      if (plan.boundary === "timeupdate" && !rangeFallbackNoted) {
        // Noted once per page: this browser has no rVFC, so pass boundaries
        // land where the coarse 4-250 ms `timeupdate` cadence puts them.
        rangeFallbackNoted = true;
        console.info(
          "kinetic: requestVideoFrameCallback unavailable; range pass " +
            "boundaries fall back to timeupdate (~4-250 ms coarse).",
        );
      }
      return;
    }
    const token = rangeWatchToken;
    let last: number | null = null;
    let interval = Number.POSITIVE_INFINITY;
    const tick = (_now: number, meta: VideoFrameCallbackMetadata): void => {
      if (
        token !== rangeWatchToken ||
        video !== element ||
        videoPlan !== plan
      ) {
        return; // retired: the callback chain ends here
      }
      // A frame presented while a seek lands (the restart of a pass its
      // sound ended early, `StageVideo.restart`) is the old place's.
      if (!element.seeking) {
        if (
          plan.boundary === "rvfc" &&
          plan.endSeconds !== null &&
          meta.mediaTime >= plan.endSeconds
        ) {
          passBoundary(element, plan);
          return;
        }
        const step = last === null ? 0 : meta.mediaTime - last;
        if (step > 0 && step < MAX_FRAME_STEP_S) {
          interval = Math.min(interval, step);
          if (meta.mediaTime + interval >= element.duration - END_EPS_S) {
            lastFrameShown(element, token, meta.mediaTime, interval);
          }
        }
      }
      last = meta.mediaTime;
      rvfcHandle = element.requestVideoFrameCallback(tick);
    };
    rvfcHandle = element.requestVideoFrameCallback(tick);
  }

  /**
   * The file's last frame, presented at `at`: one frame `interval` later
   * the file has ended, unless by then the watch was retired (a seek of the
   * player's, a new plan, the video gone), the video stopped (a menu's hold
   * among others) or it was sought elsewhere.
   */
  function lastFrameShown(
    element: HTMLVideoElement,
    token: number,
    at: number,
    interval: number,
  ): void {
    setTimeout(() => {
      if (
        token !== rangeWatchToken ||
        element.paused ||
        element.seeking ||
        element.currentTime < at
      ) {
        return;
      }
      endFile(element);
    }, interval * 1000);
  }

  /** At the file's end, and no seek away from it under way. */
  function atFileEnd(element: HTMLVideoElement): boolean {
    return (
      !element.seeking &&
      (element.ended || element.currentTime >= element.duration)
    );
  }

  function onTimeUpdate(): void {
    const plan = videoPlan;
    if (video === null || plan === null) return;
    // WebKit's later ends of a Matroska or WebM file bring only this, the
    // element playing on at the end. One the end paused has its `pause`
    // and `ended` in this same task: the video's sound reads that pause as
    // a wrap's only while the element is still at its end, so `ended` ends
    // the pass then.
    if (!video.paused && atFileEnd(video)) {
      endFile(video);
      return;
    }
    if (
      plan.boundary === "timeupdate" &&
      plan.endSeconds !== null &&
      video.currentTime >= plan.endSeconds
    ) {
      passBoundary(video, plan);
    }
  }

  function onVideoEnded(): void {
    // A late `ended` after the loop-back seek began (Chrome) is ignored.
    if (video !== null && atFileEnd(video)) endFile(video);
  }

  /**
   * The file's end ends the pass under way, once per end (`fileEndDone`;
   * the loop-back seek and a new plan re-arm it), from whichever of its
   * signals comes first: the last frame (`lastFrameShown`), a `timeupdate`
   * at the end while it plays on, or `ended`.
   */
  function endFile(element: HTMLVideoElement): void {
    const plan = videoPlan;
    if (
      video !== element ||
      plan === null ||
      videoMode === "still" ||
      fileEndDone
    ) {
      return;
    }
    fileEndDone = true;
    passBoundary(element, plan);
  }

  /**
   * Playback reached the pass end: a range's `endSeconds` on a presented
   * frame, or the file's end (`endFile`). A counted pass reports one
   * `mediaEnded()` to the machine and loops back to `loopStartSeconds`
   * while passes remain; after the last one the element pauses (WebKit can
   * leave it playing at the file's end) — the machine's gate is met and it
   * moves on. A chain or background video (nothing counted) just keeps
   * looping: forward to the pass end, back to `loopStartSeconds`, no
   * report (docs/plan.md Phases 9c and 9d). `to` is where it plays on from
   * (`StageVideo.restart` passes the pass's restart point).
   */
  function passBoundary(
    element: HTMLVideoElement,
    plan: VideoPlan,
    to = plan.loopStartSeconds,
  ): void {
    if (plan.reportEnds > 0) {
      if (!reportEnd(plan)) return;
    } else if (plan.holdAfter !== undefined) {
      videoPasses += 1;
    }
    if (passesDone(plan)) {
      stopRangeWatch();
      element.pause(); // last pass: hold at the end
      return;
    }
    playOnFrom(element, plan, to);
  }

  /**
   * Plays the element on from `to`: the seek, and, if it stopped at the
   * file's end, play() once the seek has landed (`playOnceLanded`). One
   * still playing (a range's end inside the file, or WebKit's later file
   * ends) plays on from the seek.
   */
  function playOnFrom(
    element: HTMLVideoElement,
    plan: VideoPlan,
    to: number,
  ): void {
    const stopped = element.paused || element.ended;
    fileEndDone = false;
    seekTo(element, to, true);
    startRangeWatch(element); // re-arms the rVFC chain after the seek
    if (stopped) playOnceLanded(element, plan);
  }

  /**
   * `playVideo` once the element's seek under way has landed, at once if
   * none is. play() on an ended video restarts it from 0, and in WebKit a
   * seek asked for just before or just after it did not reliably win: the
   * video played on from 0 (the segments scenario's held WebM, 4 runs in 8
   * with the seek first, 1 in 5 with it after, 2026-11-14; a segment
   * stepped to from a counted video held at its file's end, 3 runs in 28,
   * docs/plan.md Phase 50 item 4). Landed, the video is no longer ended.
   * Nothing plays if by then a menu holds it (its resume plays it), the
   * plan changed or the element went. A start from paused asks its sound's
   * delay (`fromPaused`) only then, with the video where it will play from.
   */
  function playOnceLanded(
    element: HTMLVideoElement,
    plan: VideoPlan,
    fromPaused = false,
  ): void {
    if (!element.seeking) {
      playVideo(element, plan, fromPaused);
      return;
    }
    element.addEventListener(
      "seeked",
      () => {
        if (video === element && videoPlan === plan) {
          playVideo(element, plan, fromPaused);
        }
      },
      { once: true },
    );
  }

  /**
   * Every counted pass of `plan` reported, or every pass of one that holds
   * its last frame played (`holdAfter`): the video holds where its last
   * pass left it, paused at the file's end (`ended`, or a hair short of
   * it when the last frame's signal came first) or at its range's end,
   * until a new plan (a step, a new item) counts afresh. A menu's resume
   * leaves it there (docs/plan.md Phase 50 item 5).
   */
  function passesDone(plan: VideoPlan): boolean {
    if (plan.reportEnds > 0) return videoEndedCount >= plan.reportEnds;
    return plan.holdAfter !== undefined && videoPasses >= plan.holdAfter;
  }

  /**
   * Count and report one pass of `plan` to the machine. The report can
   * move the machine forward synchronously (`mediaEnded()` ->
   * `moveForward()` once the hold has run out), and the next item's
   * `applyVideoMode` then replaces `videoPlan` and resets
   * `videoEndedCount` on this same element before control returns here.
   * Returns false when `plan` is no longer current: the caller must then
   * stop, so a stale pass never seeks, replays or reports for the next
   * item.
   */
  function reportEnd(plan: VideoPlan): boolean {
    videoEndedCount += 1;
    // One staying on screen until the next picture, or the next stack, has
    // decoded is the item before's: the machine has moved on.
    if (awaited === null && pending === null) options.onVideoEnded();
    return videoPlan === plan;
  }

  function seekTo(
    element: HTMLVideoElement,
    seconds: number,
    always = false,
  ): void {
    try {
      if (always || element.currentTime !== seconds) {
        element.currentTime = seconds;
      }
    } catch {
      // Metadata not loaded yet: the poster stays painted, which is the
      // same frame at `startSeconds` the seek would show.
    }
  }

  /**
   * Start or continue playback, and keep the machine's gate honest when
   * autoplay rejects: muted autoplay is normally allowed; if it does not
   * start, stay on the poster with no console error and report EVERY
   * remaining `ended` the plan still owes — the machine otherwise waits for
   * ends that can never come, so the timeline would dead-end on an
   * unplayable video. A play() that a later pause or start superseded
   * (`startToken`) was not refused and owes nothing: a menu's hold that
   * pauses the element while its play() is pending makes the engine
   * reject it with an AbortError (WebKit and Chrome), as the first load's
   * Esc screen does to a counted video opened by `#start=`, and the
   * resume plays every pass (docs/plan.md Phase 50 item 3).
   */
  function playVideo(
    element: HTMLVideoElement,
    plan: VideoPlan,
    fromPaused = false,
  ): void {
    if (held) return; // `setPaused(false)` starts it
    startToken += 1;
    const wait =
      fromPaused && element.paused && startDelay !== null
        ? startDelay(element)
        : 0;
    if (wait > 0) {
      const token = startToken;
      setTimeout(() => {
        if (
          token === startToken &&
          !held &&
          video === element &&
          videoPlan === plan
        ) {
          playVideo(element, plan);
        }
      }, wait);
      return;
    }
    const generation = videoGeneration;
    const token = startToken;
    element.play().catch(() => {
      if (
        token !== startToken ||
        generation !== videoGeneration ||
        videoPlan !== plan
      ) {
        return;
      }
      while (videoEndedCount < plan.reportEnds) {
        if (!reportEnd(plan)) return;
      }
    });
  }

  /**
   * Apply a mode to the reused element without touching its source. On a
   * fresh item entry the element seeks to the plan's `startSeconds` before
   * playing (stills hold that same frame); an advance within a chain lands
   * on the SAME item and is only a mode flip (once -> forever), so the
   * video keeps playing forward from where it is — never re-seeked on a
   * text advance (docs/plan.md Phase 9c). A change of `segment` (a step,
   * or the segment cleared) seeks once to the new plan's start: the
   * segment's, or the item's own (docs/plan.md Phase 49). `playOn`: the
   * video plays on from the item before (docs/content-format.md, "Playing
   * on"), where it is, sought only to its own time; its passes count
   * afresh from here,
   * the one under way the first.
   */
  function applyVideoMode(
    element: HTMLVideoElement,
    item: VideoItem,
    mode: PlaybackMode,
    freshEntry: boolean,
    segment: number | null,
    playOn = false,
  ): void {
    const stepped = segment !== videoSegment;
    videoMode = mode;
    videoSegment = segment;
    videoPlan = videoPlanFor(
      item,
      mode,
      hasRVFC(element),
      segment === null ? undefined : item.segments?.[segment],
    );
    videoEndedCount = 0; // every (re)start counts its passes afresh
    videoPasses = 0;
    fileEndDone = false;
    element.style.display = "";
    if (mode === "still") {
      // Poster still: paused at the range start, the poster attribute and
      // the CSS background beneath the frame keep the poster painted.
      stopRangeWatch();
      startToken += 1;
      element.pause();
      seekTo(element, videoPlan.startSeconds);
      tellVideo({
        element,
        plays: false,
        pass: () => null,
        restart: () => undefined,
      });
      return;
    }
    // A start on a video held at its file's end (a segment stepped to from
    // a counted video's last pass) plays once its seek lands.
    const ended = element.ended;
    if (!playOn && (freshEntry || mode === "loop-once" || stepped)) {
      seekTo(element, videoPlan.startSeconds);
    }
    // Heard before it plays: its sound may hold its start back.
    tellVideo({
      element,
      plays: true,
      pass: () => passOf(item),
      restart: () => restartPass(element, item),
    });
    if (ended) playOnceLanded(element, videoPlan, true);
    else playVideo(element, videoPlan, true);
    if (playOn) {
      // Sought where it stands, after its move in the page (`liftVideo`):
      // WebKit stops the time of a video that has had a
      // requestVideoFrameCallback once it is moved in the page, though it
      // reads as playing, with no event (the WebKit driver, macOS 27.2,
      // 2026-12-09); a seek to its own time sets it going again. Its
      // sound, as near as that, stays where it is (audio.ts
      // `videoSought`).
      seekTo(element, element.currentTime, true);
    }
    startRangeWatch(element);
  }

  /** `StageVideo.pass` for `item`, from the plan and the passes reported. */
  function passOf(item: VideoItem): ReturnType<StageVideo["pass"]> {
    const plan = videoPlan;
    if (plan === null || videoMode === "still") return null;
    const wraps =
      plan.reportEnds > 0
        ? videoEndedCount + 1 < plan.reportEnds
        : plan.holdAfter === undefined || videoPasses + 1 < plan.holdAfter;
    return {
      end: Math.min(
        plan.endSeconds ?? item.durationSeconds,
        item.durationSeconds,
      ),
      restart: wraps ? plan.loopStartSeconds : null,
    };
  }

  /** `StageVideo.restart` for `item` on `element`, while it is the one playing. */
  function restartPass(element: HTMLVideoElement, item: VideoItem): void {
    const plan = videoPlan;
    const pass = passOf(item);
    if (video !== element || plan === null || held || pass === null) return;
    if (pass.restart === null || element.paused) return;
    passBoundary(element, plan, pass.restart);
  }

  /**
   * `onText`: the cursor is on a `text` item after the video. A video that
   * holds its last frame (`holdLastFrame`) plays its passes from its own
   * item on beneath its lines and holds at the end (`VideoPlan.holdAfter`);
   * a line reached with no run of it under way (a still before, a reload,
   * a route entry), and every still of its lines, shows its `lastFrame`
   * and plays nothing, as the passes have long played out
   * (docs/content-format.md, "Text items"); without a `lastFrame` (a
   * folder the validator refuses) its poster. `carry`: the item whose
   * media it plays on (`playsOn`): a plain video takes in the video
   * lifted out for it (`carried`), a layered one the playing video as
   * its stack goes in (`commitLayered`).
   */
  function showVideo(
    item: VideoItem,
    mode: PlaybackMode,
    activeSegment: number | null,
    onText: boolean,
    transition: Transition | null = null,
    carry: string | null = null,
  ): void {
    // Layers draw over the video, its poster and its held last frame
    // (docs/plan.md Phase 65 item 2).
    const layers = usableLayers(item);
    const stacked = isLayered(item);
    const playOn = carried !== null && !stacked && mode !== "still";
    if (!playOn) dropCarried();
    if (onText && holdsLastFrame(item)) {
      const live =
        playOn ||
        (mode !== "still" &&
          drawnVideoItem === item.id &&
          drawnVideoSrc === item.file &&
          videoMode !== null &&
          videoMode !== "still");
      if (!live && item.lastFrame !== undefined) {
        const still = videoStillFrame(item, true);
        if (stacked) {
          showStillStack(item, layers, still, transition);
        } else {
          showImage(picture(still));
        }
        return;
      }
      // No `lastFrame` (a folder the validator refuses): its poster.
      if (!live) mode = "still";
    }
    // A still holds the item's own start whatever segment is active.
    const segment =
      mode !== "still" &&
      activeSegment !== null &&
      item.segments?.[activeSegment] !== undefined
        ? activeSegment
        : null;
    if (stacked) {
      showStackedVideo(item, layers, mode, segment, transition, carry);
      return;
    }
    stopAnimation();
    dropNotice();
    dropLayered();
    hideImage();
    if (playOn && carried !== null) {
      // The video lifted out plays on as the stage's own (`ensureVideo`).
      video = carried;
      carried = null;
      video.id = "visual-video";
      video.className = "visual";
    }
    const newSource = drawnVideoSrc !== item.file;
    // A new file (or the first video after a picture) gets a fresh element;
    // the same file keeps its element (`retireVideo`).
    if (newSource) retireVideo();
    const element = ensureVideo();
    const freshEntry = newSource || drawnVideoItem !== item.id;
    if (newSource) {
      videoGeneration += 1;
      element.src = item.file;
      drawnVideoSrc = item.file;
    }
    if (freshEntry) {
      // The item's poster is the frame at ITS startSeconds — two items may
      // share one file at different ranges, so it is repainted per entry.
      // Set in the same task as the element is added, so the stage never
      // paints it without its poster.
      drawnVideoItem = item.id;
      drawnVideoPoster = item.poster;
      paintPoster(element, picture(item.poster));
      element.style.backgroundSize = "contain";
      element.style.backgroundRepeat = "no-repeat";
      element.style.backgroundPosition = "center";
      applyVideoMode(element, item, mode, !playOn, segment, playOn);
      return;
    }
    if (videoMode !== mode || videoSegment !== segment) {
      applyVideoMode(element, item, mode, false, segment);
    }
  }

  /**
   * `poster` as the video element's poster, and as its CSS background:
   * painted instantly while the file loads or while autoplay is pending,
   * so the first frame is never a blank.
   */
  function paintPoster(element: HTMLVideoElement, poster: string): void {
    element.poster = poster;
    warmFile(poster); // first paint is the poster: same img decode path
    element.style.backgroundImage = `url("${poster}")`;
  }

  /**
   * A stack's video fills the stage box (`object-fit: fill`, index.html),
   * and so does the poster painted beneath its frames.
   */
  function fillPoster(element: HTMLVideoElement): void {
    element.style.backgroundSize = "100% 100%";
    element.style.backgroundRepeat = "no-repeat";
  }

  function hideVideo(): void {
    if (video === null) return;
    tellVideo(null);
    stopRangeWatch();
    startToken += 1;
    video.pause();
    video.style.display = "none";
    drawnVideoSrc = null;
    drawnVideoItem = null;
    drawnVideoPoster = null;
    videoMode = null;
    videoSegment = null;
    videoPlan = null;
    videoEndedCount = 0;
    videoGeneration += 1; // retire any pending autoplay fallback
  }

  // --- transitions (docs/content-format.md "Transitions") -----------------
  //
  // A transition hands the picture on screen (its `<img>` or `<video>`,
  // never a copy) out of the layer as the OUTGOING element and draws the
  // new item on fresh elements as always, so the new item's first paint
  // costs what a cut's does. The outgoing element is taken out of the
  // stage's flex flow (absolute, in the same box) under the incoming one
  // (positioned, later in the stage), or over it (`z-index`, the stage a
  // stacking context) where the old picture moves off the new, and both
  // play the plan's animations (render/transition.ts `transitionPlan`) with
  // the Web Animations API: opacity and transform on the compositor, and a
  // clip that keeps a moving picture inside the stage. A dissolve ramps the
  // incoming from 0 to 1 over the outgoing, which stays at 1; a fade to
  // black ramps the outgoing to 0 over the black stage, holds, then ramps
  // the incoming in; a fade through a colour, and every fade after an
  // array's first step, lays a veil of the colour (`.visual-veil`, over
  // both, the stage's size) that comes and goes. The outgoing video pauses
  // on its frame, a video's poster as background included; an incoming
  // video plays at once under its animation. At the end, or when a key, a
  // pointer press, a wheel notch, an arrival that is not reading on, skip
  // or a menu's hold ends it early, the animations are cancelled (the
  // incoming is whole and in place), the veils go and the outgoing element
  // goes: a video released as `retireVideo` does, an image dropped so its
  // decoded bitmap is no longer held by it.

  // The ramps end within a frame or two of their timer; this much later
  // the outgoing element goes, so the timer never cuts a ramp short.
  const TRANSITION_END_SLACK_MS = 50;

  interface TransitionRun {
    /** The visual item the transition brings in. */
    itemId: string;
    incoming: HTMLElement;
    /** The picture going out, and the `<video>` it plays, if any. */
    outgoing: { element: HTMLElement; video: HTMLVideoElement | null } | null;
    animations: Animation[];
    /** A fade's colour laid over both pictures (`TransitionPlan.veils`). */
    veils: HTMLElement[];
    /** A mask, tile or pixellation drawn on canvases (render/masks.ts). */
    canvas: CanvasRun | null;
    timer: ReturnType<typeof setTimeout>;
    /** `performance.now()` at its start, to tell its own key from a later one. */
    startedAt: number;
  }

  let run: TransitionRun | null = null;
  // The visual item last drawn (a text item's stack over a picture,
  // render/layers.ts `stackItem`, included), its id, and the arrival it
  // was drawn for.
  let shownVisualId: string | null = null;
  let shownVisual: Item | undefined;
  let lastArrival = 0;
  let reducedMotionQuery: MediaQueryList | null | undefined;

  function reducedMotion(): boolean {
    if (reducedMotionQuery === undefined) {
      reducedMotionQuery =
        doc.defaultView?.matchMedia?.("(prefers-reduced-motion: reduce)") ??
        null;
    }
    return reducedMotionQuery?.matches === true;
  }

  /**
   * Hands the visible `<img>` or `<video>` out of the layer, still in the
   * stage, for a transition to draw under the incoming picture; the next
   * draw makes fresh elements. A hidden `<img>` behind a video goes too,
   * so the incoming element is always the newest in the stage.
   */
  /**
   * The stage's video, paused on its frame, handed out of the layer: the
   * next video draw makes a fresh element.
   */
  function detachVideo(element: HTMLVideoElement): void {
    tellVideo(null);
    stopRangeWatch();
    startToken += 1;
    element.pause();
    element.removeEventListener("ended", onVideoEnded);
    element.removeEventListener("timeupdate", onTimeUpdate);
    video = null;
    drawnVideoSrc = null;
    drawnVideoItem = null;
    drawnVideoPoster = null;
    videoMode = null;
    videoSegment = null;
    videoPlan = null;
    videoEndedCount = 0;
    videoGeneration += 1; // retire any pending autoplay fallback
  }

  function takeOutgoing(
    next: Item | undefined = undefined,
    leave = false,
  ): TransitionRun["outgoing"] {
    stopAnimation();
    if (layered !== null) {
      // The whole stack goes out as one picture, the video it plays paused
      // on its frame; its background gives up `#visual-image` (or
      // `#visual-video`) to the incoming one. Its parts that leave play
      // their leave tracks on it meanwhile.
      const gone = layered;
      layered = null;
      const leaving = leave ? leavingParts(gone, next) : null;
      if (leaving !== null) startLeave(gone, leaving, true);
      let hosted: HTMLVideoElement | null = null;
      if (video !== null && video === gone.background) {
        hosted = video;
        detachVideo(hosted);
      }
      if (image !== null && image === gone.background) {
        image = null;
        drawnFile = null;
      }
      gone.background.id = "";
      return { element: gone.element, video: hosted };
    }
    if (liftedStill !== null) {
      // The frame of a video that plays on in the incoming picture.
      const element = liftedStill;
      liftedStill = null;
      dropImage();
      return { element, video: null };
    }
    if (video !== null && drawnVideoSrc !== null) {
      const element = video;
      detachVideo(element);
      dropImage();
      return { element, video: element };
    }
    if (
      image !== null &&
      drawnFile !== null &&
      image.style.display !== "none"
    ) {
      const element = image;
      image = null;
      drawnFile = null;
      return { element, video: null };
    }
    return null;
  }

  function releaseOutgoing(outgoing: TransitionRun["outgoing"]): void {
    if (outgoing === null) return;
    const { element } = outgoing;
    stopRuns(stackOf.get(element));
    if (outgoing.video !== null) {
      const v = outgoing.video;
      v.pause();
      v.removeAttribute("src");
      v.load();
    }
    element.remove();
  }

  function onTransitionInput(event: Event): void {
    // The key that started the transition (its arrival came in its own
    // dispatch, after this listener or before it) does not end it.
    if (run === null) return;
    if (typeof event.timeStamp === "number" && event.timeStamp < run.startedAt)
      return;
    endTransition();
  }

  const INPUT_EVENTS = ["keydown", "pointerdown", "wheel"] as const;

  function startTransition(
    itemId: string,
    transition: Transition,
    outgoing: TransitionRun["outgoing"],
  ): void {
    const incoming: HTMLElement | null =
      layered !== null
        ? layered.element
        : video !== null && drawnVideoSrc !== null
          ? video
          : image !== null && drawnFile !== null
            ? image
            : null;
    if (incoming === null || typeof incoming.animate !== "function") {
      releaseOutgoing(outgoing); // a notice, or no animation: a cut
      return;
    }
    const box = transitionBox(incoming);
    const plan = transitionPlan(transition, box);
    if (plan.totalMs <= 0) {
      releaseOutgoing(outgoing); // no step this player can draw: a cut
      return;
    }
    let canvas: CanvasRun | null = null;
    if (plan.canvas !== null) {
      // A mask, tile or pixellation (render/masks.ts): drawn on canvases
      // over both pictures, or a cut where this browser cannot draw it or
      // its mask picture has not decoded.
      const step = plan.canvas;
      canvas = startCanvasStep({
        doc,
        stage,
        box,
        step,
        stageSize: stageSize(),
        old: outgoing === null ? null : painterOf(outgoing.element),
        incoming: painterOf(incoming),
        maskImage:
          step.kind === "mask" && "file" in step.mask
            ? decodedMask(step.mask.file)
            : null,
      });
      if (canvas === null) {
        releaseOutgoing(outgoing);
        return;
      }
    }
    if (outgoing !== null) {
      const { element } = outgoing;
      element.id = "visual-outgoing";
      element.style.position = "absolute";
      element.style.top = "0";
      element.style.left = "0";
      // Above the incoming picture for a slideaway, an iris closing and a
      // zoom out; the stage is a stacking context, so this stays in it.
      if (plan.outgoingOnTop) element.style.zIndex = "1";
    }
    incoming.style.position = "relative";
    const play = (element: HTMLElement, step: StepAnimation): Animation =>
      element.animate(step.keyframes as Keyframe[], { ...step.options });
    const animations = plan.incoming.map((step) => play(incoming, step));
    if (outgoing !== null) {
      for (const step of plan.outgoing) {
        animations.push(play(outgoing.element, step));
      }
    }
    const veils: HTMLElement[] = [];
    for (const veil of plan.veils) {
      const element = doc.createElement("div");
      element.className = "visual-veil";
      element.style.position = "absolute";
      element.style.left = `${box.stage.x}px`;
      element.style.top = `${box.stage.y}px`;
      element.style.width = `${box.stage.width}px`;
      element.style.height = `${box.stage.height}px`;
      element.style.background = veil.color;
      element.style.opacity = "0";
      element.style.zIndex = "2";
      element.style.pointerEvents = "none";
      stage.append(element);
      veils.push(element);
      animations.push(play(element, veil.animation));
    }
    run = {
      itemId,
      incoming,
      outgoing,
      animations,
      veils,
      canvas,
      timer: setTimeout(endTransition, plan.totalMs + TRANSITION_END_SLACK_MS),
      startedAt: now(),
    };
    for (const type of INPUT_EVENTS) {
      doc.addEventListener(type, onTransitionInput, {
        capture: true,
        passive: true,
      });
    }
  }

  /**
   * What a canvas transition (render/masks.ts) draws of `element`, a
   * picture on the stage or going out: a layered stack at the manifest's
   * size, its parts as they stand (render/layers.ts `drawStack`); an
   * `<img>`, a `<video>`'s frame or a still `<canvas>` at its own size;
   * each painting nothing while it has nothing decoded.
   */
  function painterOf(element: HTMLElement): Painter | null {
    const built = stackOf.get(element);
    if (built !== undefined) {
      const size = stageSize();
      const stack: LayeredPicture = {
        kind: "layers",
        ...size,
        parts: built.parts,
      };
      return {
        ...size,
        paint(ctx, x, y, w, h) {
          ctx.save();
          ctx.translate(x, y);
          drawStack(ctx, stack, w, h);
          ctx.restore();
        },
      };
    }
    const tag = element.tagName;
    if (tag === "CANVAS") {
      const still = element as HTMLCanvasElement;
      if (still.width <= 0 || still.height <= 0) return null;
      return {
        width: still.width,
        height: still.height,
        paint: (ctx, x, y, w, h) => ctx.drawImage(still, x, y, w, h),
      };
    }
    if (tag !== "IMG" && tag !== "VIDEO") return null;
    const media = element as HTMLImageElement | HTMLVideoElement;
    const own =
      tag === "VIDEO"
        ? {
            width: (media as HTMLVideoElement).videoWidth,
            height: (media as HTMLVideoElement).videoHeight,
          }
        : {
            width: (media as HTMLImageElement).naturalWidth,
            height: (media as HTMLImageElement).naturalHeight,
          };
    const size = own.width > 0 && own.height > 0 ? own : stageSize();
    return {
      ...size,
      paint(ctx, x, y, w, h) {
        if (paintable(media)) ctx.drawImage(media, x, y, w, h);
      },
    };
  }

  /**
   * The mask picture `file` decoded ahead (`upcomingVisualFiles`), or
   * null when it has not decoded: it is fetched for next time, and this
   * transition cuts.
   */
  function decodedMask(file: string): HTMLImageElement | null {
    const held = masks.get(file);
    if (held?.complete && held.naturalWidth > 0) return held;
    warmMask(file);
    return null;
  }

  // The mask pictures decoded ahead (`upcomingMasks`), oldest first, apart
  // from the pictures' warm list so a run of pictures never evicts one.
  const masks = new Map<string, HTMLImageElement>();
  const MASKS_HELD = 4;

  function warmMask(file: string): void {
    const held = masks.get(file);
    masks.delete(file);
    if (held !== undefined) {
      masks.set(file, held);
      return;
    }
    const img = doc.createElement("img");
    img.src = file;
    if (typeof img.decode === "function") img.decode().catch(() => undefined);
    masks.set(file, img);
    while (masks.size > MASKS_HELD) {
      const oldest = masks.keys().next().value;
      if (oldest === undefined) break;
      masks.delete(oldest);
    }
  }

  /**
   * Where a transition draws (render/transition.ts `TransitionBox`): the
   * stage element's box, which every picture's element fills, and the
   * incoming picture contain-fitted in it: a layered stack's stage (the
   * manifest's size), else the picture's own size where it is known
   * (render/fit.ts: a picture's aspect is its own), else the manifest's.
   */
  function transitionBox(incoming: HTMLElement): TransitionBox {
    const width = stage.clientWidth || 0;
    const height = stage.clientHeight || 0;
    let size = stageSize();
    if (layered === null || incoming !== layered.element) {
      const media = incoming as Partial<HTMLImageElement & HTMLVideoElement>;
      const own = {
        width: media.naturalWidth ?? media.videoWidth ?? 0,
        height: media.naturalHeight ?? media.videoHeight ?? 0,
      };
      if (own.width > 0 && own.height > 0) size = own;
    }
    return {
      width,
      height,
      stage: containFit(size.width, size.height, width, height),
    };
  }

  /** Ends the transition under way, if any: the new picture shows whole. */
  function endTransition(): void {
    if (run === null) return;
    const ending = run;
    run = null;
    clearTimeout(ending.timer);
    for (const type of INPUT_EVENTS) {
      doc.removeEventListener(type, onTransitionInput, { capture: true });
    }
    for (const animation of ending.animations) animation.cancel();
    for (const veil of ending.veils) veil.remove();
    ending.canvas?.stop();
    ending.incoming.style.position = "";
    releaseOutgoing(ending.outgoing);
  }

  function modeNow(state: MachineState): PlaybackMode {
    return playbackModeFor(
      manifest.items[state.cursor],
      manifest.items[state.cursor + 1],
      state.skipping,
      state.transition,
      state.cursor,
      state.frontier,
      state.skipVideo === true,
    );
  }

  /**
   * Draws `item`; a layered item brings its stack in through `transition`
   * (null: a cut) once it has decoded, taking the outgoing picture then.
   */
  function draw(
    item: Item,
    state: MachineState,
    transition: Transition | null,
    carry: string | null = null,
  ): void {
    const mode = modeNow(state);
    const onText = manifest.items[state.cursor]?.type === "text";
    if (wholeOn === "still") {
      // A skip shows one picture of each item, a video's too: no `<video>`
      // is made for a poster gone in a moment.
      const still = skipStill(item, onText, isBlank);
      if (still !== null) {
        if (isLayered(item)) {
          showStillStack(item, usableLayers(item), still, null);
        } else showImage(picture(still));
        return;
      }
    }
    switch (item.type) {
      case "image": {
        const layers = usableLayers(item);
        if (isLayered(item)) {
          showStillStack(item, layers, item.file, transition);
        } else {
          showImage(picture(item.file));
        }
        return;
      }
      case "animation": {
        const layers = usableLayers(item);
        if (isLayered(item)) {
          showStackedAnimation(item, layers, mode, onText, transition, carry);
        } else {
          showAnimation(item, mode, onText);
        }
        return;
      }
      case "video":
        showVideo(
          item,
          mode,
          state.segment?.index ?? null,
          onText,
          transition,
          carry,
        );
        return;
      case "text":
        // Unreachable for a valid manifest: visualIndex() resolves a `text`
        // item to its earlier media. Guard so a bad folder shows a label
        // rather than a blank screen.
        showNotice("placeholder", t("visual.placeholder", { id: item.id }));
        return;
    }
  }

  // --- a picture whole or not yet (docs/plan.md Phase 69 items 4 and 4c) --
  //
  // A picture not decoded is never drawn over the one before: WebKit paints
  // nothing in its place, so the stage's black, and Chrome does so where the
  // `<img>` was hidden (behind a video), and shows nothing of a transition
  // into it. The one before stays on screen until the next has decoded
  // (`awaited`), with its line and `data-item` (`stackPending`); then the
  // next goes in as it would have, its transition, motion, frames or video
  // starting then. A stack waits by itself (`showStack`). A picture decoded
  // ahead (`preloadUpcoming`), as at any ordinary pace, goes in at once, and
  // so does one with nothing before it on screen. A later step gives the
  // wait up for the item it reaches; its picture goes on decoding, warm.
  // A flip-book's later frames wait frame by frame (`whenWhole`, item 4d).
  //
  // A skip shows each picture for a moment, so what a cut leaves to the next
  // frame or two would be all the reader sees of it: a picture not decoded
  // (WebKit paints nothing in its place, so the stage's black), a motion at
  // its start (a fade-in's nothing). So a picture a skip step brings is
  // drawn only once every file of it has decoded (`skipFiles`, held by
  // `warmFile`), the one before it staying meanwhile; it goes in still and
  // whole (`standWhole`); and the machine, which moves the burst on, hears
  // when it has been painted (`notePainted`). A blank picture with no line
  // is not drawn at all. The burst's last picture is waited for in the same
  // way, and then plays on from where it stands.

  // A picture still decoding, as last asked for.
  let awaited: {
    item: Item;
    state: MachineState;
    arrival: Arrival | undefined;
    timer: ReturnType<typeof setTimeout>;
  } | null = null;
  // Since when the screen has waited for a picture (`performance.now()`):
  // steps made meanwhile do not start `PICTURE_WAIT_MS` again, so however
  // slow the decoding the screen is never further behind the reader.
  let waitingSince: number | null = null;
  // The skip is on a blank picture: the one before it stays on screen.
  let passedBlank = false;
  // A skip's picture went in and has not been painted; `paints` tells its
  // own signal from an earlier one's.
  let unpainted = false;
  let paints = 0;
  // Whether a picture is all black, by the path drawn: undefined until it has
  // been looked at, once decoded (`lookAt`); null: the page may not read it.
  const blanks = new Map<string, boolean | null | undefined>();
  // The page may read none (`isBlack`): no more are looked at.
  let unreadable = false;

  /**
   * Known to be all black. A picture asked about for the first time is looked
   * at as soon as it has decoded, before it counts as ready to draw.
   */
  const isBlank: BlankPicture = (path) => {
    if (unreadable) return false;
    const file = picture(path);
    if (!blanks.has(file)) {
      blanks.set(file, undefined);
      const entry = warm.get(file);
      if (entry?.ready === true) lookAt(file, entry);
    }
    return blanks.get(file) === true;
  };

  /** Whether item `index` shows nothing: blank, with no line. */
  function blankItem(index: number): boolean {
    if (!mayPass(manifest.items, index)) return false;
    const still = skipStill(manifest.items[index], false, isBlank);
    return still !== null && isBlank(still);
  }

  /**
   * A skip's picture went in, in this task: `onSkipPainted` once the frame
   * that shows it has been drawn, a message posted from that frame's
   * callback being heard after it. A hidden page draws none.
   */
  function notePainted(): void {
    const at = Date.now();
    paints += 1;
    const paint = paints;
    const painted = (): void => {
      if (paint !== paints) return;
      unpainted = false;
      options.onSkipPainted?.(at);
    };
    unpainted = true;
    const raf = globalThis.requestAnimationFrame;
    if (typeof raf !== "function" || doc.hidden) {
      queueMicrotask(painted);
      return;
    }
    raf(() => {
      const channel = new MessageChannel();
      channel.port1.onmessage = () => {
        channel.port1.close();
        painted();
      };
      channel.port2.postMessage(null);
    });
  }

  function forgetAwaited(): void {
    if (awaited !== null) clearTimeout(awaited.timer);
    awaited = null;
    passedBlank = false;
  }

  /** A skip brought `state`, one that plays no video. */
  function skipped(state: MachineState, arrival: Arrival | undefined): boolean {
    return (
      state.skipVideo !== true && (state.skipping || arrival?.kind === "skip")
    );
  }

  /** The files `item` goes in with that must have decoded before it does. */
  function entryFiles(
    item: Item,
    state: MachineState,
    arrival: Arrival | undefined,
  ): string[] {
    const fresh = item.id !== shownVisualId;
    const onText = manifest.items[state.cursor]?.type === "text";
    if (skipped(state, arrival)) {
      return fresh ? skipFiles(item, onText, picture, isBlank) : [];
    }
    if (
      isLayered(item) || // its stack waits (`stageDecoded`)
      shownVisual === undefined || // nothing before it to keep
      carriesOn(item, state, arrival)
    ) {
      return [];
    }
    const still = entryPicture(item, modeNow(state), onText);
    if (still === null) return [];
    const file = picture(still);
    // The item on screen changes its picture only as a still: an animation's
    // held last frame, another language's picture.
    const redrawn =
      drawnFile !== null &&
      drawnFile !== file &&
      animation === null &&
      image !== null &&
      image.style.display !== "none";
    return fresh || redrawn ? [file] : [];
  }

  /** Draws `item` once its picture has decoded, or keeps the one before. */
  function updateWhole(
    item: Item,
    state: MachineState,
    arrival: Arrival | undefined,
  ): void {
    if (awaited !== null && awaited.item === item) {
      awaited.state = state; // still decoding: it goes in as now asked
      awaited.arrival = arrival;
      return;
    }
    forgetAwaited();
    const skip = skipped(state, arrival);
    const waits = entryFiles(item, state, arrival)
      .map(warmFile)
      .filter((entry) => !(entry.late || (skip ? entry.ready : entry.whole)));
    if (waits.length > 0) {
      waitingSince ??= now();
      cancelPending(); // a stack never goes in under another item's line
      const goIn = (): void => {
        if (awaited !== wait) return;
        const { state: asked, arrival: by } = wait;
        forgetAwaited();
        updateWhole(item, asked, by);
        if (awaited === null && pending === null && !passedBlank) {
          options.onStackDrawn?.();
        }
      };
      const wait = {
        item,
        state,
        arrival,
        // As a stack's: past it the picture draws when it arrives.
        timer: setTimeout(
          () => {
            for (const entry of waits) entry.late = true;
            goIn();
          },
          skip ? STACK_WAIT_MS : waitingSince + PICTURE_WAIT_MS - now(),
        ),
      };
      awaited = wait;
      void Promise.all(waits.map((entry) => entry.decoded)).then(goIn);
      return;
    }
    waitingSince = null;
    const fresh = item.id !== shownVisualId;
    if (skip && fresh && state.skipping && blankItem(state.cursor)) {
      passedBlank = true;
      paints += 1;
      unpainted = false;
      const at = Date.now();
      queueMicrotask(() => {
        if (passedBlank) options.onSkipPainted?.(at);
      });
      return;
    }
    drawUpdate(item, state, arrival);
    if (skip && fresh && state.skipping && pending === null) notePainted();
  }

  /**
   * Whether `item`, a video or an animation, plays on from the media on
   * screen (docs/content-format.md, "Playing on").
   */
  function carriesOn(
    item: Item | undefined,
    state: MachineState,
    arrival: Arrival | undefined,
  ): boolean {
    // Items by id are looked up only for an item that may play on.
    return (
      (item?.type === "video" || item?.type === "animation") &&
      item.continues === true &&
      playsOn({
        visual: item,
        shown: shownVisual,
        arrival,
        lastArrival,
        skipping: state.skipping,
      })
    );
  }

  /** `VisualLayer.update` for a picture that need not wait. */
  function drawUpdate(
    item: Item | undefined,
    state: MachineState,
    arrival: Arrival | undefined,
  ): void {
    // A skip runs no transition: the masks wait for where it stops.
    if (!state.skipping) {
      for (const file of upcomingMasks(
        manifest.items,
        state.cursor,
        PRELOAD_AHEAD,
      )) {
        warmMask(file);
      }
    }
    const fresh = arrival !== undefined && arrival.number !== lastArrival;
    // Motion (docs/content-format.md, "Motion"): reading on lets the
    // picture's motion go on and the stack before leave; any other fresh
    // arrival starts the motion on screen again and ends the leaves.
    // A picture a skip brings stands whole, and plays on from there where
    // the burst stops (`standWhole`).
    const stood = layered?.whole === "still" && item?.id === shownVisualId;
    wholeOn =
      state.skipVideo === true
        ? null
        : state.skipping
          ? "still"
          : arrival?.kind === "skip" || (stood && !fresh)
            ? "on"
            : null;
    const restart =
      wholeOn === null && motionRestarts(arrival, lastArrival, state.skipping);
    motionOn = readOn(arrival, lastArrival, state.skipping);
    leaveOn = motionOn && !held && !reducedMotion();
    drawing = item;
    if (restart || wholeOn !== null) endLeaving();
    const committed = commits;
    // A transition under way ends on any other picture, on skip, and on
    // an arrival that is not reading on; reading on over the same
    // picture (a line of its text chain) leaves it running.
    if (
      run !== null &&
      (item?.id !== run.itemId ||
        state.skipping ||
        (fresh && arrival.kind !== "read"))
    ) {
      endTransition();
    }
    // A stack still decoding brings in its transition only while reading
    // on: skip, a menu's hold or another kind of arrival cuts it in.
    if (
      pending !== null &&
      (state.skipping || held || (fresh && arrival.kind !== "read"))
    ) {
      pending.transition = null;
    }
    // Nor does it play on (docs/content-format.md, "Playing on"), nor
    // its motion, nor does the stack before leave.
    if (
      pending !== null &&
      (state.skipping || (fresh && arrival.kind !== "read"))
    ) {
      pending.carry = null;
      pending.motionOn = false;
      pending.leave = false;
    }
    const carry = carriesOn(item, state, arrival) ? shownVisualId : null;
    const transition = transitionFor({
      visual: item,
      cursorItem: manifest.items[state.cursor],
      shownId: shownVisualId,
      arrival,
      lastArrival,
      skipping: state.skipping,
      reducedMotion: reducedMotion(),
      held,
    });
    if (arrival !== undefined) lastArrival = arrival.number;
    const settle = (): void => {
      // A stack that stayed on screen starts its motion again on any
      // arrival but reading on.
      if (wholeOn !== null && commits === committed && layered !== null) {
        standWhole(layered, wholeOn);
      }
      if (restart && commits === committed && layered !== null) {
        layered.whole = null;
        for (const run of layered.runs) run?.restart();
        for (const run of innerRuns(layered)) run.restart();
        for (const node of nodesOf(layered.layers)) {
          if (node.play === null) continue;
          stopPlay(node);
          startPlay(node, null);
        }
      }
      raiseLeaving();
      motionOn = false;
      leaveOn = false;
      wholeOn = null;
    };
    if (item === undefined) {
      shownVisualId = null;
      shownVisual = undefined;
      showNotice("empty-state", emptyStateNoticeText(manifest.items.length));
      settle();
      return;
    }
    if (transition === null) {
      if (carry !== null && !isLayered(item)) liftFor(item, carry, false);
      draw(item, state, null, carry);
      settleCarry();
      shownVisualId = item.type === "text" ? null : item.id;
      shownVisual = item.type === "text" ? undefined : item;
      settle();
      return;
    }
    if (isLayered(item)) {
      // Its outgoing picture is taken once the stack has decoded.
      draw(item, state, transition, carry);
      shownVisualId = item.id;
      shownVisual = item;
      settle();
      return;
    }
    // Playing on, the picture going out shows the frame it is at.
    const through = carry === null || liftFor(item, carry, true);
    const outgoing = takeOutgoing(item, leaveOn);
    draw(item, state, null, carry);
    settleCarry();
    shownVisualId = item.id;
    shownVisual = item;
    if (through) startTransition(item.id, transition, outgoing);
    else releaseOutgoing(outgoing);
    settle();
  }

  return {
    update(item, state, arrival) {
      if (state.passed === true) return;
      if (item !== undefined) {
        updateWhole(item, state, arrival);
        return;
      }
      forgetAwaited();
      waitingSince = null;
      drawUpdate(item, state, arrival);
    },

    preloadUpcoming(cursor) {
      // Warm what the reader is most likely to enter next, in array order
      // (see `upcomingVisualFiles`). Repeat calls on the same cursor are
      // LRU touches, not refetches, so the caller can fire on every idle.
      // Past a run of timed items too, to the stop after it: they move on
      // by themselves, as fast as a frame each.
      const files = upcomingVisualFiles(
        manifest.items,
        cursor,
        PRELOAD_AHEAD + timedRunAfter(manifest.items, cursor),
        picture,
      );
      const playing = stageFiles();
      warmCap = Math.max(PRELOAD_CAP, files.length + playing.length + 1);
      for (const file of [...playing, ...files]) warmFile(file);
      warmRoutePictures(cursor);
    },

    preloadSkip(cursor) {
      const files = upcomingSkipFiles(
        manifest.items,
        cursor,
        PRELOAD_AHEAD,
        picture,
        isBlank,
      );
      warmCap = Math.max(
        PRELOAD_CAP,
        files.length + (layered?.parts.length ?? 1),
      );
      for (const file of files) warmFile(file);
      warmRoutePictures(cursor);
    },

    skipStage: {
      coming: () => awaited !== null || pending !== null || unpainted,
      blank: blankItem,
    },

    currentVisual() {
      // Exactly one surface is visible at a time: showVideo hides the <img>
      // and showImage/showAnimation/showNotice hide the <video>; a stack
      // (`showStack`) drops both, or hosts the frames or the video it
      // draws, and every other draw drops it. A picture or a stack still
      // awaited is not the one on screen, which would be another item's
      // thumbnail.
      if (awaited !== null || pending !== null) return null;
      if (layered !== null) {
        return { kind: "layers", ...stageSize(), parts: layered.parts };
      }
      if (video !== null && drawnVideoSrc !== null) return video;
      if (
        image !== null &&
        drawnFile !== null &&
        image.style.display !== "none"
      ) {
        return image;
      }
      return null;
    },

    setPaused(paused) {
      if (held === paused) return;
      held = paused;
      if (paused) {
        endTransition();
        endLeaving();
        if (pending !== null) {
          pending.transition = null;
          pending.leave = false;
        }
      }
      // A menu's hold stops the motion's clock; its end plays on.
      const moving = layered === null ? [] : innerRuns(layered);
      for (const run of [...(layered?.runs ?? []), ...moving]) {
        if (paused) run?.pause();
        else if (layered?.whole !== "still") run?.resume();
      }
      if (video === null || videoPlan === null || videoMode === "still") {
        return;
      }
      if (paused) {
        startToken += 1;
        video.pause();
      } else if (passesDone(videoPlan)) {
        // Held at its end it stays held: play() on the ended element
        // replayed the whole file from 0 in WebKit (Phase 50 item 5).
      } else {
        // WebKit can run a video on from up to 0.2 s past the time it
        // reported while held (twice in four resumes, macOS 27.2), and the
        // video's sound resumes where it stopped, with the reported time:
        // sought there, it plays on from there.
        seekTo(video, video.currentTime, true);
        playVideo(video, videoPlan, true);
      }
    },

    watchVideo(listener) {
      videoListener = listener;
      listener(stageVideo);
    },

    watchFrames(listener) {
      frameListener = listener;
    },

    setPictures(next) {
      picture = next;
      // A running animation keeps its timing: the frame on screen is
      // redrawn in the new language, the next ones follow by themselves.
      const anim = animation;
      if (anim !== null && anim.shown >= 0) {
        endFrameDissolve();
        warmFrames(anim.item.frames.map(picture));
        showFrame(anim, 0, 0);
      }
      // A video keeps playing; its poster (shown while it loads, and as a
      // still) is the new language's.
      if (
        video !== null &&
        drawnVideoSrc !== null &&
        drawnVideoPoster !== null
      ) {
        paintPoster(video, picture(drawnVideoPoster));
      }
      // A stack over a playing animation or video keeps playing: its
      // layers are redrawn in the new language in place (a still stack is
      // redrawn whole by the `update` that follows).
      const stack = layered;
      if (stack !== null && stack.rekey !== null) {
        for (const node of nodesOf(stack.layers)) {
          if (node.play !== null) {
            warmFrames(node.play.frames.map(picture));
            showLayerFrame(node.play, 0, 0);
            continue;
          }
          if (node.picture === null || node.file === null) continue;
          const src = picture(node.file);
          if (node.picture.getAttribute("src") !== src) {
            putPicture(node.picture, src);
          }
        }
        stack.key = stack.rekey();
      }
    },

    setStartDelay(delay) {
      startDelay = delay;
    },

    stackPending() {
      return pending !== null || awaited !== null || passedBlank;
    },

    videoTime(item) {
      if (
        item?.type !== "video" ||
        video === null ||
        videoPlan === null ||
        videoMode === null ||
        videoMode === "still" ||
        drawnVideoItem !== item.id
      ) {
        return null;
      }
      return video.currentTime;
    },

    destroy() {
      forgetAwaited();
      paints += 1;
      endTransition();
      endLeaving();
      dropLayered(false);
      stopAnimation();
      stopRangeWatch();
      if (video !== null) {
        retireVideo();
        drawnVideoSrc = null;
        drawnVideoItem = null;
        drawnVideoPoster = null;
        videoMode = null;
        videoSegment = null;
        videoPlan = null;
        videoEndedCount = 0;
        videoGeneration += 1;
      }
    },
  };
}
