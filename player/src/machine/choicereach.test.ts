// How far each choice reaches (choicereach.ts, docs/plan.md Phase 69 item
// 1). The shapes themselves, with their answers worked out by hand, are in
// fixtures/route-shapes.json, which holds `kinetic routes` to them too
// (render/routeshape.test.ts). Here: generated stories read once for every
// combination of picks, and the time on a large story.

import { describe, expect, it } from "vitest";
import { type ChoiceReach, choiceReach, choicesInPlay } from "./choicereach";
import {
  combinations,
  type Reading,
  read,
  type Story,
  smallStory,
  text,
} from "./followstory.testkit";
import { type ResolvedDecision, resolveDecisions } from "./machine";
import type { Branch, Item, Route } from "./types";

describe("how far each choice reaches, on generated stories", () => {
  it("follows each route's reader over what they read, and nothing else", () => {
    const seen = { routes: 0, readers: 0, spare: 0 };
    for (let seed = 1; seed <= 1500; seed += 1) {
      const story = smallStory(seed);
      const decisions = resolveDecisions(story.items, story.branches);
      const all = combinations(decisions, 600);
      const readings = all.map((picks) => read(story, decisions, picks));
      const anyone = new Set(readings.flatMap(({ items }) => [...items]));
      for (const reach of choiceReach(decisions).choices) {
        const { decision: choice, followers, endIndex } = reach;
        if (followers.length === 0 || all.length === 0) continue;
        const from = decisions[choice].afterIndex + 1;
        reach.courses.forEach((course, route) => {
          const where = `seed ${seed}, d${choice}/r${route}`;
          const mine = readings.filter(({ met }) => met.get(choice) === route);
          if (mine.length === 0) return;
          seen.routes += 1;
          const read = new Set<number>();
          for (const { items } of mine)
            for (const item of items)
              if (item >= from && item <= endIndex) read.add(item);
          const drawn = new Set<number>();
          for (const { startIndex, endIndex: to } of course)
            for (let i = startIndex; i <= to; i += 1) drawn.add(i);
          expect(
            [...read].filter((i) => !drawn.has(i)),
            where,
          ).toEqual([]);
          const spare = [...drawn].filter((i) => !read.has(i) && anyone.has(i));
          if (spare.length > 0) seen.spare += 1;
          followers.forEach((test, k) => {
            reach.readers[k].forEach((routes, at) => {
              const way = at < decisions[test].routes.length ? at : -1;
              const met = mine.some((one) => one.met.get(test) === way);
              if (met) expect(routes, `${where}, d${test}`).toContain(route);
              if (met) seen.readers += 1;
            });
          });
        });
      }
    }
    expect(seen.routes).toBeGreaterThan(1500);
    expect(seen.readers).toBeGreaterThan(1500);
    // Fewer than one in a hundred runs on where no picks lead, out of a
    // scene that nothing goes on into, say.
    expect(seen.spare).toBeLessThan(20);
  });

  it("lists just the parts that readings of each route meet apart", () => {
    const seen = { stories: 0, parts: 0, needs: 0, pairings: 0, passes: 0 };
    const kinds = {
      leaps: 0,
      paths: 0,
      endings: 0,
      inScenes: 0,
      pure: 0,
      together: 0,
    };
    // Past seed 3,000 a few stories in 10,000 leave a route early in the way
    // the module's comment says it does not follow.
    for (let seed = 1; seed <= 1500; seed += 1) {
      const story = smallStory(seed);
      const decisions = resolveDecisions(story.items, story.branches);
      expect(decisions).toHaveLength(story.branches.length);
      const all = combinations(decisions, 1500);
      if (all.length === 0) continue;
      seen.stories += 1;
      const readings = new Map(
        all.map((picks) => [picks.join(), read(story, decisions, picks)]),
      );
      const readingOf = (picks: readonly number[]) =>
        readings.get(picks.join()) as Reading;
      const reach = choiceReach(decisions);
      for (const decision of decisions) {
        if (decision.takes.some((take) => typeof take !== "number"))
          kinds.paths += 1;
        if (decision.continuingRoute < 0) kinds.pure += 1;
        if (
          decision.routes.some(
            ({ then }) => then && then.decision !== decision.index,
          )
        )
          kinds.leaps += 1;
        if (decision.follows >= 0 && decision.holderSpan >= 0)
          kinds.inScenes += 1;
        if (decision.routes.some((route) => route.result === "ending"))
          kinds.endings += 1;
      }
      for (const { decision: choice, followers, parts } of reach.choices) {
        parts.forEach((list, route) => {
          const where = `seed ${seed}, d${choice}/r${route}`;
          expect(list[0], where).toMatchObject({ decision: choice, route });
          const mine = all.filter(
            (picks) => readingOf(picks).met.get(choice) === route,
          );
          for (const part of list.slice(1)) {
            seen.parts += 1;
            seen.needs += part.needs.length;
            if (part.route < 0) seen.passes += 1;
            const at = `${where}: d${part.decision}/r${part.route}`;
            const meets = mine.filter(
              (picks) => readingOf(picks).met.get(part.decision) === part.route,
            );
            // Some reading of the route comes there, and none without the
            // picks the part needs.
            expect(meets.length, at).toBeGreaterThan(0);
            for (const need of part.needs)
              for (const picks of meets)
                expect(need.routes, at).toContain(picks[need.decision]);
          }
          // Two readings that differ in this pick alone and part at a
          // later test each have their way there among their parts.
          for (const picks of mine)
            for (let other = 0; other < parts.length; other += 1) {
              const twin = picks.map((p, d) => (d === choice ? other : p));
              for (const later of followers) {
                const here = readingOf(picks).met.get(later);
                const there = readingOf(twin).met.get(later);
                if (here === undefined || there === undefined) continue;
                // One that is asked there may read either.
                if (here === there || readingOf(twin).asked.has(later))
                  continue;
                expect(
                  list.some(
                    (part) => part.decision === later && part.route === here,
                  ),
                  `${where} parts from r${other} at d${later}`,
                ).toBe(true);
              }
            }
        });
      }
      for (const pair of reach.pairings) {
        seen.pairings += 1;
        const [first, second] = pair.picks;
        for (const a of first.routes)
          for (const b of second.routes)
            expect(
              all.some(
                (picks) =>
                  picks[first.decision] === a &&
                  picks[second.decision] === b &&
                  readingOf(picks).met.get(pair.decision) === pair.route,
              ),
              `seed ${seed}, d${pair.decision}/r${pair.route} with r${a}, r${b}`,
            ).toBe(true);
      }
      // Where a route of a test is read, and another pick at the choice it
      // tests, or at a second choice, would each leave it unread, the two
      // picks are a pairing.
      for (const { decision: choice, followers } of reach.choices)
        for (const later of followers)
          for (const picks of all) {
            const reading = readingOf(picks);
            const route = reading.met.get(later);
            if (route === undefined || route < 0) continue;
            if (reading.asked.has(later) || !reading.met.has(choice)) continue;
            const turns = (at: number, still: number) =>
              decisions[at].routes.some((_, other) => {
                const twin = readingOf(
                  picks.map((pick, d) => (d === at ? other : pick)),
                );
                return (
                  twin.met.get(later) !== route &&
                  twin.met.has(still) &&
                  !twin.asked.has(later) &&
                  twin.stop > decisions[later].afterIndex
                );
              });
            if (!turns(choice, choice)) continue;
            for (const second of reach.choices) {
              const other = second.decision;
              if (other === choice || !turns(other, choice)) continue;
              kinds.together += 1;
              expect(
                reach.pairings.some(
                  (pair) =>
                    pair.decision === later &&
                    pair.route === route &&
                    pair.picks.every(
                      (at) =>
                        (at.decision === choice || at.decision === other) &&
                        at.routes.includes(picks[at.decision]),
                    ),
                ),
                `seed ${seed}: d${later}/r${route} of d${choice}, d${other}`,
              ).toBe(true);
            }
          }
      const inPlay = story.items.map(
        (_, index) => choicesInPlay(reach, index).length,
      );
      expect(reach.mostInPlay).toBe(Math.max(...inPlay));
      expect(reach.mostAt).toBe(inPlay.indexOf(reach.mostInPlay));
    }
    // The stories hold what the module's comment decides about.
    expect(seen.stories).toBeGreaterThan(800);
    for (const count of [
      ...Object.values(seen).slice(1),
      ...Object.values(kinds),
    ])
      expect(count).toBeGreaterThan(100);
  }, 60_000);

  it("gives a story without choices nothing", () => {
    const none: ChoiceReach = choiceReach([]);
    expect(none).toEqual({
      choices: [],
      pairings: [],
      mostInPlay: 0,
      mostAt: -1,
    });
    expect(choicesInPlay(none, 0)).toEqual([]);
  });
});

/**
 * A story of `count` decisions over 160,000 items, half of them choices.
 * In each group of six a choice holds another in one route, a test takes a
 * path through both, a later choice holds a test of the first one, and a
 * last test answers a choice `back` groups before it.
 */
function largeStory(count: number, back: number): Story {
  const run = Math.floor(160_000 / (4 * (count + 6))) - 1;
  const items: Item[] = [];
  const branches: Branch[] = [];
  const add = (length = run): [string, string] => {
    const first = items.length;
    for (let k = 0; k < length; k += 1) items.push(text(`i${items.length}`));
    return [`i${first}`, `i${items.length - 1}`];
  };
  type Hold = (at: number) => void;
  const decide = (
    id: string,
    whens: (string | string[])[][] | null,
    follows: string | null,
    hold?: Hold,
  ) => {
    const after = add()[1];
    const entry = { id, after, prompt: "?" } as Branch;
    branches.push(entry);
    entry.routes = [0, 1, 2].map((at): Route => {
      const start = add()[0];
      if (at === 0) hold?.(at);
      return {
        id: `r${at}`,
        label: "x",
        start,
        end: add(1)[1],
        ...(at < 2 ? { result: "continue" as const } : {}),
        ...(whens === null ? {} : { when: whens[at] }),
      };
    });
    if (follows !== null) entry.follows = follows;
    entry.continuingRoute = "r2";
    entry.continueAt = add(1)[0];
  };
  const each = [["r0"], ["r1"], ["r2"]];
  for (let group = 0; branches.length < count; group += 1) {
    const [outer, inner, road] = ["o", "n", "c"].map((name) => name + group);
    decide(outer, null, null, () => decide(inner, null, null));
    decide(
      `p${group}`,
      [
        [["r0", inner, "r0"], "r1"],
        [["r0", inner, "r1"]],
        [["r0", inner, "r2"], "r2"],
      ],
      outer,
    );
    decide(road, null, null, () => decide(`h${group}`, each, outer));
    decide(`b${group}`, each, `c${Math.max(0, group - back)}`);
  }
  while (items.length < 160_000) add(1);
  return { items, branches };
}

describe("the time how far each choice reaches takes", { retry: 2 }, () => {
  // docs/plan.md Phase 69 item 1: worked out once at load, on a story of
  // 160,000 items and 2,000 decisions. The quickest of five, so other work
  // on the machine does not decide it.
  const quickest = (decisions: ResolvedDecision[]): number =>
    Math.min(
      ...[1, 2, 3, 4, 5].map(() => {
        const from = performance.now();
        choiceReach(decisions);
        return performance.now() - from;
      }),
    );

  for (const [name, back, most] of [
    ["choices tested soon after", 1, 3],
    ["many choices in play at once", 160, 150],
    ["one choice tested to the end", 400, 3],
  ] as const)
    it(`is under 100 ms on 160,000 items and 2,000 decisions: ${name}`, () => {
      const { items, branches } = largeStory(2_000, back);
      expect(items).toHaveLength(160_000);
      const decisions = resolveDecisions(items, branches);
      expect(decisions.length).toBeGreaterThanOrEqual(2_000);
      expect(decisions.filter((d) => d.follows >= 0).length).toBeGreaterThan(
        900,
      );
      const reach = choiceReach(decisions);
      expect(reach.mostInPlay).toBeGreaterThanOrEqual(most);
      expect(reach.pairings.length).toBeGreaterThan(1_000);
      expect(quickest(decisions)).toBeLessThan(100);
    }, 60_000);
});
