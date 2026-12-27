// The branch map's counts on the shared branch shapes (fixtures/route-shapes.json),
// which `kinetic routes` (converter/kinetic_extract/routes.py) is held to
// as well (converter/tests/test_routes.py; docs/plan.md Phase 57 item 6):
// both lay the tree out from the same resolved decisions, so the map and
// the text outline agents read draw the same decisions, routes, stretches,
// end marks, joins, shared span boxes and chapter headings. Each case's
// `reach` holds how far each choice reaches (machine/choicereach.ts) to the
// same words on both sides (docs/plan.md Phase 69 item 1).

import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { choiceReach } from "../machine/choicereach";
import { describeReach, type ReachText } from "../machine/choicereach.testkit";
import { resolveDecisions } from "../machine/machine";
import type { Branch, Chapter, Item } from "../machine/types";
import { resolveChapters } from "./chapters";
import { layOutStrip } from "./mapmodel";

interface Counts {
  resolved: number;
  decisions: number;
  routes: number;
  stretches: number;
  endings: number;
  joins: number;
  spans: number;
  chapters: number;
}

interface ShapeCase {
  name: string;
  folder?: string;
  items?: string[];
  branches?: Branch[];
  chapters?: Chapter[];
  expect: Counts;
  /**
   * The map's end marks where they are fewer than `expect.endings`: it draws
   * none for an ending route whose last item is that of a route inside it
   * that goes on (docs/plan.md Phase 69 item 8d), and `kinetic routes`
   * still counts it.
   */
  mapEndings?: number;
  reach: ReachText;
}

const REPO = new URL("../../../", import.meta.url);
const SHAPES: { cases: ShapeCase[] } = JSON.parse(
  readFileSync(new URL("fixtures/route-shapes.json", REPO), "utf8"),
);

function manifestOf(shape: ShapeCase): {
  items: Item[];
  branches: Branch[];
  chapters: Chapter[];
} {
  if (shape.folder !== undefined) {
    const manifest = JSON.parse(
      readFileSync(new URL(`${shape.folder}/manifest.json`, REPO), "utf8"),
    );
    return {
      items: manifest.items,
      branches: manifest.branches ?? [],
      chapters: manifest.chapters ?? [],
    };
  }
  return {
    items: (shape.items ?? []).map((id) => ({ id, type: "text", text: id })),
    branches: shape.branches ?? [],
    chapters: shape.chapters ?? [],
  };
}

function built(shape: ShapeCase): boolean {
  return (
    shape.folder === undefined ||
    existsSync(new URL(`${shape.folder}/manifest.json`, REPO))
  );
}

describe("the branch map's counts on fixtures/route-shapes.json", () => {
  for (const shape of SHAPES.cases) {
    it.skipIf(!built(shape))(shape.name, () => {
      const manifest = manifestOf(shape);
      const { items, branches } = manifest;
      const strip = layOutStrip(items, branches, [], resolveChapters(manifest));
      const counts: Counts = {
        resolved: strip.decisionCount,
        decisions: strip.nodes.length,
        routes: strip.routes.length,
        stretches: strip.runs.length,
        endings: strip.ends.length,
        joins: strip.joins.length,
        spans: strip.spans.length,
        chapters: strip.chapters.length,
      };
      expect(counts).toEqual({
        ...shape.expect,
        endings: shape.mapEndings ?? shape.expect.endings,
      });
    });
  }
});

describe("how far each choice reaches on fixtures/route-shapes.json", () => {
  for (const shape of SHAPES.cases) {
    it.skipIf(!built(shape))(shape.name, () => {
      const { items, branches } = manifestOf(shape);
      const decisions = resolveDecisions(items, branches);
      expect(describeReach(items, decisions, choiceReach(decisions))).toEqual(
        shape.reach,
      );
    });
  }
});
