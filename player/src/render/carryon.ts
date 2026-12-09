// What plays on from one item to the next (docs/content-format.md,
// "Playing on"; docs/plan.md Phase 65 item 3b). A video or an animation
// item with `continues: true`, reached by reading on from an item showing
// the same media, plays on from where that media is rather than from its
// start. Pure, so the rules are unit-tested without a DOM; the visual
// layer (render/visual.ts) moves the playing media over.
//
// Reading on is the set that runs a transition (render/transition.ts):
// Space, auto-forward, a pick on a choice screen entering where it leads,
// and a join or a pure choice's close reached by reading on (the machine's
// `read` arrival). Everything else starts the item as before: a skip step,
// the wheel either way, a jump (the branch map, a bookmark, `e`, `u`,
// `#start`) and the load.

import type { Arrival, Item } from "../machine/types";

/**
 * A fresh `read` arrival with no skip under way: the reader read on to
 * the item on show. A re-emit of the same arrival is none.
 */
export function readOn(
  arrival: Arrival | undefined,
  lastArrival: number,
  skipping: boolean,
): boolean {
  return (
    arrival !== undefined &&
    arrival.number !== lastArrival &&
    arrival.kind === "read" &&
    !skipping
  );
}

const sameNumbers = (
  a: readonly number[] | undefined,
  b: readonly number[] | undefined,
): boolean =>
  a === b ||
  (a !== undefined &&
    b !== undefined &&
    a.length === b.length &&
    a.every((n, i) => n === b[i]));

/**
 * Whether `a` and `b` show the same media, by their manifest fields: two
 * images the same `file`; two videos the same `file` and the same range
 * (`startSeconds`, `endSeconds`, `loopStartSeconds`, each defaulted as the
 * player plays it); two animations the same `frames`, in order, at the
 * same pace (`fps` and `frameSeconds`). Their layers, lines, passes and
 * loops do not count.
 */
export function sameMedia(a: Item | undefined, b: Item | undefined): boolean {
  if (a === undefined || b === undefined) return false;
  if (a.type === "image" && b.type === "image") return a.file === b.file;
  if (a.type === "video" && b.type === "video") {
    const start = (item: typeof a) => item.startSeconds ?? 0;
    return (
      a.file === b.file &&
      start(a) === start(b) &&
      (a.endSeconds ?? a.durationSeconds) ===
        (b.endSeconds ?? b.durationSeconds) &&
      (a.loopStartSeconds ?? start(a)) === (b.loopStartSeconds ?? start(b))
    );
  }
  if (a.type === "animation" && b.type === "animation") {
    return (
      a.frames.length === b.frames.length &&
      a.frames.every((frame, i) => frame === b.frames[i]) &&
      a.fps === b.fps &&
      sameNumbers(a.frameSeconds, b.frameSeconds)
    );
  }
  return false;
}

/** What `playsOn` decides from. */
export interface PlayOnCue {
  /** The item whose picture is about to be drawn (`visualIndex`). */
  readonly visual: Item | undefined;
  /** The visual item drawn before this update; undefined for none. */
  readonly shown: Item | undefined;
  /** The machine's arrival now; undefined when the caller has none. */
  readonly arrival: Arrival | undefined;
  /** The arrival number the previous update was drawn for. */
  readonly lastArrival: number;
  /** A skip burst runs (`MachineState.skipping`). */
  readonly skipping: boolean;
}

/**
 * Whether the video or animation about to be drawn plays on from the media
 * of the item drawn before it: it sets `continues: true`, the reader read
 * on to it (`readOn`), and the item before is another item showing the
 * same media (`sameMedia`). The visual layer then plays on only if that
 * media still plays (not a still, not stopped at its end, not in a view of
 * its `segments`); else the item starts as before.
 */
export function playsOn(cue: PlayOnCue): boolean {
  const { visual, shown } = cue;
  if (visual === undefined) return false;
  if (visual.type !== "video" && visual.type !== "animation") return false;
  if (visual.continues !== true) return false;
  if (!readOn(cue.arrival, cue.lastArrival, cue.skipping)) return false;
  if (shown === undefined || shown.id === visual.id) return false;
  return sameMedia(shown, visual);
}
