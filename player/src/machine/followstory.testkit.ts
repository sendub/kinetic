// Small generated stories whose decisions test earlier picks, and one
// reading of such a story by the picks made, worked out apart from the
// player: what choicereach.test.ts holds a choice's reach to, and
// wholeroutes.test.ts what Play all routes reads.

import type { ResolvedDecision, Take } from "./machine";
import { seeded } from "./reachgen.testkit";
import type { Branch, Item, Route } from "./types";

export interface Story {
  items: Item[];
  branches: Branch[];
}

const stops = ["ending", "return"] as const;

export const text = (id: string): Item => ({ id, type: "text", text: id });

/** A decision a later one may follow: its routes, and those nested in each. */
interface Made {
  id: string;
  routes: { id: string; nested: Made[] }[];
}

/**
 * A small story of choices, tests of them (whole routes, paths, passes),
 * nested and in shared scenes, some pure, some routes endings or returns.
 * With `goingBack`, some routes of a nested choice go back to a choice
 * around it (`returnTo`), some of those `filler`.
 */
export function smallStory(seed: number, goingBack = false): Story {
  const rand = seeded(seed);
  const upTo = (n: number) => Math.floor(rand() * n);
  const items: Item[] = [];
  const branches: Branch[] = [];
  const add = (): string => {
    items.push(text(`i${items.length}`));
    return items[items.length - 1].id;
  };
  let left = 6;

  /** `when` lists splitting the followed decision's outcomes over routes. */
  const outcomes = (followed: Made): (string | string[])[] =>
    followed.routes.flatMap((route): (string | string[])[] => {
      const inner = route.nested[upTo(route.nested.length)];
      if (inner === undefined || rand() < 0.4) return [route.id];
      return inner.routes.map((deep) => [route.id, inner.id, deep.id]);
    });

  const outer: string[] = [];
  const decide = (depth: number, before: Made[], around: string[]): Made => {
    left -= 1;
    const after = add();
    const id = `d${branches.length}`;
    const followed =
      before.length > 0 && rand() < 0.6
        ? before[upTo(before.length)]
        : undefined;
    const entry = { id, after, prompt: "?" } as Branch;
    branches.push(entry);
    const count = 2 + upTo(2);
    const whens: (string | string[])[][] = Array.from(
      { length: count },
      () => [],
    );
    if (followed !== undefined)
      for (const outcome of outcomes(followed)) {
        const to = upTo(count + 1);
        if (to < count) whens[to].push(outcome);
      }
    const follows = whens.every((when) => when.length > 0);
    const made: Made = { id, routes: [] };
    const scene = rand() < 0.3;
    const scenes = scene ? [`s${id}`, ...around] : around;
    // A pure choice: no join, each route an ending or a return.
    const pure = !scene && followed === undefined && rand() < 0.2;
    entry.routes = whens.map((when, at): Route => {
      const start = add();
      outer.push(id);
      const nested = depth < 2 ? block(depth + 1, before, scenes) : [];
      outer.pop();
      const end = add();
      made.routes.push({ id: `r${at}`, nested });
      const last = at === count - 1;
      if (goingBack && !last && outer.length > 0 && rand() < 0.4)
        return {
          id: `r${at}`,
          label: "x",
          start,
          end,
          result: "return",
          returnTo: outer[upTo(outer.length)],
          ...(rand() < 0.4 ? { filler: true } : {}),
          ...(follows ? { when } : {}),
        };
      return {
        id: `r${at}`,
        label: "x",
        start,
        end,
        ...(pure
          ? { result: rand() < 0.5 ? "ending" : "return" }
          : last
            ? {}
            : { result: rand() < 0.8 ? "continue" : stops[upTo(2)] }),
        ...(!last && scenes.length > 0 && rand() < 0.6
          ? { then: scenes[upTo(scenes.length)] }
          : {}),
        ...(follows ? { when } : {}),
      };
    });
    if (follows) entry.follows = followed?.id;
    if (scene) {
      const start = add();
      // A scene may test its own decision, as no route of it may.
      block(depth + 1, [...before, made], around);
      entry.sharedHolding = [
        { id: scenes[0], start, end: add(), result: "continue" },
      ];
    }
    const join = add();
    if (!pure) {
      entry.continuingRoute = `r${count - 1}`;
      entry.continueAt = join;
    }
    return made;
  };

  /** Some decisions in a row; those made here, which later ones may follow. */
  const block = (depth: number, before: Made[], around: string[]): Made[] => {
    const here: Made[] = [];
    const rounds = depth === 0 ? 4 : upTo(2);
    for (let k = 0; k < rounds && left > 0; k += 1)
      here.push(decide(depth, [...before, ...here], around));
    return here;
  };
  block(0, [], []);
  add();
  return { items, branches };
}

const regionEnd = ({ routes, shared }: ResolvedDecision): number =>
  Math.max(...[...routes, ...shared].map((part) => part.endIndex));

/** What one reading meets. */
export interface Reading {
  /** Each decision's route taken, -1 where it passes. */
  met: Map<number, number>;
  /** The tests with no pick to go by, which ask. */
  asked: Set<number>;
  /** The item an ending stopped it at; Infinity when it read to the end. */
  stop: number;
  /** Every item it read. */
  items: Set<number>;
}

/**
 * Reads the story once with `picks` at every decision: a choice takes its
 * pick, a test what its picks decide, and its own pick where the decision
 * it tests was passed.
 */
export function read(
  { items }: Story,
  decisions: readonly ResolvedDecision[],
  picks: readonly number[],
): Reading {
  const asked = new Set<number>();
  const taken = (at: number): number => {
    const decision = decisions[at];
    if (decision.follows < 0) return picks[at];
    let tested = decision.follows;
    let takes: readonly Take[] = decision.takes;
    for (;;) {
      const pick = taken(tested);
      if (pick < 0) {
        asked.add(at);
        return picks[at];
      }
      const take = takes[pick];
      if (typeof take === "number") return take;
      tested = take.decision;
      takes = take.takes;
    }
  };
  const met = new Map<number, number>();
  const open: { decision: number; end: number; then: () => number }[] = [];
  /** Enters a shared span or a route, leaving what does not hold it. */
  const enter = (decision: number, start: number, end: number, span = -1) => {
    const own = decisions[decision];
    open.push({
      decision,
      end,
      then: () => {
        if (span >= 0) return own.continueAt;
        const route = own.routes[met.get(decision) as number];
        if (route.then !== undefined) {
          const holder = decisions[route.then.decision];
          const scene = holder.shared[route.then.span];
          while (open.some((part) => part.decision === holder.index))
            open.pop();
          enter(
            holder.index,
            scene.startIndex,
            scene.endIndex,
            route.then.span,
          );
          return scene.startIndex;
        }
        if (own.continuingRoute < 0) return regionEnd(own) + 1;
        // One going back ends the reading: the other picks have the rest.
        return route.continuing || route.result === "continue"
          ? own.continueAt
          : items.length;
      },
    });
    return start;
  };
  let at = 0;
  let stop = Infinity;
  const seen = new Set<number>();
  while (at < items.length) {
    const here = at;
    seen.add(here);
    const fires = decisions.find((decision) => decision.afterIndex === here);
    if (fires !== undefined) {
      const route = taken(fires.index);
      met.set(fires.index, route);
      at =
        route < 0
          ? fires.continueAt
          : enter(
              fires.index,
              fires.routes[route].startIndex,
              fires.routes[route].endIndex,
            );
    } else if (open[open.length - 1]?.end === here) {
      at = open.pop()?.then() ?? at;
      if (at >= items.length) stop = here;
    } else at += 1;
  }
  return { met, asked, stop, items: seen };
}

/** Every combination of picks, or none when there are more than `limit`. */
export function combinations(
  decisions: readonly ResolvedDecision[],
  limit: number,
): number[][] {
  let all: number[][] = [[]];
  for (const { routes } of decisions) {
    all = all.flatMap((picks) => routes.map((_, at) => [...picks, at]));
    if (all.length > limit) return [];
  }
  return all;
}
