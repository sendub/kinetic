// A reader who moves about: seeded walks of a story read whole under Play
// all routes with other moves mixed in, what such a walk leaves unread, and
// the small story and few moves a failing one shrinks to
// (wholeroutes.test.ts, "nothing is lost").

import { bookmarkSubject, mergeProgress } from "../render/bookmarks";
import { runJump } from "../render/mapmodel";
import { routeLines } from "../render/routelines";
import { sanitizeContext } from "../storage/idb";
import { createContextCodec } from "../storage/ids";
import { choiceReach } from "./choicereach";
import type { Story } from "./followstory.testkit";
import { createMachine, type Machine, resolveDecisions } from "./machine";
import { seeded } from "./reachgen.testkit";
import type { MachineContext, MachineSettings, Scheduler } from "./types";
import { DEFAULT_SETTINGS } from "./types";

export const PLAY: MachineSettings = {
  ...DEFAULT_SETTINGS,
  playAllRoutes: true,
};

/**
 * The moves a reader makes besides Space, each by the number that says how
 * far or where, so that a walk is a list of them and can be cut down.
 */
export type Move =
  | { readonly kind: "read"; readonly presses: number }
  | { readonly kind: "back" | "forward"; readonly notches: number }
  | { readonly kind: "reload" }
  /** Off, `presses` of Space with the reader's own picks, and on again. */
  | {
      readonly kind: "switch" | "switchreload";
      readonly presses: number;
      readonly pick: number;
    }
  /** A click on the branch map: a route of a decision, or a shared scene. */
  | { readonly kind: "map"; readonly at: number; readonly route: number }
  /**
   * A click there on a part of a test, on a route that reads it; `bare`, on
   * whatever route the reader is on.
   */
  | {
      readonly kind: "part";
      readonly at: number;
      readonly route: number;
      readonly bare?: boolean;
    }
  | { readonly kind: "scene"; readonly at: number; readonly span: number }
  /** A click on a chapter that starts at a read item. */
  | { readonly kind: "chapter"; readonly at: number }
  | { readonly kind: "end" }
  /** A bookmark is taken here, or the last one taken is opened. */
  | { readonly kind: "mark" | "bookmark" };

/** `switchread`: a `switch` that reads on while the setting is off. */
export type MoveKind = Move["kind"] | "switchread";

/** One timer at a time, run by hand: what the machine needs of time. */
function handScheduler(): Scheduler & { run(): boolean } {
  let next: (() => void) | null = null;
  return {
    schedule(callback) {
      next = callback;
      return callback;
    },
    cancel(handle) {
      if (next === handle) next = null;
    },
    run() {
      const now = next;
      next = null;
      now?.();
      return now !== null;
    },
  };
}

/** The context as a store gives it back. */
export function stored(from: Story, context: MachineContext): MachineContext {
  const codec = createContextCodec(from.items, from.branches);
  const saved = JSON.parse(JSON.stringify(codec.toSaved(context)));
  const kept = sanitizeContext(saved);
  const back = kept === undefined ? undefined : codec.fromSaved(kept);
  if (back === undefined) throw new Error("the context did not come back");
  return back;
}

export interface Walk {
  /** Every item reading showed, as often as it did. */
  readonly shown: readonly number[];
  readonly visited: ReadonlySet<number>;
  /** Whether it came to the end card, within the presses allowed. */
  readonly ended: boolean;
  /** With `traced`: what each press or move showed. */
  readonly trace: readonly string[];
}

/** Reads `story` with `moves` on the way, then on with Space to its end. */
export function walkWith(
  story: Story,
  moves: readonly Move[],
  settings: MachineSettings = PLAY,
  traced = false,
): Walk {
  const { items, branches } = story;
  const decisions = resolveDecisions(items, branches);
  const followed = new Set(
    choiceReach(decisions)
      .choices.filter(({ followers }) => followers.length > 0)
      .map(({ decision }) => decision),
  );
  let time = handScheduler();
  const make = (
    resumeContext?: MachineContext,
    now: MachineSettings = settings,
  ): Machine => {
    time = handScheduler();
    return createMachine({
      items,
      branches,
      settings: now,
      autoAdvance: false,
      scheduler: time,
      ...(resumeContext === undefined ? {} : { resumeContext }),
    });
  };
  let machine = make();
  const shown: number[] = [machine.getState().cursor];
  const trace: string[] = [];
  let arrival = machine.arrival().number;
  const say = (what: string): void => {
    if (!traced) return;
    const { cursor, choice, skipping, endCard } = machine.getState();
    const { autoPick, walkRoute } = choice ?? {};
    let asked = "";
    if (choice !== undefined) {
      const next = autoPick && `:${choice.routes[autoPick.routeIdx].id}`;
      const back = walkRoute === undefined ? "" : `~${walkRoute}`;
      asked = `<${choice.decisionId}${next ?? back}>`;
    }
    const over = `${skipping ? " skipping" : ""}${endCard ? " END" : ""}`;
    trace.push(`${what} ${items[cursor].id}${asked}${over}`);
  };
  say("start");
  const note = (): void => {
    const now = machine.arrival();
    if (now.number === arrival) return;
    arrival = now.number;
    if (now.kind === "read") shown.push(machine.getState().cursor);
  };
  /** One press of Space, or what a choice that waits needs; false at rest. */
  const press = (pick = -1): boolean => {
    const { choice, skipping } = machine.getState();
    const { number } = machine.arrival();
    if (skipping) time.run();
    else if (choice !== undefined && choice.autoPick === undefined) {
      const routes =
        decisions.find(({ id }) => id === choice.decisionId)?.routes ?? [];
      const own = routes.findIndex(({ filler }) => filler !== true);
      const { walkRoute = Math.max(0, own) } = choice;
      machine.choose(pick < 0 ? walkRoute : pick % routes.length);
    } else machine.advance();
    note();
    const after = machine.getState();
    return machine.arrival().number !== number || after.choice !== undefined;
  };
  /** The map's rule: its `after` item read, or a route of it entered. */
  const reachedNow = (at: number): boolean => {
    const context = machine.exportContext();
    return (
      context.visited.includes(decisions[at].afterIndex) ||
      context.playedRoutes.some(({ decision }) => decision === at)
    );
  };
  /** Whether some route or scene goes on into a scene: the map draws a way. */
  const ledInto = (decision: number, span: number): boolean =>
    decisions.some(({ routes, shared }) =>
      [...routes, ...shared].some(
        ({ then }) => then?.decision === decision && then.span === span,
      ),
    );
  /**
   * The route clicked: `route`, but never one that is the reader's own way
   * of leaving something out: a filler one ("Choose again" leaves the route
   * it is in, content-format.md, "Branches"), or a choice's continuing one
   * while another is unread, where nothing later tests the choice.
   */
  const mapRoute = (at: number, route: number): number => {
    const { routes, continuingRoute } = decisions[at];
    const open = routes.flatMap(({ filler }, at) => (filler ? [] : [at]));
    const picked = open[route % open.length];
    if (picked !== continuingRoute || followed.has(at)) return picked;
    const { completedRoutes = [] } = machine.exportContext();
    const done = completedRoutes.find(({ decision }) => decision === at);
    const unread = routes.findIndex(
      ({ filler }, other) =>
        other !== picked && filler !== true && !done?.routes.includes(other),
    );
    return unread < 0 ? picked : unread;
  };
  const jumps = {
    openChoice: () =>
      decisions.findIndex(
        ({ id }) => id === machine.getState().choice?.decisionId,
      ),
    walkedChoice: () => machine.walkedChoice(),
    showChoice: (at: number) => machine.showChoice(at),
    choose: (route: number, picks?: { decision: number; route: number }[]) =>
      machine.choose(route, "map", picks),
    enterSpan: (at: number, span: number) => machine.enterSpan(at, span),
    goToChapter: (start: number) => machine.enterAt(start),
  };
  const reload = (now = settings): void => {
    const context = stored(story, machine.exportContext());
    machine.destroy();
    machine = make(context, now);
    arrival = machine.arrival().number;
  };
  const lines = routeLines(decisions);
  const tests = decisions.flatMap(({ index }) =>
    lines?.tests.has(index) ? [index] : [],
  );
  let mark: MachineContext | null = null;
  const most = 60 * items.length + 200;
  for (const move of moves) {
    if (move.kind === "read") {
      for (let n = 0; n < move.presses; n += 1) {
        press();
        say("read");
      }
    } else if (move.kind === "back" || move.kind === "forward") {
      for (let n = 0; n < move.notches; n += 1) {
        if (move.kind === "back") machine.wheelBack();
        else machine.wheelForward();
        say(move.kind);
      }
    } else if (move.kind === "reload") {
      reload();
      say("reload");
    } else if (move.kind === "switch" || move.kind === "switchreload") {
      machine.setSettings({ ...settings, playAllRoutes: false });
      say("off");
      for (let n = 0; n < move.presses; n += 1) {
        press(move.pick + n);
        say("read, off");
      }
      if (move.kind === "switchreload")
        reload({ ...settings, playAllRoutes: false });
      machine.setSettings(settings);
      say("on");
    } else if (move.kind === "map" || move.kind === "scene") {
      const at = move.at % Math.max(1, decisions.length);
      const decision = decisions[at];
      const reached = decision && reachedNow(at);
      if (reached && move.kind === "map")
        runJump(
          { kind: "route", decision: at, route: mapRoute(at, move.route) },
          jumps,
        );
      else if (reached && move.kind === "scene" && decision.shared.length > 0) {
        const span = move.span % decision.shared.length;
        if (ledInto(at, span)) machine.enterSpan(at, span);
      }
      say(`${move.kind} ${decision?.id}`);
    } else if (move.kind === "part") {
      const at = tests[move.at % Math.max(1, tests.length)];
      if (lines !== null && at !== undefined && reachedNow(at)) {
        const route = move.route % decisions[at].routes.length;
        const { lastPicks } = machine.exportContext();
        const picks = lines.picksFor(
          at,
          route,
          (of) =>
            lastPicks?.find(({ decision }) => decision === of)?.route ?? -1,
        );
        runJump(
          {
            kind: "route",
            decision: at,
            route,
            ...(move.bare ? {} : { picks }),
          },
          jumps,
        );
      }
      say(`part ${decisions[at]?.id}`);
    } else if (move.kind === "chapter") {
      const read = machine.visitedList();
      machine.enterAt(read[move.at % read.length]);
      say("chapter");
    } else if (move.kind === "end") {
      machine.jumpToEnd();
      say("e");
    } else if (move.kind === "mark") {
      const context = machine.exportContext();
      const codec = createContextCodec(items, branches);
      const { itemId } = bookmarkSubject(
        items[machine.getState().cursor],
        codec.toSaved(context),
      );
      mark = stored(story, {
        ...context,
        lastShown: items.findIndex(({ id }) => id === itemId),
      });
      say("mark");
    } else if (mark !== null) {
      machine.importContext(mergeProgress(mark, machine.exportContext()));
      say("bookmark");
    }
    note();
  }
  let still = 0;
  for (let presses = 0; presses < most && still < 3; presses += 1) {
    if (
      machine.getState().endCard !== undefined &&
      !machine.getState().skipping
    )
      break;
    still = press() ? 0 : still + 1;
    say("read");
  }
  const ended =
    machine.getState().endCard !== undefined &&
    machine.getState().choice === undefined;
  const visited = new Set(machine.visitedList());
  machine.destroy();
  return { shown, visited, ended, trace };
}

/** One to four moves of `kinds`, each after some reading, by `seed`. */
export function movesFor(
  seed: number,
  kinds: readonly MoveKind[],
  length: number,
): Move[] {
  const rand = seeded(seed * 7919 + 13);
  const upTo = (n: number) => Math.floor(rand() * n);
  const moves: Move[] = [];
  const count = 1 + upTo(4);
  for (let n = 0; n < count; n += 1) {
    moves.push({ kind: "read", presses: upTo(length) });
    const kind = kinds[upTo(kinds.length)];
    if (kind === "back" || kind === "forward") {
      moves.push({ kind: "back", notches: 1 + upTo(6) });
      if (rand() < 0.5) moves.push({ kind: "forward", notches: 1 + upTo(6) });
    } else if (kind === "switch" || kind === "switchreload")
      moves.push({ kind, presses: 0, pick: upTo(3) });
    else if (kind === "switchread")
      moves.push({ kind: "switch", presses: 1 + upTo(length), pick: upTo(3) });
    else if (kind === "map" || kind === "part")
      moves.push({ kind, at: upTo(6), route: upTo(3) });
    else if (kind === "scene") moves.push({ kind, at: upTo(6), span: upTo(3) });
    else if (kind === "chapter") moves.push({ kind, at: upTo(60) });
    else if (kind === "end") moves.push({ kind });
    else if (kind === "bookmark" || kind === "mark") {
      moves.push({ kind: "mark" });
      moves.push({ kind: "read", presses: upTo(length) });
      moves.push({ kind: "bookmark" });
    } else if (kind === "reload") moves.push({ kind });
  }
  return moves;
}

/** The items of the routes the rules may skip on purpose (`filler`). */
export function fillerItems({ items, branches }: Story): ReadonlySet<number> {
  const found = new Set<number>();
  for (const { routes } of resolveDecisions(items, branches))
    for (const { startIndex, endIndex, filler } of routes)
      if (filler === true)
        for (let index = startIndex; index <= endIndex; index += 1)
          found.add(index);
  return found;
}

/** A walk with moves on the way beside a straight reading. */
export interface Compared {
  /**
   * The items a straight reading shows that are unread at the end, but for
   * those of `filler` routes, which the rules skip on purpose.
   */
  readonly unread: readonly number[];
  readonly ended: boolean;
  /** How many items each reading showed, one read again counting again. */
  readonly shown: number;
  readonly straight: number;
}

export function compare(story: Story, moves: readonly Move[]): Compared {
  const plain = walkWith(story, []);
  const moved = walkWith(story, moves);
  const skipped = fillerItems(story);
  const unread = [...plain.visited]
    .filter((index) => !moved.visited.has(index) && !skipped.has(index))
    .sort((a, b) => a - b);
  // A story cut down by `shrunk` may have no end; that is not lost by moves.
  return {
    unread: plain.ended ? unread : [],
    ended: moved.ended || !plain.ended,
    shown: moved.shown.length,
    straight: plain.shown.length,
  };
}

/** Whether `moves` lose an item of `story`, or its end card. */
export function loses(story: Story, moves: readonly Move[]): boolean {
  const { unread, ended } = compare(story, moves);
  return unread.length > 0 || !ended;
}

/** `story` without items `from` to `to`, and all that stands in them. */
function without(story: Story, from: number, to: number): Story | null {
  const at = new Map(story.items.map(({ id }, index) => [id, index]));
  const gone = (id: string | undefined): boolean => {
    const index = id === undefined ? -1 : (at.get(id) ?? -1);
    return index >= from && index <= to;
  };
  const items = story.items.filter((_, index) => index < from || index > to);
  const idAt = (index: number) => story.items[index]?.id;
  const branches = story.branches.filter(({ after }) => !gone(after));
  const kept = new Set(branches.map(({ id }) => id));
  const next: Story["branches"] = [];
  for (const branch of branches) {
    const routes = [];
    const trim = <S extends { start: string; end: string }>(s: S): S | null => {
      if (gone(s.start) && gone(s.end)) return null;
      return {
        ...s,
        ...(gone(s.start) ? { start: idAt(to + 1) } : {}),
        ...(gone(s.end) ? { end: idAt(from - 1) } : {}),
      };
    };
    for (const route of branch.routes) {
      const cut = trim(route);
      if (cut !== null) routes.push(cut);
    }
    if (routes.length === 0) return null;
    const holding = (branch.sharedHolding ?? [])
      .map(trim)
      .filter((s): s is NonNullable<typeof s> => s !== null);
    const shared = (branch.shared ?? [])
      .map(trim)
      .filter((s): s is NonNullable<typeof s> => s !== null);
    const { follows, sharedHolding: _h, shared: _s, ...rest } = branch;
    const one = { ...rest, routes } as Story["branches"][number];
    if (gone(branch.continueAt)) {
      const join = idAt(to + 1);
      if (join === undefined) return null;
      one.continueAt = join;
    }
    if (
      branch.continuingRoute !== undefined &&
      !routes.some(({ id }) => id === branch.continuingRoute)
    )
      return null;
    if (holding.length > 0) one.sharedHolding = holding;
    if (shared.length > 0) one.shared = shared;
    if (follows !== undefined && kept.has(follows)) one.follows = follows;
    next.push(one);
  }
  const spans = new Set(
    next.flatMap((b) =>
      [...(b.shared ?? []), ...(b.sharedHolding ?? [])].map(({ id }) => id),
    ),
  );
  return {
    items,
    branches: next.map((branch) => ({
      ...branch,
      routes: branch.routes.map((route) => {
        const { when, then, returnTo, filler, ...rest } = route;
        return {
          ...rest,
          ...(when !== undefined && branch.follows !== undefined
            ? { when }
            : {}),
          ...(then !== undefined && spans.has(then) ? { then } : {}),
          ...(returnTo !== undefined && kept.has(returnTo)
            ? { returnTo, ...(filler === undefined ? {} : { filler }) }
            : {}),
        };
      }),
    })),
  };
}

/** Whether a cut story still reads as one a converter could write. */
function sound(story: Story): boolean {
  const decisions = resolveDecisions(story.items, story.branches);
  if (decisions.length !== story.branches.length) return false;
  return decisions.every((decision, at) => {
    const branch = story.branches[at];
    const after = decision.afterIndex;
    const spans = [...decision.routes, ...decision.shared].sort(
      (a, b) => a.startIndex - b.startIndex,
    );
    if (spans[0].startIndex !== after + 1) return false;
    if (
      spans.some((s, n) => n > 0 && s.startIndex !== spans[n - 1].endIndex + 1)
    )
      return false;
    const end = spans[spans.length - 1].endIndex;
    if (decision.continueAt >= 0 && decision.continueAt !== end + 1)
      return false;
    if (end + 1 >= story.items.length) return false;
    if ((branch.follows !== undefined) !== decision.follows >= 0) return false;
    return branch.routes.every(
      (route, n) =>
        (route.then === undefined) ===
          (decision.routes[n].then === undefined) &&
        (route.returnTo === undefined) ===
          (decision.routes[n].returnTo === undefined),
    );
  });
}

/** Every story one cut smaller, the largest cuts first. */
function* smaller(story: Story): Generator<Story> {
  const decisions = resolveDecisions(story.items, story.branches);
  const cuts: [number, number][] = [];
  for (const { afterIndex, continueAt, routes, shared } of decisions) {
    const end = Math.max(...[...routes, ...shared].map((s) => s.endIndex));
    cuts.push([afterIndex, end], [afterIndex + 1, end]);
    cuts.push([afterIndex, Math.max(end, continueAt)]);
    for (const { startIndex, endIndex } of [...routes, ...shared])
      cuts.push([startIndex, endIndex]);
  }
  for (let index = 0; index < story.items.length; index += 1)
    cuts.push([index, index]);
  cuts.sort((a, b) => b[1] - b[0] - (a[1] - a[0]));
  for (const [from, to] of cuts) {
    // A region cut away takes its decision with it.
    const less = without(
      from <= to
        ? {
            ...story,
            branches: story.branches.filter((_, at) => {
              const { afterIndex, routes, shared } = decisions[at];
              return !(
                afterIndex === from - 1 &&
                to >= Math.max(...[...routes, ...shared].map((s) => s.endIndex))
              );
            }),
          }
        : story,
      from,
      to,
    );
    if (less !== null) yield less;
  }
  for (const [at, branch] of story.branches.entries()) {
    const put = (changed: typeof branch): Story => ({
      items: story.items,
      branches: story.branches.map((b, n) => (n === at ? changed : b)),
    });
    if (branch.follows !== undefined) {
      const { follows: _, ...rest } = branch;
      yield put({
        ...rest,
        routes: branch.routes.map(({ when: _w, ...route }) => route),
      });
    }
    for (const [n, route] of branch.routes.entries()) {
      const swap = (changed: typeof route) =>
        put({
          ...branch,
          routes: branch.routes.map((r, k) => (k === n ? changed : r)),
        });
      const { then, returnTo, filler, result, when, ...rest } = route;
      const own = {
        ...(when === undefined ? {} : { when }),
        ...(result === undefined ? {} : { result }),
      };
      if (then !== undefined) yield swap({ ...rest, ...own });
      if (returnTo !== undefined) {
        yield swap({ ...rest, ...(when && { when }), result: "continue" });
        if (filler) yield swap({ ...rest, ...own, returnTo });
      } else if (result !== undefined && result !== "continue")
        yield swap({
          ...rest,
          ...(when && { when }),
          ...(then && { then }),
          result: "continue",
        });
      if (when !== undefined)
        for (const path of when)
          if (when.length > 1)
            yield swap({ ...route, when: when.filter((w) => w !== path) });
    }
  }
}

/** The smallest story and fewest moves found that still lose something. */
export function shrunk(
  story: Story,
  moves: readonly Move[],
  fails: (story: Story, moves: readonly Move[]) => boolean,
): { story: Story; moves: readonly Move[] } {
  let now = { story, moves };
  for (let again = true; again; ) {
    again = false;
    const tries = function* (): Generator<typeof now> {
      for (let n = 0; n < now.moves.length; n += 1)
        yield {
          story: now.story,
          moves: now.moves.filter((_, at) => at !== n),
        };
      for (const less of smaller(now.story)) {
        if (!sound(less)) continue;
        yield { story: less, moves: now.moves };
        // A shorter story comes to the same place in fewer presses.
        for (const [n, move] of now.moves.entries())
          if (move.kind === "read")
            for (let k = 1; k <= Math.min(6, move.presses); k += 1)
              yield {
                story: less,
                moves: now.moves.map((m, at) =>
                  at === n ? { kind: "read", presses: move.presses - k } : m,
                ),
              };
      }
      for (const [n, move] of now.moves.entries()) {
        const swap = (to: Move) => ({
          story: now.story,
          moves: now.moves.map((m, at) => (at === n ? to : m)),
        });
        if ("presses" in move && move.presses > 0) {
          yield swap({ ...move, presses: 0 });
          yield swap({ ...move, presses: move.presses >> 1 });
          yield swap({ ...move, presses: move.presses - 1 });
        }
        if ("notches" in move && move.notches > 1)
          yield swap({ ...move, notches: move.notches - 1 });
        if (move.kind === "map" && move.at > 0)
          yield swap({ ...move, at: move.at - 1 });
        if (move.kind === "map" && move.route > 0)
          yield swap({ ...move, route: move.route - 1 });
      }
    };
    for (const one of tries()) {
      let failing = false;
      try {
        failing = fails(one.story, one.moves);
      } catch {
        failing = false;
      }
      if (!failing) continue;
      now = one;
      again = true;
      break;
    }
  }
  return now;
}

/** A story as lines to read, one a decision. */
export function told(story: Story): string {
  const at = new Map(story.items.map(({ id }, index) => [id, index]));
  const span = (s: { start: string; end: string }) =>
    s.start === s.end ? s.start : `${s.start}..${s.end}`;
  return [
    story.items.map(({ id }) => id).join(" "),
    ...[...story.branches]
      .sort((a, b) => (at.get(a.after) ?? 0) - (at.get(b.after) ?? 0))
      .map((b) => {
        const routes = b.routes.map(
          (r) =>
            `${r.id}[${span(r)}${r.when ? ` when ${JSON.stringify(r.when)}` : ""}${r.then ? ` then ${r.then}` : ""}${r.returnTo ? ` BACK ${r.returnTo}${r.filler ? " filler" : ""}` : r.id === b.continuingRoute ? "" : ` ${r.result ?? "return"}`}]`,
        );
        const scenes = [...(b.shared ?? []), ...(b.sharedHolding ?? [])].map(
          (s) =>
            `scene ${s.id}[${span(s)} ${s.result ?? "ending"}${"then" in s && s.then ? ` then ${s.then}` : ""}]`,
        );
        return `  ${b.id} @${b.after}${b.follows ? ` follows ${b.follows}` : ""}: ${[...routes, ...scenes].join(" ")}${b.continueAt ? ` -> ${b.continueAt} (${b.continuingRoute})` : " pure"}`;
      }),
  ].join("\n");
}
