// Maps with no test of an earlier choice in them are laid out and drawn as
// they were before routes had lines of their own (docs/plan.md Phase 69
// item 3): fixtures/plain-maps.json holds a digest per story, made by the
// player as it was then. Everything a map holds is in it: each position,
// connector, tick and bound, and the markup in three states of reading.

import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { smallStory } from "../machine/followstory.testkit";
import type { Branch, Chapter, Item } from "../machine/types";
import { treeMarkup } from "./branchmap";
import { resolveChapters } from "./chapters";
import { bandsShape, cutBands, layOutStrip, markMap } from "./mapmodel";

const REPO = new URL("../../../", import.meta.url);
const read = (path: string) =>
  JSON.parse(readFileSync(new URL(path, REPO), "utf8"));

interface Plain {
  readonly items: readonly Item[];
  readonly branches: readonly Branch[];
  readonly chapters?: readonly Chapter[];
}

/** A story with each test of an earlier choice made a choice of its own. */
function untested({ items, branches, chapters }: Plain): Plain {
  return {
    items,
    branches: branches.map(({ follows: _, ...branch }) => ({
      ...branch,
      routes: branch.routes.map(({ when: _, ...route }) => route),
    })),
    ...(chapters === undefined ? {} : { chapters }),
  };
}

function stories(): Map<string, Plain> {
  const out = new Map<string, Plain>();
  for (const shape of read("fixtures/route-shapes.json").cases)
    if (shape.items !== undefined)
      out.set(
        shape.name,
        untested({
          items: shape.items.map((id: string) => ({
            id,
            type: "text",
            text: id,
          })),
          branches: shape.branches ?? [],
          chapters: shape.chapters ?? [],
        }),
      );
  for (let seed = 1; seed <= 40; seed += 1)
    out.set(`generated ${seed}`, untested(smallStory(seed, seed % 2 === 0)));
  return out;
}

function digest({ items, branches, chapters = [] }: Plain): string {
  const hash = createHash("sha256");
  const add = (value: unknown) => hash.update(JSON.stringify(value));
  const headings = resolveChapters({
    items: [...items],
    chapters: [...chapters],
  });
  const some = items.map((_, i) => i).filter((i) => i % 7 === 3);
  for (const marked of [[], some]) {
    const strip = layOutStrip(items, branches, marked, headings);
    add({ ...strip, held: null, cards: null, windows: [...strip.windows] });
    for (const width of [500, 1900]) {
      add(bandsShape(strip, width));
      const model = cutBands(strip, width);
      add(model);
      for (const seen of [0, items.length >> 1, items.length]) {
        const marks = markMap(model, {
          visited: items.map((_, i) => i).slice(0, seen),
          playedRoutes: [{ decision: 0, routes: [0] }],
          lastPicks: [{ decision: 0, route: 0 }],
          cursor: seen >> 1,
        });
        add(marks);
        add(treeMarkup(model, marks, null, "groups"));
        add(treeMarkup(model, marks, null, "merged"));
      }
    }
  }
  return hash.digest("hex").slice(0, 16);
}

describe("a story in which nothing tests an earlier choice", () => {
  const kept: Record<string, string> = read("fixtures/plain-maps.json");
  const all = stories();
  it("has every story it was kept for", () => {
    expect([...all.keys()]).toEqual(Object.keys(kept));
  });
  for (const [name, story] of all)
    it(`has the map it had: ${name}`, () => {
      expect(digest(story)).toBe(kept[name]);
    });
});
