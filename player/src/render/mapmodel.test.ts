import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { createMachine } from "../machine/machine";
import { generate, newCoverage, seeded } from "../machine/reachgen.testkit";
import type { Branch, Item, Route } from "../machine/types";
import { DEFAULT_SETTINGS } from "../machine/types";
import {
  boxesMarkup,
  capsulePath,
  cutShort,
  describeLine,
  describeTarget,
  detailMarkup,
  figuresMarkup,
  LINE_MIN_SCALE,
  LINE_STEPS_PER_OCTAVE,
  LINE_TIP_ROUTES,
  labelsMarkup,
  lineScaleStyle,
  linesMarkup,
  litMarkup,
  scrollThumb,
  tickClass,
  treeMarkup,
} from "./branchmap";
import { resolveChapters } from "./chapters";
import {
  CARD,
  CARD_ABOVE,
  CARD_BELOW,
  CARD_COUNT_DY,
  type CardSlot,
  CHAPTER,
  cardSlots,
  chapterShown,
  chapterText,
  cutBands,
  DRAWN_REACH,
  FIGURE_INK_PX,
  FIT_MARGIN_PX,
  FORK_PEEL,
  FULL_SIZE_INSET,
  figuresVisible,
  fitChapterLabel,
  fitView,
  fitWidth,
  fullSizeView,
  fullSizeWidth,
  HERE_DECISION_GAP,
  HERE_REACH,
  hitTest,
  itemPoint,
  jumpFor,
  LINE_HIT_PX,
  layOutStrip,
  lineAt,
  lineRoutes,
  litPath,
  MAP_GEOMETRY,
  MAX_SCALE,
  type MapModel,
  type MapReader,
  type MapRun,
  type MapStrip,
  type MapTarget,
  type MapView,
  mapDrawing,
  markMap,
  NODE_GROUP_MIN_SCALE,
  nodeGroupMinScale,
  openingRecord,
  pathSegments,
  placeOf,
  placeY,
  pointAlong,
  RETURN,
  RETURN_HEAD,
  remember,
  runAt,
  runJump,
  type SavedMapView,
  SMALL_NODE_GROUP_MIN_SCALE,
  scrollView,
  stripSignature,
  tickBox,
  tickPaths,
  viewFor,
  visibleWorld,
} from "./mapmodel";

/**
 * The tree cut into bands for a layout `width` wide, its padding included
 * (by default Full size's cut in a 1920 px map view).
 */
function buildMapModel(
  items: readonly Item[],
  branches: readonly Branch[] | undefined,
  width = fullSizeWidth(1920),
  bookmarkItems: readonly number[] = [],
): MapModel {
  return cutBands(layOutStrip(items, branches, bookmarkItems), width);
}

/** Fit's layout of `strip` for a vw x vh map view (`fitWidth`). */
function fitCut(strip: MapStrip, vw: number, vh: number): MapModel {
  return cutBands(strip, fitWidth(strip, vw, vh));
}

/**
 * `run`'s result and the milliseconds of CPU this thread spent on it. A
 * speed budget reads that, not the wall clock: on a loaded machine the
 * wall clock counts the time other processes held the CPU (`npm test`
 * at load average 10 to 28 took 2 to 20 times as long; docs/plan.md
 * Phase 65 item 7f).
 */
function cpuTimed<T>(run: () => T): { result: T; ms: number } {
  const start = process.threadCpuUsage();
  const result = run();
  const used = process.threadCpuUsage(start);
  return { result, ms: (used.user + used.system) / 1000 };
}

/** Full size's layout of `strip` for a map view `vw` wide. */
function fullCut(strip: MapStrip, vw: number): MapModel {
  return cutBands(strip, fullSizeWidth(vw));
}

// The branch map's pure half (docs/plan.md Phase 31): the tree laid out from
// the decisions the machine resolves, the reader's marks over it, the
// here-marker, the click-to-jump rule run through a REAL machine, and the
// view arithmetic.

function image(id: string): Item {
  return { id, type: "image", file: `${id}.jpg` };
}

// The demo's shape (fixtures/demo, trimmed): a decision whose continuing
// route holds a nested decision, and an ending route.
//  lead decide | r1-start r1-nest | nest-cont | nest-ret | r1-end | r2-start r2-end | after-1 after-2
//  0    1      | 2        3       | 4         | 5        | 6      | 7        8      | 9       10
const DEMO_ITEMS = [
  "lead",
  "decide",
  "r1-start",
  "r1-nest",
  "nest-cont",
  "nest-ret",
  "r1-end",
  "r2-start",
  "r2-end",
  "after-1",
  "after-2",
].map(image);
const DEMO_BRANCHES: Branch[] = [
  {
    id: "nested",
    after: "r1-nest",
    prompt: "Nested decision inside Route 1:",
    routes: [
      {
        id: "nest-a",
        label: "1a: carries on",
        start: "nest-cont",
        end: "nest-cont",
      },
      {
        id: "nest-b",
        label: "1b: comes back",
        start: "nest-ret",
        end: "nest-ret",
        result: "return",
      },
    ],
    continuingRoute: "nest-a",
    continueAt: "r1-end",
  },
  {
    id: "outer",
    after: "decide",
    prompt: "Demo decision: which route?",
    routes: [
      {
        id: "route1",
        label: "Route 1: continues the story",
        start: "r1-start",
        end: "r1-end",
        result: "return",
      },
      {
        id: "route2",
        label: "Route 2: an ending",
        start: "r2-start",
        end: "r2-end",
      },
    ],
    continuingRoute: "route1",
    continueAt: "after-1",
  },
];
// Machine indices follow the branch table: nested = 0, outer = 1.
const NESTED = 0;
const OUTER = 1;

function demoModel(): MapModel {
  return buildMapModel(DEMO_ITEMS, DEMO_BRANCHES);
}

/** Way back `i`'s links (Phase 63 item 12e). */
function wayLinks(model: MapModel, i: number) {
  return model.links.filter((l) => l.of?.kind === "return" && l.of.key === i);
}

/** Its lane's height: the top of everything it draws. */
function laneY(model: MapModel, i: number): number {
  return Math.min(...wayLinks(model, i).map((l) => Math.min(l.y0, l.y1)));
}

/**
 * Expects way back `i` to leave from (x, y) (where its route or span ends,
 * or for a fork the turn up from its line) and land on the top of its
 * choice's node with its arrowhead, above every other thing that choice
 * draws on its row.
 */
function expectWayBack(model: MapModel, i: number, x: number, y: number) {
  const way = model.returns[i];
  const links = wayLinks(model, i);
  // It leaves along its row from (x, y) (with no row piece, its climb's
  // turn starts there); a between span's, leftwards from its box.
  expect(
    links.some((l) =>
      way.box
        ? l.kind === "return" && l.x1 === x && l.y0 === y
        : l.kind === "return" && l.x0 === x && l.y1 === y,
    ),
    `way ${i} leaves from ${x},${y}`,
  ).toBe(true);
  const node = model.decisionAt[way.target];
  if (node === undefined) throw new Error("unset");
  const head = links.find((l) => l.kind === "head");
  if (!way.head) {
    expect(head).toBeUndefined();
    return;
  }
  if (head === undefined) throw new Error(`way ${i} has no head`);
  const top = node.y - MAP_GEOMETRY.decH / 2;
  expect(head.y1, `way ${i} lands on its node's top`).toBe(top);
  const tip = (head.x0 + head.x1) / 2;
  expect(tip).toBeGreaterThan(node.x + MAP_GEOMETRY.decH / 2);
  expect(tip).toBeLessThan(node.x + MAP_GEOMETRY.decW - MAP_GEOMETRY.decH / 2);
  // Over the top: its lane above the node.
  expect(laneY(model, i)).toBeLessThan(top - RETURN_HEAD.len);
}

/**
 * The straight subpaths (`M x y H x1`) of a path's data, as drawn: what
 * `linesMarkup` writes for a look's stretches.
 */
function segmentsOf(d: string): { x0: number; x1: number; y: number }[] {
  return Array.from(d.matchAll(/M([-\d.e]+) ([-\d.e]+)H([-\d.e]+)/g), (m) => ({
    x0: Number(m[1]),
    y: Number(m[2]),
    x1: Number(m[3]),
  }));
}

/** Whether one straight subpath of `d` covers x0..x1 on line y. */
function covers(d: string, x0: number, x1: number, y: number): boolean {
  return segmentsOf(d).some((s) => s.y === y && s.x0 <= x0 && s.x1 >= x1);
}

function demoMachine() {
  return createMachine({
    items: DEMO_ITEMS,
    branches: DEMO_BRANCHES,
    settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
  });
}

type DemoMachine = ReturnType<typeof demoMachine>;

function readerOf(m: DemoMachine): MapReader {
  const ctx = m.exportContext();
  const state = m.getState();
  return {
    visited: ctx.visited,
    playedRoutes: ctx.playedRoutes,
    completedRoutes: ctx.completedRoutes,
    lastPicks: ctx.lastPicks,
    cursor: state.cursor,
    choiceId: state.choice?.decisionId,
  };
}

function routeKey(model: MapModel, decision: number, route: number): number {
  const key = model.routes.findIndex(
    (r) => r.decision === decision && r.route === route,
  );
  if (key < 0) throw new Error(`no route ${decision}/${route}`);
  return key;
}

function opsFor(m: DemoMachine, model: MapModel) {
  return {
    openChoice: () => {
      const open = m.getState().choice;
      return open === undefined
        ? -1
        : (model.decisionById.get(open.decisionId) ?? -1);
    },
    walkedChoice: () => m.getState().choice?.walkRoute !== undefined,
    showChoice: (d: number) => m.showChoice(d),
    choose: (r: number) => m.choose(r),
    enterSpan: (d: number, span: number) => m.enterSpan(d, span),
    // A chapter click lands on its start (main.ts).
    goToChapter: (start: number) => m.enterAt(start),
  };
}

describe("buildMapModel: the tree from the decisions", () => {
  it("draws a linear story as one stretch with no decisions", () => {
    const model = buildMapModel(["a", "b", "c"].map(image), undefined);
    expect(model.decisions).toHaveLength(0);
    expect(model.runs).toEqual([expect.objectContaining({ start: 0, end: 2 })]);
    expect(model.ends).toHaveLength(1); // the story's own end
  });

  it("collapses the screens between decisions into stretches, each item in exactly one", () => {
    const model = demoModel();
    const covered = model.runs.flatMap((run) =>
      Array.from({ length: run.end - run.start + 1 }, (_, i) => run.start + i),
    );
    expect(covered.sort((a, b) => a - b)).toEqual(DEMO_ITEMS.map((_, i) => i));
    // lead..decide, then route 1's r1-start..r1-nest, the nested routes,
    // r1-end, route 2, and the line after the join.
    expect(model.runs.map((r) => [r.start, r.end])).toEqual([
      [0, 1],
      [2, 3],
      [4, 4],
      [5, 5],
      [6, 6],
      [7, 8],
      [9, 10],
    ]);
  });

  it("lays every decision out with its routes, nesting and outcomes", () => {
    const model = demoModel();
    expect(model.decisions.map((d) => d.index)).toEqual([NESTED, OUTER]);
    const outer = model.decisionAt[OUTER];
    const nested = model.decisionAt[NESTED];
    if (outer === undefined || nested === undefined) throw new Error("unset");
    const r1 = model.routes[routeKey(model, OUTER, 0)];
    const r2 = model.routes[routeKey(model, OUTER, 1)];
    // Routes stack down from the decision's row, in table order.
    expect(r1.y).toBe(outer.y);
    expect(r2.y).toBeGreaterThan(r1.y);
    // The nested decision sits on route 1's row, right of its pill; its
    // two routes make route 1 two rows tall, but route 2, an ending, fits
    // in the empty column under route 1's pill, so it tucks in on the next
    // row.
    expect(nested.y).toBe(r1.y);
    expect(nested.x).toBeGreaterThan(r1.x + MAP_GEOMETRY.routeW);
    expect(r2.y - r1.y).toBe(MAP_GEOMETRY.rowH);
    expect(r2.x).toBe(r1.x);
    expect(r2.endX + 17).toBeLessThan(nested.x + MAP_GEOMETRY.decW);
    expect(model.bands).toHaveLength(1);
    expect(model.routes.map((r) => [r.label, r.outcome])).toEqual([
      ["1a: carries on", "continues"],
      ["1b: comes back", "returns"],
      ["Route 1: continues the story", "continues"],
      ["Route 2: an ending", "ends"],
    ]);
    // Two joins (one per decision), each with a single line arriving (1a's,
    // route 1's): no dot drawn (Phase 63 item 12g). End marks for route 2
    // and the story.
    expect(model.joins).toHaveLength(0);
    expect(model.ends).toHaveLength(2);
    // One way back, 1b's, over the top onto its choice's node.
    expect(model.returns).toEqual([
      {
        target: NESTED,
        of: { kind: "route", key: routeKey(model, NESTED, 1) },
        fork: false,
        box: false,
        head: true,
      },
    ]);
    expect(model.links.filter((l) => l.kind === "head")).toHaveLength(1);
    expect(model.links.filter((l) => l.kind === "branch")).toHaveLength(4);
    // The line carries on after the outer join.
    const after = runAt(model.runs, 9);
    expect(after?.x0).toBeGreaterThan(r1.endX);
    expect(after?.y).toBe(outer.y);
  });

  it("draws a continue route's end as a join into the decision's join point, like the continuing route's (docs/plan.md Phase 38)", () => {
    // lead decide | c-1 c-2 | n-1 | p-1 | shared
    const items = ["lead", "decide", "c-1", "c-2", "n-1", "p-1", "shared"].map(
      image,
    );
    const branches: Branch[] = [
      {
        id: "rowan",
        after: "decide",
        prompt: "What does Rowan do?",
        routes: [
          {
            id: "negotiate",
            label: "Negotiate",
            start: "n-1",
            end: "n-1",
            result: "continue",
          },
          {
            id: "pay",
            label: "Pay",
            start: "p-1",
            end: "p-1",
            result: "continue",
          },
          { id: "contract", label: "Contract", start: "c-1", end: "c-2" },
        ],
        continuingRoute: "contract",
        continueAt: "shared",
      },
    ];
    const model = buildMapModel(items, branches);
    const node = model.decisionAt[0];
    if (node === undefined) throw new Error("unset");
    expect(model.routes.map((r) => [r.label, r.outcome])).toEqual([
      ["Negotiate", "continues"],
      ["Pay", "continues"],
      ["Contract", "continues"],
    ]);
    // Three join lines, every one into the one join dot on the decision's
    // row; no return line, and no end mark but the story's own.
    const joins = model.links.filter((l) => l.kind === "join");
    expect(joins).toHaveLength(3);
    expect(model.links.filter((l) => l.kind === "return")).toHaveLength(0);
    expect(model.joins).toHaveLength(1);
    const dot = model.joins[0];
    expect(dot.y).toBe(node.y);
    for (const link of joins) {
      expect(link.x1).toBe(dot.x);
      expect(link.y0).toBe(node.y);
    }
    expect(model.ends).toHaveLength(1);
    expect(model.ends[0]).toEqual(model.storyEnd);
  });

  it("keeps a large, deeply nested game's nodes apart and lays it out fast", () => {
    const { items, branches } = synthetic(30, 6, 26);
    expect(branches.length).toBeGreaterThan(500);
    expect(items.length).toBeGreaterThan(80000);
    const { result: model, ms } = cpuTimed(() =>
      buildMapModel(items, branches),
    );
    expect(model.decisions).toHaveLength(branches.length);
    expect(ms).toBeLessThan(400); // typically tens of ms
    // No two route pills share a spot: same row means far enough apart.
    const pills = [...model.routes].sort((a, b) => a.y - b.y || a.x - b.x);
    for (let i = 1; i < pills.length; i += 1) {
      const a = pills[i - 1];
      const b = pills[i];
      if (a.y === b.y)
        expect(b.x - a.x).toBeGreaterThanOrEqual(MAP_GEOMETRY.routeW);
    }
  });
});

describe("buildMapModel: bands like a score's systems, endings tucked in", () => {
  const g = MAP_GEOMETRY;
  type Box = { x0: number; y0: number; x1: number; y1: number };

  function boxesOf(model: MapModel): Box[] {
    return [
      ...model.decisions.map((d) => ({
        x0: d.x,
        y0: d.y - g.decH / 2,
        x1: d.x + g.decW,
        y1: d.y + g.decH / 2,
      })),
      ...model.routes.map((r) => ({
        x0: r.x,
        y0: r.y - g.routeH / 2,
        x1: r.x + g.routeW,
        y1: r.y + g.routeH / 2,
      })),
    ];
  }

  // The top-level decisions (parent -1), in story order.
  function topLevel(model: MapModel, prompt = "at level 1") {
    return model.decisions
      .filter((d) => d.prompt.includes(prompt))
      .sort((a, b) => a.afterIndex - b.afterIndex);
  }

  it("wraps a large game's main line into bands, in reading order, about the view's shape at Fit", () => {
    const { items, branches } = synthetic(30, 6, 26);
    const strip = layOutStrip(items, branches);
    for (const [vw, vh] of [
      [1920, 1080],
      [1920, 960],
      [1440, 1080],
    ]) {
      const model = fitCut(strip, vw, vh);
      expect(model.bands.length).toBeGreaterThan(2);
      const shape = model.width / model.height;
      const aspect = vw / vh;
      expect(shape / aspect).toBeGreaterThan(0.6);
      expect(shape / aspect).toBeLessThan(1.6);
      // Reading order: each top-level decision is right of the one before
      // on its row, or on a lower row, starting again at the left.
      const tops = topLevel(model);
      expect(tops).toHaveLength(30);
      const rowYs = [...new Set(tops.map((d) => d.y))];
      expect(rowYs).toHaveLength(model.bands.length);
      for (let i = 1; i < tops.length; i += 1) {
        const [a, b] = [tops[i - 1], tops[i]];
        if (a.y === b.y) expect(b.x).toBeGreaterThan(a.x);
        else {
          expect(b.y).toBeGreaterThan(a.y);
          expect(b.x).toBeLessThan(a.x);
        }
      }
    }
  });

  it("keeps boxes and lines apart, tucked endings included", () => {
    const { items, branches } = synthetic(12, 5, 10);
    const model = buildMapModel(items, branches);
    const boxes = boxesOf(model).sort((a, b) => a.x0 - b.x0);
    for (let i = 0; i < boxes.length; i += 1)
      for (let j = i + 1; j < boxes.length; j += 1) {
        const [a, b] = [boxes[i], boxes[j]];
        if (b.x0 >= a.x1) break;
        expect(b.y0 >= a.y1 || b.y1 <= a.y0).toBe(true);
      }
    // No stretch or join line runs through a box (they meet at edges).
    const lines = [
      ...model.runs.map((r) => ({ x0: r.x0, x1: r.x1, y: r.y })),
      ...model.links
        .filter((l) => l.kind === "join" || l.kind === "return")
        .map((l) => ({ x0: l.x0, x1: l.x1 - 24, y: l.y1 })),
    ];
    for (const line of lines)
      for (const box of boxes)
        if (line.y > box.y0 && line.y < box.y1)
          expect(line.x1 <= box.x0 + 0.5 || line.x0 >= box.x1 - 0.5).toBe(true);
    // End marks clear every box.
    for (const end of model.ends)
      for (const box of boxes)
        expect(
          end.x + 7 <= box.x0 ||
            end.x - 7 >= box.x1 ||
            end.y + 7 <= box.y0 ||
            end.y - 7 >= box.y1,
        ).toBe(true);
  });

  it("tucks an ending in right under its decision; every pill shows its choice number", () => {
    const { items, branches } = synthetic(30, 6, 26);
    const model = buildMapModel(items, branches);
    for (const node of model.decisions) {
      const [a, b, c] = node.routes.map((key) => model.routes[key]);
      expect(a.y).toBe(node.y);
      // The ending sits on the row after the first route, however tall
      // that route is (its connector spans one row, not the subtree) —
      // or, where all three are one row tall, simply after the detour.
      expect(c.outcome).toBe("ends");
      if (b.y === node.y + g.rowH && c.y === b.y + g.rowH) continue;
      expect(c.y).toBe(node.y + g.rowH);
      // The detour (it draws a line to the join) stays under everything.
      expect(b.y).toBeGreaterThanOrEqual(c.y);
    }
    // In the deep ones the detour comes after the ending, out of manifest
    // order; the pills' numbers (and tooltips) keep it legible.
    const tops = topLevel(model);
    const key = tops[0].routes[2];
    const route = model.routes[key];
    const reader = { visited: [], playedRoutes: [], cursor: 0 };
    const marks = markMap(model, { ...reader, spoilers: true });
    expect(labelsMarkup(model, marks)).toMatch(
      new RegExp(
        `<text class="map-route-c [^"]*" data-pill="${key}"[^>]*>3</text>`,
      ),
    );
    expect(describeTarget(model, marks, { kind: "route", key }).title).toBe(
      `3. ${route.label}`,
    );
    // Spoilers off: the number stays, the label is the placeholder.
    expect(
      describeTarget(model, markMap(model, reader), { kind: "route", key })
        .title,
    ).toBe(`3. Unseen route`);
    // In a shown language (Phase 56): the label through the words, its
    // language on the tooltip; hidden, still the placeholder, unmarked.
    const words = {
      prompt: (_d: number, base: string) => ({ text: base, lang: "en" }),
      label: (_d: number, _r: number, base: string) => ({
        text: `«${base}»`,
        lang: "de",
      }),
    };
    expect(
      describeTarget(
        model,
        markMap(model, { ...reader, spoilers: true, words }),
        {
          kind: "route",
          key,
        },
      ),
    ).toMatchObject({ title: `3. «${route.label}»`, lang: "de" });
    const hidden = describeTarget(model, markMap(model, { ...reader, words }), {
      kind: "route",
      key,
    });
    expect(hidden.title).toBe("3. Unseen route");
    expect(hidden.lang).toBeUndefined();
  });

  it("lays a no-decision story out as one row, and an empty one without failing", () => {
    expect(buildMapModel(["a", "b"].map(image), undefined).bands).toHaveLength(
      1,
    );
    const empty = buildMapModel([], undefined);
    expect(empty.bands).toHaveLength(1);
    expect(empty.runs).toHaveLength(0);
    expect(empty.height).toBeGreaterThan(0);
  });

  it("keeps 'you are here' and hit testing on the wrapped layout", () => {
    const { items, branches } = synthetic(30, 6, 26);
    const model = buildMapModel(items, branches);
    const tops = topLevel(model);
    const deep = tops[tops.length - 1];
    expect(deep.y).toBeGreaterThan(tops[0].y);
    // A reader on the stretch just before the last top-level decision.
    const cursor = deep.afterIndex - 2;
    const marks = markMap(model, {
      visited: [cursor],
      playedRoutes: [],
      cursor,
    });
    const run = runAt(model.runs, cursor);
    expect(marks.here.y).toBe(deep.y);
    expect(run?.x1).toBe(deep.x);
    expect(marks.here.x).toBeGreaterThan(run?.x0 ?? 0);
    expect(marks.here.x).toBeLessThan(deep.x);
    // With nothing remembered the map opens at Full size, centred on it.
    const opened = viewFor(
      model,
      openingRecord(null, "any"),
      marks.here,
      1920,
      960,
    );
    expect(opened).toEqual(fullSizeView(model, 1920, 960, marks.here.y));
    expect(opened.scale).toBe(1);
    // Near the map's bottom: as near the middle as the bottom allows.
    const sy = marks.here.y + opened.y;
    expect(sy).toBeGreaterThanOrEqual(480);
    expect(sy).toBeLessThan(960 - HERE_REACH.down);
    for (const node of model.decisions.slice(0, 50))
      expect(hitTest(model, node.x + 5, node.y)).toEqual({
        kind: "decision",
        decision: node.index,
      });
    for (const [key, route] of model.routes.slice(0, 80).entries())
      expect(hitTest(model, route.x + 5, route.y)).toEqual({
        kind: "route",
        key,
      });
  });

  it("lays the demo out as one row at Full size in a map view 600 px wide or more, and at a Fit that reaches 3x", () => {
    for (const width of [600, 800, 1280, 1920]) {
      const model = buildMapModel(DEMO_ITEMS, DEMO_BRANCHES, width);
      expect(model.bands).toHaveLength(1);
      expect(model.ticks).toEqual([]);
    }
    const strip = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    for (const [vw, vh] of [
      [1920, 1000],
      [2560, 1300],
    ]) {
      const fit = fitCut(strip, vw, vh);
      expect(fit.bands).toHaveLength(1);
      expect(fitView(fit, vw, vh).scale).toBe(MAX_SCALE);
    }
  });
});

describe("markMap: the reader's marks", () => {
  it("on a first load: nothing reached, everything unseen, here at the start", () => {
    const model = demoModel();
    const marks = markMap(model, readerOf(demoMachine()));
    expect(marks.reached).toEqual([false, false]);
    expect(new Set(marks.routes)).toEqual(new Set(["unseen"]));
    expect(marks.runs[0]).toBe("partly"); // lead seen, decide not
    // Exactly on the start dot, not a fraction of the first stretch in.
    expect(marks.here).toEqual({ ...model.start, decision: -1 });
  });

  it("after a reset (a fresh boot on the first screen) here is the start dot exactly", () => {
    const model = demoModel();
    const played = demoMachine();
    played.advance();
    played.advance();
    played.choose(1);
    expect(markMap(model, readerOf(played)).here).not.toEqual({
      ...model.start,
      decision: -1,
    });
    // "Reset progress" deletes the record and reloads: a new machine.
    const marks = markMap(model, readerOf(demoMachine()));
    expect(marks.here).toEqual({ ...model.start, decision: -1 });
    // Nothing seen at all (the cursor before any write) reads the same.
    expect(
      markMap(model, { visited: [], playedRoutes: [], cursor: 0 }).here,
    ).toEqual({ ...model.start, decision: -1 });
    // A one-screen first stretch: still the dot, not that screen's middle.
    const short = buildMapModel(
      [image("a"), image("b"), image("c")],
      [
        {
          id: "d",
          after: "a",
          prompt: "Pick",
          routes: [
            { id: "r1", label: "One", start: "b", end: "b" },
            { id: "r2", label: "Two", start: "c", end: "c" },
          ],
        } as Branch,
      ],
    );
    expect(short.runs[0]).toEqual(
      expect.objectContaining({ start: 0, end: 0 }),
    );
    expect(
      markMap(short, { visited: [0], playedRoutes: [], cursor: 0 }).here,
    ).toEqual({ ...short.start, decision: -1 });
  });

  it("marks reached decisions, played / partly / unseen routes and the last pick", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance(); // decide
    m.advance(); // the outer choice opens
    expect(markMap(model, readerOf(m)).reached).toEqual([false, true]);
    m.choose(1); // route 2, the ending
    m.advance(); // r2-end
    let marks = markMap(model, readerOf(m));
    expect(marks.routes[routeKey(model, OUTER, 1)]).toBe("played");
    expect(marks.lastPick[routeKey(model, OUTER, 1)]).toBe(true);
    expect(marks.routes[routeKey(model, OUTER, 0)]).toBe("unseen");
    expect(marks.playedCount[OUTER]).toBe(1);
    // Into route 1 from its choice screen: entered, not finished.
    m.showChoice(OUTER);
    m.choose(0);
    marks = markMap(model, readerOf(m));
    expect(marks.routes[routeKey(model, OUTER, 0)]).toBe("partly");
    expect(marks.lastPick[routeKey(model, OUTER, 0)]).toBe(true);
    expect(marks.lastPick[routeKey(model, OUTER, 1)]).toBe(false);
    expect(marks.reached[NESTED]).toBe(false);
    expect(marks.runs[model.runs.findIndex((r) => r.start === 7)]).toBe("seen");
  });

  it("puts 'you are here' on the decision while its choice screen is up", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance();
    const marks = markMap(model, readerOf(m));
    const outer = model.decisionAt[OUTER];
    expect(marks.here).toEqual({
      x: (outer?.x ?? 0) - HERE_DECISION_GAP,
      y: outer?.y,
      decision: OUTER,
    });
  });

  it("puts 'you are here' on an ending's end mark at its last screen", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance();
    m.choose(1); // route 2, the ending: r2-start
    m.advance(); // r2-end, its last screen
    const route2 = model.routes[routeKey(model, OUTER, 1)];
    const mark = model.ends.find((p) => p.y === route2.y && p.x > route2.endX);
    expect(mark).toBeDefined();
    expect(markMap(model, readerOf(m)).here).toEqual({ ...mark, decision: -1 });
    // One screen earlier it is still on the route's line, before the mark.
    const before = markMap(model, { ...readerOf(m), cursor: 7 }).here;
    expect(before.y).toBe(route2.y);
    expect(before.x).toBeLessThan(route2.endX);
  });

  it("puts 'you are here' on the main line's end mark at the story's last screen", () => {
    const model = demoModel();
    const end = model.storyEnd;
    expect(end).not.toBeNull();
    expect(model.ends).toContainEqual(end);
    const at = (cursor: number) =>
      markMap(model, {
        visited: DEMO_ITEMS.map((_, i) => i),
        playedRoutes: [],
        cursor,
      }).here;
    expect(at(10)).toEqual({ ...end, decision: -1 });
    const tail = runAt(model.runs, 10);
    expect(at(9).x).toBeLessThan(tail?.x1 ?? 0);
    // A story with no decisions ends in its mark too.
    const linear = buildMapModel(["a", "b"].map(image), []);
    expect(
      markMap(linear, { visited: [0, 1], playedRoutes: [], cursor: 1 }).here,
    ).toEqual({ ...linear.storyEnd, decision: -1 });
  });

  it("puts 'you are here' on a nested ending's mark, and keeps a returning route's last screen on its line", () => {
    // lead decide | a-start a-nest | n1 | n2 | a-end | b-1 b-2 | after
    const items = [
      "lead",
      "decide",
      "a-start",
      "a-nest",
      "n1",
      "n2",
      "a-end",
      "b-1",
      "b-2",
      "after",
    ].map(image);
    const branches: Branch[] = [
      {
        id: "inner",
        after: "a-nest",
        prompt: "Inner?",
        routes: [
          { id: "n1", label: "Inner ending", start: "n1", end: "n1" },
          {
            id: "n2",
            label: "Inner carries on",
            start: "n2",
            end: "n2",
          },
        ],
        continuingRoute: "n2",
        continueAt: "a-end",
      },
      {
        id: "outer",
        after: "decide",
        prompt: "Outer?",
        routes: [
          {
            id: "a",
            label: "Returns",
            start: "a-start",
            end: "a-end",
            result: "return",
          },
          { id: "b", label: "Continues", start: "b-1", end: "b-2" },
        ],
        continuingRoute: "b",
        continueAt: "after",
      },
    ];
    const model = buildMapModel(items, branches);
    const here = (cursor: number) =>
      markMap(model, { visited: [0, 1, cursor], playedRoutes: [], cursor })
        .here;
    const inner = model.routes.find((r) => r.label === "Inner ending");
    const innerMark = model.ends.find(
      (p) => p.y === inner?.y && p.x > (inner?.endX ?? 0),
    );
    expect(inner?.outcome).toBe("ends");
    expect(here(4)).toEqual({ ...innerMark, decision: -1 });
    // The returning route's last screen: on its own line, no end mark.
    const ret = model.routes.find((r) => r.label === "Returns");
    const lastRun = runAt(model.runs, 6);
    const at = here(6);
    expect(at.y).toBe(ret?.y);
    expect(lastRun?.x1).toBe(ret?.endX);
    expect(at.x).toBeGreaterThan(lastRun?.x0 ?? 0);
    expect(at.x).toBeLessThan(lastRun?.x1 ?? 0);
    expect(model.ends.some((p) => p.x === at.x && p.y === at.y)).toBe(false);
    // A continuing route's last screen: on its line too.
    const cont = model.routes.find((r) => r.label === "Continues");
    expect(here(8).y).toBe(cont?.y);
    expect(here(8).x).toBeLessThan(cont?.endX ?? 0);
  });

  it("puts 'you are here' on the stretch holding the item on screen", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance();
    m.choose(1); // r2-start, item 7
    const marks = markMap(model, readerOf(m));
    const run = model.runs.find((r) => r.start === 7);
    expect(marks.here.y).toBe(run?.y);
    expect(marks.here.x).toBeGreaterThan(run?.x0 ?? 0);
    expect(marks.here.x).toBeLessThan((run?.x1 ?? 0) - 1);
    expect(marks.here.decision).toBe(-1);
  });
});

describe("jumpFor and runJump: clicks move through the machine's own operations", () => {
  it("an unreached decision and its routes are inert", () => {
    const model = demoModel();
    const marks = markMap(model, readerOf(demoMachine()));
    expect(jumpFor(model, marks, { kind: "decision", decision: OUTER })).toBe(
      null,
    );
    expect(
      jumpFor(model, marks, { kind: "route", key: routeKey(model, OUTER, 0) }),
    ).toBe(null);
  });

  it("a reached decision opens its choice screen as the wheel shows it", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance();
    m.choose(1);
    m.advance(); // r2-end: the ending
    const marks = markMap(model, readerOf(m));
    const jump = jumpFor(model, marks, { kind: "decision", decision: OUTER });
    expect(jump).toEqual({ kind: "choice", decision: OUTER });
    if (jump === null) throw new Error("inert");
    const before = m.exportContext();
    runJump(jump, opsFor(m, model));
    const state = m.getState();
    expect(state.choice?.decisionId).toBe("outer");
    expect(state.choice?.walkRoute).toBe(1); // the last pick, highlighted
    // Nothing marked: seen set and played routes unchanged.
    expect(m.exportContext().visited).toEqual(before.visited);
    expect(m.exportContext().playedRoutes).toEqual(before.playedRoutes);
  });

  it("a route of a reached decision is entered at its first screen as a pick", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance();
    m.choose(1);
    m.advance();
    const marks = markMap(model, readerOf(m));
    const key = routeKey(model, OUTER, 0);
    const jump = jumpFor(model, marks, { kind: "route", key });
    expect(jump).toEqual({ kind: "route", decision: OUTER, route: 0 });
    if (jump === null) throw new Error("inert");
    runJump(jump, opsFor(m, model));
    const state = m.getState();
    expect(state.choice).toBeUndefined();
    expect(state.cursor).toBe(2); // r1-start
    const ctx = m.exportContext();
    expect(ctx.stack).toEqual([{ decision: OUTER, route: 0 }]);
    expect(ctx.visited).toContain(2);
    expect(ctx.playedRoutes).toContainEqual({
      decision: OUTER,
      routes: [0, 1],
    });
    expect(ctx.lastPicks).toContainEqual({ decision: OUTER, route: 0 });
    // Reading on from there is ordinary reading: the nested decision fires.
    m.advance(); // r1-nest
    m.advance();
    expect(m.getState().choice?.decisionId).toBe("nested");
  });

  it("a route of the choice already open is picked in place", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance(); // the outer choice, opened by reading
    const calls: string[] = [];
    const ops = opsFor(m, model);
    runJump(
      { kind: "route", decision: OUTER, route: 1 },
      {
        ...ops,
        showChoice: (d) => {
          calls.push(`show ${d}`);
          ops.showChoice(d);
        },
      },
    );
    expect(calls).toEqual([]);
    expect(m.getState().cursor).toBe(7);
    // Its own decision clicked while reading opened it: nothing to do.
    m.wheelBack();
    m.wheelBack(); // back to `decide`: one step past the choice screen
    m.advance(); // re-opened by reading
    runJump(
      { kind: "choice", decision: OUTER },
      {
        ...ops,
        showChoice: (d) => calls.push(`show ${d}`),
      },
    );
    expect(calls).toEqual([]);
  });

  it("a nested decision's route enters with its enclosing frame", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance();
    m.advance();
    m.choose(0); // route 1
    m.advance(); // r1-nest
    m.advance(); // nested choice
    m.choose(0); // nest-cont
    m.jumpToEnd();
    m.goTo(0); // away, back at the start
    const marks = markMap(model, readerOf(m));
    expect(marks.reached[NESTED]).toBe(true);
    const jump = jumpFor(model, marks, {
      kind: "route",
      key: routeKey(model, NESTED, 1),
    });
    if (jump === null) throw new Error("inert");
    runJump(jump, opsFor(m, model));
    expect(m.getState().cursor).toBe(5); // nest-ret
    expect(m.exportContext().stack).toEqual([
      { decision: OUTER, route: 0 },
      { decision: NESTED, route: 1 },
    ]);
  });

  it("machine.showChoice is inert for a decision not reached", () => {
    const m = demoMachine();
    m.showChoice(OUTER);
    expect(m.getState().choice).toBeUndefined();
    expect(m.getState().cursor).toBe(0);
    m.showChoice(99);
    expect(m.getState().cursor).toBe(0);
  });
});

describe("Fit (docs/plan.md Phase 41, 'Two views')", () => {
  it("shows the whole tree inside the view", () => {
    const { items, branches } = synthetic(4, 4, 20);
    const model = fitCut(layOutStrip(items, branches), 1920, 1080);
    const view = fitView(model, 1920, 1080);
    const seen = visibleWorld(view, 1920, 1080);
    expect(seen.x0).toBeLessThanOrEqual(model.bounds.x0);
    expect(seen.y0).toBeLessThanOrEqual(model.bounds.y0);
    expect(seen.x1).toBeGreaterThanOrEqual(model.bounds.x1);
    expect(seen.y1).toBeGreaterThanOrEqual(model.bounds.y1);
  });

  it("fills the view, less a small margin, at any size, the demo included", () => {
    // What the map draws, measured here from its parts (not `bounds`).
    const g = MAP_GEOMETRY;
    const drawn = (model: MapModel) => {
      const xs: number[] = [];
      const ys: number[] = [];
      for (const d of model.decisions) {
        xs.push(d.x, d.x + g.decW);
        ys.push(d.y - g.decH / 2, d.y + g.decH / 2);
      }
      for (const r of model.routes) {
        xs.push(r.x, r.x + g.routeW);
        ys.push(r.y - g.routeH / 2, r.y + g.routeH / 2);
      }
      // A stretch's line, and its screen count above it (12 px type on a
      // baseline 6 above the line).
      for (const r of model.runs) {
        xs.push(r.x0, r.x1);
        ys.push(r.y - 15);
      }
      for (const p of model.ends) xs.push(p.x + 7);
      // The connectors, the rows' continuation turns included.
      for (const l of model.links) {
        xs.push(l.x0, l.x1);
        ys.push(l.y0, l.y1);
      }
      // The "continues" ticks at band cuts.
      for (const t of model.ticks) {
        const b = tickBox(t);
        xs.push(b.x0, b.x1);
        ys.push(b.y0, b.y1);
      }
      return {
        x0: Math.min(...xs),
        y0: Math.min(...ys),
        x1: Math.max(...xs),
        y1: Math.max(...ys),
      };
    };
    const { items, branches } = synthetic(12, 3, 20);
    // Map views at 16:9 window sizes, under the map's header.
    const sizes = [
      [1280, 630],
      [1920, 960],
      [2560, 1300],
      [3840, 1980],
    ];
    for (const strip of [
      layOutStrip(DEMO_ITEMS, DEMO_BRANCHES),
      layOutStrip(items, branches),
    ])
      for (const [vw, vh] of sizes) {
        const model = fitCut(strip, vw, vh);
        const view = fitView(model, vw, vh);
        const box = drawn(model);
        const sx0 = box.x0 * view.scale + view.x;
        const sx1 = box.x1 * view.scale + view.x;
        const sy0 = box.y0 * view.scale + view.y;
        const sy1 = box.y1 * view.scale + view.y;
        // Inside the view, by at least most of the margin...
        expect(sx0).toBeGreaterThanOrEqual(FIT_MARGIN_PX / 2);
        expect(sy0).toBeGreaterThanOrEqual(FIT_MARGIN_PX / 2);
        expect(sx1).toBeLessThanOrEqual(vw - FIT_MARGIN_PX / 2);
        expect(sy1).toBeLessThanOrEqual(vh - FIT_MARGIN_PX / 2);
        // ...and filling it along the tighter axis, up to the margins,
        // unless the 3x limit stops it first (the compact demo in a big
        // window).
        const m2 = 2 * FIT_MARGIN_PX;
        const fill = Math.max((sx1 - sx0) / (vw - m2), (sy1 - sy0) / (vh - m2));
        if (view.scale < MAX_SCALE)
          expect(fill, `${vw}x${vh}`).toBeGreaterThan(0.97);
        else expect(fill, `${vw}x${vh}`).toBeLessThanOrEqual(1);
      }
    // A one-stretch story is not blown up past 3x.
    const tiny = fitCut(layOutStrip([image("a")], []), 3840, 1980);
    expect(fitView(tiny, 3840, 1980).scale).toBe(MAX_SCALE);
  });

  it("keeps the marker's ring and label inside the view", () => {
    // The marker is drawn in screen space at a fixed size: its ring and its
    // "you are here" label reach HERE_REACH pixels from its point.
    const inside = (
      view: { x: number; y: number; scale: number },
      here: { x: number; y: number },
      vw: number,
      vh: number,
      what: string,
    ) => {
      const sx = here.x * view.scale + view.x;
      const sy = here.y * view.scale + view.y;
      expect(sx - HERE_REACH.side, what).toBeGreaterThanOrEqual(0);
      expect(sx + HERE_REACH.side, what).toBeLessThanOrEqual(vw);
      expect(sy - HERE_REACH.up, what).toBeGreaterThanOrEqual(0);
      expect(sy + HERE_REACH.down, what).toBeLessThanOrEqual(vh);
    };
    const { items, branches } = synthetic(4, 3, 20);
    const sizes = [
      [800, 600],
      [1920, 1080],
      [1280, 630],
      [600, 900],
    ];
    for (const [name, strip] of [
      ["demo", layOutStrip(DEMO_ITEMS, DEMO_BRANCHES)],
      ["synthetic", layOutStrip(items, branches)],
    ] as const) {
      for (const [vw, vh] of sizes) {
        const model = fitCut(strip, vw, vh);
        const last = model.itemCount - 1;
        const all = Array.from({ length: model.itemCount }, (_, i) => i);
        for (const [where, reader] of [
          ["start", { visited: [0], playedRoutes: [], cursor: 0 }],
          ["end", { visited: all, playedRoutes: [], cursor: last }],
        ] as const) {
          const marks = markMap(model, reader);
          const at = `${name} ${where} ${vw}x${vh}`;
          const fit = fitView(model, vw, vh, marks.here);
          inside(fit, marks.here, vw, vh, `fit ${at}`);
          // The tree is still whole, and Fit still fills the view.
          const seen = visibleWorld(fit, vw, vh);
          expect(seen.x0).toBeLessThanOrEqual(model.bounds.x0);
          expect(seen.x1).toBeGreaterThanOrEqual(model.bounds.x1);
          expect(seen.y0).toBeLessThanOrEqual(model.bounds.y0);
          expect(seen.y1).toBeGreaterThanOrEqual(model.bounds.y1);
          const b = model.bounds;
          const fill = Math.max(
            ((b.x1 - b.x0) * fit.scale) / vw,
            ((b.y1 - b.y0) * fit.scale) / vh,
          );
          // (Unless the 3x limit stops it: the compact demo.)
          if (fit.scale < MAX_SCALE)
            expect(fill, `fill ${at}`).toBeGreaterThan(0.75);
        }
      }
    }
  });

  it("chooses the band width and the scale together: no other width shows the whole map larger", () => {
    const big = synthetic(30, 6, 26);
    const cases: [string, MapStrip][] = [
      ["570 decisions", layOutStrip(big.items, big.branches)],
      [
        "570 decisions, 180 bookmarks",
        layOutStrip(big.items, big.branches, spreadOver(big.items, 180)),
      ],
      ["the demo", layOutStrip(DEMO_ITEMS, DEMO_BRANCHES)],
      [
        "the demo, 3 bookmarks",
        layOutStrip(DEMO_ITEMS, DEMO_BRANCHES, [3, 3, 3]),
      ],
      [
        "the demo, 10 bookmarks",
        layOutStrip(DEMO_ITEMS, DEMO_BRANCHES, [0, 0, 0, 0, 0, 1, 1, 1, 1, 1]),
      ],
    ];
    for (const [name, strip] of cases) {
      // Every other band width from 200 px to the whole strip on one band
      // (24 of them, evenly spread in ratio), cut once for all three views:
      // the cut does not depend on the view, and cutting the 570 decisions
      // 25 times per view timed out under load (docs/plan.md Phase 65
      // item 7f).
      const widest = strip.length + 2 * MAP_GEOMETRY.pad;
      const others = Array.from({ length: 25 }, (_, i) => {
        const width = 200 * (widest / 200) ** (i / 24);
        return { width, model: cutBands(strip, width) };
      });
      for (const [vw, vh] of [
        [1920, 1000],
        [1280, 650],
        [600, 900],
      ]) {
        const at = `${name} in ${vw}x${vh}`;
        const chosen = fitCut(strip, vw, vh);
        const scale = fitView(chosen, vw, vh).scale;
        expect(scale, at).toBeLessThanOrEqual(MAX_SCALE);
        // Each of them shows it no larger, within 2%: the chooser scores
        // the laid-out size, Fit fills the drawn box.
        for (const { width, model } of others) {
          const other = fitView(model, vw, vh).scale;
          expect(scale, `${at} against ${width.toFixed(0)} px`).toBeGreaterThan(
            other * 0.98,
          );
        }
      }
    }
  });

  it("enlarges a small map up to 3x, on one band while that reaches 3x, and cuts it narrower than 1,280 px where that shows it larger", () => {
    // The demo reaches 3x on one band in a big window: no cut (a tie goes
    // to fewer bands).
    const demo = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    const big = fitCut(demo, 1920, 1000);
    expect(big.bands).toHaveLength(1);
    expect(fitView(big, 1920, 1000).scale).toBe(MAX_SCALE);
    // Three cards on one screen in 1280x650: cut narrower than Phase 41's
    // interim chooser allowed (bands of 1,280 px at the least), it shows
    // larger than on one band or at that width.
    const carded = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES, [3, 3, 3]);
    const fit = fitCut(carded, 1280, 650);
    const scale = fitView(fit, 1280, 650).scale;
    expect(fit.bands.length).toBeGreaterThan(1);
    expect(fit.width).toBeLessThan(1280);
    for (const width of [carded.length + 80, 1280])
      expect(scale).toBeGreaterThan(
        1.1 * fitView(cutBands(carded, width), 1280, 650).scale,
      );
  });
});

describe("Full size (docs/plan.md Phase 41, 'Two views')", () => {
  const big = synthetic(30, 6, 26);
  const strip = layOutStrip(
    big.items,
    big.branches,
    spreadOver(big.items, 180),
  );

  it("is scale exactly 1, the bands cut at the view's width so nothing runs off its sides", () => {
    for (const vw of [1280, 1440, 1920]) {
      const model = fullCut(strip, vw);
      const view = fullSizeView(model, vw, 700, 0);
      expect(view.scale).toBe(1);
      expect(model.bands.length).toBeGreaterThan(10);
      // Everything drawn (ticks included) across the view, cards too.
      expect(view.x + model.bounds.x0).toBeGreaterThanOrEqual(0);
      expect(view.x + model.bounds.x1).toBeLessThanOrEqual(vw);
      const cards = model.runs.flatMap((run) =>
        run.bookmarks.map((itemIndex, j) => ({ itemIndex, timestampMs: j })),
      );
      const slots = cardSlots(model, cards);
      expect(slots.every((slot) => slot !== null)).toBe(true);
      for (const slot of slots) {
        expect(view.x + (slot?.x ?? -1)).toBeGreaterThanOrEqual(0);
        expect(view.x + (slot?.x ?? vw) + CARD.w).toBeLessThanOrEqual(vw);
      }
    }
    // The demo and the tree without bookmarks cut to any width from 600 px.
    for (const plain of [
      layOutStrip(DEMO_ITEMS, DEMO_BRANCHES),
      layOutStrip(big.items, big.branches),
    ])
      for (const vw of [600, 800, 1000]) {
        const model = fullCut(plain, vw);
        expect(model.width).toBeLessThanOrEqual(fullSizeWidth(vw));
        expect(fullSizeView(model, vw, 700, 0).scale).toBe(1);
      }
  });

  it("keeps the marker's ring and label inside the view at a band's start and end", () => {
    for (const plain of [
      layOutStrip(DEMO_ITEMS, DEMO_BRANCHES),
      layOutStrip(big.items, big.branches),
    ])
      for (const vw of [800, 1280]) {
        const model = fullCut(plain, vw);
        const last = model.itemCount - 1;
        for (const reader of [
          { visited: [0], playedRoutes: [], cursor: 0 },
          {
            visited: Array.from({ length: last + 1 }, (_, i) => i),
            playedRoutes: [],
            cursor: last,
          },
        ]) {
          const here = markMap(model, reader).here;
          const view = fullSizeView(model, vw, 600, here.y);
          const sx = here.x * view.scale + view.x;
          const sy = here.y * view.scale + view.y;
          expect(sx - HERE_REACH.side).toBeGreaterThanOrEqual(0);
          expect(sx + HERE_REACH.side).toBeLessThanOrEqual(vw);
          expect(sy - HERE_REACH.up).toBeGreaterThanOrEqual(0);
          expect(sy + HERE_REACH.down).toBeLessThanOrEqual(600);
        }
      }
  });

  it("shrinks just enough to bring the widest band inside the view where a stretch has no place to cut within its width", () => {
    // Cards stacked on several rows over one span leave no cut within
    // 800 px: the band runs on to the first place it may be cut.
    const model = fullCut(strip, 800);
    expect(model.width).toBeGreaterThan(fullSizeWidth(800));
    const view = fullSizeView(model, 800, 700, 0);
    expect(view.scale).toBeCloseTo(fullSizeWidth(800) / model.width, 12);
    expect(view.scale).toBeLessThan(1);
    expect(view.x).toBe(FULL_SIZE_INSET);
    expect(view.x + model.bounds.x1 * view.scale).toBeLessThanOrEqual(800);
    // It scrolls at that scale, top to bottom.
    const bottom = scrollView(model, 700, view, Number.NEGATIVE_INFINITY);
    expect(bottom.y).toBeCloseTo(700 - model.height * view.scale, 9);
    // A place there comes back.
    const mid = fullSizeView(model, 800, 700, model.bands[5].line);
    expect(
      fullSizeView(
        model,
        800,
        700,
        placeY(model, placeOf(model, mid, 800, 700)),
      ).y,
    ).toBeCloseTo(mid.y, 9);
  });

  it("scrolls up and down only, never past the map's top or bottom; a map no taller than the view sits still in its middle", () => {
    const model = fullCut(strip, 1440);
    const vh = 800;
    const top = fullSizeView(model, 1440, vh, 0);
    expect(top.y).toBe(0);
    const bottom = scrollView(model, vh, top, Number.NEGATIVE_INFINITY);
    expect(bottom).toEqual({ x: top.x, y: vh - model.height, scale: 1 });
    expect(scrollView(model, vh, top, -1234.5)).toEqual({
      ...top,
      y: -1234.5,
    });
    expect(scrollView(model, vh, bottom, 50).y).toBe(0);
    // The demo is shorter than the view: centred, and it does not move.
    const demo = fullCut(layOutStrip(DEMO_ITEMS, DEMO_BRANCHES), 1280);
    const still = fullSizeView(demo, 1280, 650, 0);
    expect(still.y).toBe(Math.round((650 - demo.height) / 2));
    expect(still.x).toBe(Math.round((1280 - demo.width) / 2));
    expect(scrollView(demo, 650, still, -500)).toEqual(still);
  });

  it("puts a world height in the middle of the view, as near as the map's top and bottom allow", () => {
    const model = fullCut(strip, 1440);
    const cy = Math.round(model.height / 2);
    expect(cy + fullSizeView(model, 1440, 800, cy).y).toBe(400);
    expect(fullSizeView(model, 1440, 800, 10).y).toBe(0);
    expect(fullSizeView(model, 1440, 800, model.height - 10).y).toBe(
      800 - model.height,
    );
  });

  it("keeps what was in the middle of the view there when the bands are cut at another width (a resize)", () => {
    const at1440 = fullCut(strip, 1440);
    // On the model it was taken on, a place comes back exactly, a band
    // shorter than half the view (its middle past its end) too.
    const short = at1440.bands.findIndex((b) => b.x1 - b.x0 < 700);
    expect(short).toBeGreaterThanOrEqual(0);
    for (const band of at1440.bands) {
      const view = fullSizeView(at1440, 1440, 800, band.line + 10);
      const again = placeY(at1440, placeOf(at1440, view, 1440, 800));
      expect(fullSizeView(at1440, 1440, 800, again).y).toBeCloseTo(view.y, 9);
    }
    // Two full bands' main lines in the middle of the view, cut again.
    const full = at1440.bands.filter((b) => b.x1 - b.x0 > 1200);
    expect(full.length).toBeGreaterThan(8);
    const picks = [
      full[Math.floor(full.length / 4)],
      full[Math.floor(full.length * 0.7)],
    ];
    for (const band of picks) {
      const view = fullSizeView(at1440, 1440, 800, band.line + 10);
      const place = placeOf(at1440, view, 1440, 800);
      // The stretch nearest the view's middle, and how far along it.
      const cx = 720 - view.x;
      const cy = 400 - view.y;
      let near = { run: 0, along: 0, d: Number.POSITIVE_INFINITY };
      at1440.runs.forEach((run, i) => {
        for (const p of run.pieces) {
          const x = Math.min(p.x1, Math.max(p.x0, cx));
          const d = Math.hypot(x - cx, p.y - cy);
          if (d < near.d) near = { run: i, along: p.at + x - p.x0, d };
        }
      });
      // (A decision's box and pills may sit right under the middle.)
      expect(near.d).toBeLessThan(3 * MAP_GEOMETRY.rowH);
      for (const vw of [1000, 1920]) {
        const other = fullCut(strip, vw);
        const moved = fullSizeView(other, vw, 800, placeY(other, place));
        // The place's own point is at the middle height of the view...
        const holder = [...other.bands]
          .reverse()
          .find((b) => b.start <= place.at);
        expect(holder).toBeDefined();
        // (At 1000 px a stretch has no cut within the width: Full size is
        // a little under 1x there.)
        const k = moved.scale;
        expect(((holder?.line ?? 0) + place.dy) * k + moved.y).toBeCloseTo(
          400,
          6,
        );
        // ...and the stretch that was in the middle is near it, in view.
        const p = pointAlong(other.runs[near.run], near.along);
        expect(
          Math.abs(p.y * k + moved.y - 400),
          `${band.line} at ${vw}`,
        ).toBeLessThan(200);
        expect(p.x * k + moved.x).toBeGreaterThanOrEqual(0);
        expect(p.x * k + moved.x).toBeLessThanOrEqual(vw);
      }
    }
  });
});

describe("Full size's scroll bar (render/branchmap.ts)", () => {
  it("sizes its thumb by the share of the map in view, never under 28 px, and places it by the scroll", () => {
    expect(scrollThumb(600, 2400, 612, 0)).toEqual({ length: 153, offset: 0 });
    expect(scrollThumb(600, 2400, 612, 612 - 2400)).toEqual({
      length: 153,
      offset: 447,
    });
    expect(scrollThumb(600, 2400, 612, (612 - 2400) / 2).offset).toBe(223.5);
    expect(scrollThumb(600, 90000, 612, 0).length).toBe(28);
    // Nothing to scroll: the thumb fills the track.
    expect(scrollThumb(600, 300, 612, 0)).toEqual({ length: 600, offset: 0 });
  });
});

describe("the remembered view (docs/plan.md Phase 41)", () => {
  const { items, branches } = synthetic(10, 3, 20);
  const bookmarks = [5, 60, 61, 300];
  const strip = layOutStrip(items, branches, bookmarks);
  // Made on first use, inside the tests.
  let made: { layout: string; model: MapModel } | null = null;
  const laid = () => {
    made ??= { layout: stripSignature(strip), model: fullCut(strip, 1280) };
    return made;
  };
  const all = (n: number) => Array.from({ length: n + 1 }, (_, i) => i);
  const hereAt = (on: MapModel, cursor: number) =>
    markMap(on, { visited: all(cursor), playedRoutes: [], cursor }).here;
  // A JSON round trip: how the shell's state record keeps it.
  const stored = (record: SavedMapView) =>
    JSON.parse(JSON.stringify(record)) as SavedMapView;
  const scrolledTo = (cy: number): MapView =>
    fullSizeView(laid().model, 1280, 650, cy);

  it("opens at Full size, centred on 'you are here', with nothing remembered: a first open, or after a reset", () => {
    const { layout, model } = laid();
    for (const saved of [null, undefined]) {
      const record = openingRecord(saved, layout);
      expect(record).toEqual({ view: "full", layout, place: null });
      const here = hereAt(model, 150);
      const view = viewFor(model, record, here, 1280, 650);
      expect(view).toEqual(fullSizeView(model, 1280, 650, here.y));
      expect(view.scale).toBe(1);
    }
  });

  it("C, then a scroll, then C again: centred, the place scrolled to, centred again; a centred open follows the reader", () => {
    const { layout, model } = laid();
    let record = remember(openingRecord(undefined, layout), {
      kind: "centre",
    });
    expect(record).toEqual({ view: "full", layout, place: null });
    // A scroll: the place where the reader left it, which a reopen shows
    // wherever the reader has got to since.
    const scrolled = scrolledTo(model.bands[3].line + 30);
    record = remember(record, {
      kind: "place",
      place: placeOf(model, scrolled, 1280, 650),
    });
    const reopened = openingRecord(stored(record), layout);
    const later = viewFor(model, reopened, hereAt(model, 400), 1280, 650);
    expect(later.y).toBeCloseTo(scrolled.y, 9);
    expect(later.scale).toBe(1);
    // C again: centred, so the next open centres on the reader, wherever
    // they are by then.
    record = remember(reopened, { kind: "centre" });
    expect(record.place).toBe(null);
    for (const cursor of [30, 500]) {
      const here = hereAt(model, cursor);
      expect(
        viewFor(model, openingRecord(stored(record), layout), here, 1280, 650),
      ).toEqual(fullSizeView(model, 1280, 650, here.y));
    }
  });

  it("reopens in the last view: Fit as a Fit for the window now; switching views keeps Full size's place", () => {
    const { layout, model } = laid();
    const scrolled = scrolledTo(model.bands[2].line);
    const place = placeOf(model, scrolled, 1280, 650);
    let record = remember(openingRecord(undefined, layout), {
      kind: "place",
      place,
    });
    record = remember(record, { kind: "view", view: "fit" });
    expect(record).toEqual({ view: "fit", layout, place });
    const opened = openingRecord(stored(record), layout);
    const fit = fitCut(strip, 1920, 1000);
    const here = hereAt(fit, 150);
    expect(viewFor(fit, opened, here, 1920, 1000)).toEqual(
      fitView(fit, 1920, 1000, here),
    );
    // Back to Full size (F): where the reader left it.
    const back = remember(opened, { kind: "view", view: "full" });
    expect(back.view).toBe("full");
    expect(viewFor(model, back, here, 1280, 650).y).toBeCloseTo(scrolled.y, 9);
  });

  it("centres a Full size open on 'you are here' once the layout has changed (a bookmark added or deleted), not for another band width", () => {
    const { layout, model } = laid();
    const place = placeOf(model, scrolledTo(model.bands[4].line), 1280, 650);
    const record = remember(openingRecord(undefined, layout), {
      kind: "place",
      place,
    });
    // Laid out again for the same bookmarks, the same layout: any band
    // width keeps the place.
    const again = layOutStrip(items, branches, [...bookmarks].reverse());
    expect(stripSignature(again)).toBe(layout);
    expect(openingRecord(stored(record), layout).place).toEqual(place);
    // A bookmark more, or one fewer: another layout, centred.
    for (const marked of [
      [...bookmarks, 420],
      [5, 60, 300],
    ]) {
      const other = layOutStrip(items, branches, marked);
      const otherLayout = stripSignature(other);
      expect(otherLayout).not.toBe(layout);
      const opened = openingRecord(stored(record), otherLayout);
      expect(opened).toEqual({
        view: "full",
        layout: otherLayout,
        place: null,
      });
      const cut = fullCut(other, 1280);
      const here = hereAt(cut, 250);
      expect(viewFor(cut, opened, here, 1280, 650)).toEqual(
        fullSizeView(cut, 1280, 650, here.y),
      );
    }
    // A Fit stays a Fit.
    expect(openingRecord({ ...record, view: "fit" }, "other").view).toBe("fit");
    // Another game version is another layout too.
    const changed = synthetic(11, 3, 20);
    expect(
      stripSignature(layOutStrip(changed.items, changed.branches, bookmarks)),
    ).not.toBe(layout);
  });
});

describe("culling and hit testing", () => {
  it("draws only the nodes near the view when asked to cull", () => {
    const { items, branches } = synthetic(30, 6, 26);
    const model = buildMapModel(items, branches);
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const all = detailMarkup(model, marks).match(/<g /g)?.length ?? 0;
    expect(all).toBe(model.decisions.length + model.routes.length);
    // At 100% the compact tree's nodes are small: a view at 2x shows a
    // small part of this large tree.
    const near = visibleWorld(
      { scale: 2, x: 960 - 800 * 2, y: 540 - 400 * 2 },
      1920,
      1080,
    );
    const culled = detailMarkup(model, marks, near).match(/<g /g)?.length ?? 0;
    expect(culled).toBeGreaterThan(0);
    expect(culled).toBeLessThan(all / 20);
  });

  it("keeps node groups further out for a small tree than for a large one", () => {
    const small = demoModel();
    const large = buildMapModel(
      synthetic(30, 6, 26).items,
      synthetic(30, 6, 26).branches,
    );
    expect(nodeGroupMinScale(small)).toBe(SMALL_NODE_GROUP_MIN_SCALE);
    expect(nodeGroupMinScale(large)).toBe(NODE_GROUP_MIN_SCALE);
    expect(SMALL_NODE_GROUP_MIN_SCALE).toBeLessThan(NODE_GROUP_MIN_SCALE);
  });

  it("merges a large tree's nodes into a few paths, one per look, with no per-node element", () => {
    const { items, branches } = synthetic(30, 6, 26);
    const model = buildMapModel(items, branches);
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const markup = boxesMarkup(model, marks);
    expect(markup).not.toMatch(/<g |<rect |<text /);
    expect(markup.match(/<path /g)?.length ?? 0).toBeLessThanOrEqual(8);
    // Every node is in it, as one capsule (one closed subpath) each.
    expect(markup.match(/Z/g)?.length).toBe(
      model.decisions.length + model.routes.length,
    );
  });

  it("finds the node under a world point, or none", () => {
    const model = demoModel();
    const outer = model.decisionAt[OUTER];
    const key = routeKey(model, OUTER, 1);
    const route = model.routes[key];
    if (outer === undefined) throw new Error("unset");
    expect(hitTest(model, outer.x + 5, outer.y)).toEqual({
      kind: "decision",
      decision: OUTER,
    });
    expect(
      hitTest(model, route.x + MAP_GEOMETRY.routeW / 2, route.y + 5),
    ).toEqual({
      kind: "route",
      key,
    });
    expect(hitTest(model, 0, 0)).toBe(null);
  });
});

describe("labels and markup", () => {
  it("draws reached nodes as buttons, unreached ones inert, text escaped, full text in the label", () => {
    const items = DEMO_ITEMS;
    const branches = DEMO_BRANCHES.map((b) =>
      b.id === "outer"
        ? { ...b, prompt: `Pick <one> & "go" — ${"very ".repeat(10)}long` }
        : b,
    );
    const model = buildMapModel(items, branches);
    const m = createMachine({
      items,
      branches,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });
    m.advance();
    m.advance();
    const marks = markMap(model, readerOf(m));
    const markup = detailMarkup(model, marks);
    expect(markup).toContain('class="map-node map-dec map-reached" data-d="1"');
    expect(markup).toContain('class="map-node map-dec map-inert" data-d="0"');
    expect(markup).toContain("Pick &lt;one&gt; &amp; &quot;go&quot;");
    expect(markup).not.toContain("<one>");
    expect(markup).toContain('data-state="unseen"');
    const { title } = describeTarget(model, marks, {
      kind: "decision",
      decision: OUTER,
    });
    expect(title).toContain("very very");
    expect(title.endsWith("long")).toBe(true);
  });

  it("draws a question and route labels as plain shown text, their tags read (Phase 57)", () => {
    const branches = DEMO_BRANCHES.map((b) =>
      b.id === "outer"
        ? {
            ...b,
            prompt: "Pick {i}one{/i}{w}",
            routes: b.routes.map((r) => ({ ...r, label: `{b}${r.label}{/b}` })),
          }
        : b,
    );
    const model = buildMapModel(DEMO_ITEMS, branches);
    const marks = markMap(model, {
      ...readerOf(demoMachine()),
      spoilers: true,
    });
    expect(
      describeTarget(model, marks, { kind: "decision", decision: OUTER }).title,
    ).toBe("Pick one");
    const outerKey = model.routes.findIndex((r) => r.decision === OUTER);
    const routeTitle = describeTarget(model, marks, {
      kind: "route",
      key: outerKey,
    }).title;
    expect(routeTitle).toContain(DEMO_BRANCHES[OUTER].routes[0].label);
    expect(routeTitle).not.toMatch(/[{}]/);
    const markup = [
      detailMarkup(model, marks),
      labelsMarkup(model, marks),
    ].join("");
    expect(markup).toContain("Pick one");
    expect(markup).not.toMatch(/[{}]/);
  });
});

describe("node status text (Phase 40: no click hints)", () => {
  it("says what a node is, not what a click does; the aria label carries the same text", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance(); // decide
    m.advance(); // the outer choice opens
    const marks = markMap(model, readerOf(m));
    const status = (target: Parameters<typeof describeTarget>[2]) =>
      describeTarget(model, marks, target).status;
    expect(status({ kind: "decision", decision: OUTER })).toBe(
      "0 of 2 routes played",
    );
    expect(status({ kind: "decision", decision: NESTED })).toBe(
      "not reached yet",
    );
    expect(status({ kind: "route", key: routeKey(model, OUTER, 1) })).toBe(
      "not seen · an ending",
    );
    expect(status({ kind: "route", key: routeKey(model, NESTED, 1) })).toBe(
      "not seen · returns to the choice · decision not reached yet",
    );
    const markup = detailMarkup(model, marks);
    expect(markup).toContain(
      'aria-label="Demo decision: which route?: 0 of 2 routes played"',
    );
    expect(markup).not.toContain("click");
  });
});

describe("Spoilers: text of decisions not reached stays hidden", () => {
  // Every real string the demo's map could show: questions and labels.
  const REAL = DEMO_BRANCHES.flatMap((b) => [
    b.prompt ?? "",
    ...b.routes.map((r) => r.label),
  ]);
  const OUTER_LABELS = DEMO_BRANCHES[1].routes.map((r) => r.label);
  const NESTED_TEXT = [
    DEMO_BRANCHES[0].prompt ?? "",
    ...DEMO_BRANCHES[0].routes.map((r) => r.label),
  ];
  // All the text the map can put on the page for a reader state: both
  // markup layers, every tooltip / aria label.
  function pageText(model: MapModel, reader: MapReader): string {
    const marks = markMap(model, reader);
    const tips = [
      ...model.decisions.map((d) =>
        describeTarget(model, marks, { kind: "decision", decision: d.index }),
      ),
      ...model.routes.map((_, key) =>
        describeTarget(model, marks, { kind: "route", key }),
      ),
    ].map(({ title, status }) => `${title}\n${status}`);
    return [
      detailMarkup(model, marks),
      labelsMarkup(model, marks),
      boxesMarkup(model, marks),
      figuresMarkup(model, marks),
      ...tips,
    ].join("\n");
  }
  // A string, or any 12-character piece of it (truncation keeps a prefix).
  const leaks = (text: string, real: string) =>
    text.includes(real) || text.includes(real.slice(0, 12));

  it("is off by default: a first load hides every question and label", () => {
    const model = demoModel();
    const reader = readerOf(demoMachine());
    expect(reader.spoilers).toBeUndefined();
    const marks = markMap(model, reader);
    expect(marks.hidden).toEqual([true, true]);
    const text = pageText(model, reader);
    for (const real of REAL) expect(leaks(text, real)).toBe(false);
    expect(text).toContain("Decision not reached");
    expect(text).toContain("Unseen route");
    // Counts, marks and status lines are unchanged.
    expect(text).toContain("not reached yet");
    expect(text).toContain('class="map-count"');
  });

  it("shows a reached decision's question and all its routes, unplayed ones too; nested ones stay hidden", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance(); // decide
    m.advance(); // the outer choice opens
    const reader = readerOf(m);
    const marks = markMap(model, reader);
    expect(marks.hidden).toEqual([true, false]);
    expect(marks.routes.every((r) => r === "unseen")).toBe(true);
    const text = pageText(model, reader);
    expect(text).toContain(DEMO_BRANCHES[1].prompt);
    for (const label of OUTER_LABELS) expect(text).toContain(label);
    for (const real of NESTED_TEXT) expect(leaks(text, real)).toBe(false);
    // A hidden route keeps its choice number (its pill shows it).
    const nestedRoute = routeKey(model, NESTED, 1);
    expect(
      describeTarget(model, marks, { kind: "route", key: nestedRoute }).title,
    ).toBe(`2. Unseen route`);
    expect(
      describeTarget(model, marks, { kind: "decision", decision: NESTED })
        .title,
    ).toBe("Decision not reached");
  });

  it("on: everything shows, as before", () => {
    const model = demoModel();
    const reader = { ...readerOf(demoMachine()), spoilers: true };
    expect(markMap(model, reader).hidden).toEqual([false, false]);
    const text = pageText(model, reader);
    for (const real of REAL) expect(text).toContain(real);
    expect(text).not.toContain("Decision not reached");
    expect(text).not.toContain("Unseen route");
  });

  it("changes no layout, marks or clicks: only the text", () => {
    const model = demoModel();
    const reader = readerOf(demoMachine());
    const off = markMap(model, reader);
    const on = markMap(model, { ...reader, spoilers: true });
    expect({ ...off, hidden: [] }).toEqual({ ...on, hidden: [] });
    const shape = (markup: string) =>
      markup.replace(/>[^<]*</g, "><").replace(/aria-label="[^"]*"/g, "");
    expect(shape(detailMarkup(model, off))).toBe(
      shape(detailMarkup(model, on)),
    );
    expect(labelsMarkup(model, off)).toBe(labelsMarkup(model, on));
    expect(boxesMarkup(model, off)).toBe(boxesMarkup(model, on));
    expect(figuresMarkup(model, off)).toBe(figuresMarkup(model, on));
  });
});

// ---------------------------------------------------------------------------
// A synthetic game: `top` decisions along the main line, each with three
// routes (continuing, returning, ending); the continuing route nests a
// decision down to `depth`, the returning one down to half of it; every
// stretch is `run` screens.
// ---------------------------------------------------------------------------
describe("bookmark cards on the line (docs/plan.md Phase 35)", () => {
  const g = MAP_GEOMETRY;
  const compact = (run: { x0: number; x1: number }) => run.x1 - run.x0;
  const carded = (k: number) => k * CARD.pitch - CARD.gap + 2 * CARD.inset;
  // A bookmark as the map gets it: its item and when it was taken.
  const bm = (itemIndex: number, timestampMs = itemIndex) => ({
    itemIndex,
    timestampMs,
  });
  const box = (s: CardSlot) => ({
    x0: s.x,
    y0: s.y,
    x1: s.x + CARD.w,
    y1: s.y + CARD.h,
  });
  const overlaps = (
    a: { x0: number; y0: number; x1: number; y1: number },
    b: { x0: number; y0: number; x1: number; y1: number },
  ) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  // A large synthetic game with bookmarks on every kind of line: the main
  // line, routes, nested routes several levels down, two on one screen.
  function crowded() {
    const { items, branches } = synthetic(8, 4, 12);
    const marks: { itemIndex: number; timestampMs: number }[] = [];
    for (let i = 3; i < items.length; i += 7) marks.push(bm(i, i * 10));
    marks.push(bm(3, 5)); // a second bookmark on item 3, taken earlier
    const strip = layOutStrip(
      items,
      branches,
      marks.map((m) => m.itemIndex),
    );
    const model = fullCut(strip, 1920);
    return {
      items,
      branches,
      strip,
      model,
      marks,
      slots: cardSlots(model, marks),
    };
  }

  it("keeps stretches without bookmarks compact and grows one with k bookmarks to k cards side by side", () => {
    const plain = demoModel();
    for (const run of plain.runs) {
      expect(run.bookmarks).toEqual([]);
      expect(compact(run)).toBe(g.runW);
    }
    // Two bookmarks on the lead stretch (items 0..1), one on route 2's
    // (items 7..8).
    const model = buildMapModel(
      DEMO_ITEMS,
      DEMO_BRANCHES,
      undefined,
      [1, 0, 8],
    );
    const byStart = new Map(model.runs.map((r) => [r.start, r]));
    expect(byStart.get(0)?.bookmarks).toEqual([0, 1]);
    expect(compact(byStart.get(0) ?? plain.runs[0])).toBe(carded(2));
    expect(byStart.get(7)?.bookmarks).toEqual([8]);
    expect(compact(byStart.get(7) ?? plain.runs[0])).toBe(carded(1));
    for (const run of model.runs)
      if (run.start !== 0 && run.start !== 7) {
        expect(run.bookmarks).toEqual([]);
        expect(compact(run)).toBe(g.runW);
      }
    // A card is the old t screen's thumbnail at 100%: 280 px wide, 16:9.
    expect(CARD.w).toBe(280);
    expect(CARD.thumbH).toBe(Math.round((280 * 9) / 16));
  });

  it("ignores item indices outside the manifest", () => {
    const model = buildMapModel(
      DEMO_ITEMS,
      DEMO_BRANCHES,
      undefined,
      [-1, 99, 2.5],
    );
    expect(model).toEqual(demoModel());
    expect(cardSlots(model, [bm(-1), bm(99), bm(2.5)])).toEqual([
      null,
      null,
      null,
    ]);
  });

  it("puts every card centred on its own stretch's line at its screen's exact place: where the marker stands on that screen", () => {
    const { model, marks, slots } = crowded();
    marks.forEach((mark, i) => {
      const slot = slots[i];
      if (slot === null) throw new Error(`no card for item ${mark.itemIndex}`);
      const run = runAt(model.runs, mark.itemIndex);
      if (run === undefined) throw new Error("no stretch");
      expect(mark.itemIndex).toBeGreaterThanOrEqual(run.start);
      expect(mark.itemIndex).toBeLessThanOrEqual(run.end);
      // On one of its stretch's pieces (a band cut may split the stretch).
      const piece = run.pieces.find(
        (p) => p.y === slot.cy && slot.x >= p.x0 && slot.x + CARD.w <= p.x1,
      );
      expect(piece).toBeDefined();
      expect(slot.y + CARD.h / 2).toBe(slot.cy);
      expect(slot.x + CARD.w / 2).toBe(slot.cx);
    });
    // One bookmark per screen: the point along the line for that screen,
    // where "you are here" sits while it is up, is its card's centre.
    const single = buildMapModel(DEMO_ITEMS, DEMO_BRANCHES, undefined, [4, 8]);
    const [nested, ending] = cardSlots(single, [bm(4), bm(8)]);
    const here = (cursor: number) =>
      markMap(single, { visited: [], playedRoutes: [], cursor }).here;
    expect(here(4)).toMatchObject({ x: nested?.cx, y: nested?.cy });
    const route2 = runAt(single.runs, 8);
    if (route2 === undefined) throw new Error("no stretch");
    expect(itemPoint(route2, 8).x).toBe(ending?.cx);
  });

  it("orders the cards along each line in story order, two on one screen oldest first", () => {
    const { model, marks, slots } = crowded();
    // How far along its stretch a point is (its pieces in story order).
    const alongOn = (run: MapRun, x: number, y: number) => {
      const piece = run.pieces.find((p) => p.y === y && x >= p.x0 && x <= p.x1);
      return piece === undefined ? Number.NaN : piece.at + x - piece.x0;
    };
    const byRun = new Map<number, { item: number; t: number; at: number }[]>();
    marks.forEach((mark, i) => {
      const run = runAt(model.runs, mark.itemIndex);
      const slot = slots[i];
      if (run === undefined || slot === null) throw new Error("unplaced");
      const list = byRun.get(run.start) ?? [];
      const at = alongOn(run, slot.cx, slot.cy);
      list.push({ item: mark.itemIndex, t: mark.timestampMs, at });
      byRun.set(run.start, list);
    });
    let pairs = 0;
    for (const list of byRun.values()) {
      list.sort((a, b) => a.at - b.at);
      for (let i = 1; i < list.length; i += 1) {
        pairs += 1;
        const [a, b] = [list[i - 1], list[i]];
        expect(a.item < b.item || (a.item === b.item && a.t < b.t)).toBe(true);
      }
    }
    expect(pairs).toBeGreaterThan(0);
    // The two on item 3: the earlier one (t 5) left of the later (t 30).
    const on3 = marks
      .map((m, i) => ({ m, s: slots[i] }))
      .filter(({ m }) => m.itemIndex === 3);
    expect(on3).toHaveLength(2);
    const early = on3.find(({ m }) => m.timestampMs === 5)?.s;
    const late = on3.find(({ m }) => m.timestampMs === 30)?.s;
    expect(early?.cy).toBe(late?.cy);
    expect(early?.cx).toBeLessThan(late?.cx ?? -1);
    // A point on the line moves forward through the screens, across a
    // band cut too.
    for (const run of model.runs) {
      let last = -Infinity;
      for (let i = run.start; i <= run.end; i += 1) {
        const point = itemPoint(run, i);
        const at = alongOn(run, point.x, point.y);
        expect(at).toBeGreaterThanOrEqual(last);
        last = at;
      }
    }
  });

  // A crowded map, over a second alone: room for a busy machine.
  it("never overlaps at 100%: no card on another, on a box, or across another line", () => {
    const { model, slots } = crowded();
    const placed = slots.filter((s): s is CardSlot => s !== null);
    expect(placed.length).toBeGreaterThan(20);
    // Cards ride on routes several levels down, not only the main line.
    expect(new Set(placed.map((s) => s.cy)).size).toBeGreaterThan(3);
    for (let i = 0; i < placed.length; i += 1)
      for (let j = i + 1; j < placed.length; j += 1)
        expect(overlaps(box(placed[i]), box(placed[j]))).toBe(false);
    for (const s of placed) {
      const card = box(s);
      for (const d of model.decisions)
        expect(
          overlaps(card, {
            x0: d.x,
            y0: d.y - g.decH / 2,
            x1: d.x + g.decW,
            y1: d.y + g.decH / 2,
          }),
        ).toBe(false);
      for (const r of model.routes)
        expect(
          overlaps(card, {
            x0: r.x,
            y0: r.y - g.routeH / 2,
            x1: r.x + g.routeW,
            y1: r.y + g.routeH / 2,
          }),
        ).toBe(false);
      // Another row's line never runs through a card.
      for (const run of model.runs)
        if (run.y !== s.cy)
          expect(
            run.x0 < card.x1 &&
              card.x0 < run.x1 &&
              run.y > card.y0 &&
              run.y < card.y1,
          ).toBe(false);
      // Inside what Fit frames.
      expect(card.x0).toBeGreaterThanOrEqual(model.bounds.x0);
      expect(card.x1).toBeLessThanOrEqual(model.bounds.x1);
      expect(card.y0).toBeGreaterThanOrEqual(model.bounds.y0);
      expect(card.y1).toBeLessThanOrEqual(model.bounds.y1);
    }
  }, 30_000);

  it("gives a route nested in a route its own cards on its own line, moved down by their room, and leaves a line beside it where it was", () => {
    // Item 5 is the nested decision's second route (nest-ret), on the row
    // under the main line, beside route 2 (an ending, tucked in there).
    const plain = demoModel();
    const model = buildMapModel(DEMO_ITEMS, DEMO_BRANCHES, undefined, [5]);
    const [slot] = cardSlots(model, [bm(5)]);
    const nestB = model.routes[routeKey(model, NESTED, 1)];
    const route2 = model.routes[routeKey(model, OUTER, 1)];
    const main = model.decisionAt[OUTER];
    if (main === undefined || slot == null) throw new Error("unset");
    expect(runAt(model.runs, 5)?.y).toBe(nestB.y);
    expect(slot.cy).toBe(nestB.y);
    // Without cards the row is a row's height under the main line; with
    // one, the card's room above it too, and everything on it moves along.
    const plainB = plain.routes[routeKey(plain, NESTED, 1)];
    const plainMain = plain.decisionAt[OUTER];
    expect(plainB.y - (plainMain?.y ?? 0)).toBe(g.rowH);
    expect(nestB.y - main.y).toBe(g.rowH + CARD_ABOVE);
    // Route 2 is left of the card, under nothing but the main line: it
    // stays a row's height under it (docs/plan.md Phase 42).
    expect(route2.y - main.y).toBe(g.rowH);
    const plain2 = plain.routes[routeKey(plain, OUTER, 1)];
    expect(plain2.y - (plainMain?.y ?? 0)).toBe(g.rowH);
    // The card clears the main line's boxes above it.
    expect(slot.y).toBeGreaterThan(main.y + g.decH / 2);
  });

  it("puts a bookmark on a screen no stretch holds at the end of the stretch before it", () => {
    // A choice whose routes skip item 2 (a menu screen no route covers).
    const items = ["a", "decide", "menu", "r1", "r2", "after"].map(image);
    const branches: Branch[] = [
      {
        id: "pick",
        after: "decide",
        prompt: "Which?",
        routes: [
          { id: "one", label: "One", start: "r1", end: "r1" },
          { id: "two", label: "Two", start: "r2", end: "r2" },
        ],
      },
    ];
    const plain = buildMapModel(items, branches);
    expect(
      plain.runs.some((r) => r.start <= 2 && r.end >= 2),
      "item 2 is on no stretch",
    ).toBe(false);
    const model = buildMapModel(items, branches, undefined, [2]);
    const lead = model.runs.find((r) => r.start === 0);
    if (lead === undefined) throw new Error("no lead stretch");
    expect(lead.bookmarks).toEqual([lead.end]);
    expect(compact(lead)).toBe(carded(1));
    const [slot] = cardSlots(model, [bm(2)]);
    expect(slot?.cy).toBe(lead.y);
    expect(slot?.cx).toBe(itemPoint(lead, lead.end).x);
  });

  it("Fit shows every card scaled down with the tree; Full size is a card at the t screen's size", () => {
    const { strip, model: full } = crowded();
    const fit = fitCut(strip, 1920, 1080);
    const view = fitView(fit, 1920, 1080);
    expect(view.scale).toBeLessThan(1);
    const seen = visibleWorld(view, 1920, 1080);
    const { marks } = crowded();
    for (const s of cardSlots(fit, marks)) {
      if (s === null) continue;
      expect(s.x).toBeGreaterThanOrEqual(seen.x0);
      expect(s.x + CARD.w).toBeLessThanOrEqual(seen.x1);
      expect(s.y).toBeGreaterThanOrEqual(seen.y0);
      expect(s.y + CARD.h).toBeLessThanOrEqual(seen.y1);
    }
    // Full size: exactly 1, a card 280 px wide, every one across the
    // view (this tree's cards, a bookmark every 7 screens on rows of four
    // depths, leave no cut within 2,400 px: a 2,560 px view).
    const wide = fullCut(strip, 2560);
    const at = fullSizeView(wide, 2560, 1300, 0);
    expect(at.scale).toBe(1);
    expect(CARD.w * at.scale).toBe(280);
    for (const s of cardSlots(wide, marks)) {
      if (s === null) continue;
      expect(at.x + s.x).toBeGreaterThanOrEqual(0);
      expect(at.x + s.x + CARD.w).toBeLessThanOrEqual(2560);
    }
    // At 1920 the same cards make it run past the width: Full size
    // shrinks it to fit (`fullSizeScale`).
    expect(fullSizeView(full, 1920, 1080, 0).scale).toBeCloseTo(
      fullSizeWidth(1920) / full.width,
      12,
    );
  });

  it("remembers a place across opens with the same bookmarks; another set of bookmarked screens is another layout (centred)", () => {
    const { items, branches, strip, model, marks } = crowded();
    const layout = stripSignature(strip);
    const view = fullSizeView(model, 1440, 860, model.bands[1].line);
    const record = remember(openingRecord(undefined, layout), {
      kind: "place",
      place: placeOf(model, view, 1440, 860),
    });
    // Reopened with the same bookmarks: the same layout, the same place.
    const again = layOutStrip(
      items,
      branches,
      marks.map((m) => m.itemIndex),
    );
    expect(stripSignature(again)).toBe(layout);
    expect(openingRecord(record, stripSignature(again))).toEqual(record);
    // A bookmark more (or less) moves the stretches: centred again.
    const more = layOutStrip(items, branches, [
      ...marks.map((m) => m.itemIndex),
      5,
    ]);
    expect(stripSignature(more)).not.toBe(layout);
    expect(openingRecord(record, stripSignature(more)).place).toBe(null);
  });
});

// Phase 40 ("Map layout"): the nodes a size up, the cards their thumbnail
// alone. The type size and the card's box live in CSS, so those assertions
// read the shipped index.html, as fit.test.ts does; the card's DOM is the
// bookmarkmap walk's (no browser here).
const indexHtml = readFileSync(
  join(dirname(fileURLToPath(import.meta.url)), "..", "..", "index.html"),
  "utf8",
);
/** The declarations of the rule whose selector list matches `selector`. */
function cssRule(selector: RegExp): string {
  const found = new RegExp(
    `(?:^|[}\\s])${selector.source}\\s*\\{([^}]*)\\}`,
  ).exec(indexHtml);
  if (found === null) throw new Error(`no rule ${selector}`);
  return found[1];
}

describe("map layout (docs/plan.md Phase 40)", () => {
  const g = MAP_GEOMETRY;

  it("draws decisions 52 x 28 and route pills 32 x 24, their 13 px figures centred, on rows 42 apart", () => {
    const model = demoModel();
    const m = demoMachine();
    m.advance(); // decide
    m.advance(); // the outer choice opens
    const marks = markMap(model, readerOf(m));
    const markup = detailMarkup(model, marks);
    expect(markup).toContain(
      '<rect x="0" y="-14" width="52" height="28" rx="5"/><text class="map-dec-c" x="26" y="4.6">0/2</text>',
    );
    // A pill is its rect; its number, centred on it the same way, is in
    // the labels layer (out of the zoom's restyle).
    const pill = routeKey(model, OUTER, 1);
    const route = model.routes[pill];
    expect(markup).toMatch(
      new RegExp(
        `data-r="${pill}"[^>]*><rect x="0" y="-12" width="32" height="24" rx="12"/></g>`,
      ),
    );
    expect(labelsMarkup(model, marks)).toContain(
      `<text class="map-route-c map-route-unseen map-reached" data-pill="${pill}" aria-hidden="true" x="${route.x + 16}" y="${route.y + 4.6}">2</text>`,
    );
    expect(markup).not.toContain("map-route-c");
    expect(cssRule(/\.map-svg \.map-dec-c,\s*\.map-svg \.map-route-c/)).toMatch(
      /font-size: 13px;/,
    );
    // Merged far out (Phase 41), the nodes are the same size.
    const outerNode = model.decisionAt[OUTER];
    if (outerNode === undefined) throw new Error("no outer decision");
    const boxes = boxesMarkup(model, marks);
    expect(boxes).toContain(capsulePath(outerNode.x, outerNode.y - 14, 52, 28));
    expect(boxes).toContain(capsulePath(route.x, route.y - 12, 32, 24));
    // Rows 42 apart, routes 22 right of their decision's box.
    const outer = model.decisionAt[OUTER];
    if (outer === undefined) throw new Error("no outer decision");
    const r1 = model.routes[routeKey(model, OUTER, 0)];
    const r2 = model.routes[routeKey(model, OUTER, 1)];
    expect(r2.y - r1.y).toBe(42);
    expect(r1.x - (outer.x + 52)).toBe(22);
    // A click lands on the whole bigger box, at any zoom.
    expect(hitTest(model, outer.x + 51, outer.y + 13.5)).toEqual({
      kind: "decision",
      decision: OUTER,
    });
    expect(hitTest(model, r2.x + 31, r2.y - 11.5)).toEqual({
      kind: "route",
      key: routeKey(model, OUTER, 1),
    });
    expect(g).toMatchObject({ pad: 40, runW: 44, wrapGap: 40 });
  });

  it("makes a card its 280 x 158 thumbnail alone, centred on its line, its row only as roomy as that card needs", () => {
    expect([CARD.w, CARD.h]).toEqual([280, 158]);
    expect(CARD.h).toBe(CARD.thumbH);
    // On nested route b's line (item 5), a row under the main line.
    const plain = demoModel();
    const model = buildMapModel(DEMO_ITEMS, DEMO_BRANCHES, undefined, [5]);
    const [slot] = cardSlots(model, [{ itemIndex: 5, timestampMs: 1 }]);
    const run = runAt(model.runs, 5);
    if (slot == null || run === undefined) throw new Error("no card");
    expect(slot).toMatchObject({ y: run.y - 79, cy: run.y });
    // Room for the card: half of it and 10 above the line, half of it and
    // 24 below (the count line), so that row sits 42 + 89 under the main
    // line where it sat 42 under without the card.
    expect([CARD_ABOVE, CARD_BELOW]).toEqual([89, 103]);
    const main = model.decisionAt[OUTER];
    const plainMain = plain.decisionAt[OUTER];
    const plainRun = runAt(plain.runs, 5);
    if (main === undefined || plainMain === undefined || !plainRun)
      throw new Error("unset");
    expect(plainRun.y - plainMain.y).toBe(42);
    expect(run.y - main.y).toBe(42 + 89);
    // The count line (11 px type, baseline CARD_COUNT_DY under the line)
    // starts below the card's bottom edge, and the tree's box holds it.
    expect(CARD_COUNT_DY - 11).toBeGreaterThanOrEqual(CARD.h / 2);
    expect(model.bounds.y1).toBeGreaterThanOrEqual(run.y + CARD_COUNT_DY);
    // The card's box is that thumbnail: no caption strip under it.
    expect(cssRule(/\.bm-card/)).toContain(`height: ${CARD.h}px;`);
    expect(cssRule(/\.bm-thumb/)).toContain("height: 100%;");
    expect(indexHtml).not.toMatch(/\.bm-(cap|time|tag)\b/);
  });
});

// Phase 40 ("Map lines"): the tree's strokes are screen pixels at every
// zoom. The stage's CSS scale scales every stroke (`vector-effect` does
// not undo it in Chrome), so each width and dash is written in --line-px,
// a screen pixel in world units set per zoom step (`lineScaleStyle`); far
// out it stops growing, so the strokes thin with the zoom there.
describe("map lines (docs/plan.md Phase 40)", () => {
  /** Every rule of the shipped styles: its selector list and declarations. */
  const rules = Array.from(
    (/<style>([\s\S]*?)<\/style>/.exec(indexHtml)?.[1] ?? "")
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .matchAll(/([^{}]+)\{([^{}]*)\}/g),
    (m) => ({ selectors: m[1].trim(), body: m[2] }),
  );
  /** A stroke written in --line-px: its width in screen pixels. */
  const linePx = /^calc\(([\d.]+)px \* var\(--line-px, 1\)\)$/;
  const runRule = rules.find((r) => r.selectors === ".map-run");
  const runPx = Number(
    linePx.exec(
      /stroke-width:\s*([^;]+);/.exec(runRule?.body ?? "")?.[1] ?? "",
    )?.[1],
  );
  const linePxAt = (scale: number) =>
    Number(lineScaleStyle(scale)["--line-px"]);
  /** A stroke of `px` screen pixels as painted at `scale`. */
  const painted = (px: number, scale: number) => px * linePxAt(scale) * scale;
  /** Half a step: the most a stroke strays from its width, as a ratio. */
  const halfStep = 2 ** (1 / (2 * LINE_STEPS_PER_OCTAVE));
  /** Zooms from 0.5x to 3x, 1% apart. */
  const sweep = Array.from(
    { length: Math.ceil(Math.log(6) / Math.log(1.01)) + 1 },
    (_, i) => Math.min(MAX_SCALE, LINE_MIN_SCALE * 1.01 ** i),
  );

  it("paints a stroke at its width in screen pixels from LINE_MIN_SCALE in, within half a step: the same at Fit, 100% and 3x", () => {
    expect(runPx).toBe(5);
    // Exactly at 100% (the approved look) and at LINE_MIN_SCALE.
    expect(lineScaleStyle(1)).toEqual({ "--line-px": "1" });
    expect(painted(runPx, LINE_MIN_SCALE)).toBe(runPx);
    for (const scale of [...sweep, 0.6, 2.44]) {
      expect(painted(runPx, scale)).toBeGreaterThanOrEqual(
        runPx / halfStep - 1e-9,
      );
      expect(painted(runPx, scale)).toBeLessThanOrEqual(
        runPx * halfStep + 1e-9,
      );
    }
    // Eighths of an octave: a 5 px stroke paints 4.8-5.2 px.
    expect(LINE_STEPS_PER_OCTAVE).toBe(8);
    expect(runPx / halfStep).toBeGreaterThan(4.78);
    expect(runPx * halfStep).toBeLessThan(5.23);
  });

  it("changes --line-px only when a zoom crosses a step, so most small zooms restyle nothing", () => {
    for (const scale of sweep) {
      const steps = Math.log2(linePxAt(scale)) * LINE_STEPS_PER_OCTAVE;
      expect(Math.abs(steps - Math.round(steps))).toBeLessThan(1e-9);
    }
    // 0.5x to 3x is log2(6) = 2.6 octaves: 21 steps crossed, 22 values,
    // over 181 zooms of 1%.
    const changes = sweep.filter(
      (scale, i) => i > 0 && linePxAt(scale) !== linePxAt(sweep[i - 1]),
    ).length;
    expect(sweep.length).toBe(182);
    expect(changes).toBe(21);
    expect(new Set(sweep.map(linePxAt)).size).toBe(22);
  });

  it("thins strokes with the zoom past LINE_MIN_SCALE, a stretch never over a quarter of the space between rows", () => {
    expect(lineScaleStyle(0.25)).toEqual({
      "--line-px": String(1 / LINE_MIN_SCALE),
    });
    for (const scale of [0.05, 0.18, 0.3, 0.45, LINE_MIN_SCALE]) {
      expect(painted(runPx, scale)).toBeCloseTo(
        (runPx * scale) / LINE_MIN_SCALE,
        9,
      );
      expect(painted(runPx, scale)).toBeLessThanOrEqual(
        (MAP_GEOMETRY.rowH * scale) / 4,
      );
    }
  });

  it("keeps the counts and pill numbers out of the nodes, so a zoom's restyle leaves them alone", () => {
    const model = demoModel();
    const marks = markMap(model, readerOf(demoMachine()));
    const nodes = detailMarkup(model, marks);
    const labels = labelsMarkup(model, marks);
    expect(nodes).not.toMatch(/map-count|map-route-c/);
    // One count per count line: stretches either side of a join with no
    // dot share one (Phase 63 item 12g).
    expect(labels.match(/class="map-count"/g)?.length).toBe(
      model.runs.filter((r) => r.count !== null).length,
    );
    expect(labels.match(/class="map-route-c /g)?.length).toBe(
      model.routes.length,
    );
    // A pill's number is hidden from assistive tech (its label says it).
    expect(labels.match(/aria-hidden="true"/g)?.length).toBe(
      model.routes.length,
    );
    // Labels draw no strokes, so they need no --line-px.
    const labelRules = rules.filter((r) => r.selectors.includes("map-labels"));
    expect(labelRules.length).toBeGreaterThan(0);
    expect(labelRules.some((r) => /stroke/.test(r.body))).toBe(false);
  });

  it("writes every stroke width and dash of the tree in --line-px, with no vector-effect", () => {
    // The tree's rules; not the marker's, which its own transform
    // counter-scales.
    const tree = rules.filter(
      (r) =>
        r.selectors.includes(".map-") && !r.selectors.includes(".map-here"),
    );
    const strokes = tree.flatMap((r) =>
      Array.from(
        r.body.matchAll(/(stroke-width|stroke-dasharray):\s*([^;]+);/g),
        (m) => ({ rule: r.selectors, value: m[2].trim() }),
      ),
    );
    // Lines, stations, end marks, node outlines, hover rings.
    expect(strokes.length).toBeGreaterThanOrEqual(16);
    // Routes' lines side by side: the same, held to what lies between them.
    const strandPx = /^calc\([\d.]+px \* var\(--strand-px\)\)$/;
    expect(
      tree.filter((r) => r.body.includes("--strand-px:")).map((r) => r.body),
    ).toEqual([
      expect.stringMatching(/--strand-px: min\(1\.4, var\(--line-px, 1\)\);/),
    ]);
    const unscaled = strokes.filter(
      ({ value }) =>
        value !== "none" &&
        !value
          .split(/\s+(?=calc|0)/)
          .every((v) => v === "0" || linePx.test(v) || strandPx.test(v)),
    );
    expect(unscaled).toEqual([]);
    expect(tree.filter((r) => r.body.includes("vector-effect"))).toEqual([]);
  });
});

describe("one look at every zoom (docs/plan.md Phase 41)", () => {
  const rules = Array.from(
    (/<style>([\s\S]*?)<\/style>/.exec(indexHtml)?.[1] ?? "")
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .matchAll(/([^{}]+)\{([^{}]*)\}/g),
    (m) => ({
      selectors: m[1]
        .trim()
        .split(/\s*,\s*/)
        .map((sel) => sel.trim()),
      body: m[2],
    }),
  );
  const large = () => {
    const { items, branches } = synthetic(30, 6, 26);
    return buildMapModel(items, branches);
  };
  // The demo with every look: the outer decision reached, its route 2
  // played and the last pick, route 1 unseen; the nested decision and its
  // routes not reached.
  const demoMarks = (model: MapModel) => {
    const m = demoMachine();
    m.advance(); // decide
    m.advance(); // the outer choice opens
    m.choose(1);
    while (m.getState().cursor < DEMO_ITEMS.length - 1 && !m.getState().choice)
      m.advance();
    return markMap(model, readerOf(m));
  };
  const count = (markup: string, re: RegExp) => markup.match(re)?.length ?? 0;

  it("just below the old threshold (0.6x; 0.3x for a small tree) draws capsules with their figures, counts and pill numbers", () => {
    for (const [model, scale] of [
      [large(), 0.59],
      [demoModel(), 0.29],
    ] as const) {
      const marks = markMap(model, {
        visited: [],
        playedRoutes: [],
        cursor: 0,
      });
      const drawing = mapDrawing(model, scale, 1);
      expect(drawing).toBe("merged");
      const { tree, labels } = treeMarkup(model, marks, null, drawing);
      // Capsules (arcs), never the old plain rectangles.
      expect(tree).not.toMatch(/h52v28|h32v24/);
      expect(count(tree, /A14 14 /g)).toBe(2 * model.decisions.length);
      expect(count(tree, /A12 12 /g)).toBe(2 * model.routes.length);
      // Every figure and count, as at 100%.
      expect(count(labels, /class="map-dec-c /g)).toBe(model.decisions.length);
      expect(count(labels, /class="map-route-c /g)).toBe(model.routes.length);
      expect(count(labels, /class="map-count"/g)).toBe(
        model.runs.filter((r) => r.count !== null).length,
      );
      // Just above, the same pieces as groups.
      const near = treeMarkup(
        model,
        marks,
        null,
        mapDrawing(model, scale + 0.02, 1),
      );
      expect(count(near.tree, /<g class="map-node /g)).toBe(
        model.decisions.length + model.routes.length,
      );
    }
  });

  it("traces each merged node as its group's rect outline: the same capsule (radius half the height) and start, with the same look classes", () => {
    const model = demoModel();
    const marks = demoMarks(model);
    const groups = detailMarkup(model, marks);
    const boxes = boxesMarkup(model, marks);
    // The rects' radii: a decision's from index.html (its attribute is
    // overridden), a pill's its own attribute; both half the height.
    const decRx = rules
      .find((r) => r.selectors.includes(".map-dec rect"))
      ?.body.match(/rx:\s*([\d.]+)px/)?.[1];
    expect(Number(decRx)).toBe(MAP_GEOMETRY.decH / 2);
    expect(groups).toContain(`rx="${MAP_GEOMETRY.routeH / 2}"`);
    // A rect's outline starts at (x + rx, top) and runs clockwise, so a
    // dash pattern falls the same on either.
    expect(capsulePath(10, 20, 32, 24)).toBe(
      "M22 20H30A12 12 0 0 1 30 44H22A12 12 0 0 1 22 20Z",
    );
    const looks = new Set<string>();
    const pathOf = (cls: string) =>
      new RegExp(`<path class="map-box ${cls}" d="([^"]*)"`).exec(boxes)?.[1];
    for (const node of model.decisions) {
      const cls = /class="map-node (map-dec [^"]*)" data-d="(\d+)"/g;
      const look = Array.from(groups.matchAll(cls)).find(
        (m) => Number(m[2]) === node.index,
      )?.[1];
      if (look === undefined) throw new Error("no group");
      looks.add(look);
      expect(pathOf(look)).toContain(
        capsulePath(node.x, node.y - MAP_GEOMETRY.decH / 2, 52, 28),
      );
    }
    model.routes.forEach((route, key) => {
      const look = new RegExp(
        `class="map-node (map-route [^"]*)" data-r="${key}"`,
      ).exec(groups)?.[1];
      if (look === undefined) throw new Error("no group");
      looks.add(look);
      expect(pathOf(look)).toContain(
        capsulePath(route.x, route.y - MAP_GEOMETRY.routeH / 2, 32, 24),
      );
    });
    // Every look the demo has: reached and not, played, unseen, last pick.
    expect([...looks].sort()).toEqual([
      "map-dec map-inert",
      "map-dec map-reached",
      "map-route map-route-played map-reached map-last",
      "map-route map-route-unseen map-inert",
      "map-route map-route-unseen map-reached",
    ]);
  });

  it("puts each merged decision figure where its group puts it, with its text and look", () => {
    const model = demoModel();
    const marks = demoMarks(model);
    const groups = detailMarkup(model, marks);
    const figures = figuresMarkup(model, marks);
    for (const node of model.decisions) {
      const group = new RegExp(
        `data-d="${node.index}" transform="translate\\(([-\\d.]+) ([-\\d.]+)\\)"[^>]*>.*?<text class="map-dec-c" x="([-\\d.]+)" y="([-\\d.]+)">([^<]*)</text>`,
      ).exec(groups);
      if (group === null) throw new Error("no group figure");
      const [, tx, ty, x, y, text] = group;
      const look = marks.reached[node.index] ? "map-reached" : "map-inert";
      expect(figures).toContain(
        `<text class="map-dec-c ${look}" x="${Number(tx) + Number(x)}" y="${Number(ty) + Number(y)}">${text}</text>`,
      );
    }
    // The inert figure's colour is the inert group's.
    const inert = rules.find((r) =>
      r.selectors.includes(".map-svg .map-node.map-inert text"),
    );
    expect(inert?.selectors).toContain(".map-svg .map-dec-c.map-inert");
  });

  it("styles every look by one rule for a group's rect and a merged capsule alike, with no far-only rule", () => {
    const tree = rules.filter((r) =>
      r.selectors.some((s) => s.includes(".map-")),
    );
    expect(
      tree.filter((r) =>
        r.selectors.some((s) => /map-far|map-skeleton/.test(s)),
      ),
    ).toEqual([]);
    const boxRules = tree.filter((r) =>
      r.selectors.some((s) => s.includes(".map-box")),
    );
    expect(boxRules.length).toBeGreaterThanOrEqual(6);
    for (const rule of boxRules)
      for (const sel of rule.selectors.filter((s) => s.includes(".map-box"))) {
        // `.map-box.map-route-played` pairs with a rect rule of the same
        // classes: `.map-route.map-route-played rect`, `.map-node... rect`;
        // a lit path's hot copy (`.map-hot`) with the hover's rect.
        const classes = sel.replace(".map-box", "").split(".").filter(Boolean);
        const twin = rule.selectors.find(
          (other) =>
            other.endsWith(" rect") &&
            classes.every((c) =>
              other.includes(c === "map-hot" ? ":hover" : `.${c}`),
            ),
        );
        expect(twin, `${sel} has a rect twin in its rule`).toBeDefined();
      }
  });

  it("leaves the counts and figures out only where their digits paint under a device pixel tall", () => {
    const edge = 1 / FIGURE_INK_PX;
    expect(figuresVisible(edge, 1)).toBe(true);
    expect(figuresVisible(edge * 0.99, 1)).toBe(false);
    expect(figuresVisible(edge / 2, 2)).toBe(true);
    expect(figuresVisible((edge * 0.99) / 2, 2)).toBe(false);
    // The 570-decision tree at Fit in a 1920x1080 window: its digits are
    // about 1.8 px tall, drawn. With perf:map's 180 bookmarks spreading
    // its rows it fits at about 0.1x: under a pixel at 1x, drawn at 2x.
    const model = large();
    const { items, branches } = synthetic(30, 6, 26);
    const fit = fitCut(layOutStrip(items, branches), 1920, 956);
    expect(mapDrawing(fit, fitView(fit, 1920, 956).scale, 1)).toBe("merged");
    expect(mapDrawing(model, 0.1, 1)).toBe("bare");
    expect(mapDrawing(model, 0.1, 2)).toBe("merged");
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const bare = treeMarkup(model, marks, null, "bare");
    expect(bare.labels).toBe("");
    expect(bare.tree).toBe(treeMarkup(model, marks, null, "merged").tree);
  });
});

// Phase 41 ("Band layout"): the tree laid out as one strip and cut into
// bands like the systems of a score, every line cut at the same x, each
// band under the one before. A cut crosses only straight lines; each line
// it crosses ends in a "continues" tick and resumes from one.
describe("band layout (docs/plan.md Phase 41)", () => {
  const g = MAP_GEOMETRY;
  type Box = { what: string; x0: number; y0: number; x1: number; y1: number };
  const layOut = (
    items: readonly Item[],
    branches: readonly Branch[] | undefined,
    width: number,
    bookmarks: readonly number[] = [],
  ) => cutBands(layOutStrip(items, branches, bookmarks), width);
  // Bookmarks spread over the whole story (perf:map's way): on routes at
  // every depth, often several on one stretch.
  const spread = (items: readonly Item[], n: number) =>
    Array.from({ length: n - 1 }, (_, i) =>
      Math.floor(((i + 1) * (items.length - 1)) / n),
    );
  const big = synthetic(30, 6, 26);
  // Laid out once for the tests that read them (none changes a model):
  // four layouts of 570 decisions per test timed out under load
  // (docs/plan.md Phase 65 item 7f).
  let laidOut: [string, MapModel][] | null = null;
  const models = (): [string, MapModel][] => {
    laidOut ??= layOutModels();
    return laidOut;
  };
  const layOutModels = (): [string, MapModel][] => {
    const marked = spread(big.items, 180);
    return [
      ["570 decisions at 1440", layOut(big.items, big.branches, 1440)],
      [
        "570 decisions, 180 bookmarks at 1440",
        layOut(big.items, big.branches, 1440, marked),
      ],
      [
        "570 decisions, 180 bookmarks at 1920",
        layOut(big.items, big.branches, 1920, marked),
      ],
      [
        "570 decisions, 180 bookmarks at Fit in 1920x1080",
        fitCut(layOutStrip(big.items, big.branches, marked), 1920, 1080),
      ],
    ];
  };
  // Everything a cut may not cross, each a world box: nodes, pills,
  // cards, counts (their text at a wide 0.62 em a character), curves
  // (branches, and a join or return line's turn), joins, end marks and the
  // start dot.
  function solids(model: MapModel): Box[] {
    const out: Box[] = [];
    const reader = { visited: [], playedRoutes: [], cursor: 0 };
    const marks = markMap(model, reader);
    for (const d of model.decisions)
      out.push({
        what: `decision ${d.index}`,
        x0: d.x,
        y0: d.y - g.decH / 2,
        x1: d.x + g.decW,
        y1: d.y + g.decH / 2,
      });
    model.routes.forEach((r, key) => {
      out.push({
        what: `pill ${key}`,
        x0: r.x,
        y0: r.y - g.routeH / 2,
        x1: r.x + g.routeW,
        y1: r.y + g.routeH / 2,
      });
    });
    const cards = model.runs.flatMap((run) =>
      run.bookmarks.map((itemIndex, j) => ({ itemIndex, timestampMs: j })),
    );
    for (const slot of cardSlots(model, cards))
      if (slot !== null)
        out.push({
          what: `card at ${slot.cx}`,
          x0: slot.x,
          y0: slot.y,
          x1: slot.x + CARD.w,
          y1: slot.y + CARD.h,
        });
    const counts = labelsMarkup(model, marks).matchAll(
      /<text class="map-count( map-count-cards)?" x="([-\d.]+)" y="([-\d.]+)">([^<]*)<\/text>/g,
    );
    for (const [, cardsCount, x, y, text] of counts) {
      const size = cardsCount ? 11 : 12;
      const w = text.length * 0.62 * size;
      const x0 = cardsCount ? Number(x) : Number(x) - w / 2;
      out.push({
        what: `count "${text}"`,
        x0,
        // Its digits' ink, under 10 px tall above the baseline.
        y0: Number(y) - (cardsCount ? size : 10),
        x1: x0 + w,
        y1: Number(y),
      });
    }
    for (const l of model.links)
      if (l.kind === "branch" || l.kind === "head")
        out.push({ what: l.kind, x0: l.x0, y0: l.y0, x1: l.x1, y1: l.y1 });
      else if (l.kind === "return" && l.y0 !== l.y1) {
        // A way back's climb (its turns at its right end) or drop (its
        // turn at its left end): both ends, a turn wide.
        const r = RETURN.r;
        for (const x0 of [l.x0, l.x1 - r])
          out.push({ what: "return turn", x0, y0: l.y0, x1: x0 + r, y1: l.y1 });
      } else if (l.y0 !== l.y1)
        out.push({
          what: `${l.kind} turn`,
          x0: l.x1 - 24,
          y0: l.y0,
          x1: l.x1,
          y1: l.y1,
        });
    for (const p of model.joins)
      out.push({
        what: "join",
        x0: p.x - 5,
        y0: p.y - 5,
        x1: p.x + 5,
        y1: p.y + 5,
      });
    for (const p of model.ends)
      out.push({
        what: "end",
        x0: p.x - 7,
        y0: p.y - 7,
        x1: p.x + 7,
        y1: p.y + 7,
      });
    const s = model.start;
    out.push({
      what: "start",
      x0: s.x - 6,
      y0: s.y - 6,
      x1: s.x + 6,
      y1: s.y + 6,
    });
    return out;
  }
  // The band a world y lies in (bands never overlap down the page).
  const bandOf = (model: MapModel, y: number) =>
    model.bands.findIndex((b) => y >= b.y0 && y <= b.y1);
  // Whether a box crosses a cut: a band's left edge (not the first's,
  // where the story starts) or its right edge (not the last's).
  const crossesCut = (model: MapModel, box: Box) => {
    const b = bandOf(model, (box.y0 + box.y1) / 2);
    const band = model.bands[b];
    return (
      (b > 0 && box.x0 < band.x0) ||
      (b < model.bands.length - 1 && box.x1 > band.x1)
    );
  };

  it("never cuts through a node, pill, card, count or curve: each lies whole inside one band", () => {
    let inside = 0;
    for (const [name, model] of models()) {
      expect(model.bands.length, name).toBeGreaterThan(2);
      // Not only between top-level segments (where the main line is the one
      // line): count the cuts that cross several lines, or a card stretch.
      model.bands.forEach((_, b) => {
        const outs = model.ticks.filter(
          (t) => t.side === "out" && t.band === b,
        );
        const carded = outs.some(
          (t) => t.line === "run" && model.runs[t.run].bookmarks.length > 0,
        );
        if (outs.length > 1 || carded) inside += 1;
      });
      for (const box of solids(model)) {
        const b = bandOf(model, (box.y0 + box.y1) / 2);
        const band = model.bands[b];
        expect(band, `${name}: ${box.what} in no band`).toBeDefined();
        const at = `${name}: ${box.what} at ${box.x0}..${box.x1}, band ${b} ${band.x0}..${band.x1}`;
        expect(crossesCut(model, box), at).toBe(false);
        expect(box.y0, at).toBeGreaterThanOrEqual(band.y0 - 0.5);
        expect(box.y1, at).toBeLessThanOrEqual(band.y1 + 0.5);
      }
    }
    expect(inside).toBeGreaterThan(5);
  });

  it("continues every line a cut crosses: a tick pair in that line's look, from one band's right edge to the next band's left edge", () => {
    for (const [name, model] of models()) {
      // Read up to half way: stretches seen, partly seen and unseen.
      const half = Math.floor(model.itemCount / 2);
      const visited = Array.from({ length: half }, (_, i) => i);
      const marks = markMap(model, { visited, playedRoutes: [], cursor: half });
      const markup = linesMarkup(model, marks);
      // Each look's path read from the markup once.
      const paths = new Map<string, string>();
      const pathOf = (cls: string) => {
        let d = paths.get(cls);
        if (d === undefined) {
          d =
            new RegExp(`<path class="${cls}" d="([^"]*)"`).exec(markup)?.[1] ??
            "";
          paths.set(cls, d);
        }
        return d;
      };
      const classes = new Set<string>();
      for (let b = 0; b + 1 < model.bands.length; b += 1) {
        const edge = model.bands[b].x1;
        const next = model.bands[b + 1].x0;
        const byY = (side: "out" | "in", band: number) =>
          model.ticks
            .filter((t) => t.side === side && t.band === band)
            .sort((p, q) => p.y - q.y);
        const outs = byY("out", b);
        const ins = byY("in", b + 1);
        expect(outs.length, `${name} cut ${b}`).toBeGreaterThan(0);
        expect(ins.length, `${name} cut ${b}`).toBe(outs.length);
        outs.forEach((out, i) => {
          const into = ins[i];
          expect(out.x).toBe(edge);
          expect(into.x).toBe(next);
          // The same line, so the same look on both sides of the cut.
          expect([into.line, into.run]).toEqual([out.line, out.run]);
          const cls = tickClass(marks, out);
          expect(tickClass(marks, into)).toBe(cls);
          classes.add(cls);
          // Its stub drawn in the path of its line's look, beside the
          // line's own pieces (a stretch's by its read state), its slash
          // in that look made solid (map-tick).
          for (const tick of [out, into]) {
            const { stub, slash } = tickPaths(tick);
            expect(pathOf(cls)).toContain(stub);
            expect(pathOf(`${cls} map-tick`)).toContain(slash);
          }
          if (out.line === "run") {
            const run = model.runs[out.run];
            expect(cls).toBe(`map-run map-run-${marks.runs[out.run]}`);
            // Each piece drawn, perhaps joined with a stretch or a bare
            // join line of its look end to end (Phase 63 item 12h).
            for (const p of run.pieces)
              expect(covers(pathOf(cls), p.x0, p.x1, p.y)).toBe(true);
          }
        });
        // Every line that reaches the cut has its tick: a stretch's piece or
        // a connector's straight piece ending at the edge, or starting at
        // the next band's left edge.
        const lines = [
          ...model.runs.flatMap((r) =>
            r.pieces.map((p) => ({ x0: p.x0, x1: p.x1, y: p.y })),
          ),
          ...model.links
            .filter((l) => l.kind !== "branch")
            .map((l) => ({ x0: l.x0, x1: l.x1, y: l.y1 })),
        ];
        for (const l of lines) {
          if (l.x1 === edge && bandOf(model, l.y) === b)
            expect(outs.some((t) => t.y === l.y)).toBe(true);
          if (l.x0 === next && bandOf(model, l.y) === b + 1)
            expect(ins.some((t) => t.y === l.y)).toBe(true);
        }
      }
      if (name.includes("bookmarks")) expect(classes.size).toBeGreaterThan(1);
    }
    // A tick is a stub out past the band's edge and a slash across it, on
    // the far side of the edge from everything the band holds.
    const out = {
      x: 100,
      y: 50,
      side: "out",
      line: "run",
      run: 0,
      band: 0,
    } as const;
    expect(tickPaths(out)).toEqual({
      stub: "M100 50h5",
      slash: "M102 56l6 -12",
    });
    expect(tickPaths({ ...out, x: 40, side: "in" })).toEqual({
      stub: "M35 50h5",
      slash: "M32 56l6 -12",
    });
  });

  it("fits a 2,900 px stretch of 10 bookmarks' cards into 1,440 px bands, every piece and card inside its band", () => {
    // Ten bookmarks on the demo's lead-in (items 0 and 1).
    const marked = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1];
    const model = layOut(DEMO_ITEMS, DEMO_BRANCHES, 1440, marked);
    const lead = runAt(model.runs, 0);
    if (lead === undefined) throw new Error("no lead-in");
    expect(lead.bookmarks).toHaveLength(10);
    expect(lead.length).toBeGreaterThan(2900);
    expect(model.width).toBeLessThanOrEqual(1440);
    for (const band of model.bands)
      expect(band.x1 - band.x0).toBeLessThanOrEqual(1440 - 2 * g.pad);
    expect(lead.pieces.length).toBeGreaterThanOrEqual(3);
    let along = 0;
    for (const p of lead.pieces) {
      const band = model.bands[bandOf(model, p.y)];
      expect(p.x0).toBeGreaterThanOrEqual(band.x0);
      expect(p.x1).toBeLessThanOrEqual(band.x1);
      expect(p.at).toBeCloseTo(along, 9);
      along += p.x1 - p.x0;
    }
    expect(along).toBeCloseTo(lead.length, 9);
    const slots = cardSlots(
      model,
      marked.map((itemIndex, i) => ({ itemIndex, timestampMs: i })),
    );
    for (const slot of slots) {
      if (slot === null) throw new Error("no card");
      const band = model.bands[bandOf(model, slot.cy)];
      expect(slot.x).toBeGreaterThanOrEqual(band.x0);
      expect(slot.x + CARD.w).toBeLessThanOrEqual(band.x1);
      expect(slot.y).toBeGreaterThanOrEqual(band.y0);
      expect(slot.y + CARD.h).toBeLessThanOrEqual(band.y1);
    }
    // In story order down the bands, as they read.
    for (let i = 1; i < slots.length; i += 1) {
      const [a, b] = [slots[i - 1], slots[i]];
      if (a === null || b === null) throw new Error("no card");
      expect(b.cy > a.cy || (b.cy === a.cy && b.cx > a.cx)).toBe(true);
    }
  });

  it("puts 'you are here' on the right piece for a screen past a cut", () => {
    const marked = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1];
    const model = layOut(DEMO_ITEMS, DEMO_BRANCHES, 1440, marked);
    const lead = runAt(model.runs, 1);
    if (lead === undefined) throw new Error("no lead-in");
    // Item 1's five cards (the 6th to 10th) are past the first cut: the
    // marker on item 1 is at their middle, on the piece holding them.
    const here = markMap(model, {
      visited: [0, 1],
      playedRoutes: [],
      cursor: 1,
    }).here;
    const piece = lead.pieces.find(
      (p) => p.y === here.y && here.x >= p.x0 && here.x <= p.x1,
    );
    expect(piece).toBeDefined();
    expect(piece).not.toBe(lead.pieces[0]);
    const middle = cardSlots(
      model,
      marked.map((itemIndex, i) => ({ itemIndex, timestampMs: i })),
    )[7];
    expect(here).toEqual({ x: middle?.cx, y: middle?.cy, decision: -1 });
    expect(itemPoint(lead, 1)).toEqual({ x: here.x, y: here.y });
    // Item 0's are before it: on the first piece.
    expect(itemPoint(lead, 0).y).toBe(lead.pieces[0].y);
  });

  it("stacks the bands wrapGap apart between what they draw, each as tall as what it draws", () => {
    // How far things are drawn round their points at 100%, from the
    // shipped styles: the "you are here" ring (it can sit on any stretch,
    // end mark, the start dot, or a decision's row); a card's hover ring
    // and the newest's outline; a reached decision's outline, the widest
    // node stroke (hover and focus change only its colour: Phase 63 item
    // 12h).
    const px = (re: RegExp, body: string) => Number(re.exec(body)?.[1]);
    const ringRule = cssRule(/\.map-here-ring/);
    const ring =
      px(/r:\s*([\d.]+)px/, ringRule) +
      px(/stroke-width:\s*([\d.]+)/, ringRule) / 2;
    const cardRing = px(
      /box-shadow:\s*0 0 0 calc\(([\d.]+)px/,
      cssRule(/\.bm-card:hover,\s*\.bm-card\.bm-newest/),
    );
    const hover = px(
      /stroke-width:\s*calc\(([\d.]+)px/,
      cssRule(/\.map-dec\.map-reached rect,\s*\.map-box\.map-dec\.map-reached/),
    );
    expect([ring, cardRing, hover]).toEqual([17, 3, 3]);
    for (const [name, model] of models()) {
      const marks = markMap(model, {
        visited: [],
        playedRoutes: [],
        cursor: 0,
      });
      const top = model.bands.map(() => Infinity);
      const bottom = model.bands.map(() => -Infinity);
      const draw = (y0: number, y1: number) => {
        const b = bandOf(model, (y0 + y1) / 2);
        top[b] = Math.min(top[b], y0);
        bottom[b] = Math.max(bottom[b], y1);
      };
      for (const r of model.runs)
        for (const p of r.pieces) draw(p.y - ring, p.y + ring);
      const cards = model.runs.flatMap((r) =>
        r.bookmarks.map((itemIndex, j) => ({ itemIndex, timestampMs: j })),
      );
      for (const slot of cardSlots(model, cards))
        if (slot !== null) draw(slot.y - cardRing, slot.y + CARD.h + cardRing);
      // Counts: a compact one's digits above its line (baseline 6 above,
      // under 10 tall), a carded one's line under its cards (baseline at
      // CARD_COUNT_DY, as `bounds` holds it, 4 below).
      for (const [, cardsCount, , y] of labelsMarkup(model, marks).matchAll(
        /<text class="map-count( map-count-cards)?" x="([-\d.]+)" y="([-\d.]+)">/g,
      ))
        if (cardsCount) draw(Number(y) - 11, Number(y) + 4);
        else draw(Number(y) - 10, Number(y));
      for (const d of model.decisions) {
        draw(d.y - g.decH / 2 - hover / 2, d.y + g.decH / 2 + hover / 2);
        draw(d.y - ring, d.y + ring);
      }
      for (const r of model.routes)
        draw(r.y - g.routeH / 2 - hover / 2, r.y + g.routeH / 2 + hover / 2);
      for (const p of model.joins) draw(p.y - 6.5, p.y + 6.5);
      for (const p of [...model.ends, model.start])
        draw(p.y - ring, p.y + ring);
      for (const l of model.links) draw(l.y0 - 2, l.y1 + 2);
      for (const t of model.ticks) {
        const box = tickBox(t);
        draw(box.y0 - 2.5, box.y1 + 2.5);
      }
      model.bands.forEach((band, b) => {
        const at = `${name} band ${b}`;
        expect(band.y0, at).toBeCloseTo(top[b], 9);
        expect(band.y1, at).toBeCloseTo(bottom[b], 9);
        if (b > 0)
          expect(band.y0 - model.bands[b - 1].y1, at).toBeCloseTo(g.wrapGap, 9);
      });
      expect(model.bands[0].y0).toBeCloseTo(g.pad, 9);
      const last = model.bands[model.bands.length - 1];
      expect(model.height).toBeCloseTo(last.y1 + g.pad, 9);
    }
    // The ten cards of the demo's lead-in at 1,440 px: a card's ring to the
    // next band's card's ring is wrapGap, its count line in between where
    // the band draws one.
    const ten = layOut(
      DEMO_ITEMS,
      DEMO_BRANCHES,
      1440,
      [0, 0, 0, 0, 0, 1, 1, 1, 1, 1],
    );
    const slots = cardSlots(
      ten,
      [0, 0, 0, 0, 0, 1, 1, 1, 1, 1].map((itemIndex, i) => ({
        itemIndex,
        timestampMs: i,
      })),
    );
    const rows = [...new Set(slots.map((slot) => slot?.y ?? 0))];
    expect(rows).toHaveLength(3);
    // Band 0 has the count line (4 below its baseline, 15 under the
    // cards); band 1 has none.
    expect(rows[1] - (rows[0] + CARD.h)).toBeCloseTo(
      CARD_COUNT_DY + 4 - CARD.h / 2 + g.wrapGap + cardRing,
      9,
    );
    expect(rows[2] - (rows[1] + CARD.h)).toBeCloseTo(
      2 * cardRing + g.wrapGap,
      9,
    );
  });

  it("runs a band past the width only where no cut lies within it, and always ends", () => {
    // Too narrow for anything: still cut only where allowed, and finished.
    // On the demo a cut lies within 120 px everywhere; ten cards on its
    // lead-in leave one only between cards, 290 px apart.
    const plain = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    const carded = layOutStrip(
      DEMO_ITEMS,
      DEMO_BRANCHES,
      [0, 0, 0, 0, 0, 1, 1, 1, 1, 1],
    );
    for (const width of [0, 200, 400])
      for (const strip of [plain, carded]) {
        const model = cutBands(strip, width);
        expect(model.bands.length).toBeGreaterThan(1);
        for (const box of solids(model))
          expect(crossesCut(model, box), box.what).toBe(false);
      }
    // Each card's band is as wide as the card and more: wider than the
    // 120 px a band gets at the least.
    const narrow = cutBands(carded, 0);
    const lead = runAt(narrow.runs, 0);
    expect(lead?.pieces.length).toBeGreaterThanOrEqual(10);
    const slots = cardSlots(
      narrow,
      (lead?.bookmarks ?? []).map((itemIndex, i) => ({
        itemIndex,
        timestampMs: i,
      })),
    );
    expect(new Set(slots.map((slot) => slot?.cy)).size).toBe(10);
    for (const slot of slots) {
      const band = narrow.bands[bandOf(narrow, slot?.cy ?? -1)];
      expect(band.x1 - band.x0).toBeGreaterThan(CARD.w);
    }
    // Wide enough for all of it: one band, nothing cut.
    const whole = cutBands(plain, 4000);
    expect(whole.bands).toHaveLength(1);
    expect(whole.ticks).toEqual([]);
    expect(whole.runs.every((r) => r.pieces.length === 1)).toBe(true);
  });

  it("gives a strip one signature whatever width it is cut at, so a remembered place survives a resize", () => {
    const strip = layOutStrip(big.items, big.branches, spread(big.items, 60));
    const layout = stripSignature(strip);
    expect(
      stripSignature(
        layOutStrip(big.items, big.branches, spread(big.items, 60)),
      ),
    ).toBe(layout);
    expect(
      stripSignature(
        layOutStrip(big.items, big.branches, spread(big.items, 61)),
      ),
    ).not.toBe(layout);
    // A place taken at 1440 is restored at 1920, in the band holding it.
    const at1440 = cutBands(strip, 1440);
    const place = placeOf(
      at1440,
      fullSizeView(at1440, 1440, 800, at1440.bands[7].line),
      1440,
      800,
    );
    const record = remember(openingRecord(undefined, layout), {
      kind: "place",
      place,
    });
    expect(openingRecord(record, layout).place).toEqual(place);
    const at1920 = cutBands(strip, 1920);
    const band = at1920.bands.findIndex(
      (b) => b.start <= place.at && place.at <= b.end,
    );
    expect(band).toBeGreaterThan(0);
    expect(placeY(at1920, place)).toBe(at1920.bands[band].line + place.dy);
  });

  it("cuts even bands at Fit: no stub of a last band", () => {
    const strip = layOutStrip(big.items, big.branches, spread(big.items, 180));
    for (const [vw, vh] of [
      [1920, 1080],
      [1920, 960],
      [1440, 1080],
      [1000, 1000],
    ]) {
      const model = fitCut(strip, vw, vh);
      const widths = model.bands.map((b) => b.x1 - b.x0);
      expect(model.bands.length).toBeGreaterThan(1);
      expect(widths[widths.length - 1]).toBeGreaterThanOrEqual(
        Math.max(...widths) / 2,
      );
    }
  });
});

describe("even route spacing (docs/plan.md Phase 42)", () => {
  const g = MAP_GEOMETRY;
  // A decision with three one-row routes, cards on the main line before it
  // (two on the lead-in) and after it (one past the join).
  const threeRoutes = (() => {
    const items = ["lead", "decide", "r1", "r2", "r3", "after", "tail"].map(
      image,
    );
    const branches: Branch[] = [
      {
        id: "d",
        after: "decide",
        prompt: "Which way?",
        routes: [
          { id: "r1", label: "One", start: "r1", end: "r1" },
          {
            id: "r2",
            label: "Two",
            start: "r2",
            end: "r2",
            result: "return",
          },
          { id: "r3", label: "Three", start: "r3", end: "r3" },
        ],
        continuingRoute: "r1",
        continueAt: "after",
      },
    ];
    return { items, branches, bookmarks: [0, 0, 5] };
  })();
  // A decision whose second route holds a card on its first stretch and
  // runs on past two nested decisions, so a cut can fall on it right of
  // the card; its first route is one stretch and its join line.
  //  lead decide | r1 | c n-at | na | nb | s2 m-at | ma | mb | s3 | after
  //  0    1      | 2  | 3 4    | 5  | 6  | 7  8    | 9  | 10 | 11 | 12
  const longRoute = (() => {
    const items = [
      "lead",
      "decide",
      "r1",
      "c",
      "n-at",
      "na",
      "nb",
      "s2",
      "m-at",
      "ma",
      "mb",
      "s3",
      "after",
    ].map(image);
    const nested = (
      id: string,
      at: string,
      a: string,
      b: string,
      continueAt: string,
    ): Branch => ({
      id,
      after: at,
      prompt: `Nested ${id}?`,
      routes: [
        { id: `${id}a`, label: "On", start: a, end: a },
        { id: `${id}b`, label: "Back", start: b, end: b, result: "return" },
      ],
      continuingRoute: `${id}a`,
      continueAt,
    });
    const branches: Branch[] = [
      nested("n", "n-at", "na", "nb", "s2"),
      nested("m", "m-at", "ma", "mb", "s3"),
      {
        id: "d",
        after: "decide",
        prompt: "Which way?",
        routes: [
          { id: "r1", label: "One", start: "r1", end: "r1" },
          {
            id: "r2",
            label: "Two",
            start: "c",
            end: "s3",
            result: "return",
          },
        ],
        continuingRoute: "r1",
        continueAt: "after",
      },
    ];
    const strip = layOutStrip(items, branches, [3]);
    // The first cut in s2 (items 7-8), right of the card and of n. (Its
    // count is na's and its own together since n's join has no dot, Phase
    // 63 item 12g, so a window may run on past its end.)
    const s2 = strip.runs.find((r) => r.start === 7);
    if (s2 === undefined) throw new Error("no s2");
    let cut = -1;
    for (let i = 0; i < strip.windows.length; i += 2)
      if (strip.windows[i] < s2.x1 && strip.windows[i + 1] > s2.x0 + 1) {
        cut = Math.max(strip.windows[i], s2.x0 + 1);
        break;
      }
    if (cut < 0) throw new Error("no window in s2");
    return { items, branches, strip, width: cut + 0.01 + 2 * g.pad };
  })();
  const big = synthetic(30, 6, 26);
  const bigStrip = layOutStrip(
    big.items,
    big.branches,
    spreadOver(big.items, 180),
  );
  const ten = layOutStrip(
    DEMO_ITEMS,
    DEMO_BRANCHES,
    [0, 0, 0, 0, 0, 1, 1, 1, 1, 1],
  );
  const everyItem = layOutStrip(
    DEMO_ITEMS,
    DEMO_BRANCHES,
    DEMO_ITEMS.map((_, i) => i),
  );
  const crowded = (): [string, MapModel][] => [
    ["the demo, 10 bookmarks, Full size in 1440", fullCut(ten, 1440)],
    ["the demo, 10 bookmarks, Full size in 1920", fullCut(ten, 1920)],
    ["the demo, 10 bookmarks, Fit in 1920x1080", fitCut(ten, 1920, 1080)],
    ["the demo, a bookmark on every screen", fullCut(everyItem, 1920)],
    [
      "570 decisions, 180 bookmarks, Full size in 1440",
      fullCut(bigStrip, 1440),
    ],
    [
      "570 decisions, 180 bookmarks, Full size in 1920",
      fullCut(bigStrip, 1920),
    ],
    [
      "570 decisions, 180 bookmarks, Fit in 1920x1080",
      fitCut(bigStrip, 1920, 1080),
    ],
    ["570 decisions, 180 bookmarks, uncut", cutBands(bigStrip, 1e7)],
  ];
  const bandAt = (model: MapModel, y: number) =>
    model.bands.findIndex((b) => y >= b.y0 && y <= b.y1);
  // How far below its band's main line a world y is.
  const fromMain = (model: MapModel, y: number) =>
    y - model.bands[bandAt(model, y)].line;

  it("keeps a decision's routes rowH apart where its routes hold no card, though the main line before and after it does", () => {
    const { items, branches, bookmarks } = threeRoutes;
    const strip = layOutStrip(items, branches, bookmarks);
    for (const model of [
      cutBands(strip, 1e6),
      fullCut(strip, 1920),
      fullCut(strip, 1280),
      fitCut(strip, 1920, 1080),
      fitCut(strip, 1280, 720),
    ]) {
      const d = model.decisionAt[0];
      if (d === undefined) throw new Error("no decision");
      const [a, b, c] = d.routes.map((key) => model.routes[key]);
      expect(a.y).toBe(d.y);
      expect(b.y - a.y).toBe(g.rowH);
      expect(c.y - b.y).toBe(g.rowH);
    }
    // The cards are on the main line, one before the decision's box and
    // one past its join, as the reader sees them.
    const whole = cutBands(strip, 1e6);
    const d = whole.decisionAt[0];
    const slots = cardSlots(
      whole,
      bookmarks.map((itemIndex, i) => ({ itemIndex, timestampMs: i })),
    );
    if (d === undefined || slots.some((s) => s === null))
      throw new Error("unset");
    const [first, , last] = slots as CardSlot[];
    expect(first.cy).toBe(d.y);
    expect(first.x + CARD.w).toBeLessThan(d.x);
    expect(last.cy).toBe(d.y);
    expect(last.x).toBeGreaterThan(Math.max(...whole.joins.map((p) => p.x)));
  });

  it("gives every line a cut crosses the same height under its band's main line on both sides of the cut", () => {
    const cases: [string, MapModel][] = [
      ...crowded(),
      [
        "a card's route cut right of its card",
        cutBands(longRoute.strip, longRoute.width),
      ],
    ];
    let inside = 0;
    for (const [name, model] of cases) {
      // Each out tick is followed by its in tick, one band on.
      model.ticks.forEach((out, i) => {
        if (out.side !== "out") return;
        const into = model.ticks[i + 1];
        const at = `${name}: tick ${i}`;
        expect(into.side, at).toBe("in");
        expect(into.band, at).toBe(out.band + 1);
        expect([into.line, into.run], at).toEqual([out.line, out.run]);
        expect(into.y - model.bands[into.band].line, at).toBeCloseTo(
          out.y - model.bands[out.band].line,
          9,
        );
        if (out.y !== model.bands[out.band].line) inside += 1;
      });
      // And every stretch's pieces.
      for (const run of model.runs)
        for (const p of run.pieces)
          expect(fromMain(model, p.y), name).toBeCloseTo(
            fromMain(model, run.pieces[0].y),
            9,
          );
    }
    // Cuts fall inside decisions, crossing lines under the main line.
    expect(inside).toBeGreaterThan(20);
  });

  it("overlaps no card, count, node or pill with another, nor runs a line through one, on the demo with bookmarks and on 570 decisions with 180", () => {
    type Box = { what: string; x0: number; y0: number; x1: number; y1: number };
    const ring = 3; // a card's hover ring and the newest's outline
    for (const [name, model] of crowded()) {
      const boxes: Box[] = [];
      for (const d of model.decisions)
        boxes.push({
          what: `decision ${d.index}`,
          x0: d.x,
          y0: d.y - g.decH / 2,
          x1: d.x + g.decW,
          y1: d.y + g.decH / 2,
        });
      model.routes.forEach((r, key) => {
        boxes.push({
          what: `pill ${key}`,
          x0: r.x,
          y0: r.y - g.routeH / 2,
          x1: r.x + g.routeW,
          y1: r.y + g.routeH / 2,
        });
      });
      const cards = model.runs.flatMap((run) =>
        run.bookmarks.map((itemIndex, j) => ({ itemIndex, timestampMs: j })),
      );
      for (const s of cardSlots(model, cards))
        if (s !== null)
          boxes.push({
            what: `card at ${s.cx},${s.cy}`,
            x0: s.x - ring,
            y0: s.y - ring,
            x1: s.x + CARD.w + ring,
            y1: s.y + CARD.h + ring,
          });
      const marks = markMap(model, {
        visited: [],
        playedRoutes: [],
        cursor: 0,
      });
      for (const [, carded, x, y, text] of labelsMarkup(model, marks).matchAll(
        /<text class="map-count( map-count-cards)?" x="([-\d.]+)" y="([-\d.]+)">([^<]*)<\/text>/g,
      )) {
        const size = carded ? 11 : 12;
        const w = text.length * 0.62 * size;
        const x0 = carded ? Number(x) : Number(x) - w / 2;
        boxes.push({
          what: `count "${text}" at ${x},${y}`,
          x0,
          y0: Number(y) - (carded ? size : 10),
          x1: x0 + w,
          y1: Number(y),
        });
      }
      expect(boxes.some((b) => b.what.startsWith("card"))).toBe(true);
      // Pairs within a band (bands never overlap down the page).
      const byBand = new Map<number, Box[]>();
      for (const b of boxes) {
        const band = bandAt(model, (b.y0 + b.y1) / 2);
        byBand.set(band, [...(byBand.get(band) ?? []), b]);
      }
      const lines = [
        ...model.runs.flatMap((r) => r.pieces),
        ...model.links
          .filter((l) => l.kind !== "branch")
          .map((l) => ({
            x0: l.x0,
            x1: l.x1 - (l.y0 === l.y1 ? 0 : 24),
            y: l.y1,
          })),
      ];
      for (const [band, list] of byBand) {
        list.sort((a, b) => a.x0 - b.x0);
        for (let i = 0; i < list.length; i += 1)
          for (
            let j = i + 1;
            j < list.length && list[j].x0 < list[i].x1;
            j += 1
          ) {
            const [a, b] = [list[i], list[j]];
            expect(
              a.y0 < b.y1 && b.y0 < a.y1,
              `${name}, band ${band}: ${a.what} on ${b.what}`,
            ).toBe(false);
          }
        // A line runs through only what sits on it.
        for (const l of lines)
          for (const b of list)
            if (l.x0 < b.x1 && b.x0 < l.x1 && l.y > b.y0 && l.y < b.y1)
              expect(
                b.what.startsWith("count") ? false : l.y === (b.y0 + b.y1) / 2,
                `${name}: line at ${l.y} through ${b.what}`,
              ).toBe(true);
      }
    }
  });

  it("clears the line above a route holding a card by the card's room, in every band its line crosses", () => {
    // A cut right of the card: the route's line, in the band without its
    // card, keeps the card's room under the line above it.
    const model = cutBands(longRoute.strip, longRoute.width);
    expect(model.bands).toHaveLength(2);
    const d = model.decisionAt[2];
    if (d === undefined) throw new Error("no decision");
    const two = model.routes[d.routes[1]];
    const room = g.rowH + CARD_ABOVE;
    expect(bandAt(model, two.y)).toBe(0);
    expect(two.y - d.y).toBe(room);
    const [slot] = cardSlots(model, [{ itemIndex: 3, timestampMs: 0 }]);
    expect(slot?.cy).toBe(two.y);
    const s2 = runAt(model.runs, 7);
    const m = model.decisionAt[1];
    if (s2 === undefined || m === undefined) throw new Error("unset");
    expect(s2.pieces).toHaveLength(2);
    const later = s2.pieces[1];
    expect(bandAt(model, later.y)).toBe(1);
    expect(later.y - model.bands[1].line).toBe(room);
    expect(m.y - model.bands[1].line).toBe(room);
    // The line above it there is route 1's join line, on the main line.
    expect(
      model.links.some(
        (l) =>
          l.kind === "join" &&
          l.y0 === model.bands[1].line &&
          l.x0 === model.bands[1].x0,
      ),
    ).toBe(true);
    // And on 570 decisions with 180 bookmarks, uncut: every line over or
    // under a card keeps the card's room from its line.
    const whole = cutBands(bigStrip, 1e7);
    const cards = whole.runs.flatMap((run) =>
      run.bookmarks.map((itemIndex, j) => ({ itemIndex, timestampMs: j })),
    );
    const lines = [
      ...whole.runs.flatMap((r) => r.pieces),
      ...whole.links
        .filter((l) => l.kind === "join" || l.kind === "feed")
        .map((l) => ({
          x0: l.x0,
          x1: l.x1 - (l.y0 === l.y1 ? 0 : 24),
          y: l.y1,
        })),
    ];
    // A way back's lane rides over a card a gap clear of its ring.
    const lanes = whole.links.filter(
      (l) => l.kind === "return" && l.y0 === l.y1,
    );
    let checked = 0;
    let over = 0;
    for (const s of cardSlots(whole, cards)) {
      if (s === null) throw new Error("no card");
      for (const l of lanes) {
        if (l.x1 <= s.x || l.x0 >= s.x + CARD.w) continue;
        over += 1;
        if (l.y0 < s.cy)
          expect(s.cy - l.y0).toBeGreaterThanOrEqual(
            DRAWN_REACH.card + RETURN.gap,
          );
        // Under one, clear of its count line.
        else expect(l.y0 - s.cy).toBeGreaterThan(DRAWN_REACH.cardCount);
      }
      for (const l of lines) {
        if (l.y === s.cy || l.x1 <= s.x || l.x0 >= s.x + CARD.w) continue;
        checked += 1;
        if (l.y < s.cy) expect(s.cy - l.y).toBeGreaterThanOrEqual(room);
        else expect(l.y - s.cy).toBeGreaterThanOrEqual(g.rowH + CARD_BELOW);
      }
    }
    expect(checked).toBeGreaterThan(100);
    expect(over).toBeGreaterThan(0);
  });

  it("brings a remembered place on a route's line back on that line at another width, and signs a strip by its lines' heights", () => {
    // A place taken at Full size in 1440 with a pill under the main line in
    // the middle of the view comes back on that pill at 1920.
    const at1440 = fullCut(bigStrip, 1440);
    const at1920 = fullCut(bigStrip, 1920);
    let checked = 0;
    for (const key of [40, 400, 900, 1500]) {
      const pill = at1440.routes[key];
      const band = at1440.bands[bandAt(at1440, pill.y)];
      if (pill.y === band.line) continue;
      // Scrolled so the pill is in the middle of a 2,000 px tall view.
      const view = { x: 0, y: 1000 - pill.y, scale: 1 };
      const place = placeOf(at1440, view, 1440, 2000, pill.x);
      expect(placeY(at1920, place)).toBeCloseTo(at1920.routes[key].y, 9);
      checked += 1;
    }
    expect(checked).toBeGreaterThan(2);
    // Another height for one line is another layout.
    const lower = {
      ...bigStrip,
      runs: bigStrip.runs.map((r, i) => (i === 7 ? { ...r, y: r.y + 1 } : r)),
    };
    expect(stripSignature(lower)).not.toBe(stripSignature(bigStrip));
  });
});

function synthetic(
  top: number,
  depth: number,
  run: number,
): { items: Item[]; branches: Branch[] } {
  const items: Item[] = [];
  const branches: Branch[] = [];
  let n = 0;
  const add = (count: number): [string, string] => {
    const first = `i${n}`;
    for (let i = 0; i < count; i += 1) items.push(image(`i${n++}`));
    return [first, `i${n - 1}`];
  };
  // Appends one route body; returns its first and last item ids.
  const body = (level: number, nest: boolean): [string, string] => {
    const [first] = add(run);
    if (nest && level < depth) decision(level + 1);
    const [, last] = add(run);
    return [first, last];
  };
  const decision = (level: number): void => {
    const after = `i${n - 1}`;
    const id = `d${branches.length}`;
    const entry: Branch = {
      id,
      after,
      prompt: `Decision ${id} at level ${level}?`,
      routes: [],
    };
    branches.push(entry);
    const a = body(level, true);
    const b = body(level, level < depth / 2);
    const c = body(level, false);
    const routes: Route[] = [
      { id: "a", label: `Carry on from ${id}`, start: a[0], end: a[1] },
      {
        id: "b",
        label: `Detour from ${id}`,
        start: b[0],
        end: b[1],
        result: "return",
      },
      { id: "c", label: `End it at ${id}`, start: c[0], end: c[1] },
    ];
    Object.assign(entry, {
      routes,
      continuingRoute: "a",
      continueAt: `i${n}`,
    });
    add(1); // the continueAt item
  };
  for (let t = 0; t < top; t += 1) {
    add(run);
    decision(1);
  }
  add(run);
  return { items, branches };
}

/**
 * `n - 1` bookmarks spread over the whole story (perf:map's way): on
 * routes at every depth, often several on one stretch.
 */
function spreadOver(items: readonly Item[], n: number): number[] {
  return Array.from({ length: n - 1 }, (_, i) =>
    Math.floor(((i + 1) * (items.length - 1)) / n),
  );
}

describe("shared spans (docs/plan.md Phase 60 item 9h)", () => {
  // lead decide | a0 a1 | b0 [x0 | y0] b2 | c0 | f0 f1 | j0 end
  //  0   1      | 2  3  | 4    5    6   7  | 8  | 9  10 | 11 12
  // fight's routes a and, nested in b, sneak's route x go on to fight's
  // shared span fail, an ending.
  const ITEMS = [
    "lead",
    "decide",
    "a0",
    "a1",
    "b0",
    "x0",
    "y0",
    "b2",
    "c0",
    "f0",
    "f1",
    "j0",
    "end",
  ].map(image);
  const BRANCHES: Branch[] = [
    {
      id: "fight",
      after: "decide",
      prompt: "What now?",
      routes: [
        { id: "a", label: "Attack", start: "a0", end: "a1", then: "fail" },
        {
          id: "b",
          label: "Sneak",
          start: "b0",
          end: "b2",
          result: "continue",
        },
        { id: "c", label: "Talk", start: "c0", end: "c0" },
      ],
      continuingRoute: "c",
      continueAt: "j0",
      shared: [{ id: "fail", start: "f0", end: "f1" }],
    },
    {
      id: "sneak",
      after: "b0",
      prompt: "Where?",
      routes: [
        { id: "x", label: "Run", start: "x0", end: "x0", then: "fail" },
        { id: "y", label: "Wait", start: "y0", end: "y0" },
      ],
      continuingRoute: "y",
      continueAt: "b2",
    },
  ];
  const FIGHT = 0;
  const SNEAK = 1;
  const spanModel = (width?: number) => buildMapModel(ITEMS, BRANCHES, width);
  const spanMachine = () =>
    createMachine({
      items: ITEMS,
      branches: BRANCHES,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });

  it("draws a span once, as a box after its decision's routes, each route with then feeding it, a nested one too", () => {
    const model = spanModel();
    expect(model.spans).toHaveLength(1);
    const [span] = model.spans;
    expect(span).toEqual(
      expect.objectContaining({
        decision: FIGHT,
        span: 0,
        id: "fail",
        startIndex: 9,
        endIndex: 10,
        outcome: "ends",
      }),
    );
    expect(model.decisionAt[FIGHT]?.spans).toEqual([0]);
    const a = model.routes[routeKey(model, FIGHT, 0)];
    const x = model.routes[routeKey(model, SNEAK, 0)];
    expect([a.outcome, x.outcome]).toEqual(["shared", "shared"]);
    expect([a.span, x.span]).toEqual([0, 0]);
    expect(span.leads).toEqual([
      routeKey(model, FIGHT, 0),
      routeKey(model, SNEAK, 0),
    ]);
    // After every route's line and below every route of its decision.
    for (const route of model.routes) {
      expect(span.x).toBeGreaterThan(route.endX);
      expect(span.y).toBeGreaterThan(route.y);
    }
    // Its items are one stretch on its own line, from the box.
    const run = runAt(model.runs, 9);
    expect(run).toEqual(expect.objectContaining({ start: 9, end: 10 }));
    expect(run?.x0).toBe(span.x + MAP_GEOMETRY.routeW);
    expect(run?.y).toBe(span.y);
    expect(span.endX).toBe(run?.x1);
    // A feed line from each leading route's end to the box, and no end
    // mark at those ends: the span's own, and the story's. Its own
    // route's runs along its row, then down a column by the box; the
    // nested one's turns down at once (its row goes on past it) and runs
    // along the span's row into the box.
    const feeds = model.links.filter((l) => l.kind === "feed");
    expect(feeds).toEqual([
      expect.objectContaining({
        x0: a.endX,
        y0: a.y,
        x1: span.x,
        y1: span.y,
      }),
      expect.objectContaining({
        x0: x.endX,
        y0: x.y,
        x1: x.endX + MAP_GEOMETRY.gap,
        y1: span.y,
      }),
      expect.objectContaining({
        x0: x.endX + MAP_GEOMETRY.gap,
        y0: span.y,
        x1: span.x,
        y1: span.y,
      }),
    ]);
    for (const route of [a, x])
      expect(model.ends.some((p) => p.x === route.endX + 10)).toBe(false);
    expect(model.ends).toHaveLength(2);
    expect(model.ends).toContainEqual({ x: span.endX + 10, y: span.y });
    // b and c join fight's join, y sneak's.
    expect(model.links.filter((l) => l.kind === "join")).toHaveLength(3);
  });

  it("joins a returning or continuing span at its decision's join; a pure choice's line carries on past its spans", () => {
    // lead ask | u1 | u2 | t0 | after
    const items = ["lead", "ask", "u1", "u2", "t0", "after"].map(image);
    const branches: Branch[] = [
      {
        id: "look",
        after: "ask",
        prompt: "Look at?",
        routes: [
          { id: "sea", label: "Sea", start: "u1", end: "u1", then: "tail" },
          { id: "sky", label: "Sky", start: "u2", end: "u2" },
        ],
        shared: [{ id: "tail", start: "t0", end: "t0", result: "return" }],
      },
    ];
    const model = buildMapModel(items, branches);
    const [span] = model.spans;
    expect(span.outcome).toBe("returns");
    const node = model.decisionAt[0];
    if (node === undefined) throw new Error("unset");
    // Its way back (Phase 63 item 12e): from its end, over the top, onto
    // its choice's node; no line into the join, whose dot stands where the
    // line goes on.
    expect(model.returns).toEqual([
      {
        target: 0,
        of: { kind: "span", key: 0 },
        fork: false,
        box: false,
        head: true,
      },
    ]);
    expectWayBack(model, 0, span.endX, span.y);
    expect(model.links.filter((l) => l.kind === "join")).toEqual([]);
    expect(model.joins).toHaveLength(1);
    expect(model.joins[0].y).toBe(node.y);
    expect(runAt(model.runs, 5)?.x0).toBe(model.joins[0].x);
    // The main line goes on at `after`, past the span, not into it.
    expect(model.runs.map((r) => [r.start, r.end])).toEqual([
      [0, 1],
      [2, 2],
      [3, 3],
      [4, 4],
      [5, 5],
    ]);
    expect(runAt(model.runs, 5)?.y).toBe(node.y);
    expect(runAt(model.runs, 4)?.y).toBe(span.y);
  });

  it("draws a between-only span going back to its choice, never ending (Phase 63 item 3b)", () => {
    // lead ask | a0 a1 | b0 | g0 g1 | after
    const items = ["lead", "ask", "a0", "a1", "b0", "g0", "g1", "after"].map(
      image,
    );
    const branches: Branch[] = [
      {
        id: "first",
        after: "ask",
        prompt: "Which path first?",
        routes: [
          { id: "a", label: "A", start: "a0", end: "a1", then: "gap" },
          { id: "b", label: "B", start: "b0", end: "b0", then: "gap" },
        ],
        // `result` is moot on a between-only span: the default, "ending".
        shared: [{ id: "gap", start: "g0", end: "g1", between: true }],
      },
    ];
    const model = buildMapModel(items, branches);
    const [span] = model.spans;
    expect(span.outcome).toBe("returns");
    const node = model.decisionAt[0];
    if (node === undefined) throw new Error("unset");
    // Phase 63 item 12e: each route's line forks where it ends. The story
    // goes on into the join; the way back climbs to the lane and runs into
    // the span's line there, on the lane above the routes, right of them;
    // from the span's box the lane goes on to the choice's node.
    expect(model.returns).toEqual([
      ...[0, 1].map((key) => ({
        target: 0,
        of: { kind: "route", key },
        fork: true,
        box: false,
        head: false,
      })),
      {
        target: 0,
        of: { kind: "span", key: 0 },
        fork: false,
        box: true,
        head: true,
      },
    ]);
    const joinLines = model.links.filter((l) => l.kind === "join");
    expect(joinLines.map((l) => l.of)).toEqual([
      { kind: "route", key: 0 },
      { kind: "route", key: 1 },
    ]);
    expect(model.joins).toHaveLength(1);
    const join = model.joins[0];
    expect(join.y).toBe(node.y);
    for (const l of joinLines) expect(l.x1).toBe(join.x);
    expect(span.y).toBeLessThan(node.y - MAP_GEOMETRY.decH / 2);
    // Its box right of the pills, as far left as its line's end allows
    // (right after the pills, or its line ending where the routes' do).
    const pillsEnd = Math.max(
      ...model.routes.map((r) => r.x + MAP_GEOMETRY.routeW),
    );
    expect(span.x).toBeGreaterThan(pillsEnd);
    const reach = Math.max(...model.routes.map((r) => r.endX));
    expect(span.x === pillsEnd + MAP_GEOMETRY.gap || span.endX === reach).toBe(
      true,
    );
    for (const key of [0, 1]) {
      const route = model.routes[key];
      const climb = wayLinks(model, key).find(
        (l) => l.kind === "return" && l.y1 === route.y && l.y0 !== l.y1,
      );
      if (climb === undefined) throw new Error("no climb");
      // It turns up off its line, left of the join, and runs into the
      // span's line's end on the lane.
      expectWayBack(model, key, climb.x0, route.y);
      expect(climb.x1).toBeLessThan(join.x);
      expect(climb.x0).toBeGreaterThan(route.endX);
      expect(
        wayLinks(model, key).some(
          (l) => l.x0 === span.endX && l.y0 === span.y && l.y1 === span.y,
        ),
      ).toBe(true);
    }
    expectWayBack(model, 2, span.x, span.y);
    // B's climb hops A's line (a gap where it crosses it).
    const hop = new RegExp(
      `V${node.y + RETURN.hop}M[\\d.]+ ${node.y - RETURN.hop}V`,
    );
    expect(wayLinks(model, 1).filter((l) => hop.test(l.d))).toHaveLength(1);
    expect(wayLinks(model, 0).filter((l) => /\dM/.test(l.d))).toEqual([]);
    // The only end mark is the story's own, after `after`.
    expect(model.ends).toHaveLength(1);
    expect(model.ends[0]).toEqual(expect.objectContaining(model.storyEnd));
    expect(model.ends[0].y).toBe(node.y);
    const m = createMachine({
      items,
      branches,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });
    m.advance();
    m.advance();
    const marks = markMap(model, readerOf(m));
    expect(
      describeTarget(model, marks, { kind: "span", key: 0 }).status,
    ).toContain("returns to the choice");
    m.destroy();
    // Without `between` the same span ends in a mark.
    const plain = buildMapModel(
      items,
      branches.map((branch) => ({
        ...branch,
        shared: [{ id: "gap", start: "g0", end: "g1" }],
      })),
    );
    expect(plain.spans[0].outcome).toBe("ends");
    expect(plain.ends).toHaveLength(2);
  });

  it("marks a filler route going back in its tooltip, drawn as any route going back (Phase 64 item 3)", () => {
    const items = [
      "lead",
      "doors",
      "red-ask",
      "red-go",
      "red-back",
      "blue-ask",
      "blue-go",
      "blue-back",
      "green",
      "after",
    ].map(image);
    const sure = (door: string, filler: boolean): Branch => ({
      id: `${door}-sure`,
      after: `${door}-ask`,
      prompt: "Open it?",
      routes: [
        { id: "go", label: "Go on", start: `${door}-go`, end: `${door}-go` },
        {
          id: "back",
          label: "Choose again",
          start: `${door}-back`,
          end: `${door}-back`,
          result: "return",
          returnTo: "doors",
          ...(filler ? { filler: true } : {}),
        },
      ],
    });
    const door = (id: string): Route => ({
      id,
      label: id,
      start: `${id}-ask`,
      end: `${id}-back`,
      result: "continue",
    });
    const model = buildMapModel(items, [
      {
        id: "doors",
        after: "doors",
        prompt: "Which door?",
        continuingRoute: "green",
        continueAt: "after",
        routes: [
          door("red"),
          door("blue"),
          { id: "green", label: "Green", start: "green", end: "green" },
        ],
      },
      sure("red", false),
      sure("blue", true),
    ]);
    const red = routeKey(model, 1, 1);
    const blue = routeKey(model, 2, 1);
    expect(model.routes[red].filler).toBeUndefined();
    expect(model.routes[blue].filler).toBe(true);
    // Both go back the same way: the blue way-back drawing is kept.
    expect([model.routes[red].outcome, model.routes[blue].outcome]).toEqual([
      "returns",
      "returns",
    ]);
    expect(model.returns.map((way) => way.target)).toEqual([0, 0]);
    const marks = markMap(model, {
      visited: [],
      playedRoutes: [],
      completedRoutes: [],
      lastPicks: [],
      cursor: 0,
    });
    const status = (key: number) =>
      describeTarget(model, marks, { kind: "route", key }).status;
    expect(status(blue)).toBe(
      "not seen · returns to the choice · filler · decision not reached yet",
    );
    expect(status(red)).not.toContain("filler");
  });

  it("draws a route going back into the join of the decision its returnTo names (Phase 63 item 8)", () => {
    // lead doors | red-ask red-go red-back | blue-ask blue-go blue-back |
    // green | after
    const items = [
      "lead",
      "doors",
      "red-ask",
      "red-go",
      "red-back",
      "blue-ask",
      "blue-go",
      "blue-back",
      "green",
      "after",
    ].map(image);
    const sure = (door: string): Branch => ({
      id: `${door}-sure`,
      after: `${door}-ask`,
      prompt: "Open it?",
      routes: [
        { id: "go", label: "Go on", start: `${door}-go`, end: `${door}-go` },
        {
          id: "back",
          label: "Choose again",
          start: `${door}-back`,
          end: `${door}-back`,
          result: "return",
          returnTo: "doors",
        },
      ],
    });
    const branches: Branch[] = [
      {
        id: "doors",
        after: "doors",
        prompt: "Which door?",
        continuingRoute: "green",
        continueAt: "after",
        routes: [
          {
            id: "red",
            label: "Red",
            start: "red-ask",
            end: "red-back",
            result: "continue",
          },
          {
            id: "blue",
            label: "Blue",
            start: "blue-ask",
            end: "blue-back",
            result: "continue",
          },
          { id: "green", label: "Green", start: "green", end: "green" },
        ],
      },
      sure("red"),
      sure("blue"),
    ];
    const model = buildMapModel(items, branches);
    const doors = model.decisionAt[0];
    if (doors === undefined) throw new Error("unset");
    // The red door's line is the doors' own row: its confirmation's join
    // sits on it too, left of the doors' join.
    const onRow = model.joins
      .filter((j) => j.y === doors.y)
      .sort((p, q) => p.x - q.x);
    expect(onRow).toHaveLength(2);
    const doorsJoin = onRow[1];
    const backs = model.routes.filter((r) => r.route === 1 && r.decision > 0);
    expect(backs.map((r) => r.outcome)).toEqual(["returns", "returns"]);
    // Phase 63 item 12e: each goes from its own line's end over the top
    // onto the doors' node, not into a join; the two share one lane (one
    // choice, merged), its climb right of both confirmations' joins and
    // left of the doors' join, with a gap where it crosses a forward line.
    expect(model.returns).toEqual(
      backs.map((r) => ({
        target: 0,
        of: { kind: "route", key: model.routes.indexOf(r) },
        fork: false,
        box: false,
        head: true,
      })),
    );
    backs.forEach((r, i) => {
      expectWayBack(model, i, r.endX, r.y);
    });
    expect(laneY(model, 0)).toBe(laneY(model, 1));
    const climbs = backs.map((r, i) => {
      const climb = wayLinks(model, i).find(
        (l) => l.kind === "return" && l.y1 === r.y && l.y0 < r.y,
      );
      if (climb === undefined) throw new Error("no climb");
      return climb;
    });
    expect(new Set(climbs.map((l) => l.x1)).size).toBe(1);
    expect(climbs[0].x1).toBeGreaterThan(onRow[0].x);
    expect(climbs[0].x1).toBeLessThan(doorsJoin.x);
    for (const l of climbs) expect(l.d).toContain(`V${doors.y + RETURN.hop}M`);
    const backKeys = backs.map((r) => model.routes.indexOf(r));
    expect(
      model.links.filter(
        (l) =>
          l.kind === "join" &&
          l.of?.kind === "route" &&
          backKeys.includes(l.of.key),
      ),
    ).toEqual([]);
    const blueSure = model.decisionAt[2];
    if (blueSure === undefined) throw new Error("unset");
    const blueJoins = model.joins.filter((j) => j.y === blueSure.y);
    expect(blueJoins).toHaveLength(1);
    expect(blueJoins[0].x).toBeLessThan(doorsJoin.x);
    // Only the confirmations' "Go on" routes and the story end have marks.
    expect(model.ends).toHaveLength(3);
    const m = createMachine({
      items,
      branches,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });
    const marks = markMap(model, readerOf(m));
    const key = model.routes.indexOf(backs[0]);
    expect(
      describeTarget(model, marks, { kind: "route", key }).status,
    ).toContain("returns to the choice");
    m.destroy();
  });

  it("keeps a span's box, its feed lines' turns and its line whole at any band width", () => {
    const strip = layOutStrip(ITEMS, BRANCHES);
    for (let width = 200; width <= 1400; width += 37) {
      const model = cutBands(strip, width);
      const [span] = model.spans;
      const band = model.bands.find(
        (b) => span.y >= b.y0 && span.y <= b.y1 && span.x >= b.x0,
      );
      expect(band).toBeDefined();
      expect(span.x + MAP_GEOMETRY.routeW).toBeLessThanOrEqual(band?.x1 ?? 0);
      // Each feed line's turns lie in one band, ending at the span's line
      // there (a nested route's feed may turn in a band before the box's).
      const turns = model.links.filter(
        (l) => l.kind === "feed" && l.y1 !== l.y0,
      );
      expect(turns).toHaveLength(2);
      for (const turn of turns) {
        const holder = model.bands.find(
          (b) => turn.y0 >= b.y0 && turn.y1 <= b.y1,
        );
        if (holder === undefined || band === undefined)
          throw new Error("a turn across bands");
        expect(turn.y1 - holder.line).toBe(span.y - band.line);
        expect(turn.x0).toBeGreaterThanOrEqual(holder.x0);
        expect(turn.x1).toBeLessThanOrEqual(holder.x1);
      }
    }
  });

  it("marks a span as its items are read and puts 'you are here' on it, then on its end mark", () => {
    const model = spanModel();
    const m = spanMachine();
    const marks = () => markMap(model, readerOf(m));
    const [span] = model.spans;
    expect(marks().spans).toEqual(["unseen"]);
    m.advance();
    m.advance(); // fight's choice
    m.choose(0); // a0
    m.advance(); // a1
    m.advance(); // f0: into the span
    expect(m.getState().cursor).toBe(9);
    expect(marks().spans).toEqual(["partly"]);
    const run = runAt(model.runs, 9);
    if (run === undefined) throw new Error("unset");
    expect(marks().here).toEqual({ ...itemPoint(run, 9), decision: -1 });
    m.advance(); // f1, the span's last screen: its end mark
    expect(marks().spans).toEqual(["played"]);
    expect(marks().here).toEqual({
      x: span.endX + 10,
      y: span.y,
      decision: -1,
    });
    // At a's own last screen the reader is on a's line, not an end mark.
    const a = model.routes[routeKey(model, FIGHT, 0)];
    expect(markMap(model, { ...readerOf(m), cursor: 3 }).here.y).toBe(a.y);
  });

  it("a click on the span box of a reached decision enters it at its first screen, by a route leading in", () => {
    const model = spanModel();
    const m = spanMachine();
    expect(
      jumpFor(model, markMap(model, readerOf(m)), { kind: "span", key: 0 }),
    ).toBe(null);
    m.enterSpan(FIGHT, 0); // inert: not reached
    expect(m.getState().cursor).toBe(0);
    m.advance();
    m.advance();
    m.choose(2); // c0, the continuing route
    const [span] = model.spans;
    expect(
      hitTest(model, span.x + MAP_GEOMETRY.routeW / 2, span.y + 3),
    ).toEqual({ kind: "span", key: 0 });
    const marks = markMap(model, readerOf(m));
    const jump = jumpFor(model, marks, { kind: "span", key: 0 });
    expect(jump).toEqual({ kind: "span", decision: FIGHT, span: 0 });
    if (jump === null) throw new Error("inert");
    runJump(jump, opsFor(m, model));
    expect(m.getState().cursor).toBe(9);
    expect(m.getState().choice).toBeUndefined();
    expect(m.exportContext().stack).toEqual([{ decision: FIGHT, route: 0 }]);
    // Reading on: the span's end is an ending, so fight's choice again.
    m.advance();
    m.advance();
    expect(m.getState().choice?.decisionId).toBe("fight");
  });

  it("says what a span box and a route going on to it are", () => {
    const model = spanModel();
    const m = spanMachine();
    m.advance();
    m.advance();
    const marks = markMap(model, readerOf(m));
    expect(describeTarget(model, marks, { kind: "span", key: 0 })).toEqual({
      title: "Shared scene",
      status: "not seen · an ending",
    });
    expect(
      describeTarget(model, marks, {
        kind: "route",
        key: routeKey(model, FIGHT, 0),
      }).status,
    ).toBe("not seen · goes on to a shared scene");
    const markup = detailMarkup(model, marks);
    expect(markup).toContain(
      'data-s="0" data-state="unseen" transform="translate(',
    );
    expect(markup).toContain('aria-label="Shared scene: not seen · an ending"');
    expect(boxesMarkup(model, marks)).toContain("map-span");
    expect(linesMarkup(model, marks)).toContain('class="map-feed"');
  });
});

describe("chapters on the main line (docs/plan.md Phase 61 item 3)", () => {
  // The demo story: lead decide | ...the outer decision's region... |
  // after-1 after-2 (0 1 | 2-8 | 9 10). Chapters at lead, after-1 and
  // after-2, labels invented.
  const CHAPTERS = [
    { id: "ch-one", label: "Chapter 1: The yard", start: "lead" },
    { id: "ch-two", label: "Chapter 2: <i>Rain</i> & dusk", start: "after-1" },
    { id: "ch-three", label: "Chapter 3", start: "after-2" },
  ];
  const resolved = resolveChapters({
    items: DEMO_ITEMS,
    branches: DEMO_BRANCHES,
    chapters: CHAPTERS,
  });
  const strip = () => layOutStrip(DEMO_ITEMS, DEMO_BRANCHES, [], resolved);
  const model = (width = fullSizeWidth(1920)) => cutBands(strip(), width);
  const reader = (
    visited: number[],
    spoilers = false,
    cursor = visited[visited.length - 1] ?? 0,
  ): MapReader => ({ visited, playedRoutes: [], cursor, spoilers });

  it("splits the main line at each start, the heading between the two stretches", () => {
    const m = model();
    expect(m.chapters.map((c) => [c.id, c.start])).toEqual([
      ["ch-one", 0],
      ["ch-two", 9],
      ["ch-three", 10],
    ]);
    const main = m.runs.filter((r) => r.y === m.bands[0].line);
    // after-1 and after-2 are now a stretch each, each after its heading.
    for (const c of m.chapters) {
      const opened = m.runs.find((r) => r.start === c.start);
      expect(opened?.x0).toBe(c.x + CHAPTER.w);
      expect(opened?.y).toBe(c.y);
    }
    expect(main.map((r) => [r.start, r.end])).toContainEqual([9, 9]);
    expect(main.map((r) => [r.start, r.end])).toContainEqual([10, 10]);
    // The first sits at the story's start, the start dot on its lead.
    expect(m.chapters[0].x).toBe(m.start.x);
    // Without chapters the tail is one stretch, the layout shorter.
    const plain = buildMapModel(DEMO_ITEMS, DEMO_BRANCHES);
    expect(plain.chapters).toEqual([]);
    expect(plain.runs.find((r) => r.start === 9)?.end).toBe(10);
    expect(strip().length).toBeGreaterThan(
      layOutStrip(DEMO_ITEMS, DEMO_BRANCHES).length + 2 * CHAPTER.w,
    );
    expect(stripSignature(strip())).not.toBe(
      stripSignature(layOutStrip(DEMO_ITEMS, DEMO_BRANCHES)),
    );
  });

  it("the bounds hold every heading", () => {
    const m = model();
    for (const c of m.chapters) {
      expect(c.x).toBeGreaterThanOrEqual(m.bounds.x0);
      expect(c.x + CHAPTER.w).toBeLessThanOrEqual(m.bounds.x1);
      expect(c.y - CHAPTER.h / 2).toBeGreaterThanOrEqual(m.bounds.y0);
    }
  });

  it("a band cut never falls through a heading, at any width", () => {
    const s = strip();
    for (const c of s.chapters)
      for (let i = 0; i < s.windows.length; i += 2) {
        const from = s.windows[i];
        const to = s.windows[i + 1];
        expect(to < c.x || from > c.x + CHAPTER.w).toBe(true);
      }
    for (const width of [200, 320, 480, 700]) {
      const m = cutBands(s, width);
      for (const c of m.chapters) {
        const band = m.bands.find((b) => b.line === c.y);
        expect(band).toBeDefined();
        expect(c.x + CHAPTER.w).toBeLessThanOrEqual((band?.x1 ?? 0) + 1e-9);
      }
    }
  });

  it("marks a chapter reached once its start is seen; with Spoilers off one not reached is hidden", () => {
    const m = model();
    const marks = markMap(m, reader([0, 1]));
    expect(marks.chapterReached).toEqual([true, false, false]);
    expect(marks.chapterHidden).toEqual([false, true, true]);
    expect(chapterText(m, marks, 0)).toBe("Chapter 1: The yard");
    expect(chapterText(m, marks, 1)).toBe("Chapter not reached");
    expect(chapterShown(m, marks, 1)).toBeNull();
    const spoiled = markMap(m, reader([0, 1], true));
    expect(spoiled.chapterHidden).toEqual([false, false, false]);
    expect(chapterText(m, spoiled, 1)).toBe("Chapter 2: <i>Rain</i> & dusk");
  });

  it("the layout is the same whatever the reader has seen", () => {
    const before = model();
    const marksA = markMap(before, reader([0]));
    const marksB = markMap(before, reader([0, 1, 2, 3, 9, 10], true));
    expect(marksA.chapterReached).not.toEqual(marksB.chapterReached);
    expect(model()).toEqual(before);
  });

  it("draws the shown language's label when a translation is given", () => {
    const m = model();
    const words = {
      prompt: (_d: number, base: string) => ({ text: base, lang: "en" }),
      label: (_d: number, _r: number, base: string) => ({
        text: base,
        lang: "en",
      }),
      chapter: (index: number, base: string) =>
        index === 0
          ? { text: "الفصل الأول", lang: "ar" }
          : { text: base, lang: "en" },
    };
    const marks = markMap(m, { ...reader([0]), words });
    expect(chapterShown(m, marks, 0)).toEqual({
      text: "الفصل الأول",
      lang: "ar",
    });
    const labels = labelsMarkup(m, marks);
    expect(labels).toContain('lang="ar" direction="rtl"');
    expect(labels).toContain(">الفصل الأول</text>");
  });

  it("hit-tests a heading's box (not its leads)", () => {
    const m = model();
    const c = m.chapters[1];
    expect(hitTest(m, c.x + CHAPTER.w / 2, c.y)).toEqual({
      kind: "chapter",
      key: 1,
    });
    expect(hitTest(m, c.x + 2, c.y)).toBeNull();
    expect(hitTest(m, c.x + CHAPTER.w / 2, c.y + CHAPTER.h)).toBeNull();
  });

  it("a click on a reached chapter continues from its start; one not reached is inert", () => {
    const m = model();
    const machine = createMachine({
      items: DEMO_ITEMS,
      branches: DEMO_BRANCHES,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });
    machine.advance();
    machine.advance(); // the outer choice
    machine.choose(1); // route 2, the ending: r2-start
    expect(
      jumpFor(m, markMap(m, readerOf(machine)), { kind: "chapter", key: 1 }),
    ).toBeNull();
    const marks = markMap(m, readerOf(machine));
    const jump = jumpFor(m, marks, { kind: "chapter", key: 0 });
    expect(jump).toEqual({ kind: "chapter", start: 0 });
    if (jump === null) throw new Error("inert");
    const seen = machine.exportContext().visited;
    runJump(jump, opsFor(machine, m));
    expect(machine.getState().cursor).toBe(0);
    expect(machine.getState().choice).toBeUndefined();
    expect(machine.exportContext().stack).toEqual([]);
    expect(machine.exportContext().visited).toEqual(
      expect.arrayContaining([...seen]),
    );
  });

  it("runJump hands a chapter to the shell and nothing else", () => {
    const calls: string[] = [];
    runJump(
      { kind: "chapter", start: 9 },
      {
        openChoice: () => -1,
        walkedChoice: () => false,
        showChoice: (d) => calls.push(`show ${d}`),
        choose: (r) => calls.push(`choose ${r}`),
        enterSpan: (d, sp) => calls.push(`span ${d} ${sp}`),
        goToChapter: (start) => calls.push(`chapter ${start}`),
      },
    );
    expect(calls).toEqual(["chapter 9"]);
  });

  it("draws a reached heading as a focusable button, one not reached faded and out of the tab order", () => {
    const m = model();
    const marks = markMap(m, reader([0, 1]));
    const detail = detailMarkup(m, marks);
    expect(detail).toMatch(
      /<g class="map-node map-chapter map-reached" data-c="0"[^>]*tabindex="0" role="button" aria-label="Chapter 1: The yard: chapter"/,
    );
    const inert =
      detail.match(
        /<g class="map-node map-chapter map-inert" data-c="1"[^>]*>/,
      )?.[0] ?? "";
    expect(inert).not.toContain("tabindex");
    expect(inert).toContain(
      'aria-label="Chapter not reached: chapter · not reached yet"',
    );
    // Nothing of a hidden label reaches the page.
    const all = detail + labelsMarkup(m, marks) + boxesMarkup(m, marks);
    expect(all).not.toContain("Rain");
    expect(describeTarget(m, marks, { kind: "chapter", key: 1 })).toEqual({
      title: "Chapter not reached",
      status: "chapter · not reached yet",
    });
    // Spoilers on: the label, escaped, in the label and its text.
    const spoiled = markMap(m, reader([0, 1], true));
    expect(detailMarkup(m, spoiled)).toContain(
      'aria-label="Chapter 2: &lt;i&gt;Rain&lt;/i&gt; &amp; dusk: chapter · not reached yet"',
    );
    // Cut to its box, then escaped.
    expect(labelsMarkup(m, spoiled)).toContain(
      ">Chapter 2: &lt;i&gt;Rain&lt;/i&gt;…</text>",
    );
    // The merged drawing draws the same plates.
    expect(boxesMarkup(m, marks)).toContain("map-box map-chapter map-reached");
    expect(boxesMarkup(m, marks)).toContain("map-box map-chapter map-inert");
  });

  it("draws each lead in the look of the stretch it meets", () => {
    const m = model();
    const lines = linesMarkup(m, markMap(m, reader([0, 1])));
    const c = m.chapters[0];
    const seen =
      lines.match(/class="map-run map-run-seen" d="([^"]*)"/)?.[1] ?? "";
    expect(seen).toContain(`M${c.x} ${c.y}h${CHAPTER.lead}`);
    expect(seen).toContain(
      `M${c.x + CHAPTER.w - CHAPTER.lead} ${c.y}h${CHAPTER.lead}`,
    );
  });
});

describe("chapters in routes (docs/plan.md Phase 63 item 1)", () => {
  // The demo story (0 lead, 1 decide | 2 r1-start, 3 r1-nest | 4 nest-cont
  // | 5 nest-ret | 6 r1-end | 7 r2-start, 8 r2-end | 9 after-1, 10
  // after-2): a chapter where route 1 resumes after its nested decision,
  // one inside route 2, both "Part 3", and one at the nested decision's
  // second route's first item. Labels invented.
  const CHAPTERS = [
    { id: "part-r2", label: "Part 3", start: "r2-end" },
    { id: "part-r1", label: "Part 3", start: "r1-end" },
    { id: "nest", label: "Coming back", start: "nest-ret" },
  ];
  const resolved = resolveChapters({
    items: DEMO_ITEMS,
    branches: DEMO_BRANCHES,
    chapters: CHAPTERS,
  });
  const model = () =>
    cutBands(
      layOutStrip(DEMO_ITEMS, DEMO_BRANCHES, [], resolved),
      fullSizeWidth(1920),
    );
  const byId = (m: MapModel, id: string) => {
    const c = m.chapters.find((chapter) => chapter.id === id);
    if (c === undefined) throw new Error(`no heading ${id}`);
    return c;
  };
  const reader = (visited: number[], spoilers = false): MapReader => ({
    visited,
    playedRoutes: [],
    cursor: visited[visited.length - 1] ?? 0,
    spoilers,
  });

  it("draws a heading on a route's line at its item, between the stretch before and the one it opens", () => {
    const m = model();
    expect(m.chapters).toHaveLength(3);
    const r2 = byId(m, "part-r2");
    const pill2 = m.routes[routeKey(m, OUTER, 1)];
    expect(r2.y).toBe(pill2.y);
    expect(r2.y).not.toBe(m.bands[0].line);
    const before = m.runs.find((r) => r.start === 7);
    const opened = m.runs.find((r) => r.start === 8);
    expect(before?.end).toBe(7);
    expect(before?.x1).toBe(r2.x);
    expect(opened?.x0).toBe(r2.x + CHAPTER.w);
    expect(opened?.y).toBe(r2.y);
    // Route 1 carries the decision's own line on: its heading sits on it,
    // after the nested decision's join.
    const r1 = byId(m, "part-r1");
    expect(m.runs.find((r) => r.start === 6)?.x0).toBe(r1.x + CHAPTER.w);
    expect(r1.x).toBeGreaterThan(m.decisions[NESTED].x);
    // At a nested route's first item: right after its pill, on its line.
    const nest = byId(m, "nest");
    const pill = m.routes[routeKey(m, NESTED, 1)];
    expect(nest.y).toBe(pill.y);
    expect(nest.x).toBe(pill.x + MAP_GEOMETRY.routeW);
  });

  it("keeps two chapters with one label apart, each with its own heading", () => {
    const m = model();
    const marks = markMap(m, reader([0, 1, 2, 3, 4, 5, 6, 7, 8]));
    const keys = m.chapters
      .map((c, key) => ({ c, key }))
      .filter(({ c }) => c.label === "Part 3");
    expect(keys.map(({ c }) => c.id).sort()).toEqual(["part-r1", "part-r2"]);
    expect(keys.map(({ key }) => chapterText(m, marks, key))).toEqual([
      "Part 3",
      "Part 3",
    ]);
    expect(new Set(keys.map(({ c }) => `${c.x} ${c.y}`)).size).toBe(2);
  });

  it("reached once its start is seen, or once the item reading shows it after is", () => {
    const m = model();
    const key = (id: string) => m.chapters.findIndex((c) => c.id === id);
    // r2-start read: route 2's chapter at r2-end is what Space shows next.
    const marks = markMap(m, reader([0, 1, 7]));
    expect(marks.chapterReached[key("part-r2")]).toBe(true);
    expect(marks.chapterOpen[key("part-r2")]).toBe(true);
    expect(marks.chapterHidden[key("part-r2")]).toBe(false);
    // r1-end follows the nested decision's continuing route (nest-cont),
    // unread; nest-ret is a route's first item (a pick enters it).
    for (const id of ["part-r1", "nest"]) {
      expect(marks.chapterReached[key(id)]).toBe(false);
      expect(marks.chapterOpen[key(id)]).toBe(false);
      expect(chapterText(m, marks, key(id))).toBe("Chapter not reached");
      expect(jumpFor(m, marks, { kind: "chapter", key: key(id) })).toBeNull();
    }
    expect(markMap(m, reader([0, 1, 2, 3, 4])).chapterReached).toEqual(
      m.chapters.map((c) => c.id === "part-r1"),
    );
  });

  it("with Spoilers on every chapter opens, and a jump onto unseen content opens the routes around it", () => {
    const m = model();
    const key = m.chapters.findIndex((c) => c.id === "part-r1");
    const machine = demoMachine();
    const spoiled = markMap(m, { ...readerOf(machine), spoilers: true });
    expect(spoiled.chapterOpen).toEqual([true, true, true]);
    expect(spoiled.chapterReached[key]).toBe(false);
    expect(
      detailMarkup(m, spoiled).match(
        new RegExp(
          `<g class="map-node map-chapter map-reached" data-c="${key}"[^>]*tabindex="0"`,
        ),
      ),
    ).not.toBeNull();
    const jump = jumpFor(m, spoiled, { kind: "chapter", key });
    expect(jump).toEqual({ kind: "chapter", start: 6 });
    if (jump === null) throw new Error("inert");
    runJump(jump, opsFor(machine, m));
    expect(machine.getState().cursor).toBe(6);
    expect(machine.exportContext().stack).toEqual([
      { decision: OUTER, route: 0 },
    ]);
    machine.advance(); // route 1 is the continuing route: on to after-1
    expect(machine.getState().cursor).toBe(9);
  });
});

describe("reached from inside a route (docs/plan.md Phase 63 item 1b)", () => {
  // A decision whose `after` item is unseen is still reached once the
  // reader is inside it: a route of it entered, or a screen of one seen,
  // whatever led there (a chapter jump with Spoilers on, a `u` landing).
  it("a Spoilers jump into a nested route reaches its decision and the one enclosing it", () => {
    const resolved = resolveChapters({
      items: DEMO_ITEMS,
      branches: DEMO_BRANCHES,
      chapters: [{ id: "nest", label: "Coming back", start: "nest-ret" }],
    });
    const m = cutBands(
      layOutStrip(DEMO_ITEMS, DEMO_BRANCHES, [], resolved),
      fullSizeWidth(1920),
    );
    const machine = demoMachine();
    const before = markMap(m, { ...readerOf(machine), spoilers: true });
    expect(before.reached).toEqual([false, false]);
    const jump = jumpFor(m, before, { kind: "chapter", key: 0 });
    if (jump === null) throw new Error("inert");
    runJump(jump, opsFor(machine, m));
    expect(machine.getState().cursor).toBe(5);
    const reader = readerOf(machine);
    // Neither `after` item (decide, r1-nest) was seen.
    expect(reader.visited).not.toContain(1);
    expect(reader.visited).not.toContain(3);
    for (const spoilers of [false, true]) {
      const marks = markMap(m, { ...reader, spoilers });
      expect(marks.reached).toEqual([true, true]);
      expect(marks.hidden).toEqual([false, false]);
      const nestB = routeKey(m, NESTED, 1);
      expect(marks.routes[nestB]).not.toBe("unseen");
      expect(marks.lastPick[nestB]).toBe(true);
      expect(marks.routes[routeKey(m, OUTER, 0)]).toBe("partly");
      expect(marks.lastPick[routeKey(m, OUTER, 0)]).toBe(true);
      for (const d of [NESTED, OUTER]) {
        expect(
          jumpFor(m, marks, { kind: "decision", decision: d }),
        ).not.toBeNull();
        expect(
          describeTarget(m, marks, { kind: "decision", decision: d }).title,
        ).toBe(DEMO_BRANCHES[d].prompt);
      }
      expect(figuresMarkup(m, marks)).not.toContain(">?<");
    }
    // The click the map offers lands: the nested decision's choice screen.
    const open = jumpFor(m, markMap(m, reader), {
      kind: "decision",
      decision: NESTED,
    });
    if (open === null) throw new Error("inert");
    runJump(open, opsFor(machine, m));
    expect(machine.getState().choice?.decisionId).toBe("nested");
  });

  it("reached by an entered route alone, at any decision enclosing it too, never by nothing", () => {
    const m = demoModel();
    const none: MapReader = { visited: [], playedRoutes: [], cursor: 0 };
    expect(markMap(m, none).reached).toEqual([false, false]);
    expect(markMap(m, { ...none, spoilers: true }).reached).toEqual([
      false,
      false,
    ]);
    // The nested decision's route entered, nothing seen: the enclosing
    // decision too, and the machine opens both.
    expect(
      markMap(m, {
        ...none,
        playedRoutes: [{ decision: NESTED, routes: [0] }],
      }).reached,
    ).toEqual([true, true]);
    const machine = demoMachine();
    machine.importContext({
      ...machine.exportContext(),
      playedRoutes: [{ decision: NESTED, routes: [0] }],
    });
    expect(markMap(m, readerOf(machine)).reached).toEqual([true, true]);
    machine.showChoice(OUTER);
    expect(machine.getState().choice?.decisionId).toBe("outer");
    // Route 2 completed: the outer decision only; the nested one, in
    // route 1, stays not reached and hidden.
    const done = markMap(m, {
      ...none,
      completedRoutes: [{ decision: OUTER, routes: [1] }],
    });
    expect(done.reached).toEqual([false, true]);
    expect(done.hidden).toEqual([true, false]);
  });

  it("reaches every enclosing decision, at any depth, and no other; the machine opens each of them", () => {
    // d0 > d1 > d2 down the carrying-on routes; d3 is in d0's detour.
    const { items, branches } = synthetic(1, 3, 2);
    const m = buildMapModel(items, branches);
    const at = (id: string) => {
      const d = m.decisionById.get(id);
      if (d === undefined) throw new Error(`no decision ${id}`);
      return d;
    };
    const deepRoute = m.routes[routeKey(m, at("d2"), 0)];
    expect(items[deepRoute.startIndex].id).toBe(
      branches[at("d2")].routes[0].start,
    );
    const expected = m.decisionAt.map((_, d) =>
      ["d0", "d1", "d2"].some((id) => at(id) === d),
    );
    expect(expected.filter(Boolean)).toHaveLength(3);
    const none: MapReader = { visited: [], playedRoutes: [], cursor: 0 };
    const enteredOnly = markMap(m, {
      ...none,
      playedRoutes: [{ decision: at("d2"), routes: [0] }],
    });
    expect(enteredOnly.reached).toEqual(expected);
    expect(enteredOnly.hidden).toEqual(expected.map((r) => !r));
    // A real landing on the deep route's second screen, nothing before it
    // read: the map and the machine agree on every decision.
    const machine = createMachine({
      items,
      branches,
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });
    machine.enterAt(deepRoute.startIndex + 1);
    const landed = markMap(m, readerOf(machine));
    expect(landed.reached).toEqual(expected);
    m.decisionAt.forEach((_, d) => {
      machine.showChoice(d);
      expect(machine.getState().choice?.decisionId === branches[d].id).toBe(
        expected[d],
      );
    });
  });
});

describe("fitChapterLabel: a label cut to its heading's box", () => {
  it("keeps a label that fits, folding blanks", () => {
    expect(fitChapterLabel("Chapter 1")).toBe("Chapter 1");
    expect(fitChapterLabel("  Chapter \n 1 ")).toBe("Chapter 1");
  });

  it("cuts a long one at a character and ends it with an ellipsis", () => {
    const long = "Chapter 12: The long walk home through the hills";
    const cut = fitChapterLabel(long);
    expect(cut.endsWith("…")).toBe(true);
    expect(long.startsWith(cut.slice(0, -1))).toBe(true);
    expect(cut.length).toBeLessThan(long.length);
  });

  it("wide characters take a whole em each", () => {
    const wide = "第一章".repeat(10);
    const cut = fitChapterLabel(wide);
    const room =
      (CHAPTER.w - 2 * CHAPTER.lead - 2 * CHAPTER.pad) / CHAPTER.font;
    expect(Array.from(cut.slice(0, -1)).length).toBeLessThanOrEqual(
      Math.floor(room),
    );
    expect(cut.endsWith("…")).toBe(true);
  });
});

describe("spans holding decisions (docs/plan.md Phase 61 item 12)", () => {
  // intro d | a0 | b0 | c0 | s0 n x0 y0 s1 | k0 | join end
  //  0    1 | 2  | 3  | 4  | 5  6 7  8  9  | 10 | 11   12
  // `fork` off d: a and b going on to `scene`, c (continuing, joining at
  // join); `scene` (s0..s1) goes on into `coda` (k0, "continue"). `inside`
  // off n, inside `scene`: x going on to `coda`, y (continuing, joining at
  // s1).
  const ITEMS = [
    "intro",
    "d",
    "a0",
    "b0",
    "c0",
    "s0",
    "n",
    "x0",
    "y0",
    "s1",
    "k0",
    "join",
    "end",
  ].map(image);
  const branchesOf = (sceneFirst = true): Branch[] => {
    const scene = { id: "scene", start: "s0", end: "s1", then: "coda" };
    const coda = {
      id: "coda",
      start: "k0",
      end: "k0",
      result: "continue" as const,
    };
    return [
      {
        id: "fork",
        after: "d",
        prompt: "Which door?",
        routes: [
          { id: "a", label: "Left", start: "a0", end: "a0", then: "scene" },
          { id: "b", label: "Right", start: "b0", end: "b0", then: "scene" },
          { id: "c", label: "Stay", start: "c0", end: "c0" },
        ],
        continuingRoute: "c",
        continueAt: "join",
        // `scene` holds `inside`: so in `sharedHolding` (since 1.16.0),
        // with `coda` there too when it comes first.
        sharedHolding: sceneFirst ? [scene, coda] : [coda, scene],
      },
      {
        id: "inside",
        after: "n",
        prompt: "Wait or leave?",
        routes: [
          { id: "x", label: "Leave", start: "x0", end: "x0", then: "coda" },
          { id: "y", label: "Wait", start: "y0", end: "y0" },
        ],
        continuingRoute: "y",
        continueAt: "s1",
      },
    ];
  };
  const FORK = 0;
  const INSIDE = 1;
  const holdingMachine = () =>
    createMachine({
      items: ITEMS,
      branches: branchesOf(),
      settings: { ...DEFAULT_SETTINGS, playAllRoutes: false },
    });

  it("draws a decision a span holds inside the span's box, as one inside a route", () => {
    const model = buildMapModel(ITEMS, branchesOf());
    const [scene, coda] = model.spans;
    expect([scene.id, coda.id]).toEqual(["scene", "coda"]);
    const inside = model.decisionAt[INSIDE];
    if (inside === undefined) throw new Error("not drawn");
    // On the span's line, right of its box: its first stretch (s0..n),
    // the decision, its routes below, and the span's line on after its
    // join (s1).
    expect(inside.y).toBe(scene.y);
    expect(inside.x).toBeGreaterThan(scene.x);
    expect(runAt(model.runs, 5)?.y).toBe(scene.y);
    expect(runAt(model.runs, 9)?.y).toBe(scene.y);
    const y = model.routes[routeKey(model, INSIDE, 1)];
    expect(y.y).toBeGreaterThan(scene.y);
    expect(scene.endX).toBe(runAt(model.runs, 9)?.x1);
    // The next span goes below everything the first one holds.
    expect(coda.y).toBeGreaterThan(y.y);
  });

  it("feeds a span from a span's then and from a route inside a span, its box right of both", () => {
    const model = buildMapModel(ITEMS, branchesOf());
    const [scene, coda] = model.spans;
    expect(scene.outcome).toBe("shared");
    expect(scene.feeds).toBe(1);
    expect(coda.feeds).toBe(-1);
    const a = routeKey(model, FORK, 0);
    const b = routeKey(model, FORK, 1);
    const x = routeKey(model, INSIDE, 0);
    expect(scene.leads).toEqual([a, b]);
    // coda is reached by x directly and by a and b through scene.
    expect([...coda.leads].sort((p, q) => p - q)).toEqual(
      [a, b, x].sort((p, q) => p - q),
    );
    expect(model.routes[x].span).toBe(1);
    expect(coda.x).toBeGreaterThan(scene.endX);
    expect(coda.x).toBeGreaterThan(model.routes[x].endX);
    // A feed line leaves scene's end and one leaves x's, each turning down
    // to coda's row.
    const feeds = model.links.filter((l) => l.kind === "feed");
    for (const from of [scene, model.routes[x]])
      expect(feeds).toContainEqual(
        expect.objectContaining({ x0: from.endX, y0: from.y, y1: coda.y }),
      );
    // scene draws no line of its own to the join or an end mark.
    expect(
      model.links.some((l) => l.kind !== "feed" && l.x0 === scene.endX),
    ).toBe(false);
    expect(model.ends.some((e) => e.y === scene.y)).toBe(false);
  });

  it("lays a span fed from inside another out below it, whatever their order in shared", () => {
    const model = buildMapModel(ITEMS, branchesOf(false));
    const coda = model.spans.find((s) => s.id === "coda");
    const scene = model.spans.find((s) => s.id === "scene");
    if (coda === undefined || scene === undefined) throw new Error("unset");
    expect(coda.span).toBe(0);
    expect(scene.span).toBe(1);
    expect(coda.y).toBeGreaterThan(scene.y);
    expect(model.decisionAt[FORK]?.spans).toEqual([
      model.spans.indexOf(coda),
      model.spans.indexOf(scene),
    ]);
  });

  it("marks the spans played through a route that led in, and the held decision's routes as its own", () => {
    const model = buildMapModel(ITEMS, branchesOf());
    const m = holdingMachine();
    const marks = () => markMap(model, readerOf(m));
    m.advance();
    m.advance(); // fork's choice
    m.choose(0); // a0
    m.advance(); // s0: into scene
    m.advance(); // n
    m.advance(); // inside's choice
    expect(m.getState().choice?.decisionId).toBe("inside");
    m.choose(1); // y0
    m.advance(); // s1
    m.advance(); // k0: coda, by scene's then
    expect(m.getState().cursor).toBe(10);
    expect(marks().spans).toEqual(["played", "played"]);
    expect(marks().routes[routeKey(model, INSIDE, 1)]).toBe("played");
    expect(marks().routes[routeKey(model, INSIDE, 0)]).toBe("unseen");
    m.advance(); // coda continues: join
    expect(m.getState().cursor).toBe(11);
  });

  it("a click on a held decision's route picks it there, the span's lead route open around it", () => {
    const model = buildMapModel(ITEMS, branchesOf());
    const m = holdingMachine();
    m.advance();
    m.advance();
    m.choose(1); // b0
    m.advance(); // s0
    m.advance(); // n: inside reached
    const marks = markMap(model, readerOf(m));
    const key = routeKey(model, INSIDE, 0);
    const jump = jumpFor(model, marks, { kind: "route", key });
    if (jump === null) throw new Error("inert");
    runJump(jump, opsFor(m, model));
    expect(m.getState().cursor).toBe(7);
    expect(m.exportContext().stack).toEqual([
      { decision: FORK, route: 1 },
      { decision: INSIDE, route: 0 },
    ]);
  });

  it("keeps the span boxes and the decision inside whole at any band width", () => {
    const strip = layOutStrip(ITEMS, branchesOf());
    for (let width = 200; width <= 1400; width += 37) {
      const model = cutBands(strip, width);
      for (const span of model.spans) {
        const band = model.bands.find(
          (b) => span.y >= b.y0 && span.y <= b.y1 && span.x >= b.x0,
        );
        expect(band).toBeDefined();
        expect(span.x + MAP_GEOMETRY.routeW).toBeLessThanOrEqual(band?.x1 ?? 0);
      }
      const inside = model.decisionAt[INSIDE];
      expect(inside).toBeDefined();
    }
  });
});

describe("ways back over the top (docs/plan.md Phase 63 item 12e)", () => {
  const g = MAP_GEOMETRY;

  /**
   * Where one way back's lines cross another's, on the strip: a lane
   * through a climb or a drop, or a run along a row through a drop or
   * through a climb with no gap there (ways that share a lane, merged,
   * touch only at its ends). Counts in `gapped` the runs through a gap.
   */
  function crossings(strip: MapStrip, gapped = { n: 0 }): string[] {
    const eps = 0.5;
    const across: {
      i: number;
      y: number;
      x0: number;
      x1: number;
      lane: boolean;
    }[] = [];
    const down: {
      i: number;
      x: number;
      y0: number;
      y1: number;
      climb: boolean;
    }[] = [];
    strip.returns.forEach((r, i) => {
      across.push({
        i,
        y: r.ly,
        x0: r.lx,
        x1: r.box ? r.sx : r.cx,
        lane: true,
      });
      if (!r.box) {
        across.push({ i, y: r.sy, x0: r.sx, x1: r.cx, lane: false });
        down.push({ i, x: r.cx, y0: r.ly, y1: r.sy, climb: true });
      }
      if (r.head) down.push({ i, x: r.lx, y0: r.ly, y1: r.top, climb: false });
    });
    const out: string[] = [];
    for (const h of across)
      for (const v of down) {
        if (h.i === v.i) continue;
        const a = strip.returns[h.i];
        const b = strip.returns[v.i];
        if (a.target === b.target && a.ly === b.ly) continue;
        if (
          v.x > h.x0 + eps &&
          v.x < h.x1 - eps &&
          h.y > v.y0 + eps &&
          h.y < v.y1 - eps
        ) {
          if (!h.lane && v.climb && b.hops.includes(h.y)) gapped.n += 1;
          else
            out.push(`way ${h.i} at y ${h.y} through way ${v.i} at x ${v.x}`);
        }
      }
    return out;
  }

  /**
   * What a climb or a drop must not run through: every node, pill and box
   * (a way's own drop ends on its node's top), join dot and end mark.
   */
  function solidsOf(strip: MapStrip) {
    const out: {
      what: string;
      x0: number;
      x1: number;
      y0: number;
      y1: number;
    }[] = [];
    for (const n of strip.nodes)
      out.push({
        what: `node ${n.index}`,
        x0: n.x,
        x1: n.x + g.decW,
        y0: n.y - g.decH / 2,
        y1: n.y + g.decH / 2,
      });
    for (const r of [...strip.routes, ...strip.spans])
      out.push({
        what: `pill at ${r.x},${r.y}`,
        x0: r.x,
        x1: r.x + g.routeW,
        y0: r.y - g.routeH / 2,
        y1: r.y + g.routeH / 2,
      });
    // Only a join drawn as a dot (Phase 63 item 12g): a single line runs
    // straight through one with none, and a climb may cross it there.
    for (const p of strip.joins.filter((j) => j.dot !== false))
      out.push({
        what: "join",
        x0: p.x - 5,
        x1: p.x + 5,
        y0: p.y - 5,
        y1: p.y + 5,
      });
    for (const p of strip.ends)
      out.push({
        what: "end",
        x0: p.x - 7,
        x1: p.x + 7,
        y0: p.y - 7,
        y1: p.y + 7,
      });
    return out;
  }

  /** The forward lines' straight runs along their rows, on the strip. */
  function forwardRows(strip: MapStrip) {
    const out: { x0: number; x1: number; y: number }[] = strip.runs.map(
      (r) => ({ x0: r.x0, x1: r.x1, y: r.y }),
    );
    for (const l of strip.links)
      if (l.kind === "join")
        out.push({ x0: l.ax, x1: l.ay === l.by ? l.bx : l.bx - 24, y: l.ay });
      else if (l.kind === "feed")
        out.push({
          x0: l.ax,
          x1: l.ay === l.by ? l.bx : l.mx - g.gap / 2,
          y: l.ay,
        });
    return out;
  }

  /**
   * Every way back on `strip` lands on its node's top, between its round
   * ends; its climb and drop run through nothing solid, and its climb has
   * a gap wherever a forward line crosses it. Returns how many crossings
   * it checked.
   */
  function expectWaysSound(
    strip: MapStrip,
    at: string,
    gapped = { n: 0 },
  ): number {
    expect(crossings(strip, gapped), at).toEqual([]);
    const solids = solidsOf(strip);
    const rows = forwardRows(strip);
    let hops = 0;
    strip.returns.forEach((r, i) => {
      const where = `${at}, way ${i}`;
      const node = strip.nodes.find((n) => n.index === r.target);
      if (node === undefined) throw new Error(`${where}: no node`);
      if (r.head) {
        expect(r.top, where).toBe(node.y - g.decH / 2);
        expect(r.lx, where).toBeGreaterThanOrEqual(node.x + g.decH / 2);
        expect(r.lx, where).toBeLessThanOrEqual(node.x + g.decW - g.decH / 2);
      }
      expect(r.ly, where).toBeLessThan(node.y - g.decH / 2 - RETURN_HEAD.len);
      const columns = [
        ...(r.box ? [] : [{ x: r.cx, y0: r.ly, y1: r.sy }]),
        ...(r.head ? [{ x: r.lx, y0: r.ly, y1: r.top }] : []),
      ];
      for (const c of columns)
        for (const s of solids)
          if (c.x > s.x0 && c.x < s.x1)
            expect(
              c.y1 <= s.y0 + 0.5 || c.y0 >= s.y1 - 0.5,
              `${where}: x ${c.x} from ${c.y0} to ${c.y1} through ${s.what}`,
            ).toBe(true);
      // Its lane runs through nothing solid but a between-only span's box
      // on it.
      const x1 = r.box ? r.sx : r.cx;
      for (const sol of solids)
        if (sol.x1 > r.lx && sol.x0 < x1 && sol.y0 < r.ly && sol.y1 > r.ly)
          expect(
            strip.spans.some((sp) => sp.y === r.ly && sp.x === sol.x0),
            `${where}: its lane at ${r.ly} through ${sol.what}`,
          ).toBe(true);
      if (r.box) return;
      for (const row of rows)
        if (
          row.x0 < r.cx - 0.5 &&
          row.x1 > r.cx + 0.5 &&
          row.y > r.ly + RETURN.r &&
          row.y < r.sy - RETURN.r
        ) {
          hops += 1;
          expect(r.hops, `${where}: a gap at ${row.y}`).toContain(row.y);
        }
      if (!r.fork) return;
      // Phase 63 item 12f: a fork peels off its line, a peel's width left
      // of its climb, which it shares with every fork to its choice (they
      // merge once, above the lines); no gap of any climb sits on a peel.
      expect(r.sx, `${where}: its peel`).toBe(r.cx - FORK_PEEL.w);
      for (const other of strip.returns)
        if (other.fork && other.target === r.target)
          expect(other.cx, `${where}: one climb`).toBe(r.cx);
      strip.returns.forEach((o, j) => {
        for (const h of o.box ? [] : o.hops)
          expect(
            o.cx > r.sx - RETURN.hop &&
              o.cx < r.cx - 0.5 &&
              h > r.sy - FORK_PEEL.h - RETURN.hop &&
              h < r.sy + RETURN.hop,
            `${where}: way ${j}'s gap at ${o.cx},${h} on the peel`,
          ).toBe(false);
      });
    });
    return hops;
  }

  it("peels a between span's forks off their lines on a curve, merging them above each upper line into one climb that keeps its gaps where it crosses those lines (Phase 63 item 12f)", () => {
    // lead ask | a | b | c | g | after: three routes going on to `gap`.
    const items = ["lead", "ask", "a", "b", "c", "g", "after"].map(image);
    const branches: Branch[] = [
      {
        id: "first",
        after: "ask",
        prompt: "Which path first?",
        routes: ["a", "b", "c"].map((id) => ({
          id,
          label: id.toUpperCase(),
          start: id,
          end: id,
          then: "gap",
        })),
        shared: [{ id: "gap", start: "g", end: "g", between: true }],
      },
    ];
    const model = buildMapModel(items, branches);
    const join = model.joins[0];
    const ys = model.routes.map((r) => r.y);
    expect(ys[0]).toBeLessThan(ys[1]);
    expect(ys[1]).toBeLessThan(ys[2]);
    const climbs = [0, 1, 2].map((key) => {
      expect(model.returns[key].fork).toBe(true);
      const route = model.routes[key];
      const climb = wayLinks(model, key).find(
        (l) => l.kind === "return" && l.y1 === route.y && l.y0 < l.y1,
      );
      if (climb === undefined) throw new Error(`no climb from ${key}`);
      return { route, climb, cx: climb.x1 };
    });
    // One climb column for all three, left of the join.
    const cx = climbs[0].cx;
    expect(climbs.map((c) => c.cx)).toEqual([cx, cx, cx]);
    expect(cx).toBeLessThan(join.x);
    for (const { route, climb } of climbs) {
      // The peel starts on the route's own line, past its end, heading
      // along it (its control point on the line: a horizontal tangent),
      // and ends heading straight up, a peel's height above the line.
      expect(climb.x0).toBe(cx - FORK_PEEL.w);
      expect(climb.x0).toBeGreaterThan(route.endX);
      expect(
        climb.d.startsWith(
          `M${cx - FORK_PEEL.w} ${route.y}Q${cx} ${route.y} ${cx} ${route.y - FORK_PEEL.h}V`,
        ),
      ).toBe(true);
      // Nothing of it runs along the line before the peel.
      expect(
        wayLinks(model, model.routes.indexOf(route)).filter(
          (l) => l.y0 === route.y && l.y1 === route.y,
        ),
      ).toEqual([]);
    }
    // A peel meets the climbs from below above its line, clear of the gap
    // they keep where they cross that line.
    expect(FORK_PEEL.h).toBeGreaterThan(RETURN.hop + 2 * RETURN.stroke);
    const gap = (y: number) => `V${y + RETURN.hop}M${cx} ${y - RETURN.hop}V`;
    // C's climb crosses A's and B's lines, B's A's, A's none.
    expect(climbs[2].climb.d).toContain(gap(ys[0]));
    expect(climbs[2].climb.d).toContain(gap(ys[1]));
    expect(climbs[1].climb.d).toContain(gap(ys[0]));
    expect(climbs[1].climb.d).not.toContain(gap(ys[1]));
    expect(climbs[0].climb.d).not.toMatch(/\dM/);
    // No gap at a fork: none on the row a peel leaves from, but crossing
    // that row in the shared climb a peel's width right of where it leaves.
    for (const { route, climb } of climbs)
      for (const other of climbs)
        if (other.climb.d.includes(gap(route.y)))
          expect(other.cx - climb.x0).toBe(FORK_PEEL.w);
    expect(expectWaysSound(layOutStrip(items, branches), "A, B, C")).toBe(3);
  });

  it("draws a return route from its end over the top onto its choice's node; ways back to one choice share a lane", () => {
    // lead ask | a | b | c | after
    const items = ["lead", "ask", "a", "b", "c", "after"].map(image);
    const branches: Branch[] = [
      {
        id: "ask",
        after: "ask",
        prompt: "Which?",
        routes: [
          { id: "a", label: "A", start: "a", end: "a", result: "return" },
          { id: "b", label: "B", start: "b", end: "b", result: "return" },
          { id: "c", label: "C", start: "c", end: "c" },
        ],
        continuingRoute: "c",
        continueAt: "after",
      },
    ];
    const model = buildMapModel(items, branches);
    expect(model.returns.map((w) => [w.target, w.of, w.head])).toEqual([
      [0, { kind: "route", key: 0 }, true],
      [0, { kind: "route", key: 1 }, true],
    ]);
    for (const key of [0, 1]) {
      const route = model.routes[key];
      expect(route.outcome).toBe("returns");
      expectWayBack(model, key, route.endX, route.y);
    }
    // One lane, one landing: B's climb and A's merge into it.
    expect(laneY(model, 0)).toBe(laneY(model, 1));
    const heads = model.links.filter((l) => l.kind === "head");
    expect(new Set(heads.map((h) => h.d)).size).toBe(1);
    // Only C goes into the join.
    expect(
      model.links.filter((l) => l.kind === "join").map((l) => l.of),
    ).toEqual([{ kind: "route", key: 2 }]);
    // The map grows above the choice for the lane: nothing is drawn above
    // it, and the band holds it.
    expect(model.bounds.y0).toBeLessThanOrEqual(laneY(model, 0));
    expect(model.bands[0].y0).toBeLessThanOrEqual(
      laneY(model, 0) - RETURN.stroke,
    );
    expect(expectWaysSound(layOutStrip(items, branches), "A and B")).toBe(0);
  });

  it("rides a nested choice's way back on a lower lane than its enclosing choice's, hopping its sibling's line (the demo's 1b)", () => {
    // The demo's shape with route 2 going back to the outer choice too.
    const branches = DEMO_BRANCHES.map((b) =>
      b.id !== "outer"
        ? b
        : {
            ...b,
            routes: b.routes.map((r) =>
              r.id === "route2" ? { ...r, result: "return" as const } : r,
            ),
          },
    );
    const model = buildMapModel(DEMO_ITEMS, branches);
    const nested = model.decisionAt[NESTED];
    if (nested === undefined) throw new Error("unset");
    const ways = model.returns.map((w) => w.target);
    expect(ways.sort()).toEqual([NESTED, OUTER]);
    const inner = model.returns.findIndex((w) => w.target === NESTED);
    const outer = model.returns.findIndex((w) => w.target === OUTER);
    const b1 = model.routes[routeKey(model, NESTED, 1)];
    const r2 = model.routes[routeKey(model, OUTER, 1)];
    expectWayBack(model, inner, b1.endX, b1.y);
    expectWayBack(model, outer, r2.endX, r2.y);
    // Lower: the nested choice's lane under the enclosing one's.
    expect(laneY(model, inner)).toBeGreaterThan(laneY(model, outer));
    // 1b's climb has a gap where 1a's line crosses it, on 1a's row.
    const a1 = model.routes[routeKey(model, NESTED, 0)];
    const climb = wayLinks(model, inner).find(
      (l) => l.kind === "return" && l.y1 === b1.y && l.y0 < b1.y,
    );
    expect(climb?.d).toContain(
      `V${a1.y + RETURN.hop}M${climb?.x1} ${a1.y - RETURN.hop}V`,
    );
    expect(
      expectWaysSound(layOutStrip(DEMO_ITEMS, branches), "demo"),
    ).toBeGreaterThan(0);
  });

  it("draws a returnTo route two choices out onto that choice's node, its lane over the lanes in between", () => {
    // lead a-ask | b-ask | c-ask c-go | c-back | b-two | a-two | after
    const items = [
      "lead",
      "a-ask",
      "b-ask",
      "c-ask",
      "c-go",
      "c-back",
      "b-two",
      "a-two",
      "after",
    ].map(image);
    const branches: Branch[] = [
      {
        id: "a",
        after: "a-ask",
        prompt: "A?",
        routes: [
          {
            id: "a1",
            label: "A1",
            start: "b-ask",
            end: "b-two",
            result: "continue",
          },
          { id: "a2", label: "A2", start: "a-two", end: "a-two" },
        ],
        continuingRoute: "a2",
        continueAt: "after",
      },
      {
        id: "b",
        after: "b-ask",
        prompt: "B?",
        routes: [
          {
            id: "b1",
            label: "B1",
            start: "c-ask",
            end: "c-back",
            result: "return",
          },
          { id: "b2", label: "B2", start: "b-two", end: "b-two" },
        ],
      },
      {
        id: "c",
        after: "c-ask",
        prompt: "C?",
        routes: [
          { id: "go", label: "Go", start: "c-go", end: "c-go" },
          {
            id: "back",
            label: "Back",
            start: "c-back",
            end: "c-back",
            result: "return",
            returnTo: "a",
          },
        ],
      },
    ];
    const model = buildMapModel(items, branches);
    const back = model.routes[routeKey(model, 2, 1)];
    const deep = model.returns.findIndex(
      (w) => w.of.kind === "route" && model.routes[w.of.key] === back,
    );
    expect(model.returns[deep]).toEqual({
      target: 0,
      of: { kind: "route", key: model.routes.indexOf(back) },
      fork: false,
      box: false,
      head: true,
    });
    expectWayBack(model, deep, back.endX, back.y);
    // B1 goes back to B: its lane lower than the way two choices out.
    const toB = model.returns.findIndex((w) => w.target === 1);
    expect(toB).toBeGreaterThanOrEqual(0);
    expect(laneY(model, toB)).toBeGreaterThan(laneY(model, deep));
    expect(
      expectWaysSound(layOutStrip(items, branches), "two out"),
    ).toBeGreaterThan(0);
  });

  it("never crosses one way back with another, runs none through a node, and gaps every forward line it crosses, on 400 generated stories", () => {
    const rand = seeded(1203);
    const between = seeded(1204);
    const back = seeded(1205);
    const coverage = newCoverage();
    let ways = 0;
    let hops = 0;
    let boxes = 0;
    let forks = 0;
    let deep = 0;
    const gapped = { n: 0 };
    for (let n = 0; n < 400; n += 1) {
      const manifest = generate(rand, coverage, between, back);
      const strip = layOutStrip(manifest.items, manifest.branches ?? []);
      hops += expectWaysSound(
        strip,
        `story ${n}: ${JSON.stringify(manifest)}`,
        gapped,
      );
      ways += strip.returns.length;
      boxes += strip.returns.filter((r) => r.box).length;
      forks += strip.returns.filter((r) => r.fork).length;
      const at = new Map(strip.nodes.map((d) => [d.index, d]));
      for (const r of strip.returns)
        if (r.of.kind === "route") {
          const holder = strip.routes[r.of.key].decision;
          if (at.get(holder)?.parent !== r.target && holder !== r.target)
            deep += 1;
        }
    }
    expect(ways).toBeGreaterThan(400);
    expect(hops).toBeGreaterThan(100);
    expect(boxes).toBeGreaterThan(10);
    expect(deep).toBeGreaterThan(5);
    // Ways leaving from inside an enclosing way back run through its climb
    // at a gap.
    expect(gapped.n).toBeGreaterThan(0);
    expect(forks).toBeGreaterThan(20);
  });

  it("lights a route's whole path on hover: its line, what is nested in it, the span it goes on to, both ways after a fork, its join", () => {
    // The between case: A and B both go on into the between-only span.
    const items = ["lead", "ask", "a0", "a1", "b0", "g0", "g1", "after"].map(
      image,
    );
    const branches: Branch[] = [
      {
        id: "first",
        after: "ask",
        prompt: "Which path first?",
        routes: [
          { id: "a", label: "A", start: "a0", end: "a1", then: "gap" },
          { id: "b", label: "B", start: "b0", end: "b0", then: "gap" },
        ],
        shared: [{ id: "gap", start: "g0", end: "g1", between: true }],
      },
    ];
    const model = buildMapModel(items, branches);
    const lit = litPath(model, { kind: "route", key: 0 });
    if (lit === null) throw new Error("unlit");
    expect([...lit.routes]).toEqual([0]);
    expect([...lit.spans]).toEqual([0]);
    // A's fork and the span's way on from its box; not B's.
    expect([...lit.returns].sort()).toEqual([0, 2]);
    expect([...lit.joins]).toEqual([0]);
    expect([...lit.decisions]).toEqual([]);
    // A's stretch (a0..a1), the span's (g0..g1) and, on from the join
    // its forward line runs into, the main line's after it to the story's
    // end (Phase 63 item 12g); not B's or the main line before.
    expect(
      [...lit.runs].map((k) => [model.runs[k].start, model.runs[k].end]),
    ).toEqual([
      [2, 3],
      [5, 6],
      [7, 7],
    ]);
    // The choice node lights all of it; the span its own line and way.
    const all = litPath(model, { kind: "decision", decision: 0 });
    expect([...(all?.routes ?? [])].sort()).toEqual([0, 1]);
    expect([...(all?.returns ?? [])].sort()).toEqual([0, 1, 2]);
    expect([...(all?.decisions ?? [])]).toEqual([0]);
    const span = litPath(model, { kind: "span", key: 0 });
    expect([...(span?.routes ?? [])]).toEqual([]);
    expect([...(span?.returns ?? [])]).toEqual([2]);
    expect(litPath(model, { kind: "chapter", key: 0 })).toBeNull();
    // The overlay draws only that: A's fork and the box's way and head,
    // A's pill in its hover look, no start dot, no B.
    const marks = markMap(model, {
      visited: [0, 1],
      playedRoutes: [],
      cursor: 1,
    });
    const overlay = litMarkup(model, marks, null, "groups", {
      kind: "route",
      key: 0,
    });
    if (overlay === null) throw new Error("no overlay");
    const ds = (i: number) => wayLinks(model, i).map((l) => l.d);
    for (const d of [...ds(0), ...ds(2)]) expect(overlay.tree).toContain(d);
    for (const d of ds(1).filter((d) => !ds(0).includes(d)))
      expect(overlay.tree).not.toContain(d);
    expect(overlay.tree).toContain("map-hot");
    expect(overlay.tree).not.toContain("tabindex");
    expect(overlay.labels).toContain('data-pill="0"');
    expect(overlay.labels).not.toContain('data-pill="1"');
    const s = model.start;
    expect(overlay.tree).not.toContain(`M${s.x - 6} ${s.y}`);
  });

  it("lights a nested choice with its routes and their ways back when its enclosing route is lit (the demo)", () => {
    const model = demoModel();
    const r1 = routeKey(model, OUTER, 0);
    const lit = litPath(model, { kind: "route", key: r1 });
    if (lit === null) throw new Error("unlit");
    expect([...lit.decisions]).toEqual([NESTED]);
    expect([...lit.routes].sort()).toEqual(
      [r1, routeKey(model, NESTED, 0), routeKey(model, NESTED, 1)].sort(),
    );
    expect([...lit.returns]).toEqual([0]);
    expect([...lit.joins].sort()).toEqual([NESTED, OUTER].sort());
    // Route 2, an ending, lights only itself and its end mark.
    const r2 = litPath(model, {
      kind: "route",
      key: routeKey(model, OUTER, 1),
    });
    expect([...(r2?.returns ?? [])]).toEqual([]);
    expect(r2?.ends.size).toBe(1);
  });
});

describe("join dots only where lines meet; the hover lights to the next turn (docs/plan.md Phase 63 item 12g)", () => {
  // lead ask | a | b | after1 after2
  // 0    1   | 2 | 3 | 4      5
  const ITEMS = ["lead", "ask", "a", "b", "after1", "after2"].map(image);
  const choice = (aResult?: Route["result"], bResult?: Route["result"]) =>
    [
      {
        id: "d",
        after: "ask",
        prompt: "Which?",
        routes: [
          { id: "a", label: "A", start: "a", end: "a", result: aResult },
          { id: "b", label: "B", start: "b", end: "b", result: bResult },
        ],
        continuingRoute: aResult === "ending" ? "b" : "a",
        continueAt: "after1",
      },
    ] as Branch[];
  const runOf = (model: MapModel | MapStrip, start: number) => {
    const at = model.runs.findIndex((r) => r.start === start);
    if (at < 0) throw new Error(`no run at ${start}`);
    return at;
  };

  it("draws no dot where a single line runs straight on, and counts the stretches either side as one", () => {
    // A goes on, B comes back: A's line is the only one into the join.
    const strip = layOutStrip(ITEMS, choice(undefined, "return"));
    expect(strip.joins).toHaveLength(1);
    expect(strip.joins[0].dot).toBe(false);
    const a = strip.runs[runOf(strip, 2)];
    const after = strip.runs[runOf(strip, 4)];
    expect(after.count).toBeNull();
    expect(a.count?.screens).toBe(3);
    expect(a.count?.bookmarks).toBe(0);
    expect(a.count?.runs).toEqual([runOf(strip, 2), runOf(strip, 4)]);
    // Centred on the two together, the join between included (B's way
    // back climbs right of A's end, clear of it).
    const mid = (a.x0 + after.x1) / 2;
    expect(Math.abs((a.count?.x ?? 0) - mid)).toBeLessThan(20);
    for (const w of strip.returns)
      expect(Math.abs(w.cx - (a.count?.x ?? 0))).toBeGreaterThanOrEqual(
        RETURN.clear + 4,
      );
    const model = cutBands(strip, fullSizeWidth(1920));
    expect(model.joins).toHaveLength(0);
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const lines = linesMarkup(model, marks);
    // The start dot only.
    expect(lines.match(/a5 5 /g)).toBeNull();
    const counts = [
      ...labelsMarkup(model, marks).matchAll(
        /<text class="map-count" x="([-\d.]+)" y="[-\d.]+">([^<]*)</g,
      ),
    ].map((m) => m[2]);
    // lead..ask, A and after together, B.
    expect(counts.sort()).toEqual(["1", "2", "3"]);
  });

  it("draws the dot and keeps the counts apart where two lines arrive", () => {
    const strip = layOutStrip(ITEMS, choice(undefined, "continue"));
    expect(strip.joins[0].dot).toBe(true);
    const a = strip.runs[runOf(strip, 2)];
    const after = strip.runs[runOf(strip, 4)];
    expect(a.count?.screens).toBe(1);
    expect(after.count?.screens).toBe(2);
    expect(after.count?.x).toBe((after.x0 + after.x1) / 2);
    const model = cutBands(strip, fullSizeWidth(1920));
    expect(model.joins).toHaveLength(1);
    expect(model.joinOwners).toEqual([0]);
  });

  it("draws no dot for a single line turning up into the join, but keeps its counts on their own rows", () => {
    // A ends, B goes on: B's line turns up from the row below.
    const strip = layOutStrip(ITEMS, choice("ending", undefined));
    expect(strip.joins[0].dot).toBe(false);
    expect(strip.runs[runOf(strip, 3)].count?.screens).toBe(1);
    expect(strip.runs[runOf(strip, 4)].count?.screens).toBe(2);
  });

  it("keeps the dot where no line arrives: it starts the line carrying on", () => {
    // A pure choice whose routes both go back: the line past its region
    // starts at the join.
    const branches: Branch[] = [
      {
        id: "d",
        after: "ask",
        prompt: "Which?",
        routes: [
          { id: "a", label: "A", start: "a", end: "a", result: "return" },
          { id: "b", label: "B", start: "b", end: "b", result: "return" },
        ],
      },
    ];
    const strip = layOutStrip(ITEMS, branches);
    expect(strip.joins).toHaveLength(1);
    expect(strip.joins[0].dot).toBe(true);
  });

  it("starts a new count at a chapter heading after the join, and sums bookmarks under the first card", () => {
    const chapters = resolveChapters({
      items: ITEMS,
      chapters: [
        { id: "c1", label: "One", start: "lead" },
        { id: "c2", label: "Two", start: "after1" },
      ],
    });
    const headed = layOutStrip(
      ITEMS,
      choice(undefined, "return"),
      [],
      chapters,
    );
    expect(headed.runs[runOf(headed, 2)].count?.screens).toBe(1);
    expect(headed.runs[runOf(headed, 4)].count?.screens).toBe(2);
    // A card on after2: the count says A and after together, under it.
    const carded = layOutStrip(ITEMS, choice(undefined, "return"), [5]);
    const after = carded.runs[runOf(carded, 4)];
    expect(carded.runs[runOf(carded, 2)].count).toBeNull();
    expect(after.count).toEqual({
      x: after.x0 + CARD.inset,
      screens: 3,
      bookmarks: 1,
      runs: [runOf(carded, 2), runOf(carded, 4)],
    });
  });

  it("chains through nested joins (the demo's 1a, then route 1 into the outer join) and never lets a band cut through the count", () => {
    const strip = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    // Both joins have a single line arriving: no dots.
    expect(strip.joins.map((j) => j.dot)).toEqual([false, false]);
    // 1a (4), r1-end (6) and the main line after (9, 10): one count.
    const first = strip.runs[runOf(strip, 4)];
    expect(first.count?.screens).toBe(4);
    expect(first.count?.runs).toEqual([
      runOf(strip, 4),
      runOf(strip, 6),
      runOf(strip, 9),
    ]);
    const at = first.count?.x ?? 0;
    for (let i = 0; i < strip.windows.length; i += 2)
      expect(strip.windows[i + 1] < at - 4 || strip.windows[i] > at + 4).toBe(
        true,
      );
  });

  it("keeps every count line clear of the ways back's climbs on 400 generated stories", () => {
    const rand = seeded(1203);
    const between = seeded(1204);
    const back = seeded(1205);
    const coverage = newCoverage();
    let merged = 0;
    let dots = 0;
    let bare = 0;
    for (let n = 0; n < 400; n += 1) {
      const manifest = generate(rand, coverage, between, back);
      const strip = layOutStrip(manifest.items, manifest.branches ?? []);
      for (const run of strip.runs) {
        const c = run.count;
        if (c === null || c.bookmarks > 0) continue;
        if (c.runs.length > 1) merged += 1;
        const half = (String(c.screens).length * 0.62 * 12) / 2;
        for (const w of strip.returns) {
          if (w.box || !(w.ly < run.y && w.sy >= run.y)) continue;
          expect(
            Math.abs(w.cx - c.x),
            `story ${n}: count at ${c.x},${run.y} by climb ${w.cx}`,
          ).toBeGreaterThanOrEqual(half);
        }
      }
      // A dot exactly where two or more join lines (or none) arrive.
      strip.joins.forEach((j) => {
        const arriving = strip.links.filter(
          (l) =>
            l.kind === "join" &&
            l.of !== undefined &&
            l.of.kind !== "return" &&
            (l.of.kind === "route"
              ? strip.routes[l.of.key].decision
              : strip.spans[l.of.key].decision) === j.of,
        ).length;
        expect(j.dot).toBe(arriving !== 1);
        if (j.dot) dots += 1;
        else bare += 1;
      });
      // Every stretch counted once.
      const counted = strip.runs.flatMap((r) => r.count?.runs ?? []);
      expect(counted.sort((a, b) => a - b)).toEqual(
        strip.runs.map((_, i) => i),
      );
    }
    expect(merged).toBeGreaterThan(50);
    expect(dots).toBeGreaterThan(50);
    expect(bare).toBeGreaterThan(50);
  });

  it("lights a route on to the next choice's node, not its routes", () => {
    // lead ask | a | b | mid ask2 | c | d | tail
    const items = [
      "lead",
      "ask",
      "a",
      "b",
      "mid",
      "ask2",
      "c",
      "d",
      "tail",
    ].map(image);
    const branches: Branch[] = [
      ...choice(undefined, "continue").map((b) => ({
        ...b,
        continueAt: "mid",
      })),
      {
        id: "e",
        after: "ask2",
        prompt: "Again?",
        routes: [
          { id: "c", label: "C", start: "c", end: "c" },
          { id: "d", label: "D", start: "d", end: "d", result: "ending" },
        ],
        continuingRoute: "c",
        continueAt: "tail",
      },
    ];
    const model = buildMapModel(items, branches);
    const lit = litPath(model, { kind: "route", key: routeKey(model, 0, 0) });
    if (lit === null) throw new Error("unlit");
    expect([...lit.decisions]).toEqual([1]);
    expect([...lit.routes]).toEqual([routeKey(model, 0, 0)]);
    expect([...lit.joins]).toEqual([0]);
    expect(
      [...lit.runs].map((k) => model.runs[k].start).sort((a, b) => a - b),
    ).toEqual([2, 4]);
    expect(lit.ends.size).toBe(0);
    // The overlay draws the next node, but none of its pills.
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const overlay = litMarkup(model, marks, null, "groups", {
      kind: "route",
      key: routeKey(model, 0, 0),
    });
    expect(overlay?.labels).toContain(`data-pill="${routeKey(model, 0, 0)}"`);
    expect(overlay?.labels).not.toContain(
      `data-pill="${routeKey(model, 1, 0)}"`,
    );
  });

  it("lights the demo's route 1 through both joins to the story's end mark, and an ending or a way back stops there", () => {
    const model = demoModel();
    const r1 = routeKey(model, OUTER, 0);
    const lit = litPath(model, { kind: "route", key: r1 });
    if (lit === null) throw new Error("unlit");
    expect([...lit.ends]).toEqual([model.endOwners.indexOf(null)]);
    expect(
      [...lit.runs].map((k) => model.runs[k].start).sort((a, b) => a - b),
    ).toEqual([2, 4, 5, 6, 9]);
    // 1b: its own line and its way back to the arrowhead, nothing on.
    const back = litPath(model, {
      kind: "route",
      key: routeKey(model, NESTED, 1),
    });
    expect([...(back?.returns ?? [])]).toEqual([0]);
    expect(back?.joins.size).toBe(0);
    expect(back?.ends.size).toBe(0);
    expect([...(back?.runs ?? [])].map((k) => model.runs[k].start)).toEqual([
      5,
    ]);
    // 1a: on through its join and the rest of route 1 (route 1's line
    // into the outer join, as a tail, not its pill), to the story's end.
    const on = litPath(model, {
      kind: "route",
      key: routeKey(model, NESTED, 0),
    });
    if (on === null) throw new Error("unlit");
    expect([...on.routes]).toEqual([routeKey(model, NESTED, 0)]);
    expect([...on.tails.routes]).toEqual([r1]);
    expect([...on.joins].sort()).toEqual([NESTED, OUTER].sort());
    expect(
      [...on.runs].map((k) => model.runs[k].start).sort((a, b) => a - b),
    ).toEqual([4, 6, 9]);
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const overlay = litMarkup(model, marks, null, "groups", {
      kind: "route",
      key: routeKey(model, NESTED, 0),
    });
    const r1Join = model.links.find(
      (l) => l.kind === "join" && l.of?.kind === "route" && l.of.key === r1,
    );
    const r1Branch = model.links.find(
      (l) => l.kind === "branch" && l.of?.kind === "route" && l.of.key === r1,
    );
    // Route 1's line into the outer join, which has no dot: lit in the
    // look of its last stretch (Phase 63 item 12h).
    if (r1Join === undefined) throw new Error("no join line");
    expect(r1Join.run).toBe(runOf(model, 6));
    expect(
      covers(
        /class="map-run map-run-unseen" d="([^"]*)"/.exec(
          overlay?.tree ?? "",
        )?.[1] ?? "",
        r1Join.x0,
        r1Join.x1,
        r1Join.y0,
      ),
    ).toBe(true);
    expect(overlay?.tree).not.toContain(r1Branch?.d ?? "none");
    // Route 2, an ending: its end mark.
    const r2 = litPath(model, {
      kind: "route",
      key: routeKey(model, OUTER, 1),
    });
    expect(r2?.joins.size).toBe(0);
    expect([...(r2?.ends ?? [])]).toEqual([
      model.endOwners.findIndex(
        (of) => of?.kind === "route" && of.key === routeKey(model, OUTER, 1),
      ),
    ]);
  });

  it("follows the lit line across a band cut onto the next band", () => {
    const strip = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    // Cut inside the main line's last stretch (after-1..after-2).
    const tail = strip.runs[runOf(strip, 9)];
    let cut = -1;
    for (let i = 0; i < strip.windows.length; i += 2)
      if (strip.windows[i] < tail.x1 && strip.windows[i + 1] > tail.x0 + 1) {
        cut = Math.max(strip.windows[i], tail.x0 + 1);
        break;
      }
    if (cut < 0) throw new Error("no window in the tail");
    const model = cutBands(strip, cut + 0.01 + 2 * MAP_GEOMETRY.pad);
    expect(model.bands.length).toBeGreaterThan(1);
    const key = runOf(model, 9);
    expect(model.runs[key].pieces.length).toBeGreaterThan(1);
    const lit = litPath(model, {
      kind: "route",
      key: routeKey(model, OUTER, 0),
    });
    if (lit === null) throw new Error("unlit");
    expect(lit.runs.has(key)).toBe(true);
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const lines = linesMarkup(model, marks, null, lit);
    const last = model.runs[key].pieces[model.runs[key].pieces.length - 1];
    // The piece in the later band, its in tick and the story's end mark.
    expect(lines).toContain(`M${last.x0} ${last.y}H${last.x1}`);
    const tick = model.ticks.find(
      (t) => t.run === key && t.side === "in" && t.line === "run",
    );
    if (tick === undefined) throw new Error("no tick");
    expect(lines).toContain(tickPaths(tick).slash);
    const end = model.storyEnd;
    expect(lines).toContain(`M${(end?.x ?? 0) - 7} ${(end?.y ?? 0) - 7}h14`);
  });
});

describe("no break where a join dot went; highlighting keeps every shape (docs/plan.md Phase 63 item 12h)", () => {
  const runOf = (model: MapModel, start: number) => {
    const at = model.runs.findIndex((r) => r.start === start);
    if (at < 0) throw new Error(`no run at ${start}`);
    return at;
  };
  const pathOf = (markup: string, cls: string) =>
    new RegExp(`<path class="${cls}" d="([^"]*)"`).exec(markup)?.[1] ?? "";
  // The demo's nested join (1a the only line in) and the outer join
  // (route 1 the only line in), both with no dot, on one line.
  const demo = () => {
    const model = demoModel();
    const join = (decision: number, route: number) => {
      const key = routeKey(model, decision, route);
      const link = model.links.find(
        (l) => l.kind === "join" && l.of?.kind === "route" && l.of.key === key,
      );
      if (link === undefined) throw new Error("no join line");
      return link;
    };
    return {
      model,
      nested: join(NESTED, 0),
      outer: join(OUTER, 0),
      a: model.runs[runOf(model, 4)],
      r1End: model.runs[runOf(model, 6)],
      after: model.runs[runOf(model, 9)],
    };
  };

  it("draws a join with no dot as the stretch it runs on from, with no connector piece: one unbroken line where the states match", () => {
    const { model, nested, outer, a, r1End, after } = demo();
    expect(model.joins).toHaveLength(0);
    // Each bare join line takes the look of the stretch before it.
    expect(nested.run).toBe(runOf(model, 4));
    expect(outer.run).toBe(runOf(model, 6));
    expect([a.y, r1End.y, after.y, nested.y0, outer.y0]).toEqual(
      Array(5).fill(a.y),
    );
    expect([nested.x0, nested.x1]).toEqual([a.pieces[0].x1, r1End.x0]);
    expect([outer.x0, outer.x1]).toEqual([r1End.pieces[0].x1, after.x0]);
    // All unseen: one subpath from 1a's start through route 1's end and
    // both joins to the main line's last stretch's end, no join line.
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const lines = linesMarkup(model, marks);
    const unseen = segmentsOf(pathOf(lines, "map-run map-run-unseen"));
    expect(unseen).toContainEqual({ x0: a.x0, x1: after.x1, y: a.y });
    expect(
      segmentsOf(pathOf(lines, "map-join")).filter((s) => s.y === a.y),
    ).toEqual([]);
    // The lit copy draws the same line the same way.
    const overlay = litMarkup(model, marks, null, "groups", {
      kind: "route",
      key: routeKey(model, NESTED, 0),
    });
    expect(
      segmentsOf(pathOf(overlay?.tree ?? "", "map-run map-run-unseen")),
    ).toContainEqual({ x0: a.x0, x1: after.x1, y: a.y });
  });

  it("draws stretches seen differently end to end at the old join point, each in its own look", () => {
    const { model, nested, a, r1End, after } = demo();
    // 1a read, route 1's end not: 1a's look runs to the nested join's
    // point, route 1's end's from there.
    const marks = markMap(model, {
      visited: [0, 1, 2, 3, 4],
      playedRoutes: [],
      cursor: 4,
    });
    expect(marks.runs[runOf(model, 4)]).toBe("seen");
    expect(marks.runs[runOf(model, 6)]).toBe("unseen");
    const lines = linesMarkup(model, marks);
    const seen = segmentsOf(pathOf(lines, "map-run map-run-seen"));
    const unseen = segmentsOf(pathOf(lines, "map-run map-run-unseen"));
    expect(seen).toContainEqual({ x0: a.x0, x1: nested.x1, y: a.y });
    expect(unseen).toContainEqual({ x0: r1End.x0, x1: after.x1, y: a.y });
    // Nothing else drawn between them on the line.
    const between = [...seen, ...unseen].filter(
      (s) => s.y === a.y && s.x1 > a.x1 && s.x0 < r1End.x0,
    );
    expect(between).toEqual([{ x0: a.x0, x1: nested.x1, y: a.y }]);
    expect(
      segmentsOf(pathOf(lines, "map-join")).filter((s) => s.y === a.y),
    ).toEqual([]);
  });

  it("cuts a bare join line as a stretch, its ticks in the stretch's look", () => {
    const strip = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    const bare = strip.links.filter((l) => l.run !== undefined);
    expect(bare).toHaveLength(2);
    // A cut inside the outer join's line.
    const outer = bare.reduce((p, q) => (q.bx - q.ax > p.bx - p.ax ? q : p));
    let cut = -1;
    for (let i = 0; i < strip.windows.length; i += 2)
      if (
        strip.windows[i + 1] > outer.ax + 1 &&
        strip.windows[i] < outer.bx - 1
      ) {
        cut = Math.max(strip.windows[i], outer.ax + 1);
        break;
      }
    if (cut < 0) throw new Error("no window in the join line");
    const model = cutBands(strip, cut + 0.01 + 2 * MAP_GEOMETRY.pad);
    expect(model.bands.length).toBeGreaterThan(1);
    const pieces = model.links.filter((l) => l.run === outer.run);
    expect(pieces.length).toBeGreaterThan(1);
    const ticks = model.ticks.filter((t) => t.run === outer.run);
    expect(ticks.map((t) => [t.line, t.side]).sort()).toEqual(
      [
        ["run", "in"],
        ["run", "out"],
      ].sort(),
    );
  });

  it("draws a span's box and a chapter's plate with their rounded corners as a rect does, not as a capsule", () => {
    // A rect's outline: from (x + r, top) clockwise, corner arcs and the
    // straight sides between.
    expect(capsulePath(10, 20, 32, 24, 5)).toBe(
      "M15 20H37A5 5 0 0 1 42 25V39A5 5 0 0 1 37 44H15A5 5 0 0 1 10 39V25A5 5 0 0 1 15 20Z",
    );
    // Half the height still draws the capsule.
    expect(capsulePath(10, 20, 32, 24)).toBe(capsulePath(10, 20, 32, 24, 12));
  });

  it("gives every lit copy its original's classes, the hovered node only map-hot more", () => {
    const items = ["lead", "ask", "a0", "a1", "b0", "g0", "g1", "after"].map(
      image,
    );
    const branches: Branch[] = [
      {
        id: "first",
        after: "ask",
        prompt: "Which path first?",
        routes: [
          { id: "a", label: "A", start: "a0", end: "a1", then: "gap" },
          { id: "b", label: "B", start: "b0", end: "b0", then: "gap" },
        ],
        shared: [{ id: "gap", start: "g0", end: "g1", between: true }],
      },
    ];
    for (const model of [demoModel(), buildMapModel(items, branches)]) {
      for (const visited of [[], [0, 1, 2], [0, 1, 2, 3, 4, 5, 6, 7]]) {
        const marks = markMap(model, {
          visited,
          playedRoutes: [],
          cursor: Math.max(0, visited.length - 1),
        });
        const lines = linesMarkup(model, marks);
        const boxes = boxesMarkup(model, marks);
        const targets: MapTarget[] = [
          ...model.routes.map((_, key) => ({ kind: "route" as const, key })),
          ...model.spans.map((_, key) => ({ kind: "span" as const, key })),
          ...model.decisions.map((d) => ({
            kind: "decision" as const,
            decision: d.index,
          })),
        ];
        for (const target of targets) {
          const lit = litMarkup(model, marks, null, "groups", target);
          if (lit === null) continue;
          // Every lit line and node path: its class drawn unlit, each of
          // its subpaths among the unlit ones of that class.
          for (const [, cls, d] of lit.tree.matchAll(
            /<path class="([^"]*)" d="([^"]*)"/g,
          )) {
            const plain = cls.replace(" map-hot", "");
            const unlit = cls.startsWith("map-box") ? boxes : lines;
            const original = pathOf(unlit, plain);
            expect(original, `${plain} drawn unlit`).not.toBe("");
            const subpaths = (s: string) => s.split(/(?=M)/);
            for (const sub of subpaths(d))
              expect(subpaths(original), `${cls}: ${sub}`).toContain(sub);
          }
        }
      }
    }
  });

  it("changes only colours on hover, focus and a lit path's hot copy: no width, dash, cap, radius or fill shape", () => {
    const style = /<style>([\s\S]*?)<\/style>/.exec(indexHtml)?.[1] ?? "";
    const rules = Array.from(
      style.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^}]*)\}/g),
      (m) => ({ selectors: m[1].trim(), body: m[2] }),
    );
    const hot = rules.filter(
      (r) =>
        r.selectors.includes(".map-") &&
        /:hover|:focus-visible|\.map-hot|\.map-lit/.test(r.selectors) &&
        !/\.map-(tool|undo|scroll|thumb)/.test(r.selectors),
    );
    expect(hot.length).toBeGreaterThanOrEqual(4);
    for (const r of hot)
      expect(r.body, r.selectors).not.toMatch(
        /stroke-width|stroke-dasharray|stroke-linecap|stroke-linejoin|\brx\b|\bry\b|\br:|\bwidth\b|\bheight\b|fill:\s*none|transform/,
      );
  });
});

describe("hover over lines (docs/plan.md Phase 63 item 12i)", () => {
  // The demo's whole shape (fixtures/demo): the outer choice's Route 1
  // with its nested choice, Route 2 (an ending) and Route 3 holding the
  // doors (a pure choice: the red door, with its confirmation whose
  // "Choose again" goes back to the doors, and the blue door, both going
  // on to the interlude between them).
  const DOORS_ITEMS = [
    "lead",
    "decide",
    "r1-start",
    "r1-nest",
    "nest-cont",
    "nest-ret",
    "r1-end",
    "r2-start",
    "r2-end",
    "r3-start",
    "door-red",
    "red-go",
    "red-back",
    "red-end",
    "door-blue",
    "interlude",
    "r3-end",
    "after-1",
    "after-2",
  ].map(image);
  const DOORS_BRANCHES: Branch[] = [
    DEMO_BRANCHES[0],
    {
      ...DEMO_BRANCHES[1],
      routes: [
        ...DEMO_BRANCHES[1].routes,
        {
          id: "route3",
          label: "Route 3: two doors",
          start: "r3-start",
          end: "r3-end",
          result: "ending",
        },
      ],
    },
    {
      id: "red-confirm",
      after: "door-red",
      prompt: "Open the red door?",
      routes: [
        { id: "red-go", label: "Go on", start: "red-go", end: "red-go" },
        {
          id: "red-back",
          label: "Choose again",
          start: "red-back",
          end: "red-back",
          result: "return",
          returnTo: "doors",
        },
      ],
      continuingRoute: "red-go",
      continueAt: "red-end",
    },
    {
      id: "doors",
      after: "r3-start",
      prompt: "Route 3: which door first?",
      routes: [
        {
          id: "red",
          label: "The red door",
          start: "door-red",
          end: "red-end",
          result: "ending",
          then: "interlude",
        },
        {
          id: "blue",
          label: "The blue door",
          start: "door-blue",
          end: "door-blue",
          result: "ending",
          then: "interlude",
        },
      ],
      shared: [
        {
          id: "interlude",
          start: "interlude",
          end: "interlude",
          result: "ending",
          between: true,
        },
      ],
    },
  ];
  // Machine indices follow the branch table.
  const RED_CONFIRM = 2;
  const DOORS = 3;
  const doors = () => buildMapModel(DOORS_ITEMS, DOORS_BRANCHES);
  const runOf = (model: MapModel, start: number) => {
    const at = model.runs.findIndex((r) => r.start === start);
    if (at < 0) throw new Error(`no run at ${start}`);
    return at;
  };
  const sorted = (keys: number[]) => [...keys].sort((a, b) => a - b);
  const middle = (model: MapModel, run: number) => {
    const p = model.runs[run].pieces[0];
    return { x: (p.x0 + p.x1) / 2, y: p.y };
  };

  it("lights the route a line alone on its row is for, not the route holding its choice (the blue door, not Route 3)", () => {
    const model = doors();
    const blue = routeKey(model, DOORS, 1);
    const run = runOf(
      model,
      DOORS_ITEMS.findIndex((i) => i.id === "door-blue"),
    );
    expect(lineRoutes(model).runs[run]).toEqual([blue]);
    const { x, y } = middle(model, run);
    expect(lineAt(model, x, y, 1)).toEqual([blue]);
    // Route 3's own stretch, before the doors, is Route 3's.
    const r3 = routeKey(model, OUTER, 2);
    expect(lineRoutes(model).runs[runOf(model, 9)]).toEqual([r3]);
    // Without the rule Route 3's path takes the blue door's line in too.
    expect(litPath(model, { kind: "route", key: r3 })?.runs.has(run)).toBe(
      true,
    );
  });

  it("lights both ways back that share a lane, each route whose path takes either in", () => {
    const model = doors();
    const goOn = routeKey(model, RED_CONFIRM, 0);
    const again = routeKey(model, RED_CONFIRM, 1);
    const red = routeKey(model, DOORS, 0);
    const blue = routeKey(model, DOORS, 1);
    const againWay = model.returns.findIndex(
      (w) => w.of.kind === "route" && w.of.key === again,
    );
    const boxWay = model.returns.findIndex((w) => w.box);
    expect(againWay).toBeGreaterThanOrEqual(0);
    expect(boxWay).toBeGreaterThanOrEqual(0);
    const lane = (i: number) =>
      model.links
        .map((l, k) => ({ l, k }))
        .filter(
          ({ l }) =>
            l.of?.kind === "return" &&
            l.of.key === i &&
            l.kind === "return" &&
            l.y0 === l.y1 &&
            l.y0 === laneY(model, i),
        );
    const a = lane(againWay);
    const b = lane(boxWay);
    expect(a.length).toBeGreaterThan(0);
    expect(b.length).toBeGreaterThan(0);
    // Each piece on its own: Choose again's way (not the red door's or
    // Route 3's, which hold it); the interlude's, every route going on
    // into it (Go on through the red door's end).
    const by = lineRoutes(model);
    for (const { k } of a) expect(by.links[k]).toEqual([again]);
    for (const { k } of b)
      expect(by.links[k]).toEqual(sorted([goOn, red, blue]));
    // Where they run together, both.
    const y = a[0].l.y0;
    expect(b[0].l.y0).toBe(y);
    const x0 = Math.max(a[0].l.x0, b[0].l.x0);
    const x1 = Math.min(a[0].l.x1, b[0].l.x1);
    expect(x1).toBeGreaterThan(x0);
    expect(lineAt(model, (x0 + x1) / 2, y + 2, 1)).toEqual(
      sorted([goOn, again, red, blue]),
    );
  });

  it("lights a fork's peel for the routes reaching that fork", () => {
    const model = doors();
    const goOn = routeKey(model, RED_CONFIRM, 0);
    const red = routeKey(model, DOORS, 0);
    const blue = routeKey(model, DOORS, 1);
    const peelOf = (key: number) => {
      const way = model.returns.findIndex(
        (w) => w.fork && w.of.kind === "route" && w.of.key === key,
      );
      const k = model.links.findIndex(
        (l) => l.of?.kind === "return" && l.of.key === way && l.d.includes("Q"),
      );
      if (k < 0) throw new Error(`no peel for ${key}`);
      return k;
    };
    const by = lineRoutes(model);
    expect(by.links[peelOf(blue)]).toEqual([blue]);
    // The red door's fork comes after Go on's join too.
    expect(by.links[peelOf(red)]).toEqual(sorted([goOn, red]));
    // Three quarters along the blue door's peel, off its forward line.
    const segs = pathSegments(model.links[peelOf(blue)].d);
    const x = segs[4 * 5 + 2];
    const y = segs[4 * 5 + 3];
    expect(lineAt(model, x, y, 1)).toEqual([blue]);
  });

  it("lights the line after a join for every route meeting there, and each route's line into it for that route", () => {
    // lead ask | a | b | after1 after2: A and B (a continue route) join.
    const items = ["lead", "ask", "a", "b", "after1", "after2"].map(image);
    const model = buildMapModel(items, [
      {
        id: "d",
        after: "ask",
        prompt: "Which?",
        routes: [
          { id: "a", label: "A", start: "a", end: "a" },
          { id: "b", label: "B", start: "b", end: "b", result: "continue" },
        ],
        continuingRoute: "a",
        continueAt: "after1",
      },
    ]);
    const by = lineRoutes(model);
    expect(by.runs[runOf(model, 4)]).toEqual([0, 1]);
    const joins = model.links
      .map((l, k) => ({ l, k }))
      .filter(({ l }) => l.kind === "join" && l.of?.kind === "route");
    expect(joins.map(({ l, k }) => [l.of?.key, by.links[k]])).toEqual([
      [0, [0]],
      [1, [1]],
    ]);
    // Route 1's line into the demo's outer join: Route 1 and 1a (on
    // through its nested join), so the line into Aftermath lights Route 1.
    const demo = demoModel();
    const r1 = routeKey(demo, OUTER, 0);
    const oneA = routeKey(demo, NESTED, 0);
    expect(lineRoutes(demo).runs[runOf(demo, 9)]).toEqual(sorted([r1, oneA]));
  });

  it("lights nothing for the main line before any choice: its line is no route's", () => {
    const model = doors();
    const run = runOf(model, 0);
    expect(lineRoutes(model).runs[run]).toEqual([]);
    const { x, y } = middle(model, run);
    // On the line: a line, lighting no route; off it: no line.
    expect(lineAt(model, x, y, 1)).toEqual([]);
    expect(litPath(model, { kind: "line", routes: [] })).toBeNull();
  });

  it("is hovered within 5.5 screen pixels of a line's middle at any scale, and not beyond", () => {
    const model = doors();
    const { x, y } = middle(model, runOf(model, 0));
    expect(LINE_HIT_PX).toBe(5.5);
    for (const px of [1, 0.5, 4]) {
      expect(lineAt(model, x, y + 5 * px, px)).toEqual([]);
      expect(lineAt(model, x, y + 6 * px, px)).toBeNull();
    }
  });

  it("follows a line across a band cut: its pieces, ticks and the stretch beyond light the same routes", () => {
    const strip = layOutStrip(DEMO_ITEMS, DEMO_BRANCHES);
    const tail = strip.runs.findIndex((r) => r.start === 9);
    const t = strip.runs[tail];
    let cut = -1;
    for (let i = 0; i < strip.windows.length; i += 2)
      if (strip.windows[i] < t.x1 && strip.windows[i + 1] > t.x0 + 1) {
        cut = Math.max(strip.windows[i], t.x0 + 1);
        break;
      }
    if (cut < 0) throw new Error("no window in the tail");
    const model = cutBands(strip, cut + 0.01 + 2 * MAP_GEOMETRY.pad);
    const key = runOf(model, 9);
    const pieces = model.runs[key].pieces;
    expect(pieces.length).toBeGreaterThan(1);
    const want = sorted([
      routeKey(model, OUTER, 0),
      routeKey(model, NESTED, 0),
    ]);
    const by = lineRoutes(model);
    for (const p of pieces)
      expect(lineAt(model, (p.x0 + p.x1) / 2, p.y, 1)).toEqual(want);
    const ticks = model.ticks
      .map((tick, k) => ({ tick, k }))
      .filter(({ tick }) => tick.run === key);
    expect(ticks.length).toBe(2);
    for (const { k } of ticks) expect(by.ticks[k]).toEqual(want);
    // The overlay of those routes together draws the piece past the cut.
    const marks = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    const overlay = litMarkup(model, marks, null, "groups", {
      kind: "line",
      routes: want,
    });
    const last = pieces[pieces.length - 1];
    expect(overlay?.tree).toContain(`M${last.x0} ${last.y}H${last.x1}`);
    expect(overlay?.tree).not.toContain("map-hot");
  });

  it("lights a line's routes together, as their pills would be hovered together", () => {
    const model = doors();
    const red = routeKey(model, DOORS, 0);
    const blue = routeKey(model, DOORS, 1);
    const both = litPath(model, { kind: "line", routes: [red, blue] });
    const one = (key: number) => litPath(model, { kind: "route", key });
    if (both === null) throw new Error("unlit");
    for (const field of ["routes", "spans", "runs", "returns", "ends"] as const)
      expect(sorted([...both[field]])).toEqual(
        sorted([
          ...new Set([
            ...(one(red)?.[field] ?? []),
            ...(one(blue)?.[field] ?? []),
          ]),
        ]),
      );
  });

  it("names the line's routes in story order, each with its choice's prompt, cut short, and past four how many more", () => {
    const model = doors();
    const marks = markMap(model, {
      visited: [],
      playedRoutes: [],
      cursor: 0,
      spoilers: true,
    });
    const goOn = routeKey(model, RED_CONFIRM, 0);
    const red = routeKey(model, DOORS, 0);
    const said = describeLine(model, marks, [goOn, red]);
    expect(said).toEqual({
      routes: [
        { title: "1. The red door", prompt: "Route 3: which door first?" },
        { title: "1. Go on", prompt: "Open the red door?" },
      ],
      more: 0,
    });
    const all = model.routes.map((_, key) => key);
    const many = describeLine(model, marks, all);
    expect(many.routes).toHaveLength(LINE_TIP_ROUTES - 1);
    expect(many.more).toBe(all.length - (LINE_TIP_ROUTES - 1));
    expect(many.routes[0].title).toBe("1. Route 1: continues the story");
    expect(many.routes[0].prompt).toBe("Demo decision: which route?");
    // Spoilers off, nothing reached: placeholders, as on the pills.
    const hidden = markMap(model, { visited: [], playedRoutes: [], cursor: 0 });
    expect(describeLine(model, hidden, [red]).routes[0]).toEqual({
      title: "1. Unseen route",
      prompt: "Decision not reached",
    });
    expect(cutShort("  a   long\nlabel ", 20)).toBe("a long label");
    expect(cutShort("abcdefghij", 5)).toBe("abcd…");
    expect(cutShort("abc defghij", 5)).toBe("abc…");
  });

  it("finds the lines of a large, deeply nested game fast, once per layout", () => {
    const { items, branches } = synthetic(30, 6, 26);
    const model = buildMapModel(items, branches);
    const p = model.runs[model.runs.length - 1].pieces[0];
    const first = cpuTimed(() => {
      const routes = lineRoutes(model);
      lineAt(model, (p.x0 + p.x1) / 2, p.y, 1);
      return routes;
    });
    const by = first.result;
    expect(by.runs).toHaveLength(model.runs.length);
    expect(first.ms).toBeLessThan(400);
    // Made once: the same lists again.
    expect(lineRoutes(model)).toBe(by);
    const again = cpuTimed(() => {
      for (let i = 0; i < 1000; i += 1) lineAt(model, p.x0 + i, p.y + 3, 1);
    });
    expect(again.ms).toBeLessThan(200);
  });

  it("reads the map's path data as straight segments", () => {
    expect(pathSegments("M0 0H10V5h-3l1 2Z")).toEqual([
      0, 0, 10, 0, 10, 0, 10, 5, 10, 5, 7, 5, 7, 5, 8, 7, 8, 7, 0, 0,
    ]);
    const q = pathSegments("M0 0Q10 0 10 10");
    expect(q).toHaveLength(4 * 8);
    expect(q.slice(-2)).toEqual([10, 10]);
    const c = pathSegments("M0 0C5 0 5 10 10 10M20 20H30");
    expect(c).toHaveLength(4 * 9);
    expect(c.slice(-4)).toEqual([20, 20, 30, 20]);
  });
});
