// The branch map's lines for the routes of a choice that later scenes
// depend on (docs/plan.md Phase 69 item 3), worked out from how far each
// choice reaches (machine/choicereach.ts). Pure, and only what the layout
// needs (render/mapmodel.ts): which lines run through each item, side by
// side in one bundle, and which decisions are tests of an earlier choice.
//
// A LINE is one route of such a choice, in a colour of its own, from the
// choice to the last place the choice matters. Lines run in one order
// everywhere, by the story order of their choices and then by route, so a
// line keeps its place among the others between two parts. A choice whose
// routes read alike at every later test has no lines, and neither has a
// route of a test that no route of its choice leads to.

import {
  type ChoiceReach,
  choiceReach,
  type RoutePart,
} from "../machine/choicereach";
import type { ResolvedDecision } from "../machine/machine";

/**
 * Lines side by side, in world units: `pitch` from one's middle to the
 * next's, `apart` more between two choices' lines, each `stroke` wide,
 * turning a corner with radius `r`. At most `most` have a place of their
 * own; any more would share the last one. `colours` is how many colours
 * index.html has for them (`--k-route-0` on).
 */
export const BUNDLE = {
  pitch: 7,
  apart: 3,
  stroke: 4,
  r: 9,
  most: Number.POSITIVE_INFINITY,
  colours: 8,
} as const;

/** One route's line. Its `id` is its place in `RouteLines.lines`. */
export interface RouteLine {
  readonly id: number;
  /** The choice, by machine index, and the route by position. */
  readonly choice: number;
  readonly route: number;
  /** Which of the `BUNDLE.colours` it is drawn in. */
  readonly colour: number;
  /** Where it differs from the choice's other routes (`Reach.parts`). */
  readonly parts: readonly RoutePart[];
}

/** Lines that run side by side; one object for each set of them. */
export interface Bundle {
  /** Their ids, top to bottom. */
  readonly ids: readonly number[];
  /** How far below the middle each runs. */
  readonly off: ReadonlyMap<number, number>;
  /** How far above and below the middle the outermost run. */
  readonly half: number;
}

export interface RouteLines {
  readonly lines: readonly RouteLine[];
  /** The decisions that test an earlier choice, by machine index. */
  readonly tests: ReadonlySet<number>;
  /** The lines running through an item; null for none. */
  at(index: number): Bundle | null;
  /** The bundle of these lines; null for none. */
  of(ids: readonly number[]): Bundle | null;
  /** The lines of a choice, in route order; none for one without. */
  linesOf(choice: number): readonly number[];
  /** Of the lines reading a part of `test` (`ids`), those it tells apart. */
  readingOf(test: number, ids: readonly number[]): number[];
  /**
   * The lines that pass a test by, out of those coming to it; null when
   * nobody passes it.
   */
  passing(test: number, ids: readonly number[]): readonly number[] | null;
  /**
   * The picks at earlier choices with which a route of `test` is read:
   * those in force (`pickAt`, a decision's; -1 none) where they read it,
   * else the first that do. None for a route no line leads to.
   */
  picksFor(
    test: number,
    route: number,
    pickAt: (decision: number) => number,
  ): { decision: number; route: number }[];
  /** Of the lines arriving at a decision's join, those that go on. */
  past(decision: number, ids: readonly number[]): number[];
  /** The most lines side by side anywhere. */
  readonly widest: number;
}

function regionEnd(decision: ResolvedDecision): number {
  let end = -1;
  for (const part of [...decision.routes, ...decision.shared])
    end = Math.max(end, part.endIndex);
  return end;
}

/**
 * The lines of a story's routes, or null for a story in which nothing
 * tests an earlier choice.
 */
export function routeLines(
  decisions: readonly ResolvedDecision[],
): RouteLines | null {
  if (decisions.every((decision) => decision.follows < 0)) return null;
  return linesFrom(decisions, choiceReach(decisions));
}

function linesFrom(
  decisions: readonly ResolvedDecision[],
  reach: ChoiceReach,
): RouteLines | null {
  const followed = reach.choices.filter((one) => one.followers.length > 0);
  const tests = new Set(followed.flatMap((one) => one.followers));
  if (tests.size === 0) return null;
  const apart = followed.filter(({ parts }) =>
    parts.some((list) => list.length > 1),
  );

  const lines: { -readonly [K in keyof RouteLine]: RouteLine[K] }[] = [];
  const byChoice = new Map<number, number[]>();
  /** The decision at whose join each choice's lines stop. */
  const lastOf = new Map<number, number>();
  const courses: (typeof apart)[number]["courses"][number][] = [];
  for (const { decision: choice, followers, endIndex, ...one } of apart) {
    const ids: number[] = [];
    one.courses.forEach((course, route) => {
      ids.push(lines.length);
      courses.push(course);
      lines.push({
        id: lines.length,
        choice,
        route,
        colour: 0,
        parts: one.parts[route],
      });
    });
    byChoice.set(choice, ids);
    // The outermost of those that reach furthest: it is joined last.
    const last = [choice, ...followers].find(
      (at) => regionEnd(decisions[at]) === endIndex,
    );
    lastOf.set(choice, last ?? choice);
  }

  const bundles = new Map<string, Bundle>();
  const of = (ids: readonly number[]): Bundle | null => {
    if (ids.length === 0) return null;
    const sorted = [...new Set(ids)].sort((a, b) => a - b);
    const key = sorted.join(",");
    const known = bundles.get(key);
    if (known !== undefined) return known;
    const at: number[] = [];
    sorted.forEach((id, k) => {
      const before = at[k - 1] ?? 0;
      const step =
        k === 0 || k >= BUNDLE.most
          ? 0
          : lines[id].choice === lines[sorted[k - 1]].choice
            ? BUNDLE.pitch
            : BUNDLE.pitch + BUNDLE.apart;
      at.push(before + step);
    });
    const half = at[at.length - 1] / 2;
    const bundle: Bundle = {
      ids: sorted,
      off: new Map(sorted.map((id, k) => [id, at[k] - half])),
      half,
    };
    bundles.set(key, bundle);
    return bundle;
  };

  // How each test's routes, and passing it, are read: by choice.
  const readBy = new Map<number, Map<number, readonly (readonly number[])[]>>();
  for (const { decision: choice, followers, readers } of followed)
    followers.forEach((test, k) => {
      const by = readBy.get(test) ?? new Map();
      by.set(choice, readers[k]);
      readBy.set(test, by);
    });

  // The items whose set of lines differs from the one before, and the
  // lines from there on: one sweep over where each starts and stops.
  const steps = new Map<number, { on: number[]; off: number[] }>();
  const stepAt = (index: number) => {
    const step = steps.get(index) ?? { on: [], off: [] };
    steps.set(index, step);
    return step;
  };
  courses.forEach((course, id) => {
    for (const { startIndex, endIndex } of course) {
      stepAt(startIndex).on.push(id);
      stepAt(endIndex + 1).off.push(id);
    }
  });
  // A route of a test that nobody who comes to it reads: no line goes in.
  const closed: { start: number; end: number }[] = [];
  for (const [test, by] of readBy)
    decisions[test].routes.forEach(({ startIndex, endIndex }, at) => {
      if ([...by.values()].some((reads) => reads[at].length > 0)) return;
      closed.push({ start: startIndex, end: endIndex });
      stepAt(startIndex);
      stepAt(endIndex + 1);
    });
  closed.sort((a, b) => a.start - b.start);
  const starts: number[] = [];
  const sets: (Bundle | null)[] = [];
  const running = new Set<number>();
  const shut: { start: number; end: number }[] = [];
  let nextShut = 0;
  let widest = 0;
  for (const index of [...steps.keys()].sort((a, b) => a - b)) {
    const { on, off } = stepAt(index);
    for (const id of off) running.delete(id);
    for (const id of on) running.add(id);
    while (nextShut < closed.length && closed[nextShut].start <= index)
      shut.push(closed[nextShut++]);
    while (shut.length > 0 && shut[shut.length - 1].end < index) shut.pop();
    // A choice made inside such a route still has its own lines there.
    const inside = shut[shut.length - 1]?.start ?? -1;
    const here = of(
      [...running].filter(
        (id) => decisions[lines[id].choice].afterIndex >= inside,
      ),
    );
    if (here === (sets[sets.length - 1] ?? null)) continue;
    starts.push(index);
    sets.push(here);
    widest = Math.max(widest, here?.ids.length ?? 0);
  }

  colour(lines, byChoice, [...bundles.values()]);

  const linesOf = (choice: number) => byChoice.get(choice) ?? [];
  const at = (index: number) => {
    let low = 0;
    let high = starts.length;
    while (low < high) {
      const mid = (low + high) >> 1;
      if (starts[mid] <= index) low = mid + 1;
      else high = mid;
    }
    return sets[low - 1] ?? null;
  };
  const readingOf = (test: number, ids: readonly number[]) =>
    ids.filter((id) => readBy.get(test)?.has(lines[id].choice) === true);
  return {
    lines,
    tests,
    widest,
    of,
    linesOf,
    at,
    readingOf,
    picksFor(test, route, pickAt) {
      const { startIndex } = decisions[test].routes[route];
      let best: { decision: number; route: number }[] = [];
      let kept = -1;
      for (const id of readingOf(test, at(startIndex)?.ids ?? [])) {
        const line = lines[id];
        const part = line.parts.find(
          (one) => one.decision === test && one.route === route,
        );
        const picks = [
          { decision: line.choice, route: line.route },
          ...(part?.needs ?? []).map(({ decision, routes }) => ({
            decision,
            route: routes.includes(pickAt(decision))
              ? pickAt(decision)
              : routes[0],
          })),
        ];
        const same = picks.filter(
          (pick) => pickAt(pick.decision) === pick.route,
        ).length;
        // The fewest other routes than the reader is on.
        if (same - picks.length > kept - best.length || best.length === 0) {
          best = picks;
          kept = same;
        }
      }
      return best;
    },
    passing(test, ids) {
      const by = readBy.get(test);
      if (by === undefined) return null;
      const passes = ([...by.values()] as (readonly number[])[][]).some(
        (reads) => reads[reads.length - 1].length > 0,
      );
      if (!passes) return null;
      return ids.filter((id) => {
        const reads = by.get(lines[id].choice);
        return reads?.[reads.length - 1].includes(lines[id].route) ?? true;
      });
    },
    past(decision, ids) {
      const { afterIndex } = decisions[decision];
      const end = regionEnd(decisions[decision]);
      return ids.filter((id) => {
        const last = lastOf.get(lines[id].choice) ?? -1;
        if (last === decision) return false;
        const lastEnd = regionEnd(decisions[last]);
        return (
          lastEnd > end ||
          (lastEnd === end && decisions[last].afterIndex < afterIndex)
        );
      });
    },
  };
}

/**
 * Gives each line its colour: another one for each route of a choice (up
 * to `BUNDLE.colours` of them), and for two lines side by side; past that,
 * the one least used by the lines that run along with it anywhere.
 */
function colour(
  lines: { colour: number }[],
  byChoice: ReadonlyMap<number, readonly number[]>,
  bundles: readonly Bundle[],
): void {
  const beside = lines.map(() => new Set<number>());
  const along = lines.map(() => new Set<number>());
  for (const { ids } of bundles)
    ids.forEach((id, k) => {
      if (k > 0) beside[id].add(ids[k - 1]);
      for (let j = 0; j < k; j += 1) along[id].add(ids[j]);
    });
  for (const ids of byChoice.values())
    ids.forEach((id, k) => {
      const uses = new Array<number>(BUNDLE.colours).fill(0);
      for (const other of along[id]) uses[lines[other].colour] += 1;
      for (const other of beside[id]) uses[lines[other].colour] += 1e3;
      const from = Math.max(0, k - BUNDLE.colours + 1);
      for (const other of ids.slice(from, k)) uses[lines[other].colour] += 1e6;
      lines[id].colour = uses.indexOf(Math.min(...uses));
    });
}
