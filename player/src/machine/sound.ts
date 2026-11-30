// What should sound at an item (docs/content-format.md, "What plays at an
// item"; docs/plan.md Phase 47, item 4). Pure: the machine (machine.ts
// `targetSound`) owns the story order and hands this module a `SoundPath`;
// this module finds, for music and for ambience separately, the nearest
// item at or before a given one along that path that sets the channel, and
// keeps the answers so an arrival costs next to nothing. The walk and its
// cost are machine/pathback.ts's: the tables are built on the first
// resolution and only for a manifest whose items carry audio; one without
// makes none.

import { createPathLookup, type StoryPath } from "./pathback";
import type { Item, TargetSound } from "./types";

/** The story order a resolution walks, from the machine. */
export type SoundPath = StoryPath;

/** Where a channel's value comes from: the setting item's index, or -1. */
export interface SoundSetters {
  readonly music: number;
  readonly ambience: number;
}

const NONE: SoundSetters = Object.freeze({ music: -1, ambience: -1 });

const NO_AMBIENCE: readonly string[] = Object.freeze([]);

/** The target of a manifest without audio, or of a screen with none. */
export const SILENCE: TargetSound = Object.freeze({
  music: null,
  ambience: NO_AMBIENCE,
  voice: null,
  videoSound: null,
});

/** Whether any item of the manifest carries `audio`. */
export function hasItemAudio(items: readonly Item[]): boolean {
  return items.some((item) => item.audio !== undefined);
}

/** The music the setter gives (null: silence or none found). */
export function musicOf(items: readonly Item[], setter: number): string | null {
  return setter < 0 ? null : (items[setter].audio?.music ?? null);
}

/** The ambience the setter gives (empty: silence or none found). */
export function ambienceOf(
  items: readonly Item[],
  setter: number,
): readonly string[] {
  return setter < 0
    ? NO_AMBIENCE
    : (items[setter].audio?.ambience ?? NO_AMBIENCE);
}

export interface SoundResolver {
  /** The music and ambience setters at item `index` for the path now. */
  at(index: number): SoundSetters;
  /** The picks changed, or the seen set was replaced: forget every answer. */
  invalidate(): void;
  /**
   * Item `index` has just been seen for the first time. The step back from
   * a run's first item reads the seen marks of the items at run edges (a
   * route's first and last item, a decision's `after` item, a join and the
   * item before it), so a first sight of one forgets every answer.
   */
  seen(index: number): void;
}

export function createSoundResolver(
  items: readonly Item[],
  path: SoundPath,
): SoundResolver {
  const lookup = createPathLookup(items.length, path, [
    (index) => items[index].audio?.music !== undefined,
    (index) => items[index].audio?.ambience !== undefined,
  ]);
  return {
    at(index) {
      const [music, ambience] = lookup.at(index);
      return music < 0 && ambience < 0 ? NONE : { music, ambience };
    },
    invalidate: lookup.invalidate,
    seen: lookup.seen,
  };
}
