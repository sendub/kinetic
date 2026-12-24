// What Play all routes keeps of the routes it follows (docs/plan.md Phase 69
// item 2; docs/content-format.md, "Branches"). machine.ts walks the story;
// this module holds the records that walk reads, and what `choiceReach`
// says about them by place. Pure data and lookups: no DOM, no story flow.
//
// The words used here, beside those of ./choicereach:
//
// - A choice is FOLLOWED when a later decision tests it. Its record
//   (`FollowedChoice`) is made as its route is picked, and is OPEN until
//   reading goes on past its reach.
// - A TURN is one route being read. Each pick at a followed choice starts
//   the next, so what was read before a route began is told by its turn.
//   `reading` is the turn being read: after a detour, the one it left.
// - What was READ THIS PASS (`ReadRuns`) is kept as runs of items, so its
//   size follows the decisions met, never the items.
// - A DETOUR is a test's route read out of its turn: one no route of the
//   choice comes to, or one that needs picks other than those in force. The
//   picks it changed go back when it ends, and the step it was taken from is
//   taken again.
// - An EXIT is something unread a route led on to as it was turned back at
//   the end of its choice's reach. What no later route comes to is read
//   from there in the end, as a detour.
// - A JUMP is a step that passed read content, kept as a link between the
//   two items so the wheel goes back the way the reading came.

import type { ChoiceReach, RoutePicks } from "./choicereach";
import type { FollowRecord, ReadRun } from "./types";

/** The record before anything was read. */
export const NOTHING_FOLLOWED: FollowRecord = Object.freeze({
  turn: 0,
  reading: 0,
  choices: [],
  reads: [],
  detours: [],
  exits: [],
  jumps: [],
});

/** The items read this pass, each with the turn it was first read in. */
export interface ReadRuns {
  /** The turn item `index` was read in; -1 where it was not. */
  turnOf(index: number): number;
  /**
   * The last of the unbroken items from read item `index` on whose turns
   * after its own all pass `passes`.
   */
  readTo(index: number, passes: (turn: number) => boolean): number;
  /** Records item `index`, unless it is there already. */
  add(index: number, turn: number): void;
  /** Forgets items `from` to `to` but for those read before turn `unlessBefore`. */
  cut(from: number, to: number, unlessBefore?: number): void;
  /** The runs, ascending; the same array until one changes. */
  list(): readonly ReadRun[];
}

/** `runs` are ascending and apart, as `list()` gives them. */
export function createReadRuns(runs: readonly ReadRun[]): ReadRuns {
  let all: ReadRun[] = [...runs];
  let listed: readonly ReadRun[] | null = null;
  /** The place of the last run starting at or before item `index`, or -1. */
  const placeOf = (index: number): number => {
    let low = 0;
    for (let high = all.length; low < high; ) {
      const middle = (low + high) >> 1;
      if (all[middle].from <= index) low = middle + 1;
      else high = middle;
    }
    return low - 1;
  };
  const holding = (index: number): number => {
    const at = placeOf(index);
    return at >= 0 && all[at].to >= index ? at : -1;
  };
  return {
    turnOf(index) {
      const at = holding(index);
      return at < 0 ? -1 : all[at].turn;
    },
    readTo(index, passes) {
      let at = holding(index);
      while (all[at + 1]?.from === all[at].to + 1 && passes(all[at + 1].turn))
        at += 1;
      return all[at].to;
    },
    add(index, turn) {
      if (holding(index) >= 0) return;
      const at = placeOf(index);
      const before = all[at];
      const after = all[at + 1];
      const joins = before?.turn === turn && before.to === index - 1;
      const meets = after?.turn === turn && after.from === index + 1;
      const from = joins ? before.from : index;
      const to = meets ? after.to : index;
      all.splice(
        joins ? at : at + 1,
        (joins ? 1 : 0) + (meets ? 1 : 0),
        Object.freeze({ from, to, turn }),
      );
      listed = null;
    },
    cut(from, to, unlessBefore = -1) {
      const kept: ReadRun[] = [];
      for (const run of all) {
        if (run.turn < unlessBefore || run.to < from || run.from > to) {
          kept.push(run);
          continue;
        }
        if (run.from < from) kept.push({ ...run, to: from - 1 });
        if (run.to > to) kept.push({ ...run, from: to + 1 });
      }
      all = kept;
      listed = null;
    },
    list() {
      listed ??= Object.freeze([...all]);
      return listed;
    },
  };
}

/** A test's route as a part of one choice's: read with any of `routes`. */
export interface PartOf {
  readonly choice: number;
  readonly route: number;
  readonly needs: readonly RoutePicks[];
}

/** A test's route that is a part of some route of a choice. */
export interface TestRoute {
  readonly decision: number;
  readonly route: number;
  /** The last item of the test's own routes and spans. */
  readonly regionEnd: number;
}

/** What `choiceReach` says, by where the walk asks for it. */
export interface FollowTables {
  /** The last item choice `decision` matters at; -1 where no test reads it. */
  reachEnd(decision: number): number;
  /** The tests of choice `decision`, in story order. */
  testsOf(decision: number): readonly number[];
  /** The followed choices test `decision` comes down to. */
  testedBy(decision: number): readonly number[];
  /** The tests' routes among the parts of `choice`, by `regionEnd`. */
  partsOf(choice: number): readonly TestRoute[];
  /** The choices with a part whose `regionEnd` is from `from` to `last`. */
  choicesIn(from: number, last: number): ReadonlySet<number>;
  /** The choices' routes that route `route` of test `decision` is a part of. */
  readWith(decision: number, route: number): readonly PartOf[];
}

/** The first of `parts` (ascending) whose `regionEnd` is `from` or later. */
export function firstFrom(
  parts: readonly { readonly regionEnd: number }[],
  from: number,
): number {
  let low = 0;
  for (let high = parts.length; low < high; ) {
    const middle = (low + high) >> 1;
    if (parts[middle].regionEnd < from) low = middle + 1;
    else high = middle;
  }
  return low;
}

/**
 * The tables of `reach`. `taken` says whether Play all routes takes a route
 * by itself: a part only another route comes to is one no route does.
 */
export function followTables(
  reach: ChoiceReach,
  regionEnds: readonly number[],
  taken: (decision: number, route: number) => boolean,
): FollowTables {
  const ends = new Map<number, number>();
  const tests = new Map<number, readonly number[]>();
  const tested = new Map<number, number[]>();
  const parts = new Map<number, TestRoute[]>();
  const reads = new Map<string, PartOf[]>();
  const key = (decision: number, route: number) => `${decision}/${route}`;
  for (const {
    decision: choice,
    followers,
    endIndex,
    parts: own,
  } of reach.choices) {
    if (followers.length === 0) continue;
    ends.set(choice, endIndex);
    tests.set(choice, followers);
    for (const test of followers) {
      const roots = tested.get(test);
      if (roots === undefined) tested.set(test, [choice]);
      else roots.push(choice);
    }
    const mine = new Map<string, TestRoute>();
    own.forEach((list, route) => {
      if (!taken(choice, route)) return;
      for (const part of list) {
        if (part.decision === choice || part.route < 0) continue;
        const needs = part.needs.map(({ decision, routes }) => ({
          decision,
          routes: routes.filter((other) => taken(decision, other)),
        }));
        if (needs.some(({ routes }) => routes.length === 0)) continue;
        const at = key(part.decision, part.route);
        const use = { choice, route, needs };
        const uses = reads.get(at);
        if (uses === undefined) reads.set(at, [use]);
        else uses.push(use);
        mine.set(at, {
          decision: part.decision,
          route: part.route,
          regionEnd: regionEnds[part.decision],
        });
      }
    });
    parts.set(
      choice,
      [...mine.values()].sort((a, b) => a.regionEnd - b.regionEnd),
    );
  }
  const all = [...parts]
    .flatMap(([choice, list]) =>
      list.map(({ regionEnd }) => ({ regionEnd, choice })),
    )
    .sort((a, b) => a.regionEnd - b.regionEnd);
  return {
    reachEnd: (decision) => ends.get(decision) ?? -1,
    testsOf: (decision) => tests.get(decision) ?? [],
    testedBy: (decision) => tested.get(decision) ?? [],
    partsOf: (choice) => parts.get(choice) ?? [],
    choicesIn: (from, last) => {
      const found = new Set<number>();
      for (let at = firstFrom(all, from); at < all.length; at += 1) {
        if (all[at].regionEnd > last) break;
        found.add(all[at].choice);
      }
      return found;
    },
    readWith: (decision, route) => reads.get(key(decision, route)) ?? [],
  };
}
