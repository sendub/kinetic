// Chapters (docs/content-format.md, "Chapters"; docs/plan.md Phase 61 item
// 3): the manifest's optional `chapters`, each starting at an item on the
// main line and running to the next one's start. The branch map draws a
// heading at each start (mapmodel.ts) and a click on a reached one
// continues from there as a bookmark does (`chapterContext`); the Esc
// screen names the chapter the reader is in (`chapterAt`). Pure.
//
// The validator is the authority on the table; the player keeps what it can
// use, as it does with a decision it cannot resolve: an entry with an id
// used before, a blank label, a start no item has, one off the main line or
// one not after the chapter before is skipped, and the rest still show. An
// older player ignores the field.

import { type ResolvedDecision, resolveDecisions } from "../machine/machine";
import type { Chapter, Item, MachineContext, Manifest } from "../machine/types";

/** A chapter the player shows, its start resolved to an item index. */
export interface ResolvedChapter {
  /** Its place among the resolved chapters (the map's chapter index). */
  readonly index: number;
  readonly id: string;
  /** The manifest's label, the base every language file translates. */
  readonly label: string;
  /** The item it starts at. */
  readonly start: number;
}

/**
 * The last item of a decision's region: the one before its `continueAt`,
 * or for a pure choice its last route or shared span end.
 */
function regionLast(decision: ResolvedDecision): number {
  if (decision.continuingRoute >= 0) return decision.continueAt - 1;
  let end = -1;
  for (const route of decision.routes)
    if (route.endIndex > end) end = route.endIndex;
  for (const span of decision.shared)
    if (span.endIndex > end) end = span.endIndex;
  return end;
}

/**
 * Whether item `index` lies on the main line: in no decision's region
 * (after its `after` item, up to `regionLast`), so in no route or shared
 * span, and every reader passes it. A nested decision's region lies inside
 * its enclosing route, so only the top-level ones are tested.
 */
export function onMainLine(
  decisions: readonly ResolvedDecision[],
  index: number,
): boolean {
  for (const decision of decisions) {
    if (decision.parent >= 0) continue;
    if (index > decision.afterIndex && index <= regionLast(decision))
      return false;
  }
  return true;
}

/**
 * The chapters of `manifest` the player shows, in order (see the header):
 * each with a fresh id, a label holding a non-space character and a start
 * on the main line after the start of the chapter kept before it.
 * `decisions` is the resolved branch table, when the caller has it.
 */
export function resolveChapters(
  manifest: Pick<Manifest, "items" | "branches" | "chapters">,
  decisions?: readonly ResolvedDecision[],
): ResolvedChapter[] {
  const entries: unknown = manifest.chapters;
  if (!Array.isArray(entries) || entries.length === 0) return [];
  const items: readonly Item[] = manifest.items;
  const table = decisions ?? resolveDecisions(items, manifest.branches ?? []);
  const byId = new Map<string, number>();
  items.forEach((item, index) => {
    if (!byId.has(item.id)) byId.set(item.id, index);
  });
  const kept: ResolvedChapter[] = [];
  const ids = new Set<string>();
  for (const entry of entries as unknown[]) {
    if (typeof entry !== "object" || entry === null) continue;
    const { id, label, start } = entry as Partial<
      Record<keyof Chapter, unknown>
    >;
    if (typeof id !== "string" || ids.has(id)) continue;
    if (typeof label !== "string" || label.trim() === "") continue;
    const at = typeof start === "string" ? byId.get(start) : undefined;
    if (at === undefined) continue;
    const previous = kept[kept.length - 1];
    if (previous !== undefined && at <= previous.start) continue;
    if (!onMainLine(table, at)) continue;
    ids.add(id);
    kept.push({ index: kept.length, id, label, start: at });
  }
  return kept;
}

/**
 * The chapter holding item `index`: the last whose start is at or before
 * it in array order (story order on the main line), null before the first
 * or with none. A chapter starts on the main line, so for an item inside a
 * route this is the chapter holding the route's decision. Binary search.
 */
export function chapterAt(
  chapters: readonly ResolvedChapter[],
  index: number,
): ResolvedChapter | null {
  let low = 0;
  let high = chapters.length - 1;
  let found: ResolvedChapter | null = null;
  while (low <= high) {
    const mid = (low + high) >> 1;
    if (chapters[mid].start <= index) {
      found = chapters[mid];
      low = mid + 1;
    } else high = mid - 1;
  }
  return found;
}

/**
 * The context a click on a chapter restores (render/bookmarks.ts
 * `mergeProgress` then `Machine.importContext`, exactly as a bookmark
 * card's): the place a bookmark taken at the chapter's start on the
 * current reading would hold. Its start item, no open route (it lies on the
 * main line), and the played-this-pass record as it stood there: the
 * reader's current one for the decisions before the start, none at or
 * after it, so reading on plays the later decisions' routes afresh. The
 * seen set, routes and picks are left to the merge (the reader's own).
 */
export function chapterContext(
  current: MachineContext,
  start: number,
  decisions: readonly Pick<ResolvedDecision, "afterIndex">[],
): MachineContext {
  const pass = current.passRoutes ?? current.playedRoutes;
  return {
    lastShown: start,
    visited: [],
    stack: [],
    playedRoutes: [],
    completedRoutes: [],
    passRoutes: pass.filter(
      (set) => (decisions[set.decision]?.afterIndex ?? start) < start,
    ),
    lastPicks: [],
  };
}
