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
//
// A FOLD (Phase 69 item 3b): where more than `BUNDLE.most` lines would run
// side by side, the choices whose next part is furthest on have theirs
// carried together by one STRAND under the others, a whole choice's or none.
// Their lines are out again at each of their parts: coming to it, through it
// and from it. Which are out is worked out for each stretch of the story
// between two places where lines part or meet (`foldsOf`), so a line keeps
// its look along a stretch.

import {
  type ChoiceReach,
  choiceReach,
  type RoutePart,
} from "../machine/choicereach";
import {
  joinsAtContinue,
  type ResolvedDecision,
  type SpanRef,
} from "../machine/machine";

/**
 * Lines side by side, in world units: `pitch` from one's middle to the
 * next's, `apart` more between two choices' lines, each `stroke` wide,
 * turning a corner with radius `r`. Past `most` side by side, a strand of
 * folded ones counted as one, whole choices' fold; only the lines a scene
 * tells apart may be more. `colours` is how many colours index.html has for
 * them (`--k-route-0` on).
 */
export const BUNDLE = {
  pitch: 7,
  apart: 3,
  stroke: 4,
  r: 9,
  most: 8,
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

/** What a strand of folded lines is called where a line's id is asked for. */
export const STRAND = -1;

/** A line of a bundle as drawn: a route's own, or the strand (`STRAND`). */
export interface Lane {
  readonly line: number;
  /** How far below the bundle's middle it runs. */
  readonly dy: number;
  /** The lines it stands for: itself, or those folded into the strand. */
  readonly holds: readonly number[];
}

/** Lines that run side by side; one object for each set and fold of them. */
export interface Bundle {
  /** The ids of all in it, folded ones too, in their order. */
  readonly ids: readonly number[];
  /** Those folded into its strand. */
  readonly folded: ReadonlySet<number>;
  /** What is drawn, top to bottom: the strand last. */
  readonly drawn: readonly Lane[];
  /** How far below the middle each runs, a folded one with its strand. */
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
  /** The bundle of these lines, `folded` ones in a strand; null for none. */
  of(ids: readonly number[], folded?: (id: number) => boolean): Bundle | null;
  /**
   * The bundle of all the lines in any of these; null for none. One is
   * folded in it where it is in each of them that has it.
   */
  together(...bundles: readonly (Bundle | null | undefined)[]): Bundle | null;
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
  /** The most drawn side by side along any stretch, a strand as one. */
  readonly widest: number;
}

/**
 * A decision's menu-region end: the last end of its routes and its shared
 * spans (machine.ts `regionEnd`; a pure choice's close continues past both).
 */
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
  const of = (
    ids: readonly number[],
    folds: (id: number) => boolean = () => false,
  ): Bundle | null => {
    if (ids.length === 0) return null;
    const sorted = [...new Set(ids)].sort((a, b) => a - b);
    const folded = sorted.filter(folds);
    const key = `${sorted.join(",")}|${folded.join(",")}`;
    const known = bundles.get(key);
    if (known !== undefined) return known;
    const inStrand = new Set(folded);
    const lanes = sorted
      .filter((id) => !inStrand.has(id))
      .map((id) => ({ line: id, holds: [id] }));
    if (folded.length > 0) lanes.push({ line: STRAND, holds: folded });
    const choiceOf = (line: number) =>
      line === STRAND ? STRAND : lines[line].choice;
    let y = 0;
    const at = lanes.map(({ line }, k) => {
      if (k > 0)
        y +=
          choiceOf(line) === choiceOf(lanes[k - 1].line)
            ? BUNDLE.pitch
            : BUNDLE.pitch + BUNDLE.apart;
      return y;
    });
    const half = y / 2;
    const drawn = lanes.map((lane, k): Lane => ({ ...lane, dy: at[k] - half }));
    const bundle: Bundle = {
      ids: sorted,
      folded: inStrand,
      drawn,
      off: new Map(
        drawn.flatMap(({ dy, holds }) =>
          holds.map((id): [number, number] => [id, dy]),
        ),
      ),
      half,
    };
    bundles.set(key, bundle);
    return bundle;
  };
  const together = (
    ...some: readonly (Bundle | null | undefined)[]
  ): Bundle | null => {
    const all = some.filter((one) => one != null);
    const out = new Set(
      all.flatMap(({ ids, folded }) => ids.filter((id) => !folded.has(id))),
    );
    return of(
      all.flatMap(({ ids }) => ids),
      (id) => !out.has(id),
    );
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
  // The lines from each of `starts` on, by id.
  let starts: number[] = [];
  let sets: (readonly number[])[] = [];
  const running = new Set<number>();
  const shut: { start: number; end: number }[] = [];
  let nextShut = 0;
  for (const index of [...steps.keys()].sort((a, b) => a - b)) {
    const { on, off } = stepAt(index);
    for (const id of off) running.delete(id);
    for (const id of on) running.add(id);
    while (nextShut < closed.length && closed[nextShut].start <= index)
      shut.push(closed[nextShut++]);
    while (shut.length > 0 && shut[shut.length - 1].end < index) shut.pop();
    // A choice made inside such a route still has its own lines there.
    const inside = shut[shut.length - 1]?.start ?? -1;
    const here = [...running]
      .filter((id) => decisions[lines[id].choice].afterIndex >= inside)
      .sort((a, b) => a - b);
    if (here.join() === (sets[sets.length - 1] ?? []).join()) continue;
    starts.push(index);
    sets.push(here);
  }

  let folds: Folds = new Map();
  if (sets.some((ids) => ids.length > BUNDLE.most)) {
    folds = foldsOf(decisions, apart, (index) =>
      choicesIn(sets[lastAt(starts, index)] ?? [], lines),
    );
    // Folds change where the lines themselves do not: at each stretch.
    const from = [...new Set([...starts, ...folds.keys()])].sort(
      (a, b) => a - b,
    );
    sets = from.map((index) => sets[lastAt(starts, index)] ?? []);
    starts = from;
  }
  // A stretch without folds of its own has none: only its start is noted.
  const here = starts.map((index, k) => {
    const folded = folds.get(index);
    return of(
      sets[k],
      folded === undefined ? undefined : (id) => folded.has(lines[id].choice),
    );
  });
  const widest = Math.max(0, ...here.map((one) => one?.drawn.length ?? 0));

  colour(lines, byChoice, [...bundles.values()]);

  const linesOf = (choice: number) => byChoice.get(choice) ?? [];
  const at = (index: number) => here[lastAt(starts, index)] ?? null;
  const readingOf = (test: number, ids: readonly number[]) =>
    ids.filter((id) => readBy.get(test)?.has(lines[id].choice) === true);
  return {
    lines,
    tests,
    widest,
    of,
    together,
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

/** The last of `starts` (ascending) at or before `index`; -1 for none. */
function lastAt(starts: readonly number[], index: number): number {
  let low = 0;
  let high = starts.length;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (starts[mid] <= index) low = mid + 1;
    else high = mid;
  }
  return low - 1;
}

/** How many of these lines each choice has, in story order. */
function choicesIn(
  ids: readonly number[],
  lines: readonly { readonly choice: number }[],
): Map<number, number> {
  const count = new Map<number, number>();
  for (const id of ids)
    count.set(lines[id].choice, (count.get(lines[id].choice) ?? 0) + 1);
  return count;
}

/** The choices folded along each stretch, by its first item. */
type Folds = Map<number, ReadonlySet<number>>;

/** By choice, the first item at which it is next told apart. */
type Ahead = ReadonlyMap<number, number>;

const NOTHING: Ahead = new Map();
const NONE: ReadonlySet<number> = new Set();

/**
 * Which choices fold along each stretch of a line: from its start, or from
 * where the decision before leads on, to the next decision or its end.
 *
 * Walked backwards, so each stretch knows where every choice is next told
 * apart, on whichever way the reader goes on: at a test on this line, or
 * nearest among those inside a decision's routes, those the routes lead on
 * to (a shared scene, what follows the join) included. A route that ends or
 * goes back comes to none. The nearest are out, as many as `BUNDLE.most`
 * allows with the strand; so the one just passed is what folds, and nothing
 * folds that is told apart again before what stays. Out whatever the limit:
 * along the first and last stretch of each part of a choice, its own.
 */
function foldsOf(
  decisions: readonly ResolvedDecision[],
  apart: ChoiceReach["choices"],
  /** The choices with lines at an item, and how many each has there. */
  linesAt: (index: number) => ReadonlyMap<number, number>,
): Folds {
  const folds: Folds = new Map();
  /** The choices whose routes each decision tells apart, itself among them. */
  const tells = new Map<number, Set<number>>();
  for (const { decision: choice, parts } of apart)
    for (const { decision } of parts.flat()) {
      const told = tells.get(decision) ?? new Set();
      tells.set(decision, told.add(choice));
    }
  const inside = new Map<number, ResolvedDecision[]>();
  for (const decision of decisions) {
    const list = inside.get(decision.parent) ?? [];
    inside.set(decision.parent, list);
    list.push(decision);
  }
  for (const list of inside.values())
    list.sort((a, b) => a.afterIndex - b.afterIndex);

  const settle = (start: number, ahead: Ahead, kept: ReadonlySet<number>) => {
    const here = linesAt(start);
    let out = 0;
    let left = 0;
    for (const [choice, count] of here)
      if (kept.has(choice)) out += count;
      else left += count;
    // One line alone saves nothing by a strand of its own.
    if (out + left <= BUNDLE.most || left < 2) {
      folds.set(start, NONE);
      return;
    }
    const far = (choice: number) => ahead.get(choice) ?? Infinity;
    const rest = [...here.keys()]
      .filter((choice) => !kept.has(choice))
      .sort((a, b) => far(a) - far(b) || a - b || 0);
    const folded = new Set(rest);
    for (const choice of rest) {
      const count = here.get(choice) ?? 0;
      // One of more routes than ever fit does not fold those past it too.
      if (count + 1 > BUNDLE.most) continue;
      if (out + count + 1 > BUNDLE.most) break;
      out += count;
      left -= count;
      folded.delete(choice);
    }
    folds.set(start, left < 2 ? NONE : folded);
  };

  /** What lies ahead from the start of each shared scene, by its place. */
  const scenes = new Map<string, Ahead>();
  const intoScene = (to: SpanRef): Ahead => {
    const key = `${to.decision}+${to.span}`;
    const known = scenes.get(key);
    if (known !== undefined) return known;
    scenes.set(key, NOTHING); // what a way round comes to
    const { shared, index } = decisions[to.decision];
    const scene = shared[to.span];
    const after =
      scene.then !== undefined
        ? intoScene(scene.then)
        : scene.result === "continue"
          ? (past.get(index) ?? NOTHING)
          : NOTHING;
    const ahead = walk(scene, index, after, NONE, NONE);
    scenes.set(key, ahead);
    return ahead;
  };
  /** What lies ahead past each decision's join. */
  const past = new Map<number, Ahead>();

  /** Lays one line's stretches' folds; what lies ahead from its start. */
  function walk(
    { startIndex, endIndex }: { startIndex: number; endIndex: number },
    parent: number,
    after: Ahead,
    /** The choices whose lines are out along its first and last stretch. */
    first: ReadonlySet<number>,
    last: ReadonlySet<number>,
  ): Ahead {
    const stops: { decision: ResolvedDecision; from: number }[] = [];
    let from = startIndex;
    for (const decision of inside.get(parent) ?? []) {
      if (decision.afterIndex < from || decision.afterIndex > endIndex)
        continue;
      stops.push({ decision, from });
      const next = continuationOf(decision);
      from =
        next > decision.afterIndex && next <= endIndex ? next : endIndex + 1;
      if (from > endIndex) break;
    }
    let ahead = after;
    const both = new Set([...first, ...last]);
    if (from <= endIndex) settle(from, ahead, stops.length > 0 ? last : both);
    for (let k = stops.length - 1; k >= 0; k -= 1) {
      const { decision, from: start } = stops[k];
      const ends = k === stops.length - 1 && from > endIndex;
      ahead = before(decision, ahead, ends ? last : NONE);
      settle(start, ahead, k === 0 ? first : NONE);
    }
    return ahead;
  }

  function before(
    decision: ResolvedDecision,
    after: Ahead,
    last: ReadonlySet<number>,
  ): Ahead {
    const { index, afterIndex, routes, shared } = decision;
    past.set(index, after);
    const own = tells.get(index) ?? NONE;
    shared.forEach((_, span) => {
      intoScene({ decision: index, span });
    });
    const ahead = new Map(after);
    for (const route of routes) {
      const on =
        route.then !== undefined
          ? intoScene(route.then)
          : joinsAtContinue(route)
            ? after
            : NOTHING;
      const from = walk(route, index, on, own, new Set([...own, ...last]));
      for (const [choice, at] of from)
        ahead.set(choice, Math.min(at, ahead.get(choice) ?? Infinity));
    }
    for (const choice of own) ahead.set(choice, afterIndex);
    // Before a choice is made it has nothing ahead.
    ahead.delete(index);
    return ahead;
  }

  const whole = { startIndex: 0, endIndex: Infinity };
  walk(whole, -1, NOTHING, NONE, NONE);
  return folds;
}

/** Where a decision's line carries on after it (the machine's flow). */
export function continuationOf(decision: ResolvedDecision): number {
  return decision.continuingRoute >= 0
    ? decision.continueAt
    : regionEnd(decision) + 1;
}

/**
 * Gives each line its colour: another one for each route of a choice (up
 * to `BUNDLE.colours` of them), and for two lines side by side; past that,
 * the one least often used by the lines out along with it, then by those
 * folded there.
 */
function colour(
  lines: { colour: number }[],
  byChoice: ReadonlyMap<number, readonly number[]>,
  bundles: readonly Bundle[],
): void {
  const near = lines.map(() => new Map<number, number>());
  const count = (id: number, other: number, by: number) =>
    near[id].set(other, (near[id].get(other) ?? 0) + by);
  for (const { ids, folded } of bundles) {
    const out = ids.filter((id) => !folded.has(id));
    ids.forEach((id, k) => {
      for (const other of ids.slice(0, k)) count(id, other, 1);
    });
    out.forEach((id, k) => {
      for (const other of out.slice(0, k)) count(id, other, 1e3);
      if (k > 0) count(id, out[k - 1], 1e6);
    });
  }
  for (const ids of byChoice.values())
    ids.forEach((id, k) => {
      const uses = new Array<number>(BUNDLE.colours).fill(0);
      for (const [other, by] of near[id]) uses[lines[other].colour] += by;
      const from = Math.max(0, k - BUNDLE.colours + 1);
      for (const other of ids.slice(from, k)) uses[lines[other].colour] += 1e12;
      lines[id].colour = uses.indexOf(Math.min(...uses));
    });
}
