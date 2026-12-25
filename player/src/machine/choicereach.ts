// How far each choice reaches (docs/plan.md Phase 69 item 1): for every
// decision a reader answers, the later decisions that test the answer, the
// parts of the story that differ from route to route, and the parts read
// only with one route of each of two choices. Pure: the resolved decisions
// in (`resolveDecisions`), a table out, worked out once at load. Play all
// routes walks a route by it and the branch map draws a line a route from
// it. converter/kinetic_extract/choice_reach.py is the same for `kinetic
// routes`; fixtures/route-shapes.json holds the two to the same answers.
//
// The words used here:
//
// - A CHOICE is a decision that follows nothing. One whose `follows` or
//   `when` table the player cannot read is a choice too, as it plays (a
//   test inside a route of the very decision it names among them, which the
//   format forbids). Any other decision is a TEST.
// - A test reads the pick at the decision it `follows` and at each nested
//   decision its `when` paths go on through. Where one of those is a test
//   itself, it reads what that one reads. So each test comes down to one or
//   more choices, and is a FOLLOWER of each of them. A nested decision whose
//   every route is answered alike is not read.
// - A choice's REACH runs from its `after` item to the last item of its own
//   routes and spans and of all its followers', wherever they stand and
//   whether or not its routes differ there. Reaches may overlap with neither
//   inside the other; each keeps its own end.
// - A route's PARTS are what its reader meets and a reader of another route
//   of the choice does not: its own span, then, in story order, its way
//   through each follower where the routes differ: the route taken there, or
//   that the decision is passed. Two routes may share a part, which a third
//   does not have. A follower's route holds all inside it, a follower nested
//   in it being a part of its own where the routes that come there differ.
// - What a part NEEDS is the picks at other choices without which no reader
//   of the route comes to it. A part may need one of several routes. A pick
//   is no need where every other route has ended the story by then. The
//   routes that hold the choice itself are not listed, its every reader
//   having taken them: a choice made in one route of another needs nothing
//   of that other, wherever it is tested.
// - A PAIRING is a follower's route read only with certain routes of two
//   choices: a test of one inside a part of the other, or a `when` path (or
//   a chain of tests) reading both. Any one of the routes listed for each
//   choice reads it, so one reading of each pairing reads everything. One
//   that needs three choices is listed for each two of them. A decision
//   passed has nothing to read, so it is no pairing.
//
// The shapes that need a rule:
//
// - Shared scenes. A shared span is no part of any route: the route's own
//   `then`, or that of a route nested in it, leads into it, and the first
//   route to come there reads it. A test in one, of the decision it belongs
//   to, has parts only for the routes that lead into it. A test in one of
//   another choice needs a route that leads into it, unless every route
//   does. A choice in one is a choice like any other, made once whichever
//   route led in.
// - Endings. A reader comes to a follower only when the route goes on that
//   far: the continuing route, a `"continue"` one, one whose `then`s end in
//   a `"continue"` span, and every route of a pure choice, which closes and
//   reads on. A route that ends the story or returns to its choice has no
//   part after its end, nor one held by such a route after that one's; one
//   that goes on into an outer decision's span has none in what it leaves.
//   The same holds after a follower that the route always takes such a way
//   through; where that hangs on other picks, the later parts are still
//   listed. A follower's route that only a stopped route would take is in
//   nobody's parts. Nor is it listed as a need that a nested choice did not
//   leave a route early, so what a part needs may fall short there.
// - Going back (`returnTo`). Such a route is its own span alone, `filler` or
//   not. The routes beside it go on as ever.
// - A pick not known. Where the tested decision was passed itself, the test
//   is a question that may read any of its routes, so all of them are parts
//   but those the routes beside it read too: the one case of two parts at
//   one decision that need the same picks. A test of a decision that a
//   reader has not come to, being in a route not taken, reads the pick kept
//   from another reading, so where a tested decision stands adds no need.
//
// A choice is IN PLAY at each item from the one after its `after` item to
// the end of its reach, but for the other routes of the decisions whose
// routes hold it: no reader of those is choosing there.
//
// Cost: near-linear in decisions, routes, pairs of a choice and its
// follower (each times how deep it is nested) and pairings, never in items.
// `WAYS` bounds what a pile of nested paths could multiply to.

import {
  joinsAtContinue,
  type ResolvedDecision,
  type SpanRef,
  type Take,
} from "./machine";

/** Some routes of one decision, by their positions, ascending. */
export interface RoutePicks {
  readonly decision: number;
  readonly routes: readonly number[];
}

/** One part of a route: its own span, or its way through a follower. */
export interface RoutePart {
  /** The choice itself for the route's own span, else the follower. */
  readonly decision: number;
  /** The route of that decision read; -1 where the decision is passed. */
  readonly route: number;
  /** That route's span; -1 and -1 where the decision is passed. */
  readonly startIndex: number;
  readonly endIndex: number;
  /** The picks at other choices it is read with only, by decision index. */
  readonly needs: readonly RoutePicks[];
}

/** How far one choice reaches. */
export interface Reach {
  /** The choice, by its index among the resolved decisions. */
  readonly decision: number;
  /** The tests of it, directly or through others, in story order. */
  readonly followers: readonly number[];
  /** The last item it matters at. */
  readonly endIndex: number;
  /** For each of its routes, by position, its parts in story order. */
  readonly parts: readonly (readonly RoutePart[])[];
  /** Where it is in play: disjoint spans of items, ascending. */
  readonly inPlay: readonly ItemSpan[];
  /**
   * For each follower, by position in `followers`: which of the choice's
   * routes read each of its routes, by position, then which pass it.
   */
  readonly readers: readonly (readonly (readonly number[])[])[];
  /**
   * For each of its routes, by position, where its reader may come to while
   * the choice is in play: spans of items, disjoint and ascending. What
   * another route of the choice, or of a follower, alone reads is not in
   * them. None where nothing follows the choice.
   */
  readonly courses: readonly (readonly ItemSpan[])[];
}

export interface ItemSpan {
  readonly startIndex: number;
  readonly endIndex: number;
}

/** A follower's route read only with these routes of two choices. */
export interface Pairing extends ItemSpan {
  readonly decision: number;
  readonly route: number;
  readonly picks: readonly [RoutePicks, RoutePicks];
}

export interface ChoiceReach {
  /** Every choice, in story order. */
  readonly choices: readonly Reach[];
  /** In story order of what they read, then by their choices. */
  readonly pairings: readonly Pairing[];
  /** The most choices in play at once, and the first item where they are. */
  readonly mostInPlay: number;
  readonly mostAt: number;
}

/** The choices in play at an item, by decision index, in story order. */
export function choicesInPlay(reach: ChoiceReach, index: number): number[] {
  return reach.choices
    .filter(({ inPlay }) =>
      inPlay.some((span) => span.startIndex <= index && index <= span.endIndex),
    )
    .map((choice) => choice.decision);
}

/**
 * One way to come to something: for each choice it depends on, the routes
 * that will do. A choice not in it may be answered any way.
 */
type Way = ReadonlyMap<number, readonly number[]>;

/** Several ways, any of which will do; none when it cannot be. */
type Ways = readonly Way[];

const ANY: Ways = [new Map()];

/** More ways than this to one place are taken as what they have in common. */
const WAYS = 32;

/** How many of a choice's routes leave it open which was picked. */
type AllOf = (choice: number) => number;

/** Both at once; null when no reader does both. */
function both(a: Way, b: Way): Way | null {
  if (a.size === 0) return b;
  if (b.size === 0) return a;
  const out = new Map(a);
  for (const [choice, routes] of b) {
    const had = out.get(choice);
    const kept = had?.filter((route) => routes.includes(route)) ?? routes;
    if (kept.length === 0) return null;
    out.set(choice, kept);
  }
  return out;
}

function union(a: readonly number[], b: readonly number[]): number[] {
  return [...new Set([...a, ...b])].sort((x, y) => x - y);
}

/** Whether every reader who comes by `a` comes by `b` too. */
function within(a: Way, b: Way): boolean {
  for (const [choice, routes] of b)
    if (!a.get(choice)?.every((route) => routes.includes(route))) return false;
  return true;
}

/** The one way that is either of the two exactly; null where none is. */
function either(a: Way, b: Way, all: AllOf): Way | null {
  if (within(a, b)) return b;
  if (within(b, a)) return a;
  if (a.size !== b.size) return null;
  let differs = -1;
  for (const [choice, routes] of a) {
    const other = b.get(choice);
    if (other === undefined) return null;
    if (routes.join() === other.join()) continue;
    if (differs >= 0) return null;
    differs = choice;
  }
  const out = new Map(a);
  const routes = union(a.get(differs) ?? [], b.get(differs) ?? []);
  if (routes.length >= all(differs)) out.delete(differs);
  else out.set(differs, routes);
  return out;
}

/** What every one of `ways` asks for: the least a reader needs. */
function common(ways: Ways, all: AllOf): Way {
  const out = new Map(ways[0]);
  for (const way of ways)
    for (const [choice, routes] of out) {
      const joined = union(routes, way.get(choice) ?? []);
      if (!way.has(choice) || joined.length >= all(choice)) out.delete(choice);
      else out.set(choice, joined);
    }
  return out;
}

/** Adds a way to `ways`, joined with those it differs little from. */
function addWay(ways: Way[], way: Way, all: AllOf): void {
  let added = way;
  for (let k = 0; k < ways.length; ) {
    const joined = either(ways[k], added, all);
    if (joined === null) {
      k += 1;
      continue;
    }
    ways.splice(k, 1);
    added = joined;
    k = 0;
  }
  ways.push(added);
  if (ways.length > WAYS) ways.splice(0, ways.length, common(ways, all));
}

/** The ways to do one of `a` and one of `b` at once. */
function bothOf(a: Ways, b: Ways, all: AllOf): Ways {
  if (a === ANY) return b;
  if (b === ANY) return a;
  const out: Way[] = [];
  for (const one of a)
    for (const other of b) {
      const way = both(one, other);
      if (way !== null) addWay(out, way, all);
    }
  return out;
}

/** Whether a reader coming by `way` may have picked `route` at `choice`. */
const admits = (way: Way, choice: number, route: number): boolean =>
  way.get(choice)?.includes(route) ?? true;

/** `way` without what it asks of `choice`, or what `held` asks as well. */
function without(way: Way, choice: number, held: Way = new Map()): Way {
  const out = new Map(way);
  out.delete(choice);
  for (const [at, routes] of held)
    if (routes.every((route) => way.get(at)?.includes(route))) out.delete(at);
  return out;
}

const byDecision = (a: RoutePicks, b: RoutePicks) => a.decision - b.decision;

function picksOf(way: Way): RoutePicks[] {
  return [...way]
    .map(([decision, routes]) => ({ decision, routes }))
    .sort(byDecision);
}

const wordOf = (picks: readonly RoutePicks[]): string =>
  picks.map(({ decision, routes }) => `${decision}:${routes}`).join(" ");

/** One text for `ways` whatever their order, to tell two apart by. */
const textOf = (ways: Ways): string =>
  [ways.length, ...ways.map((way) => wordOf(picksOf(way))).sort()].join("|");

/**
 * What a decision's picks come to: for each of its routes, and for passing
 * it (last), the ways to it from the choices it reads. Where the decision
 * stands plays no part.
 */
interface Answers {
  readonly routes: readonly Ways[];
  readonly passes: Ways;
}

/** The routes of a choice at a later test. */
interface Coming {
  /** Those that come to it. */
  readonly routes: readonly number[];
  /** How many read on as far as that, whether past it or to it. */
  readonly going: number;
}

function comingBy(course: readonly Course[], index: number): Coming {
  const routes: number[] = [];
  let going = 0;
  course.forEach((spans, route) => {
    if (comesTo(spans, index)) routes.push(route);
    if (spans.some((part) => part.endIndex >= index)) going += 1;
  });
  return { routes, going };
}

/** A choice's reader at one of its followers. */
interface Meeting {
  readonly test: number;
  /** The ways to come to it. */
  readonly into: Ways;
  /** The ways to each of its routes, by position, then to passing it. */
  readonly ways: readonly Ways[];
}

/**
 * How far each choice among the resolved decisions reaches; see the comment
 * at the top of this file.
 */
export function choiceReach(
  decisions: readonly ResolvedDecision[],
): ChoiceReach {
  const order = decisions
    .map((decision) => decision.index)
    .sort((a, b) => decisions[a].afterIndex - decisions[b].afterIndex || a - b);
  const routeCount: AllOf = (choice) => decisions[choice].routes.length;
  const followers = followersOf(decisions, order);
  const leads = leadsOf(decisions);
  const courses = createCourses(decisions, leads);
  const answers = answersOf(decisions, courses, order, routeCount);
  const holders = createHolders(decisions, leads, answers, routeCount);

  const meetings = new Map<number, Meeting[]>();
  /** Each choice's routes' courses, as its followers turn them. */
  const turns = new Map<number, Course[]>();
  // For each test, by choice, the routes of it that come there. The other
  // tests of the choice before it count only for its followers.
  const comings = decisions.map(() => new Map<number, Coming>());
  const coming = (test: number, choice: number): Coming => {
    const known = comings[test].get(choice);
    if (known !== undefined) return known;
    const course = decisions[choice].routes.map((_, at) =>
      courses.route(choice, at),
    );
    const found = comingBy(course, decisions[test].afterIndex);
    comings[test].set(choice, found);
    return found;
  };
  for (const [choice, tests] of followers) {
    const held = holders.of(choice);
    const least = common(held, routeCount);
    const course = decisions[choice].routes.map((_, at) =>
      courses.route(choice, at),
    );
    /** What of them lies behind the followers that turned them. */
    const behind = course.map((): Course => []);
    meetings.set(
      choice,
      tests.map((test): Meeting => {
        const into = bothOf(held, holders.of(test), routeCount);
        const { routes, passes } = answers[test];
        const ways = [...routes, passes].map((answer) =>
          bothOf(into, answer, routeCount),
        );
        const { afterIndex } = decisions[test];
        const here = comingBy(course, afterIndex);
        comings[test].set(choice, here);
        for (const route of here.routes) {
          // Where the route always comes here, it reads on only as its ways
          // through do. What lies behind is done with: the tests are in
          // story order.
          const always = into.some(
            (way) =>
              admits(way, choice, route) &&
              without(way, choice, least).size === 0,
          );
          if (!always) continue;
          const on = ways.flatMap((some, at) =>
            !some.some((way) => admits(way, choice, route))
              ? []
              : at < routes.length
                ? courses.route(test, at)
                : courses.past(test),
          );
          if (on.length === 0) continue;
          const passed = [{ startIndex: 0, endIndex: afterIndex }];
          behind[route] = joined(behind[route], shared(course[route], passed));
          course[route] = turned(course[route], afterIndex, joined(on));
        }
        return { test, into, ways };
      }),
    );
    turns.set(
      choice,
      course.map((spans, route) => joined(behind[route], spans)),
    );
  }

  const pairings = new Map<string, Pairing>();
  /** Each followed choice's courses, for those made only by its routes. */
  const ran = new Map<number, Reach>();
  const choices = order
    .filter((at) => decisions[at].follows < 0)
    .map((choice): Reach => {
      const { routes } = decisions[choice];
      const parts: RoutePart[][] = routes.map((route, at) => [
        { decision: choice, route: at, ...spanOf(route), needs: [] },
      ]);
      const least = common(holders.of(choice), routeCount);
      const readers: number[][][] = [];
      for (const { test, into, ways } of meetings.get(choice) ?? []) {
        const reads: number[][] = ways.map(() => []);
        readers.push(reads);
        const all: AllOf = (at) => coming(test, at).going;
        // Only the routes that come here count: an answer that suits all of
        // them is no difference.
        const here = coming(test, choice).routes.filter((route) =>
          into.some((way) => admits(way, choice, route)),
        );
        ways.forEach((some, at) => {
          const left = lastingBy(some, (at) => coming(test, at)).map((way) =>
            without(way, -1, least),
          );
          const taken = decisions[test].routes[at] as ItemSpan | undefined;
          const place = {
            decision: test,
            route: taken === undefined ? -1 : at,
            ...(taken === undefined ? NOWHERE : spanOf(taken)),
          };
          if (taken !== undefined) pair(pairings, place, choice, left);
          const mine = here.map((route) => {
            const out: Way[] = [];
            for (const way of left)
              if (admits(way, choice, route))
                addWay(out, without(way, choice), all);
            return out;
          });
          here.forEach((route, k) => {
            if (mine[k].length > 0) reads[at].push(route);
          });
          const first = textOf(mine[0] ?? []);
          if (mine.every((out) => textOf(out) === first)) return;
          here.forEach((route, k) => {
            if (mine[k].length > 0)
              parts[route].push({
                ...place,
                needs: picksOf(common(mine[k], all)),
              });
          });
        });
      }
      const tests = followers.get(choice) ?? [];
      const ends = [choice, ...tests].map((at) => regionEnd(decisions[at]));
      const endIndex = Math.max(...ends);
      const inReach = [
        { startIndex: decisions[choice].afterIndex + 1, endIndex },
      ];
      const coursesOf = (turns.get(choice) ?? []).map((course, route) => {
        let left = shared(course, inReach);
        tests.forEach((test, k) => {
          const { afterIndex, routes } = decisions[test];
          const region = {
            startIndex: afterIndex + 1,
            endIndex: regionEnd(decisions[test]),
          };
          const read = routes.flatMap((_, at) =>
            readers[k][at].includes(route) ? courses.route(test, at) : [],
          );
          left = keptTo(left, region, joined(read));
        });
        // A choice made in one route of another keeps to that one's course.
        for (const [other, picks] of least) {
          const held = ran.get(other);
          if (held === undefined) continue;
          left = keptTo(
            left,
            {
              startIndex: decisions[other].afterIndex + 1,
              endIndex: held.endIndex,
            },
            joined(...picks.map((pick) => held.courses[pick])),
          );
        }
        return left;
      });
      const reach: Reach = {
        decision: choice,
        followers: tests,
        endIndex,
        parts,
        inPlay: holders.playedIn(choice, endIndex),
        readers,
        courses: coursesOf,
      };
      if (tests.length > 0) ran.set(choice, reach);
      return reach;
    });
  return {
    choices,
    pairings: [...pairings.values()].sort(
      (a, b) =>
        a.startIndex - b.startIndex ||
        a.picks[0].decision - b.picks[0].decision ||
        a.picks[1].decision - b.picks[1].decision,
    ),
    ...mostOf(choices),
  };
}

const NOWHERE: ItemSpan = { startIndex: -1, endIndex: -1 };

const spanOf = ({ startIndex, endIndex }: ItemSpan): ItemSpan => ({
  startIndex,
  endIndex,
});

/** The last item of a decision's routes and shared spans. */
function regionEnd(decision: ResolvedDecision): number {
  let end = -1;
  for (const part of decision.routes) end = Math.max(end, part.endIndex);
  for (const part of decision.shared) end = Math.max(end, part.endIndex);
  return end;
}

/** Notes the pairings of `choice` that `ways` to a follower's route make. */
function pair(
  pairings: Map<string, Pairing>,
  place: Omit<RoutePart, "needs">,
  choice: number,
  ways: Ways,
): void {
  for (const way of ways) {
    const mine = way.get(choice);
    if (mine === undefined) continue;
    for (const [decision, routes] of way) {
      if (decision === choice) continue;
      const picks: [RoutePicks, RoutePicks] = [
        { decision: choice, routes: mine },
        { decision, routes },
      ];
      picks.sort(byDecision);
      // A test of both is met from each of them.
      const key = `${place.decision}/${place.route} ${wordOf(picks)}`;
      if (!pairings.has(key)) pairings.set(key, { ...place, picks });
    }
  }
}

/** `ways` for the routes that come to a test, asking for no needless one. */
function lastingBy(ways: Ways, coming: (choice: number) => Coming): Ways {
  const out: Way[] = [];
  for (const way of ways) {
    const cut = new Map<number, readonly number[]>();
    let comes = true;
    for (const [choice, routes] of way) {
      const here = coming(choice);
      const kept = routes.filter((route) => here.routes.includes(route));
      if (kept.length === 0) comes = false;
      if (kept.length < here.going) cut.set(choice, kept);
    }
    if (comes) addWay(out, cut, (choice) => coming(choice).going);
  }
  return out;
}

/** The decisions a test's table reads, at any depth. */
function readBy({ follows, takes }: ResolvedDecision): number[] {
  if (follows < 0) return [];
  const out = [follows];
  const walk = (list: readonly Take[]) => {
    for (const take of list)
      if (typeof take !== "number") {
        out.push(take.decision);
        walk(take.takes);
      }
  };
  walk(takes);
  return out;
}

/** For each choice that any test comes down to, those tests in story order. */
function followersOf(
  decisions: readonly ResolvedDecision[],
  order: readonly number[],
): Map<number, number[]> {
  const roots: ReadonlySet<number>[] = [];
  const out = new Map<number, number[]>();
  for (const at of order) {
    const found = new Set<number>();
    for (const read of readBy(decisions[at]))
      if (decisions[read].follows < 0) found.add(read);
      else for (const root of roots[read] ?? []) found.add(root);
    roots[at] = found;
    for (const root of found) {
      const tests = out.get(root);
      if (tests === undefined) out.set(root, [at]);
      else tests.push(at);
    }
  }
  return out;
}

/**
 * Each decision's `Answers`, by its index. A pick whose route does not come
 * to a test (it ended the story, say) is none of the test's answers.
 */
function answersOf(
  decisions: readonly ResolvedDecision[],
  courses: Courses,
  order: readonly number[],
  all: AllOf,
): Answers[] {
  const answers: Answers[] = [];
  for (const at of order) {
    const { follows, takes, routes, afterIndex } = decisions[at];
    if (follows < 0) {
      answers[at] = {
        routes: routes.map((_, route) => [new Map([[at, [route]]])]),
        passes: [],
      };
      continue;
    }
    const found: Way[][] = routes.map(() => []);
    const passes: Way[] = [];
    const add = (to: Way[], ways: Ways) => {
      for (const way of ways) addWay(to, way, all);
    };
    const walk = (tested: number, list: readonly Take[], by: Ways) => {
      // Not come to yet, or passed: no pick is known, so the test asks.
      const known = answers[tested] as Answers | undefined;
      const unknown = bothOf(by, known?.passes ?? ANY, all);
      for (const to of found) add(to, unknown);
      list.forEach((take, route) => {
        const ways = bothOf(by, known?.routes[route] ?? [], all);
        const course = courses.route(tested, route);
        if (ways.length === 0 || !comesTo(course, afterIndex)) return;
        if (typeof take === "object") walk(take.decision, take.takes, ways);
        else add(take < 0 ? passes : found[take], ways);
      });
    };
    walk(follows, takes, ANY);
    answers[at] = { routes: found, passes };
  }
  return answers;
}

/** A route, or else a shared span, whose `then` goes on into another span. */
interface Lead {
  readonly decision: number;
  /** -1 for a span. */
  readonly route: number;
  /** -1 for a route. */
  readonly span: number;
}

const spanKey = ({ decision, span }: SpanRef): string => `${decision}+${span}`;

/** What goes on into each shared span (`spanKey`). */
function leadsOf(decisions: readonly ResolvedDecision[]): Map<string, Lead[]> {
  const leads = new Map<string, Lead[]>();
  const note = (then: SpanRef | undefined, lead: Lead) => {
    if (then === undefined) return;
    const list = leads.get(spanKey(then));
    if (list === undefined) leads.set(spanKey(then), [lead]);
    else list.push(lead);
  };
  for (const { index, routes, shared } of decisions) {
    routes.forEach((part, route) => {
      note(part.then, { decision: index, route, span: -1 });
    });
    shared.forEach((part, span) => {
      note(part.then, { decision: index, route: -1, span });
    });
  }
  return leads;
}

/** Where a reader may come to: spans of items, disjoint and ascending. */
type Course = readonly ItemSpan[];

function joined(...courses: Course[]): Course {
  const out: { startIndex: number; endIndex: number }[] = [];
  const spans = courses.flat();
  spans.sort((a, b) => a.startIndex - b.startIndex);
  for (const { startIndex, endIndex } of spans) {
    const last = out[out.length - 1];
    if (last === undefined || startIndex > last.endIndex + 1)
      out.push({ startIndex, endIndex });
    else last.endIndex = Math.max(last.endIndex, endIndex);
  }
  return out;
}

const comesTo = (course: Course, index: number): boolean =>
  course.some((part) => holds(part, index));

/** What two courses both have. */
function shared(a: Course, b: Course): Course {
  const out: ItemSpan[] = [];
  for (let i = 0, j = 0; i < a.length && j < b.length; ) {
    const startIndex = Math.max(a[i].startIndex, b[j].startIndex);
    const endIndex = Math.min(a[i].endIndex, b[j].endIndex);
    if (startIndex <= endIndex) out.push({ startIndex, endIndex });
    if (a[i].endIndex < b[j].endIndex) i += 1;
    else j += 1;
  }
  return out;
}

/** `course` with only what `kept` has too inside `region`. */
function keptTo(course: Course, region: ItemSpan, kept: Course): Course {
  const { startIndex, endIndex } = region;
  return joined(
    shared(course, [
      { startIndex: 0, endIndex: startIndex - 1 },
      { startIndex: endIndex + 1, endIndex: Infinity },
    ]),
    shared(shared(course, [region]), kept),
  );
}

/** From `index` on, what `course` has past it that `on` has too. */
function turned(course: Course, index: number, on: Course): Course {
  const past = [{ startIndex: index + 1, endIndex: Infinity }];
  return joined(
    [{ startIndex: index, endIndex: index }],
    shared(shared(course, on), past),
  );
}

/** Where a decision's readers read on. */
interface Courses {
  /** All a reader of a route may come to from its first item on. */
  route(decision: number, route: number): Course;
  /** All a reader may come to past a decision's join or close. */
  past(decision: number): Course;
}

function createCourses(
  decisions: readonly ResolvedDecision[],
  leads: ReadonlyMap<string, readonly Lead[]>,
): Courses {
  /** The key of the route or span holding a decision; null for none. */
  const holderKey = (at: number): string | null => {
    const { parent, holderSpan } = decisions[at];
    if (holderSpan >= 0) return spanKey({ decision: parent, span: holderSpan });
    const route = holdingRoute(decisions, at);
    return route < 0 ? null : `${parent}/${route}`;
  };
  // For each route and span, the ways out of it to a span of an outer
  // decision before its own end: from which decision directly inside it.
  const leaving = new Map<string, { from: number; to: SpanRef }[]>();
  for (const list of leads.values())
    for (const { decision, route, span } of list) {
      const own = decisions[decision];
      const to = (route < 0 ? own.shared[span] : own.routes[route]).then;
      for (
        let at = decision, depth = 0;
        to !== undefined && at !== to.decision && depth < decisions.length;
        at = decisions[at].parent, depth += 1
      ) {
        const key = holderKey(at);
        if (key === null) break;
        const ways = leaving.get(key);
        if (ways === undefined) leaving.set(key, [{ from: at, to }]);
        else ways.push({ from: at, to });
      }
    }
  const known = new Map<string, Course>();
  const once = (key: string, find: () => Course): Course => {
    const had = known.get(key);
    if (had !== undefined) return had;
    known.set(key, []); // what a table that goes round comes to
    const course = find();
    known.set(key, course);
    return course;
  };
  /** Out of a route or span by a decision in it that comes after an item. */
  const out = (key: string, after: number): Course[] =>
    (leaving.get(key) ?? [])
      .filter(({ from }) => decisions[from].afterIndex > after)
      .map(({ to }) => span(to));
  const past = (at: number): Course =>
    once(`${at}`, () => {
      const own = decisions[at];
      const from =
        own.continuingRoute >= 0 ? own.continueAt : regionEnd(own) + 1;
      const key = holderKey(at);
      if (key === null) return [{ startIndex: from, endIndex: Infinity }];
      const { parent, holderSpan } = own;
      const route = holdingRoute(decisions, at);
      const { endIndex } =
        holderSpan >= 0
          ? decisions[parent].shared[holderSpan]
          : decisions[parent].routes[route];
      return joined(
        from <= endIndex ? [{ startIndex: from, endIndex }] : [],
        holderSpan >= 0
          ? spanEnd({ decision: parent, span: holderSpan })
          : routeEnd(parent, route),
        ...out(key, own.afterIndex),
      );
    });
  /** On from the end of a shared span, and of a route. */
  const spanEnd = (ref: SpanRef): Course => {
    const own = decisions[ref.decision];
    const { result, then } = own.shared[ref.span];
    if (then !== undefined) return span(then);
    return result === "continue" || own.continuingRoute < 0
      ? past(ref.decision)
      : [];
  };
  const routeEnd = (at: number, place: number): Course => {
    const own = decisions[at];
    const part = own.routes[place];
    if (part.then !== undefined) return span(part.then);
    if (part.returnTo !== undefined) return [];
    return joinsAtContinue(part) || own.continuingRoute < 0 ? past(at) : [];
  };
  const span = (ref: SpanRef): Course =>
    once(spanKey(ref), () =>
      joined(
        [spanOf(decisions[ref.decision].shared[ref.span])],
        spanEnd(ref),
        ...out(spanKey(ref), -1),
      ),
    );
  return {
    past,
    route: (at, place) => {
      const key = `${at}/${place}`;
      return once(key, () =>
        joined(
          [spanOf(decisions[at].routes[place])],
          routeEnd(at, place),
          ...out(key, -1),
        ),
      );
    },
  };
}

const holds = (part: ItemSpan, index: number): boolean =>
  part.startIndex <= index && index <= part.endIndex;

/** The route of its parent holding a decision; -1 when no route does. */
function holdingRoute(
  decisions: readonly ResolvedDecision[],
  at: number,
): number {
  const { parent, holderSpan, afterIndex } = decisions[at];
  if (parent < 0 || holderSpan >= 0) return -1;
  return decisions[parent].routes.findIndex((part) => holds(part, afterIndex));
}

/** What the routes and spans holding a decision make of it. */
interface Holders {
  /** The ways into everything that holds a decision. */
  of(decision: number): Ways;
  /** Where a choice reaching to `endIndex` is in play. */
  playedIn(choice: number, endIndex: number): ItemSpan[];
}

function createHolders(
  decisions: readonly ResolvedDecision[],
  leads: ReadonlyMap<string, readonly Lead[]>,
  answers: readonly Answers[],
  all: AllOf,
): Holders {
  const intoSpan = new Map<string, Ways>();
  /** By any route, or the end of any other span, that goes on into it. */
  const waysInto = (ref: SpanRef): Ways => {
    const key = spanKey(ref);
    const had = intoSpan.get(key);
    if (had !== undefined) return had;
    intoSpan.set(key, []); // what a table that goes round comes to
    const out: Way[] = [];
    for (const { decision, route, span } of leads.get(key) ?? []) {
      const ways =
        route < 0
          ? waysInto({ decision, span })
          : bothOf(of(decision), answers[decision].routes[route], all);
      for (const way of ways) addWay(out, way, all);
    }
    intoSpan.set(key, out);
    return out;
  };
  const known: (Ways | undefined)[] = [];
  const of = (at: number): Ways => {
    const had = known[at];
    if (had !== undefined) return had;
    known[at] = ANY; // what a table that goes round comes to
    const { parent, holderSpan } = decisions[at];
    const route = holdingRoute(decisions, at);
    const ways =
      holderSpan >= 0
        ? waysInto({ decision: parent, span: holderSpan })
        : route < 0
          ? ANY
          : bothOf(of(parent), answers[parent].routes[route], all);
    known[at] = ways;
    return ways;
  };
  return {
    of,
    playedIn(choice, endIndex) {
      const from = decisions[choice].afterIndex + 1;
      const left: ItemSpan[] = [];
      for (
        let at = choice, depth = 0;
        decisions[at].parent >= 0 && depth < decisions.length;
        at = decisions[at].parent, depth += 1
      ) {
        const held = holdingRoute(decisions, at);
        if (held < 0) continue;
        decisions[decisions[at].parent].routes.forEach((part, route) => {
          if (route !== held && part.startIndex >= from) left.push(part);
        });
      }
      left.sort((a, b) => a.startIndex - b.startIndex);
      const out: ItemSpan[] = [];
      let start = from;
      for (const part of left) {
        if (part.startIndex > endIndex) break;
        if (part.startIndex > start)
          out.push({ startIndex: start, endIndex: part.startIndex - 1 });
        start = Math.max(start, part.endIndex + 1);
      }
      if (start <= endIndex) out.push({ startIndex: start, endIndex });
      return out;
    },
  };
}

/** The most choices in play at one item, and the first such item. */
function mostOf(
  choices: readonly Reach[],
): Pick<ChoiceReach, "mostInPlay" | "mostAt"> {
  const steps = new Map<number, number>();
  const step = (index: number, by: number) =>
    steps.set(index, (steps.get(index) ?? 0) + by);
  for (const { inPlay } of choices)
    for (const { startIndex, endIndex } of inPlay) {
      step(startIndex, 1);
      step(endIndex + 1, -1);
    }
  let now = 0;
  let mostInPlay = 0;
  let mostAt = -1;
  for (const [index, by] of [...steps].sort((a, b) => a[0] - b[0])) {
    now += by;
    if (now > mostInPlay) {
      mostInPlay = now;
      mostAt = index;
    }
  }
  return { mostInPlay, mostAt };
}
