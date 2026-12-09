// The seeded random story generator reach.test.ts holds the validator
// and the machine to (docs/plan.md Phase 48 item 6 and after), shared with
// the branch map's tests (mapmodel.test.ts: its ways back on generated
// stories, Phase 63 item 12e). See reach.test.ts for what it covers.

import { resolveDecisions } from "./machine";
import type {
  Branch,
  Item,
  Manifest,
  Route,
  RouteResult,
  SharedSpan,
} from "./types";

/** mulberry32: a small seeded generator, so a failure reproduces. */
export function seeded(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** What a batch of generated manifests exercised, so it cannot go thin. */
export interface Coverage {
  nested: number;
  pure: number;
  continuing: number;
  gaps: number;
  farJoins: number;
  results: Record<string, number>;
  spans: number;
  nestedThens: number;
  /** Nested `then`s naming a span two or more decisions out (item 9i2). */
  deepThens: number;
  /** Decisions a shared span holds (Phase 61 item 12). */
  held: number;
  /** `then`s of routes inside a span naming a later span of its holder. */
  heldThens: number;
  /** Spans whose own `then` names a later span (Phase 61 item 12). */
  spanThens: number;
  /**
   * Routes of a decision inside a span naming a span of another decision,
   * where a route of a decision nested in the span's own led into the
   * span: its end walks out through that route (Phase 61 item 13b).
   */
  leadThens: number;
  /** Pure choices whose routes all go on to a between-only span. */
  between: number;
  /** Routes going back to an enclosing decision (`returnTo`, item 8). */
  returns: number;
  /** Of those, routes going back two or more decisions out. */
  deepReturns: number;
  /** Of those, filler ones (`filler`, Phase 64 item 3); the rest content. */
  fillers: number;
}

export function newCoverage(): Coverage {
  return {
    nested: 0,
    pure: 0,
    continuing: 0,
    gaps: 0,
    farJoins: 0,
    results: { default: 0, ending: 0, return: 0, continue: 0 },
    spans: 0,
    nestedThens: 0,
    deepThens: 0,
    held: 0,
    heldThens: 0,
    spanThens: 0,
    leadThens: 0,
    between: 0,
    returns: 0,
    deepReturns: 0,
    fillers: 0,
  };
}

/**
 * The routes of a manifest whose span end walks out through the route that
 * led into the span holding their decision (`Coverage.leadThens`).
 */
export function leadThens(manifest: Manifest): number {
  const table = resolveDecisions(manifest.items, manifest.branches ?? []);
  let found = 0;
  for (const inner of table) {
    if (inner.holderSpan < 0) continue;
    const ledByNested = table.some(
      (other) =>
        other.index !== inner.parent &&
        other.routes.some(
          (route) =>
            route.then?.decision === inner.parent &&
            route.then.span === inner.holderSpan,
        ),
    );
    if (!ledByNested) continue;
    for (const route of inner.routes)
      if (route.then !== undefined && route.then.decision !== inner.index)
        found += 1;
  }
  return found;
}

/** A decision's spans: `shared`'s, then `sharedHolding`'s. */
export function spansOf(branch: Branch): SharedSpan[] {
  return [...(branch.shared ?? []), ...(branch.sharedHolding ?? [])];
}

/**
 * Makes some pure choices' routes all go on into a between-only span of
 * theirs (docs/plan.md Phase 63 item 3): a `shared` span with no `then`
 * that nothing else names becomes `between`, and every route of its
 * decision names it. Drawn from `rand`, apart from the generator's own
 * draws, so the shapes without it stay as they were.
 */
export function addBetween(
  branches: Branch[],
  rand: () => number,
  coverage: Coverage,
): void {
  for (const branch of branches) {
    if (branch.continuingRoute !== undefined) continue;
    const others = branches.filter((other) => other !== branch);
    const span = (branch.shared ?? []).find(
      (candidate) =>
        candidate.then === undefined &&
        !spansOf(branch).some((other) => other.then === candidate.id) &&
        !others.some((other) =>
          [...other.routes, ...spansOf(other)].some(
            (part) => part.then === candidate.id,
          ),
        ),
    );
    if (span === undefined || rand() >= 0.6) continue;
    span.between = true;
    for (const route of branch.routes) route.then = span.id;
    coverage.between += 1;
  }
}

/**
 * Makes a route of some nested decisions go back to a decision enclosing
 * it (docs/plan.md Phase 63 item 8): a route that is not the continuing
 * one and has no `then` gets `result: "return"` and `returnTo` naming an
 * enclosing decision, through routes and spans, at any depth; one route
 * per decision, so each keeps a route that does not go back. About half
 * are `filler` (docs/plan.md Phase 64 item 3), the rest content. Drawn
 * from `rand`, apart from the generator's own draws.
 */
export function addReturns(
  manifest: Manifest,
  rand: () => number,
  coverage: Coverage,
): void {
  const branches = manifest.branches ?? [];
  const table = resolveDecisions(manifest.items, branches);
  for (const decision of table) {
    if (decision.parent < 0 || rand() >= 0.5) continue;
    const branch = branches.find((entry) => entry.id === decision.id);
    if (branch === undefined) continue;
    const open = branch.routes.filter(
      (route) =>
        route.then === undefined && route.id !== branch.continuingRoute,
    );
    if (open.length === 0) continue;
    const outer: string[] = [];
    for (let up = decision.parent; up >= 0; up = table[up].parent)
      outer.push(table[up].id);
    const route = open[Math.floor(rand() * open.length)];
    const pick = Math.floor(rand() * outer.length);
    route.result = "return";
    route.returnTo = outer[pick];
    coverage.returns += 1;
    if (pick > 0) coverage.deepReturns += 1;
    if (rand() < 0.5) {
      route.filler = true;
      coverage.fillers += 1;
    }
  }
}

/**
 * The items inside a filler route going back (`returnTo` with `filler`):
 * Play all routes never picks one, so its items are not warned on
 * (validate_content.py `reach_warnings`) and the machine's play-all walk
 * leaves them out. One with content Play all routes takes.
 */
export function inFillers(manifest: Manifest): Set<number> {
  const found = new Set<number>();
  for (const decision of resolveDecisions(
    manifest.items,
    manifest.branches ?? [],
  ))
    for (const route of decision.routes)
      if (route.filler === true)
        for (let i = route.startIndex; i <= route.endIndex; i += 1)
          found.add(i);
  return found;
}

export function generate(
  rand: () => number,
  coverage: Coverage,
  between?: () => number,
  returns?: () => number,
): Manifest {
  const ids: string[] = [];
  const branches: Branch[] = [];
  /**
   * Every route made so far, with whether it is its decision's continuing
   * one and its decision's depth.
   */
  const made: { route: Route; continuing: boolean; depth: number }[] = [];
  const fixups: (() => void)[] = [];
  /** The decisions whose span is being laid out, outermost first. */
  const holding: Branch[] = [];
  /** Routes made inside spans, with the decisions holding them. */
  const inSpans: { route: Route; continuing: boolean; holders: Branch[] }[] =
    [];
  const at = (id: string) => Number(id.slice(1));
  const int = (low: number, high: number) =>
    low + Math.floor(rand() * (high - low + 1));
  const item = () => {
    ids.push(`i${ids.length}`);
    return ids.length - 1;
  };
  const gap = (chance: number) => {
    if (rand() >= chance) return;
    coverage.gaps += 1;
    for (let n = int(1, 2); n > 0; n -= 1) item();
  };

  function decision(depth: number): void {
    const after = item();
    if (depth > 0) coverage.nested += 1;
    gap(0.15); // between `after` and the first route
    const routeCount = int(2, 4);
    const continuing = rand() < 0.6 ? int(0, routeCount - 1) : -1;
    const choices: (RouteResult | undefined)[] = [
      undefined,
      "ending",
      "return",
      ...(continuing >= 0 ? (["continue"] as const) : []),
    ];
    const routes: Route[] = [];
    const nestedFrom = made.length;
    for (let r = 0; r < routeCount; r += 1) {
      if (r > 0) gap(0.15); // between two routes
      const start = ids.length;
      sequence(depth + 1);
      const result = choices[int(0, choices.length - 1)];
      coverage.results[result ?? "default"] += 1;
      routes.push({
        id: `r${r}`,
        label: `Route ${r}`,
        start: ids[start],
        end: ids[ids.length - 1],
        ...(result === undefined ? {} : { result }),
      });
    }
    const nested = made.slice(nestedFrom);
    routes.forEach((route, r) => {
      made.push({ route, continuing: r === continuing, depth });
      if (holding.length > 0)
        inSpans.push({
          route,
          continuing: r === continuing,
          holders: [...holding],
        });
    });
    const branch: Branch = {
      id: `d${branches.length}`,
      after: ids[after],
      prompt: "Which?",
      routes,
    };
    branches.push(branch);
    // Shared spans after the routes, each read by some of this decision's
    // routes and now and then by a route of a decision nested in them.
    if (rand() < 0.35) {
      const shared: SharedSpan[] = [];
      const holdingSpans: SharedSpan[] = [];
      for (let k = int(1, 2); k > 0; k -= 1) {
        // A span holding a decision is followed by one more, now and
        // then, which that decision's routes can go on into.
        if (k === 1 && holdingSpans.length > 0 && rand() < 0.5) k += 1;
        gap(0.15);
        const first = item();
        let holds = false;
        if (depth < 2 && rand() < 0.5) {
          // A span holding decisions of its own (since 1.16.0).
          const before = branches.length;
          holding.push(branch);
          sequence(depth + 1);
          holding.pop();
          coverage.held += branches.length - before;
          holds = branches.length > before;
        } else for (let n = int(0, 1); n > 0; n -= 1) item();
        const result = choices[int(0, choices.length - 1)];
        // One that holds a decision goes in `sharedHolding`; now and then
        // one that holds none does too.
        (holds || rand() < 0.2 ? holdingSpans : shared).push({
          id: `s${branch.id}-${shared.length + holdingSpans.length}`,
          start: ids[first],
          end: ids[ids.length - 1],
          ...(result === undefined ? {} : { result }),
        });
        coverage.spans += 1;
      }
      if (shared.length > 0) branch.shared = shared;
      if (holdingSpans.length > 0) branch.sharedHolding = holdingSpans;
      const spans = spansOf(branch);
      routes.forEach((route, r) => {
        if (rand() >= 0.5) return;
        const span = spans[int(0, spans.length - 1)];
        // The continuing route reads only a "continue" span of its own.
        if (r === continuing && span.result !== "continue") return;
        route.then = span.id;
      });
      // A nested route goes on into a span holding a decision now and
      // then (the walk out of that decision's routes passes through it).
      const held = holdingSpans.filter((span) =>
        branches.some(
          (inner) =>
            at(inner.after) >= at(span.start) &&
            at(inner.after) <= at(span.end),
        ),
      );
      for (const { route, continuing: joins, depth: inner } of nested) {
        if (joins || route.then !== undefined || rand() >= 0.3) continue;
        route.then =
          held.length > 0 && rand() < 0.8
            ? held[int(0, held.length - 1)].id
            : spans[int(0, spans.length - 1)].id;
        coverage.nestedThens += 1;
        if (inner >= depth + 2) coverage.deepThens += 1;
      }
    }
    if (continuing < 0) {
      coverage.pure += 1;
      return;
    }
    coverage.continuing += 1;
    branch.continuingRoute = routes[continuing].id;
    gap(0.2); // between the last route end and `continueAt`
    // The next item: a later one in this sequence, past the enclosing
    // route's end (nested routes sharing an ending), or now and then any
    // later item at all, which the validator also accepts.
    const next = ids.length;
    const far = rand() < 0.15;
    if (far) coverage.farJoins += 1;
    fixups.push(() => {
      branch.continueAt = ids[far ? int(next, ids.length - 1) : next];
    });
  }

  function sequence(depth: number): void {
    const nodes = int(1, depth === 0 ? 5 : 3);
    for (let n = 0; n < nodes; n += 1) {
      if (depth < 3 && rand() < 0.45 / (depth + 1)) decision(depth);
      else item();
    }
  }

  item(); // the opening is never a decision's route
  sequence(0);
  item(); // so every `continueAt` has an item to name
  for (const fixup of fixups) fixup();
  // Routes inside a span naming a span of a decision holding it, and spans
  // naming another of their decision's, always one laid out later, so no
  // `then` leads back into a span holding it.
  for (const { route, continuing, holders } of inSpans) {
    if (continuing || route.then !== undefined || rand() >= 0.9) continue;
    const holder = holders[int(0, holders.length - 1)];
    const later = spansOf(holder).filter(
      (span) => at(span.start) > at(route.end),
    );
    if (later.length === 0) continue;
    route.then = later[int(0, later.length - 1)].id;
    coverage.heldThens += 1;
  }
  for (const branch of branches) {
    const named = branch.routes.find(
      (route) => route.id === branch.continuingRoute,
    )?.then;
    for (const span of spansOf(branch)) {
      if (span.id === named || rand() >= 0.3) continue;
      const later = spansOf(branch).filter(
        (other) => at(other.start) > at(span.end),
      );
      if (later.length === 0) continue;
      span.then = later[int(0, later.length - 1)].id;
      coverage.spanThens += 1;
    }
  }
  if (between !== undefined) addBetween(branches, between, coverage);
  const items: Item[] = ids.map((id) => ({
    id,
    type: "image",
    file: `${id}.jpg`,
  }));
  const manifest: Manifest = {
    schemaVersion: 1,
    width: 1280,
    height: 720,
    items,
    branches,
  };
  if (returns !== undefined) addReturns(manifest, returns, coverage);
  return manifest;
}
