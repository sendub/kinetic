// Chapters (docs/content-format.md, "Chapters"; docs/plan.md Phase 61 item
// 3, Phase 63 item 1): the manifest's optional `chapters`, each an author's
// bookmark at any item, on the main line, in a route or in a shared span.
// The branch map draws a heading at each start on the line that item is on
// (mapmodel.ts), and a click on one the reader may open lands there
// (`Machine.enterAt`); the Esc screen names the chapter the reader is in
// (`chapterAt`). Pure.
//
// The validator is the authority on the table; the player keeps what it can
// use, as it does with a decision it cannot resolve: an entry with an id
// used before, a blank label, a start no item has, or a start an earlier
// entry already has, is skipped, and the rest still show. A player before
// 1.18.0 kept only the chapters on the main line in story order, and skips
// the rest; one before 1.16.0 ignores the field.

import {
  joinsAtContinue,
  type ResolvedDecision,
  type ResolvedRoute,
  type ResolvedSpan,
  resolveDecisions,
} from "../machine/machine";
import type { Chapter, Item, Manifest } from "../machine/types";

/** A chapter the player shows, its start resolved to an item index. */
export interface ResolvedChapter {
  /**
   * Its place among the resolved chapters, which are in story (array)
   * order of their starts (the map's chapter index).
   */
  readonly index: number;
  readonly id: string;
  /** The manifest's label, the base every language file translates. */
  readonly label: string;
  /** The item it starts at. */
  readonly start: number;
  /**
   * The items a forward step shows the start from (`chapterLeads`): with
   * one of them seen the reader may open the chapter with Spoilers off.
   */
  readonly leads: readonly number[];
}

/** The last item of a decision's routes and shared spans. */
function regionEnd(decision: ResolvedDecision): number {
  let end = -1;
  for (const route of decision.routes)
    if (route.endIndex > end) end = route.endIndex;
  for (const span of decision.shared)
    if (span.endIndex > end) end = span.endIndex;
  return end;
}

/**
 * The items from which reading's forward step (Space) shows item `start`
 * next, by the story's structure (docs/content-format.md, "Chapters"):
 *
 * - The item before it, when the step between them is a plain one: that
 *   item is no decision's `after` item (Space opens the choice there) and
 *   no route's or shared span's last item, and `start` is no route's or
 *   shared span's first item (a route is entered by a pick).
 * - The last item of each route or shared span whose end goes on to
 *   `start`: a route or span with `then` to its span's first item; the
 *   continuing route, a `"continue"` route or a `"continue"` span to its
 *   decision's `continueAt`; for a pure choice, any route or span without
 *   `then` to the item after the choice's region (the close once every
 *   route has played). A place past the end of the route or span holding
 *   the decision is that holder's own end, followed the same way.
 *
 * A following decision's routes, entered with no choice by an earlier
 * pick, are not counted: which one reading enters depends on that pick.
 * Linear in the decisions' routes and spans, times their nesting depth.
 */
export function chapterLeads(
  decisions: readonly ResolvedDecision[],
  count: number,
): (start: number) => number[] {
  const afters = new Set<number>();
  const ends = new Set<number>();
  const starts = new Set<number>();
  for (const decision of decisions) {
    afters.add(decision.afterIndex);
    for (const part of [...decision.routes, ...decision.shared]) {
      ends.add(part.endIndex);
      starts.add(part.startIndex);
    }
  }
  const depthCap = 2 * decisions.length + 2;
  type Part = ResolvedRoute | ResolvedSpan;
  const holderOf = (decision: ResolvedDecision): Part | undefined => {
    const parent = decisions[decision.parent];
    if (parent === undefined) return undefined;
    if (decision.holderSpan >= 0) return parent.shared[decision.holderSpan];
    return parent.routes.find(
      (route) =>
        route.startIndex <= decision.afterIndex &&
        decision.afterIndex <= route.endIndex,
    );
  };
  // Where flow lands when it reaches item `at` from decision `decision`'s
  // region: `at` itself while it lies in the line holding the decision,
  // else wherever the end of the route or span holding it goes on to.
  const arrive = (
    decision: ResolvedDecision,
    at: number,
    depth: number,
  ): number[] => {
    if (decision.parent < 0) return at >= 0 && at < count ? [at] : [];
    const holder = holderOf(decision);
    if (holder === undefined) return [];
    if (at <= holder.endIndex) return [at];
    return offEnd(decisions[decision.parent], holder, depth + 1);
  };
  // Where flow goes off the end of `part`, a route or span of `decision`.
  const offEnd = (
    decision: ResolvedDecision,
    part: Part,
    depth: number,
  ): number[] => {
    if (depth > depthCap) return [];
    if (part.then !== undefined) {
      const span = decisions[part.then.decision]?.shared[part.then.span];
      return span === undefined ? [] : [span.startIndex];
    }
    const out: number[] = [];
    const joins =
      "continuing" in part ? joinsAtContinue(part) : part.result === "continue";
    if (joins && decision.continueAt >= 0)
      out.push(...arrive(decision, decision.continueAt, depth));
    if (decision.continuingRoute < 0)
      out.push(...arrive(decision, regionEnd(decision) + 1, depth));
    return out;
  };
  // Each route's and span's end, with where it goes on to.
  const onward: { end: number; to: number[] }[] = [];
  for (const decision of decisions)
    for (const part of [...decision.routes, ...decision.shared])
      onward.push({ end: part.endIndex, to: offEnd(decision, part, 0) });
  return (start) => {
    const leads: number[] = [];
    const before = start - 1;
    if (
      before >= 0 &&
      !afters.has(before) &&
      !ends.has(before) &&
      !starts.has(start)
    )
      leads.push(before);
    for (const { end, to } of onward)
      if (to.includes(start) && !leads.includes(end)) leads.push(end);
    return leads.sort((a, b) => a - b);
  };
}

/**
 * The chapters of `manifest` the player shows (see the header), in story
 * order of their starts: each with a fresh id, a label holding a non-space
 * character and a start naming an item no earlier entry starts at.
 * `decisions` is the resolved branch table, when the caller has it.
 */
export function resolveChapters(
  manifest: Pick<Manifest, "items" | "branches" | "chapters">,
  decisions?: readonly ResolvedDecision[],
): ResolvedChapter[] {
  const entries: unknown = manifest.chapters;
  if (!Array.isArray(entries) || entries.length === 0) return [];
  const items: readonly Item[] = manifest.items;
  const byId = new Map<string, number>();
  items.forEach((item, index) => {
    if (!byId.has(item.id)) byId.set(item.id, index);
  });
  const usable: { id: string; label: string; start: number }[] = [];
  const ids = new Set<string>();
  const starts = new Set<number>();
  for (const entry of entries as unknown[]) {
    if (typeof entry !== "object" || entry === null) continue;
    const { id, label, start } = entry as Partial<
      Record<keyof Chapter, unknown>
    >;
    if (typeof id !== "string" || ids.has(id)) continue;
    if (typeof label !== "string" || label.trim() === "") continue;
    const at = typeof start === "string" ? byId.get(start) : undefined;
    if (at === undefined || starts.has(at)) continue;
    ids.add(id);
    starts.add(at);
    usable.push({ id, label, start: at });
  }
  if (usable.length === 0) return [];
  const table = decisions ?? resolveDecisions(items, manifest.branches ?? []);
  const leadsOf = chapterLeads(table, items.length);
  return usable
    .sort((a, b) => a.start - b.start)
    .map((chapter, index) => ({
      index,
      ...chapter,
      leads: leadsOf(chapter.start),
    }));
}

/**
 * The chapter holding item `index` (the Esc screen's line): the last whose
 * start is at or before it in array (story) order, null before the first
 * or with none. Inside a route this may be a chapter of a neighbouring
 * route that comes earlier in the array, or the one holding the route's
 * decision. Binary search over the resolved chapters, sorted by start.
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
