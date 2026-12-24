// The branch table resolved in one pass (machine.ts `resolveDecisions`,
// docs/plan.md Phase 69 item 1b), held to the plain way of asking every
// decision about every other (resolvedecisions.testkit.ts): the same table
// for generated stories, sound ones and ones no validator would pass, and
// the time on a large story.

import { describe, expect, it } from "vitest";
import { createMachine, resolveDecisions } from "./machine";
import { generate, newCoverage, seeded } from "./reachgen.testkit";
import { resolveDecisionsPlainly } from "./resolvedecisions.testkit";
import type { Branch, Item, Route, RouteResult, SharedSpan } from "./types";
import { DEFAULT_SETTINGS } from "./types";

interface Story {
  items: Item[];
  branches: Branch[];
}

type Rand = () => number;

const text = (id: string): Item => ({ id, type: "text", text: id });

const pick = <T>(rand: Rand, from: readonly T[]): T =>
  from[Math.floor(rand() * from.length)];

/** Every span and route of a decision, to spoil. */
const partsOf = (branch: Branch): (Route | SharedSpan)[] => [
  ...branch.routes,
  ...(branch.shared ?? []),
  ...(branch.sharedHolding ?? []),
];

/** Makes some decisions follow an earlier one, by route or by path. */
function addFollows(branches: Branch[], rand: Rand): void {
  for (const branch of branches) {
    if (rand() >= 0.5) continue;
    const followed = pick(rand, branches);
    branch.follows = followed.id;
    const outcomes = followed.routes.flatMap((route): (string | string[])[] => {
      const inner = pick(rand, branches);
      return rand() < 0.7
        ? [route.id]
        : inner.routes.map((deep) => [route.id, inner.id, deep.id]);
    });
    for (const route of branch.routes) {
      const when = outcomes.splice(0, Math.ceil(rand() * 2));
      if (when.length > 0) route.when = when;
    }
  }
}

/** A sound story of the reach tests' generator, with tests of choices. */
function soundStory(seed: number): Story {
  const story = generate(
    seeded(seed),
    newCoverage(),
    seeded(seed + 1),
    seeded(seed + 2),
  );
  const branches = [...(story.branches ?? [])];
  addFollows(branches, seeded(seed + 3));
  return { items: [...story.items], branches };
}

/** A sound story with some of its fields moved, dropped or misnamed. */
function spoiltStory(seed: number): Story {
  const { items, branches } = soundStory(seed);
  const rand = seeded(seed + 4);
  const item = () => (rand() < 0.1 ? "nowhere" : pick(rand, items).id);
  for (let left = 1 + Math.floor(rand() * 6); left > 0; left -= 1) {
    if (branches.length === 0) break;
    const branch = pick(rand, branches);
    const part = pick(rand, partsOf(branch));
    const other = pick(rand, branches);
    pick(rand, [
      () => {
        part.start = item();
      },
      () => {
        part.end = item();
      },
      () => {
        branch.after = item();
      },
      () => {
        branch.continueAt = item();
      },
      () => {
        // The very span of a part of another decision.
        const { start, end } = pick(rand, partsOf(other));
        part.start = start;
        part.end = end;
      },
      () => {
        branch.after = other.after;
      },
      () => {
        branch.id = other.id;
      },
      () => {
        part.id = pick(rand, partsOf(other)).id;
      },
      () => {
        part.then = pick(rand, partsOf(other)).id;
      },
      () => {
        branches.splice(branches.indexOf(branch), 1);
        branches.splice(Math.floor(rand() * branches.length), 0, branch);
      },
      () => {
        pick(rand, items).id = pick(rand, items).id;
      },
    ])();
  }
  return { items, branches };
}

/** Decisions anywhere over few items: spans that cross, repeat or loop. */
function scatteredStory(seed: number): Story {
  const rand = seeded(seed);
  const items = Array.from({ length: 6 + Math.floor(rand() * 30) }, (_, k) =>
    text(`i${k}`),
  );
  const names = ["s0", "s1", "s2", "s3"];
  const results: (RouteResult | undefined)[] = [
    undefined,
    "ending",
    "return",
    "continue",
  ];
  const item = () => (rand() < 0.01 ? "nowhere" : pick(rand, items).id);
  const part = (id: string, near: number, wide: number) => {
    const from = Math.min(items.length - 1, near + Math.floor(rand() * 6));
    const to = Math.min(items.length - 1, from + Math.floor(rand() * wide));
    const result = pick(rand, results);
    return {
      id,
      start: rand() < 0.01 ? "nowhere" : `i${from}`,
      end: `i${to}`,
      ...(result === undefined ? {} : { result }),
      ...(rand() < 0.4 ? { then: pick(rand, names) } : {}),
    };
  };
  const branches = Array.from(
    { length: 1 + Math.floor(rand() * 8) },
    (_, d): Branch => {
      const near = Math.floor(rand() * items.length);
      const wide = pick(rand, [2, 6, items.length]);
      const routes = [0, 1, 2]
        .slice(0, rand() < 0.02 ? 1 : 2 + Math.floor(rand() * 2))
        .map(
          (r): Route => ({
            ...part(`r${r}`, near, wide),
            label: "x",
            ...(rand() < 0.2
              ? { returnTo: `d${Math.floor(rand() * 8)}`, filler: true }
              : {}),
          }),
        );
      const spans = () =>
        names
          .filter(() => rand() < 0.3)
          .map((name) => part(name, pick(rand, [0, near]), items.length));
      return {
        id: `d${rand() < 0.05 ? 0 : d}`,
        after: rand() < 0.5 ? `i${near}` : item(),
        prompt: "?",
        routes,
        shared: spans(),
        sharedHolding: spans(),
        ...(rand() < 0.8 ? { continuingRoute: "r0", continueAt: item() } : {}),
      };
    },
  );
  addFollows(branches, rand);
  return { items, branches };
}

describe("the branch table resolved in one pass", () => {
  // What the stories must hold for the comparison to mean anything.
  const wants = {
    sound: { held: 500, inSpan: 200, follows: 100, thens: 500, returns: 200 },
    spoilt: { held: 500, inSpan: 200, follows: 100, thens: 500, returns: 200 },
    scattered: { held: 500, inSpan: 200, follows: 50, thens: 500, returns: 10 },
  };
  for (const [name, make] of [
    ["sound", soundStory],
    ["spoilt", spoiltStory],
    ["scattered", scatteredStory],
  ] as const)
    it(`is the plain way's on 2,000 ${name} stories`, () => {
      const seen = { held: 0, inSpan: 0, follows: 0, thens: 0, returns: 0 };
      let dropped = 0;
      for (let seed = 1; seed <= 2_000; seed += 1) {
        const { items, branches } = make(seed * 10);
        const table = resolveDecisions(items, branches);
        expect(table, `seed ${seed * 10}`).toStrictEqual(
          resolveDecisionsPlainly(items, branches),
        );
        dropped += branches.length - table.length;
        for (const decision of table) {
          if (decision.parent >= 0) seen.held += 1;
          if (decision.holderSpan >= 0) seen.inSpan += 1;
          if (decision.follows >= 0) seen.follows += 1;
          for (const route of decision.routes) {
            if (route.then !== undefined) seen.thens += 1;
            if (route.returnTo !== undefined) seen.returns += 1;
          }
        }
      }
      for (const [what, least] of Object.entries(wants[name]))
        expect(seen[what as keyof typeof seen], what).toBeGreaterThan(least);
      if (name === "sound") expect(dropped).toBe(0);
      else expect(dropped).toBeGreaterThan(500);
    }, 60_000);
});

/** Where the decisions of a large story are laid out (`largeStory`). */
type Layout = "line" | "route" | "span" | "scenes";

/**
 * A story of `count` decisions over 160,000 items, each a test of the one
 * before it whose first route goes on into the first of two shared spans of
 * its own, which goes on into the second. They follow one another
 * (`"line"`), or lie in a route of the first decision (`"route"`), in a
 * shared span of it (`"span"`), or half in each of two spans of it
 * (`"scenes"`). In the route, and in the first of the two scenes, every
 * other one goes on into the outer decision's last span instead.
 */
function largeStory(count: number, layout: Layout): Story {
  const items: Item[] = [];
  const branches: Branch[] = [];
  const run = Math.max(1, Math.floor(160_000 / (6 * count)) - 1);
  const add = (length = run) => {
    const start = `i${items.length}`;
    for (let k = 0; k < length; k += 1) items.push(text(`i${items.length}`));
    return { start, end: `i${items.length - 1}` };
  };
  const joins = { result: "continue" } as const;
  const decide = (at: number, out: boolean) => {
    const branch: Branch = {
      id: `d${at}`,
      after: add().end,
      prompt: "?",
      routes: ["r0", "r1"].map((id) => ({
        id,
        label: "x",
        ...add(),
        ...joins,
        ...(at > 1 ? { when: [id] } : {}),
      })),
      shared: [
        { id: `s${at}`, ...add(), ...joins, then: `t${at}` },
        { id: `t${at}`, ...add(), ...joins },
      ],
      continuingRoute: "r1",
      ...(at > 1 ? { follows: `d${at - 1}` } : {}),
    };
    branch.routes[0].then = out && at % 2 === 1 ? "last" : `s${at}`;
    branches.push(branch);
    branch.continueAt = add(1).start;
  };
  const decideAll = (from: number, to: number, out: boolean) => {
    const { start } = add(1);
    for (let at = from; at < to; at += 1) decide(at, out);
    return { start, end: add(1).end };
  };
  if (layout === "line") decideAll(1, count, false);
  else {
    const outer = { id: "d0", after: add(1).end, prompt: "?" } as Branch;
    branches.push(outer);
    const half = { route: count, span: 1, scenes: count >> 1 }[layout];
    const first = () => decideAll(1, half, true);
    outer.routes = [
      {
        id: "r0",
        label: "x",
        ...(layout === "route" ? first() : add(1)),
        ...joins,
        then: layout === "scenes" ? "first" : "last",
      },
      { id: "r1", label: "x", ...add(1) },
    ];
    outer.sharedHolding = [
      ...(layout === "scenes" ? [{ id: "first", ...first(), ...joins }] : []),
      { id: "last", ...decideAll(half, count, false), ...joins },
    ];
    outer.continuingRoute = "r1";
    outer.continueAt = add(1).start;
  }
  while (items.length < 160_000) add(1);
  return { items, branches };
}

describe("the time the branch table takes at every load", { retry: 2 }, () => {
  // docs/plan.md Phase 69 item 1b. The quickest of five, two retries and
  // limits well over what is measured (about 50 ms at 8,000 decisions), so
  // other work on the machine does not decide it: the search this replaced
  // took 3.7 s or more there.
  const quickest = (run: () => void): number =>
    Math.min(
      ...[1, 2, 3, 4, 5].map(() => {
        const from = performance.now();
        run();
        return performance.now() - from;
      }),
    );

  for (const layout of ["line", "route", "span", "scenes"] as const)
    for (const [count, most] of [
      [2_000, 100],
      [8_000, 500],
    ] as const)
      it(`is under ${most} ms on 160,000 items and ${count} decisions, ${layout}`, () => {
        const { items, branches } = largeStory(count, layout);
        expect(items).toHaveLength(160_000);
        const table = resolveDecisions(items, branches);
        expect(table.length).toBeGreaterThanOrEqual(count - 1);
        expect(
          table.filter((d) => d.follows >= 0 && d.routes[0].then !== undefined),
        ).toHaveLength(count - 2);
        expect(
          quickest(() => resolveDecisions(items, branches)),
          "the table",
        ).toBeLessThan(most);
        expect(
          quickest(() =>
            createMachine({ items, branches, settings: DEFAULT_SETTINGS }),
          ),
          "the machine with it",
        ).toBeLessThan(2 * most);
      }, 60_000);

  it("is under 600 ms for a save of 20,000 decisions whose routes got new ends", () => {
    // Every route completed and no route's or span's end seen, as after the
    // folder's routes were extended: each completion is checked against the
    // decisions nested in its route.
    const { items, branches } = largeStory(20_000, "route");
    const table = resolveDecisions(items, branches);
    const ends = new Set(
      table.flatMap(({ routes, shared }) =>
        [...routes, ...shared].map((part) => part.endIndex),
      ),
    );
    const options = { items, branches, settings: DEFAULT_SETTINGS };
    const all = table.map(({ index, routes }) => ({
      decision: index,
      routes: routes.map((_, route) => route),
    }));
    const resumeContext = {
      ...createMachine(options).exportContext(),
      visited: items.map((_, at) => at).filter((at) => !ends.has(at)),
      playedRoutes: all,
      completedRoutes: all,
    };
    expect(
      quickest(() => createMachine({ ...options, resumeContext })),
    ).toBeLessThan(600);
  }, 60_000);
});
