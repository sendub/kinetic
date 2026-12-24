// How far each choice reaches (choicereach.ts) in the words
// fixtures/route-shapes.json gives it, for the tests that hold it and
// `kinetic routes` (converter/tests/test_routes.py `reach_text`) to the
// same answers.

import type { ChoiceReach, RoutePart, RoutePicks } from "./choicereach";
import type { ResolvedDecision } from "./machine";
import type { Item } from "./types";

export interface ReachText {
  most: number;
  mostAt: string | null;
  choices: Record<
    string,
    {
      items: number;
      last: string;
      followers: string[];
      routes: Record<string, string[]>;
    }
  >;
  pairings: string[];
}

export function describeReach(
  items: readonly Item[],
  decisions: readonly ResolvedDecision[],
  reach: ChoiceReach,
): ReachText {
  const picks = (at: RoutePicks): string =>
    `${decisions[at.decision].id}/${at.routes
      .map((route) => decisions[at.decision].routes[route].id)
      .join("|")}`;
  const place = (part: { decision: number; route: number }): string => {
    const { id, routes } = decisions[part.decision];
    return part.route < 0 ? `${id} passes` : `${id}/${routes[part.route].id}`;
  };
  const words = (part: RoutePart): string =>
    part.needs.length > 0
      ? `${place(part)} with ${part.needs.map(picks).join(" + ")}`
      : place(part);
  return {
    most: reach.mostInPlay,
    mostAt: items[reach.mostAt]?.id ?? null,
    choices: Object.fromEntries(
      reach.choices.map((choice) => {
        const { id, afterIndex, routes } = decisions[choice.decision];
        return [
          id,
          {
            items: choice.endIndex - afterIndex,
            last: items[choice.endIndex].id,
            followers: choice.followers.map((at) => decisions[at].id),
            routes: Object.fromEntries(
              choice.parts.map((parts, route) => [
                routes[route].id,
                parts.map(words),
              ]),
            ),
          },
        ];
      }),
    ),
    pairings: reach.pairings.map(
      (pair) => `${place(pair)}: ${pair.picks.map(picks).join(" + ")}`,
    ),
  };
}
