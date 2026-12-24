// The branch table resolved the plain way: every question about the table
// asked of all of it, so quadratic in decisions, as machine.ts did until
// docs/plan.md Phase 69 item 1b. The yardstick resolvedecisions.test.ts
// holds `resolveDecisions` to; a change to the rules there is made here too.

import type {
  ResolvedDecision,
  ResolvedRoute,
  ResolvedSpan,
  SpanRef,
  Take,
} from "./machine";
import type { Branch, Item, Route, SharedSpan } from "./types";

/** Whether some outcome of `takes`, at any depth, takes no route. */
function takesPass(takes: readonly Take[]): boolean {
  return takes.some((take) =>
    typeof take === "number" ? take < 0 : takesPass(take.takes),
  );
}

/**
 * Resolves the branch table to item indices (docs/content-format.md,
 * "Branches"). The validator has already checked the table; an unresolvable
 * item id, an inverted span, a continuing route without `continueAt` or a
 * `"continue"` route on a decision without one (no join to continue to)
 * drops that one decision rather than guessing, so the manifest still plays.
 */
export function resolveDecisionsPlainly(
  items: readonly Item[],
  branches: readonly Branch[],
): ResolvedDecision[] {
  const resolved: ResolvedDecision[] = [];
  /** The `branches` entry of each resolved decision, by position. */
  const sources: Branch[] = [];
  if (items.length === 0 || branches.length === 0) return resolved;
  const byId = new Map<string, number>();
  items.forEach((item, index) => {
    if (!byId.has(item.id)) byId.set(item.id, index);
  });
  for (const branch of branches) {
    const afterIndex = byId.get(branch.after);
    if (afterIndex === undefined) continue;
    const continuingRoute = branch.routes.findIndex(
      (route) => route.id === branch.continuingRoute,
    );
    const continueAt =
      branch.continueAt === undefined
        ? -1
        : (byId.get(branch.continueAt) ?? -1);
    // `continuingRoute` and `continueAt` are a pair; a half of the pair that
    // does not resolve leaves the join unknown, so the decision is dropped.
    if (continuingRoute >= 0 !== continueAt >= 0) continue;
    const routes: ResolvedRoute[] = [];
    let sound = branch.routes.length >= 2;
    branch.routes.forEach((route, index) => {
      const startIndex = byId.get(route.start);
      const endIndex = byId.get(route.end);
      if (startIndex === undefined || endIndex === undefined) {
        sound = false;
        return;
      }
      if (startIndex > endIndex) sound = false;
      if (route.result === "continue" && continueAt < 0) sound = false;
      routes.push({
        id: route.id,
        label: route.label,
        startIndex,
        endIndex,
        result: route.result ?? "ending",
        continuing: index === continuingRoute,
        ...(typeof route.picture === "string"
          ? { picture: route.picture }
          : {}),
      });
    });
    if (!sound || routes.length !== branch.routes.length) continue;
    resolved.push({
      index: resolved.length,
      id: branch.id,
      prompt: branch.prompt,
      afterIndex,
      routes,
      shared: resolveShared(branch, byId, continueAt),
      continuingRoute,
      continueAt,
      parent: -1,
      holderSpan: -1,
      follows: -1,
      takes: [],
    });
    sources.push(branch);
  }
  const kept = keepInsideSpans(resolved, sources);
  resolveFollows(kept.decisions, kept.sources);
  resolveThens(kept.decisions, kept.sources);
  resolveReturns(kept.decisions, kept.sources);
  return kept.decisions;
}

/**
 * Sets each route's `returnTo` (docs/content-format.md, "Branches";
 * folder_model.py `_resolve_returns`): the decision of that id enclosing
 * the route's decision (up the `parent` chain, through routes and spans),
 * where the route is not the continuing one, has no `then` that resolves
 * and its `result` is `"return"`, and its decision keeps a route without
 * one. Any other reads as absent, as a player older than 1.18.0 reads
 * every one: the route's own `"return"` acts. A resolved one keeps its
 * `filler` mark (since 1.19.0).
 */
function resolveReturns(
  resolved: ResolvedDecision[],
  sources: readonly Branch[],
): void {
  resolved.forEach((decision, position) => {
    const found: (number | undefined)[] = sources[position].routes.map(
      (route, routeIdx) => {
        const name = route.returnTo;
        const own = decision.routes[routeIdx];
        if (typeof name !== "string" || own === undefined) return undefined;
        if (own.continuing || own.then !== undefined) return undefined;
        if (own.result !== "return") return undefined;
        for (
          let at = decision.parent, depth = 0;
          at >= 0 && depth < resolved.length;
          at = resolved[at].parent, depth += 1
        )
          if (resolved[at].id === name) return at;
        return undefined;
      },
    );
    if (found.every((at) => at !== undefined)) return;
    found.forEach((at, routeIdx) => {
      if (at === undefined) return;
      decision.routes[routeIdx].returnTo = at;
      if (sources[position].routes[routeIdx].filler === true)
        decision.routes[routeIdx].filler = true;
    });
  });
}

/**
 * The narrowest route span (or, with `spans`, route or shared span) of a
 * decision other than `child` holding `child`'s `after` item: that
 * decision and the span's place in its `shared` (-1 for a route); the
 * earliest decision on a tie. Spans nest or are disjoint, so the tightest
 * is the enclosing one, and a top-level decision has none ({-1, -1}).
 */
function holderOf(
  decisions: readonly ResolvedDecision[],
  child: ResolvedDecision,
  spans: boolean,
): { decision: number; span: number } {
  let tightest = Infinity;
  let found = { decision: -1, span: -1 };
  const at = child.afterIndex;
  for (const outer of decisions) {
    if (outer.index === child.index) continue;
    const parts: { startIndex: number; endIndex: number }[] = spans
      ? [...outer.routes, ...outer.shared]
      : outer.routes;
    parts.forEach((part, place) => {
      const width = part.endIndex - part.startIndex;
      if (at < part.startIndex || at > part.endIndex || width >= tightest)
        return;
      tightest = width;
      found = {
        decision: outer.index,
        span: place < outer.routes.length ? -1 : place - outer.routes.length,
      };
    });
  }
  return found;
}

/**
 * Nests the decisions (`parent`, `holderSpan`), dropping each one a shared
 * span holds that does not lie inside it, a route or span of it outside
 * the span (docs/content-format.md, "Branches"; folder_model.py
 * `_keep_inside_spans`): where such a decision's routes belong is not
 * known, so they play as plain items. Dropping one can change another's
 * holder, so the nesting is worked out again until every decision a span
 * holds lies inside it. Returns the kept decisions, re-indexed, with
 * their `branches` entries.
 */
function keepInsideSpans(
  decisions: ResolvedDecision[],
  sources: Branch[],
): { decisions: ResolvedDecision[]; sources: Branch[] } {
  let table = decisions;
  let entries = sources;
  for (;;) {
    const holders = table.map((child) => holderOf(table, child, true));
    table.forEach((child, at) => {
      child.parent = holders[at].decision;
      child.holderSpan = holders[at].span;
    });
    const inside = table.map((child) => {
      if (child.holderSpan < 0) return true;
      const span = table[child.parent].shared[child.holderSpan];
      return [...child.routes, ...child.shared].every(
        (part) =>
          part.startIndex >= span.startIndex && part.endIndex <= span.endIndex,
      );
    });
    if (inside.every(Boolean)) return { decisions: table, sources: entries };
    entries = entries.filter((_, at) => inside[at]);
    table = table.filter((_, at) => inside[at]);
    table.forEach((decision, at) => {
      decision.index = at;
    });
  }
}

/**
 * A decision's `shared` and `sharedHolding` spans that resolve, in that
 * order (docs/content-format.md, "Branches"; `spanEntries`): an id, both
 * ends naming items in order, a known `result`,
 * and a join for a `"continue"` one. Any other is left out, so a route
 * naming it acts on its own `result`, as a player older than 1.15.0 does
 * (folder_model.py `_shared_spans`). `between: true` counts only on a
 * `shared` span with no `then` of a pure choice (no join); elsewhere the
 * span plays as any other.
 */
function resolveShared(
  branch: Branch,
  byId: ReadonlyMap<string, number>,
  continueAt: number,
): ResolvedSpan[] {
  const spans: ResolvedSpan[] = [];
  const plain = Array.isArray(branch.shared) ? branch.shared : [];
  for (const span of spanEntries(branch)) {
    if (typeof span?.id !== "string") continue;
    const startIndex = byId.get(span.start);
    const endIndex = byId.get(span.end);
    const result = span.result ?? "ending";
    if (startIndex === undefined || endIndex === undefined) continue;
    if (startIndex > endIndex) continue;
    if (result !== "ending" && result !== "return" && result !== "continue")
      continue;
    if (result === "continue" && continueAt < 0) continue;
    const between =
      span.between === true &&
      plain.includes(span) &&
      continueAt < 0 &&
      span.then === undefined;
    spans.push({ id: span.id, startIndex, endIndex, result, between });
  }
  return spans;
}

/**
 * A decision's span entries as written: its `shared` spans, then its
 * `sharedHolding` ones (since 1.16.0), the order `ResolvedDecision.shared`
 * keeps.
 */
function spanEntries(branch: Branch): readonly SharedSpan[] {
  return [
    ...(Array.isArray(branch.shared) ? branch.shared : []),
    ...(Array.isArray(branch.sharedHolding) ? branch.sharedHolding : []),
  ];
}

/**
 * Sets each route's and shared span's `then` (docs/content-format.md,
 * "Branches"; folder_model.py `_resolve_thens`): the span of that id of
 * its own decision or, failing that, of the nearest enclosing decision
 * that has one (up the `parent` chain, through routes and spans). The
 * continuing route's names a span of its own decision whose span `then`s,
 * each naming a span of its own decision, lead to a `"continue"` one, so
 * that it still joins at `continueAt`. A span's never names itself, and
 * no `then` names a span that leads back, through `then`s inside or of
 * the spans it reaches, into a span holding the route or span naming it
 * (a reading would go round for ever). Any other `then` reads as absent,
 * as a player older than 1.15.0 reads every route's and one older than
 * 1.16.0 every span's.
 */
function resolveThens(
  resolved: ResolvedDecision[],
  sources: readonly Branch[],
): void {
  const find = (decision: ResolvedDecision, name: unknown): SpanRef | null => {
    if (typeof name !== "string") return null;
    let holder = decision;
    for (let depth = 0; depth <= resolved.length; depth += 1) {
      const at = holder.shared.findIndex((span) => span.id === name);
      if (at >= 0) return { decision: holder.index, span: at };
      if (holder.parent < 0) return null;
      holder = resolved[holder.parent];
    }
    return null;
  };
  type Site = {
    decision: ResolvedDecision;
    span: boolean;
    at: number;
    target: SpanRef;
  };
  const sites: Site[] = [];
  // Spans' `then`s first, so the continuing route's chain is known when
  // its own `then` is checked.
  resolved.forEach((decision, position) => {
    const entries = spanEntries(sources[position]);
    decision.shared.forEach((span, at) => {
      const entry = entries.find((raw) => raw?.id === span.id);
      const target = find(decision, entry?.then);
      if (
        target !== null &&
        !(target.decision === decision.index && target.span === at)
      )
        sites.push({ decision, span: true, at, target });
    });
  });
  resolved.forEach((decision, position) => {
    sources[position].routes.forEach((route, routeIdx) => {
      const target = find(decision, route.then);
      if (target === null) return;
      if (
        routeIdx === decision.continuingRoute &&
        !continuesAt(resolved, decision, target)
      )
        return;
      sites.push({ decision, span: false, at: routeIdx, target });
    });
  });
  const key = (ref: SpanRef) => `${ref.decision}:${ref.span}`;
  const edges = new Map<string, SpanRef[]>();
  const reaches = (start: SpanRef, goals: ReadonlySet<string>): boolean => {
    const todo = [start];
    const met = new Set([key(start)]);
    while (todo.length > 0) {
      const here = todo.pop() as SpanRef;
      if (goals.has(key(here))) return true;
      for (const next of edges.get(key(here)) ?? []) {
        if (met.has(key(next))) continue;
        met.add(key(next));
        todo.push(next);
      }
    }
    return false;
  };
  for (const site of sites) {
    const part = site.span
      ? site.decision.shared[site.at]
      : site.decision.routes[site.at];
    const holders: SpanRef[] = [];
    for (const decision of resolved) {
      decision.shared.forEach((span, at) => {
        if (site.span && decision === site.decision && at === site.at) return;
        if (
          span.startIndex <= part.startIndex &&
          part.endIndex <= span.endIndex
        )
          holders.push({ decision: decision.index, span: at });
      });
    }
    if (site.span)
      holders.push({ decision: site.decision.index, span: site.at });
    if (reaches(site.target, new Set(holders.map(key)))) continue;
    for (const holder of holders) {
      const list = edges.get(key(holder)) ?? [];
      list.push(site.target);
      edges.set(key(holder), list);
    }
    if (site.span) site.decision.shared[site.at].then = site.target;
    else site.decision.routes[site.at].then = site.target;
  }
}

/**
 * Whether the span chain from `ref` (each span's `then`) stays in
 * `decision`'s own spans and ends in a `"continue"` one.
 */
function continuesAt(
  resolved: readonly ResolvedDecision[],
  decision: ResolvedDecision,
  ref: SpanRef,
): boolean {
  let at: SpanRef | undefined = ref;
  for (let depth = 0; depth <= decision.shared.length; depth += 1) {
    if (at === undefined || at.decision !== decision.index) return false;
    const span: ResolvedSpan = resolved[at.decision].shared[at.span];
    if (span.then === undefined) return span.result === "continue";
    at = span.then;
  }
  return false;
}

/**
 * Sets each decision's `follows` and `takes` from its entry's `follows` and
 * its routes' `when` (docs/content-format.md, "Branches"), where the table
 * is sound: the followed decision is another, earlier in array order (its
 * `after` first) and not one enclosing this decision; every `when` entry
 * names a route of it, or is a path through decisions nested in its routes
 * (`takesFor`), no outcome twice; at most one route has no `when`; and an
 * outcome no route takes has a `continueAt` to pass on to. Anything else
 * leaves the decision ordinary.
 */
function resolveFollows(
  resolved: ResolvedDecision[],
  sources: readonly Branch[],
): void {
  const byId = new Map<string, number>();
  for (const decision of resolved) {
    if (!byId.has(decision.id)) byId.set(decision.id, decision.index);
  }
  resolved.forEach((decision, position) => {
    const named = sources[position].follows;
    if (typeof named !== "string") return;
    const followedIndex = byId.get(named);
    if (followedIndex === undefined) return;
    const followed = resolved[followedIndex];
    if (followed.afterIndex >= decision.afterIndex) return; // itself too
    // Enclosing counts route spans only here (a decision inside a span of
    // the followed one may follow it): the route parents.
    for (
      let parent = holderOf(resolved, decision, false).decision, depth = 0;
      parent >= 0 && depth < resolved.length;
      parent = holderOf(resolved, resolved[parent], false).decision, depth += 1
    ) {
      if (parent === followed.index) return; // it encloses this decision
    }
    const takes = takesFor(followed, sources[position].routes, resolved, byId);
    if (takes === null) return;
    if (takesPass(takes) && decision.continueAt < 0) return;
    decision.follows = followed.index;
    decision.takes = takes;
  });
}

/** `Take` while `takesFor` builds it: undefined where nothing names it yet. */
type DraftTake = number | undefined | { decision: number; takes: DraftTake[] };

/**
 * For each route of `followed`, what the routes among `routes` take there
 * (`Take`). A `when` entry is a route id of `followed`, or a path: that
 * route id, then a decision whose `after` item lies in the route's span and
 * one of its route ids, and so on, ending on a route id. An outcome is
 * named once: a route named whole, or the same path twice, or a route
 * named whole and a path below it, or one route refined by two different
 * nested decisions, is unsound. The `when`-less route takes every outcome
 * no route names, at any depth; a nested decision whose routes all go to
 * one route is that route. Null when the `when` lists are unsound.
 */
function takesFor(
  followed: ResolvedDecision,
  routes: readonly Route[],
  resolved: readonly ResolvedDecision[],
  byId: ReadonlyMap<string, number>,
): Take[] | null {
  const root: DraftTake[] = followed.routes.map(() => undefined);
  let rest = -1;
  for (let routeIdx = 0; routeIdx < routes.length; routeIdx += 1) {
    const when = routes[routeIdx].when;
    if (when === undefined) {
      if (rest >= 0) return null; // two routes without `when`
      rest = routeIdx;
      continue;
    }
    if (!Array.isArray(when) || when.length === 0) return null;
    for (const entry of when as readonly unknown[]) {
      const path = typeof entry === "string" ? [entry] : entry;
      if (
        !Array.isArray(path) ||
        path.length % 2 === 0 ||
        (typeof entry !== "string" && path.length < 3) ||
        !path.every((id) => typeof id === "string")
      )
        return null;
      let decision = followed;
      let draft = root;
      for (let step = 0; ; step += 2) {
        const at = decision.routes.findIndex(
          (route) => route.id === path[step],
        );
        if (at < 0) return null;
        const slot = draft[at];
        if (step + 1 === path.length) {
          if (slot !== undefined) return null; // named twice, or below too
          draft[at] = routeIdx;
          break;
        }
        const nested = byId.get(path[step + 1]);
        if (nested === undefined) return null;
        const inner = resolved[nested];
        const route = decision.routes[at];
        if (
          inner.afterIndex < route.startIndex ||
          inner.afterIndex > route.endIndex
        )
          return null; // not nested in that route
        if (slot === undefined) {
          const node = {
            decision: nested,
            takes: inner.routes.map((): DraftTake => undefined),
          };
          draft[at] = node;
          draft = node.takes;
        } else if (typeof slot === "object" && slot.decision === nested) {
          draft = slot.takes;
        } else {
          return null; // named whole, or refined by another decision
        }
        decision = inner;
      }
    }
  }
  const fill = (draft: readonly DraftTake[]): Take[] =>
    draft.map((slot): Take => {
      if (slot === undefined) return rest;
      if (typeof slot === "number") return slot;
      const takes = fill(slot.takes);
      const first = takes[0];
      return typeof first === "number" && takes.every((take) => take === first)
        ? first
        : { decision: slot.decision, takes };
    });
  return fill(root);
}
