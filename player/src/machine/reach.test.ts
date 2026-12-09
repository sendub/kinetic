import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMachine, resolveDecisions } from "./machine";
import {
  generate,
  inFillers,
  leadThens,
  newCoverage,
  seeded,
} from "./reachgen.testkit";
import type { Manifest, RouteResult } from "./types";
import { DEFAULT_SETTINGS } from "./types";

// The validator's unreachable-item warning (tools/validate_content.py,
// `reach_warnings`; docs/plan.md Phase 48 item 6) held to the machine: on
// seeded generated manifests (decisions, nested decisions, every route
// result, continuing routes and pure choices, gaps, joins that land far
// on, shared spans read by routes of their decision and of nested ones,
// two or more levels in too, whose ends offer those decisions again;
// spans holding decisions of their own, whose routes name later spans of
// the decisions enclosing them, also where a nested route led into the
// span, spans whose own `then` goes on into another, and pure choices
// whose routes all go on into a between-only span of theirs, Phase 63
// item 3, and nested decisions with a route going back to a decision
// enclosing them, item 8: a filler one, whose items the validator does
// not warn on, or one with content, which play-all takes once a pass and
// comes back from through the routes it left, Phase 64 item 3),
// the items the validator warns on are exactly the items the machine's
// play-all walk from the opening never shows, and still are when the walk
// jumps by the map to the start of each span it enters (item 13c). One
// Python process takes the whole batch; the CLI's wiring of the warning
// is tools/test_validate_content.py's. On the same manifests a wheel step
// back then forward at every screen of a reading walk, with Play all
// routes on and off, comes back to the same screen and frames (item 13d);
// and a reading walk with the reader's own picks keeps the pass record's
// rules (docs/plan.md Phase 63 item 8b): a decision held by a route entered
// again shows its choice, and an ending's end never reads on unasked; and
// reading's press lands where the wheel's forward step goes (item 8c): a
// step back from where a press landed comes back to where it left, but
// for the play-all offers in reading order the docs keep out of the walk.

const here = dirname(fileURLToPath(import.meta.url));
const repo = join(here, "..", "..", "..");
const python = join(repo, ".venv", "bin", "python");

const SEED = 4806;
const MANIFESTS = 1000;
// The generator tests walk a thousand manifests in a few seconds, near
// vitest's 5 s default when the machine is busy: give them room
// (docs/plan.md Phase 61 item 15b).
const GENERATOR_TIMEOUT_MS = 60_000;

/**
 * The items the machine's play-all walk from the opening never shows. With
 * `jump`, each time reading enters a shared span through a route leading
 * in, the map's jump to that span's start is taken there (docs/plan.md
 * Phase 61 item 13c): it keeps the route that led in, so the walk shows
 * the same items. `entries` counts those jumps.
 */
function neverShown(
  manifest: Manifest,
  jump = false,
  entries: { count: number } = { count: 0 },
): number[] {
  const table = resolveDecisions(manifest.items, manifest.branches ?? []);
  const starts = new Map<number, { decision: number; span: number }>();
  for (const decision of table)
    decision.shared.forEach((span, at) => {
      if (!starts.has(span.startIndex))
        starts.set(span.startIndex, { decision: decision.index, span: at });
    });
  /**
   * Whether the innermost open route reads span `ref` (its `then` chain):
   * reading entered the span through a route leading in, not by a join
   * landing on its first item from elsewhere (a far `continueAt`).
   */
  const ledIn = (ref: { decision: number; span: number }): boolean => {
    const stack = m.exportContext().stack;
    const top = stack[stack.length - 1];
    if (top === undefined) return false;
    let next = table[top.decision].routes[top.route].then;
    for (let n = 0; next !== undefined && n <= manifest.items.length; n += 1) {
      if (next.decision === ref.decision && next.span === ref.span) return true;
      next = table[next.decision].shared[next.span].then;
    }
    return false;
  };
  const m = createMachine({
    items: manifest.items,
    branches: manifest.branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: true },
    autoAdvance: false,
  });
  // One press is one step, and takes an auto-pick at once; the walk is
  // over when a press neither moves the cursor nor opens a choice. A press
  // on a span read already this pass stops its skip burst (`readAgain`)
  // where it stands, and reading goes on from there.
  const cap = 20 * manifest.items.length + 100;
  let presses = 0;
  for (; presses < cap; presses += 1) {
    const before = m.getState();
    m.advance();
    const state = m.getState();
    const span = starts.get(state.cursor);
    if (
      jump &&
      span !== undefined &&
      state.cursor !== before.cursor &&
      state.choice === undefined &&
      ledIn(span)
    ) {
      entries.count += 1;
      m.enterSpan(span.decision, span.span);
      continue;
    }
    if (before.skipping) continue;
    if (state.cursor === before.cursor && state.choice === undefined) break;
  }
  expect(presses, "the play-all walk did not end").toBeLessThan(cap);
  const shown = new Set(m.visitedList());
  m.destroy();
  // A filler route going back is never picked by play-all, nor warned on.
  const back = inFillers(manifest);
  return manifest.items
    .map((_, i) => i)
    .filter((i) => !shown.has(i) && !back.has(i));
}

/** A screen as the round trip compares it: the item, the choice, the frames. */
function screenOf(m: ReturnType<typeof createMachine>): string {
  const state = m.getState();
  const frames = m
    .exportContext()
    .stack.map((frame) => `${frame.decision}.${frame.route}`)
    .join(",");
  const choice =
    state.choice === undefined ? "" : ` choice ${state.choice.decisionId}`;
  return `item ${state.cursor}${choice} frames [${frames}]`;
}

/**
 * A reading walk from the opening (play-all's picks, or picks drawn from
 * `rand` with it off) that takes a wheel step back and then forward at
 * every screen it shows (docs/plan.md Phase 61 item 13d): each comes back
 * to the same screen with the same open frames, and a step back from any
 * screen but the opening moves. A re-offer of play-all is left out, as the
 * wheel walks the story's order, not the reading's; so is a choice before
 * any of its routes is read, whose step forward stays on the item before
 * it. Returns the failures; `trips` counts the round trips taken.
 */
function roundTrips(
  manifest: Manifest,
  playAll: boolean,
  rand: () => number,
  trips: { count: number },
): string[] {
  const m = createMachine({
    items: manifest.items,
    branches: manifest.branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: playAll },
    autoAdvance: false,
  });
  const failures: string[] = [];
  const pick = (routes: number, auto?: number) =>
    auto ?? Math.floor(rand() * routes);
  let previous = "";
  const cap = 20 * manifest.items.length + 100;
  for (let presses = 0; presses < cap && failures.length === 0; presses += 1) {
    const state = m.getState();
    const here = screenOf(m);
    const reOffer = state.choice?.autoPick?.backFromLabel !== undefined;
    if (here !== previous && !state.skipping && !reOffer) {
      previous = here;
      m.wheelBack();
      const back = screenOf(m);
      if (back === here) {
        if (state.cursor !== 0) failures.push(`back stays at ${here}`);
      } else {
        trips.count += 1;
        m.wheelForward();
        const again = screenOf(m);
        const unread = again === back && state.choice !== undefined;
        if (again !== here && !unread)
          failures.push(`${here} -> back ${back} -> forward ${again}`);
      }
    }
    const before = m.getState();
    if (before.choice !== undefined) {
      m.choose(
        pick(before.choice.routes.length, before.choice.autoPick?.routeIdx),
      );
      continue;
    }
    m.advance();
    const after = m.getState();
    if (before.skipping) continue;
    if (after.cursor === before.cursor && after.choice === undefined) break;
  }
  m.destroy();
  return failures;
}

const VALIDATE = `
import json, re, sys
sys.path.insert(0, "tools")
import validate_content as v
out = []
for manifest in json.load(sys.stdin):
    lines = v.reach_warnings(manifest)
    out.append({
        "problems": v.id_problems(manifest) + v.branches_problems(manifest)
                    + v.shared_problems(manifest),
        "warned": [int(re.match(r"warning: manifest\\.json: items\\[(\\d+)\\]",
                                line)[1]) for line in lines],
    })
print(json.dumps(out))
`;

interface Verdict {
  problems: string[];
  warned: number[];
}

/** The validator's problems and warned item indices, one per manifest. */
function validate(manifests: Manifest[]): Verdict[] {
  if (!existsSync(python)) {
    throw new Error(
      `${python} is missing: create the venv (AGENTS.md, "Commands")`,
    );
  }
  const out = execFileSync(python, ["-c", VALIDATE], {
    cwd: repo,
    input: JSON.stringify(manifests),
    maxBuffer: 64 * 1024 * 1024,
  });
  return JSON.parse(out.toString()) as Verdict[];
}

afterEach(() => {
  vi.useRealTimers();
});

describe("the validator's unreachable items match the machine", {
  timeout: GENERATOR_TIMEOUT_MS,
}, () => {
  it(`agree on ${MANIFESTS} generated manifests (seed ${SEED})`, () => {
    vi.useFakeTimers();
    const rand = seeded(SEED);
    const between = seeded(SEED + 2);
    const returns = seeded(SEED + 3);
    const coverage = newCoverage();
    const manifests = Array.from({ length: MANIFESTS }, () =>
      generate(rand, coverage, between, returns),
    );
    const verdicts = validate(manifests);
    let unshown = 0;
    const entries = { count: 0 };
    manifests.forEach((manifest, index) => {
      coverage.leadThens += leadThens(manifest);
      const never = neverShown(manifest);
      unshown += never.length;
      const where = `manifest ${index} (seed ${SEED}): ${JSON.stringify(manifest)}`;
      expect(verdicts[index].problems, where).toEqual([]);
      expect(verdicts[index].warned, where).toEqual(never);
      // A map jump to a span just entered keeps the route that led in
      // (item 13c): the walk shows the same items.
      expect(neverShown(manifest, true, entries), `jump: ${where}`).toEqual(
        never,
      );
    });
    expect(entries.count).toBeGreaterThan(MANIFESTS / 2);
    // The batch exercised every shape it is meant to.
    expect(unshown).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.nested).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.pure).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.continuing).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.gaps).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.farJoins).toBeGreaterThan(MANIFESTS / 20);
    for (const count of Object.values(coverage.results))
      expect(count).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.spans).toBeGreaterThan(MANIFESTS / 4);
    expect(coverage.nestedThens).toBeGreaterThan(MANIFESTS / 20);
    expect(coverage.deepThens, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 100,
    );
    expect(coverage.held, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 4,
    );
    expect(coverage.heldThens, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 20,
    );
    expect(coverage.spanThens, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 20,
    );
    expect(coverage.leadThens, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 100,
    );
    expect(coverage.between, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 20,
    );
    expect(coverage.returns, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 4,
    );
    expect(coverage.deepReturns, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 20,
    );
    expect(coverage.fillers, JSON.stringify(coverage)).toBeGreaterThan(
      MANIFESTS / 10,
    );
    expect(
      coverage.returns - coverage.fillers,
      JSON.stringify(coverage),
    ).toBeGreaterThan(MANIFESTS / 10);
  });
});

describe("a wheel step back then forward comes back", {
  timeout: GENERATOR_TIMEOUT_MS,
}, () => {
  for (const playAll of [true, false]) {
    it(`at every screen of the reading walk, Play all routes ${playAll ? "on" : "off"}`, () => {
      vi.useFakeTimers();
      const rand = seeded(SEED);
      const picks = seeded(SEED + 1);
      const between = seeded(SEED + 2);
      const returns = seeded(SEED + 3);
      const trips = { count: 0 };
      const bad: string[] = [];
      for (let i = 0; i < MANIFESTS; i += 1) {
        const manifest = generate(rand, newCoverage(), between, returns);
        const failures = roundTrips(manifest, playAll, picks, trips);
        if (failures.length > 0)
          bad.push(
            `manifest ${i} (seed ${SEED}): ${failures[0]}: ${JSON.stringify(manifest)}`,
          );
      }
      expect(bad.slice(0, 3)).toEqual([]);
      expect(trips.count).toBeGreaterThan(30 * MANIFESTS);
    });
  }
});

/**
 * A reading walk from the opening with the reader's own picks (Play all
 * routes on: now and then a route other than the countdown's, played
 * already this pass or not; off: any route), held to the two pass-record
 * rules of docs/plan.md Phase 63 item 8b. A press on a decision's `after`
 * item, the decision held by the open route (or at the top level), shows
 * its choice or enters a route of it: a route entered again plays the
 * decisions it holds afresh, so none is passed as played already (a
 * decision inside a shared span is one decision whichever route led in,
 * and is left out). And a press on the last item of an ending route, or of
 * an ending shared span its own decision's route led into, at a decision
 * with a continuing route (where the wheel's walk stops) never moves on
 * without a choice. Returns the failures; `checks` counts both kinds.
 */
function passRecords(
  manifest: Manifest,
  playAll: boolean,
  rand: () => number,
  checks: { fires: number; endings: number },
): string[] {
  const table = resolveDecisions(manifest.items, manifest.branches ?? []);
  const m = createMachine({
    items: manifest.items,
    branches: manifest.branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: playAll },
    autoAdvance: false,
  });
  const failures: string[] = [];
  const cap = 20 * manifest.items.length + 100;
  for (let presses = 0; presses < cap && failures.length === 0; presses += 1) {
    const before = m.getState();
    if (before.choice !== undefined) {
      const auto = before.choice.autoPick?.routeIdx;
      const own = auto === undefined || rand() < 0.3;
      m.choose(own ? Math.floor(rand() * before.choice.routes.length) : auto);
      continue;
    }
    const stack = m.exportContext().stack;
    const top = stack[stack.length - 1];
    const here = before.cursor;
    const fires = table.filter((decision) => {
      if (decision.afterIndex !== here || decision.holderSpan >= 0)
        return false;
      if (top === undefined) return decision.parent < 0;
      const route = table[top.decision].routes[top.route];
      return (
        decision.parent === top.decision &&
        here >= route.startIndex &&
        here <= route.endIndex
      );
    });
    let ending = false;
    if (top !== undefined && !before.skipping) {
      const decision = table[top.decision];
      const route = decision.routes[top.route];
      if (decision.continuingRoute >= 0 && route.then === undefined)
        ending =
          route.endIndex === here &&
          !route.continuing &&
          route.result === "ending";
      else if (decision.continuingRoute >= 0 && route.then !== undefined) {
        const span = table[route.then.decision].shared[route.then.span];
        ending =
          route.then.decision === top.decision &&
          span.endIndex === here &&
          span.then === undefined &&
          span.result === "ending";
      }
    }
    m.advance();
    const after = m.getState();
    if (before.skipping) continue;
    const moved = after.cursor !== before.cursor;
    if (!moved && after.choice === undefined) break;
    const where = `item ${here} [${stack.map((f) => `${f.decision}.${f.route}`).join(",")}]`;
    for (const decision of fires) {
      checks.fires += 1;
      const entered = m
        .exportContext()
        .stack.some((frame) => frame.decision === decision.index);
      if (after.choice?.decisionId !== decision.id && !entered)
        failures.push(`${where}: ${decision.id} passed unshown`);
    }
    if (ending) {
      checks.endings += 1;
      if (moved && after.choice === undefined)
        failures.push(`${where}: an ending's end read on to ${after.cursor}`);
    }
  }
  m.destroy();
  return failures;
}

describe("reading with the reader's own picks keeps the pass record", {
  timeout: GENERATOR_TIMEOUT_MS,
}, () => {
  for (const playAll of [true, false]) {
    it(`Play all routes ${playAll ? "on" : "off"}`, () => {
      vi.useFakeTimers();
      const rand = seeded(SEED);
      const picks = seeded(SEED + 4);
      const between = seeded(SEED + 2);
      const returns = seeded(SEED + 3);
      const checks = { fires: 0, endings: 0 };
      const bad: string[] = [];
      for (let i = 0; i < MANIFESTS; i += 1) {
        const manifest = generate(rand, newCoverage(), between, returns);
        const failures = passRecords(manifest, playAll, picks, checks);
        if (failures.length > 0)
          bad.push(
            `manifest ${i} (seed ${SEED}): ${failures[0]}: ${JSON.stringify(manifest)}`,
          );
      }
      expect(bad.slice(0, 3)).toEqual([]);
      expect(checks.fires).toBeGreaterThan(4 * MANIFESTS);
      expect(checks.endings).toBeGreaterThan(MANIFESTS);
    });
  }
});

/**
 * What reaching the end of route `frame` acts as, through the spans its
 * `then` goes on into: the last one's `result`, or the route's own.
 */
function endResult(
  table: ReturnType<typeof resolveDecisions>,
  frame: { decision: number; route: number },
): RouteResult | "continuing" {
  const route = table[frame.decision].routes[frame.route];
  if (route.continuing) return "continuing";
  let result = route.result;
  let then = route.then;
  for (let n = 0; then !== undefined && n <= table.length; n += 1) {
    const span = table[then.decision].shared[then.span];
    result = span.result;
    then = span.then;
  }
  return result;
}

/**
 * The presses of a reading walk with Play all routes on that the wheel's
 * walk, in story order, does not take (docs/content-format.md,
 * "Branches": play-all's offers again in reading order are not steps of
 * the walk), each named. "re-offer": a press onto a choice play-all offers
 * again (as `roundTrips` leaves them out). "span return": a press from
 * inside a shared span, at its end, back to before the span and after its
 * decision, with no choice: a pure choice the route that led in left
 * closing there, its holder reading on. "return joins": the end of a
 * `"return"` route, or of a route whose spans end on a `"return"` one,
 * joining its decision at `continueAt` with no choice because every route
 * has played this pass, where the walk leads back to the choice screen.
 * Returns the name, or null.
 */
function playAllOnly(
  table: ReturnType<typeof resolveDecisions>,
  before: {
    cursor: number;
    stack: readonly { decision: number; route: number }[];
  },
  after: ReturnType<ReturnType<typeof createMachine>["getState"]>,
): string | null {
  if (after.choice?.autoPick?.backFromLabel !== undefined) return "re-offer";
  if (after.choice !== undefined) return null;
  for (const decision of table)
    for (const span of decision.shared)
      if (
        span.startIndex <= before.cursor &&
        before.cursor <= span.endIndex &&
        after.cursor < span.startIndex &&
        after.cursor > decision.afterIndex
      )
        return "span return";
  for (const frame of before.stack)
    if (
      table[frame.decision].continueAt === after.cursor &&
      endResult(table, frame) === "return"
    )
      return "return joins";
  return null;
}

/**
 * A reading walk from the opening with the reader's own picks (as
 * `passRecords`) where, after every press with no choice open that moves,
 * a wheel step back comes back to the screen the press left and a step
 * forward to the screen it landed on (docs/plan.md Phase 63 item 8c):
 * reading's press lands where the wheel's forward step goes. A pure choice
 * closing passes its choice screen in the walk, past its region, where
 * reading closes it unshown: the step back passes such screens. The presses `playAllOnly` names are left out, counted in
 * `checks.skipped`. Returns the failures.
 */
function pressSteps(
  manifest: Manifest,
  playAll: boolean,
  rand: () => number,
  checks: { presses: number; skipped: Record<string, number> },
): string[] {
  const table = resolveDecisions(manifest.items, manifest.branches ?? []);
  const m = createMachine({
    items: manifest.items,
    branches: manifest.branches,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: playAll },
    autoAdvance: false,
  });
  const failures: string[] = [];
  const cap = 20 * manifest.items.length + 100;
  for (let presses = 0; presses < cap && failures.length === 0; presses += 1) {
    const before = m.getState();
    if (before.choice !== undefined) {
      const auto = before.choice.autoPick?.routeIdx;
      const own = auto === undefined || rand() < 0.3;
      m.choose(own ? Math.floor(rand() * before.choice.routes.length) : auto);
      continue;
    }
    const stack = m.exportContext().stack;
    const here = screenOf(m);
    m.advance();
    const after = m.getState();
    const there = screenOf(m);
    if (before.skipping || after.skipping) continue;
    if (there === here) break;
    const skip = playAll
      ? playAllOnly(table, { cursor: before.cursor, stack }, after)
      : null;
    if (skip !== null) {
      checks.skipped[skip] = (checks.skipped[skip] ?? 0) + 1;
      continue;
    }
    checks.presses += 1;
    let steps = 0;
    let back = here;
    for (; steps <= table.length; ) {
      m.wheelBack();
      steps += 1;
      back = screenOf(m);
      // A closing pure choice's screen, past its region: no walk route
      // follows it. (Not "over the item the step left": a `"return"`
      // route's screen is drawn over its decision's `after`, item 12b.)
      const state = m.getState();
      const closing =
        state.choice !== undefined &&
        state.choice.walkRoute === undefined &&
        table.find((decision) => decision.id === state.choice?.decisionId)
          ?.continueAt === -1;
      if (!closing || back === here) break;
    }
    for (let n = 0; n < steps; n += 1) m.wheelForward();
    let again = screenOf(m);
    // A choice none of whose routes is read: the walk stays before it.
    if (again === back && after.choice !== undefined) {
      m.advance();
      again = screenOf(m);
    }
    if (back !== here || again !== there)
      failures.push(
        `${here} -> press ${there} -> back ${back} -> forward ${again}`,
      );
  }
  m.destroy();
  return failures;
}

describe("reading's press lands where the wheel's forward step goes", {
  timeout: GENERATOR_TIMEOUT_MS,
}, () => {
  for (const playAll of [true, false]) {
    it(`Play all routes ${playAll ? "on" : "off"}`, () => {
      vi.useFakeTimers();
      const rand = seeded(SEED);
      const picks = seeded(SEED + 5);
      const between = seeded(SEED + 2);
      const returns = seeded(SEED + 3);
      const checks = { presses: 0, skipped: {} as Record<string, number> };
      const bad: string[] = [];
      for (let i = 0; i < MANIFESTS; i += 1) {
        const manifest = generate(rand, newCoverage(), between, returns);
        const failures = pressSteps(manifest, playAll, picks, checks);
        if (failures.length > 0)
          bad.push(
            `manifest ${i} (seed ${SEED}): ${failures[0]}: ${JSON.stringify(manifest)}`,
          );
      }
      expect(bad.slice(0, 3)).toEqual([]);
      expect(checks.presses).toBeGreaterThan(30 * MANIFESTS);
      if (playAll)
        for (const kind of ["re-offer", "span return", "return joins"])
          expect(checks.skipped[kind], kind).toBeGreaterThan(0);
      else expect(checks.skipped).toEqual({});
    });
  }
});
