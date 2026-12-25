// The lines of the routes that later scenes depend on (docs/plan.md Phase
// 69 item 3): which run through each item (render/routelines.ts), and how
// the branch map lays them out, lights them, words them and answers a click
// on a part (render/mapmodel.ts, render/branchmap.ts). Invented stories.

import { describe, expect, it } from "vitest";
import { smallStory } from "../machine/followstory.testkit";
import { resolveDecisions } from "../machine/machine";
import type { Branch, Item, Route } from "../machine/types";
import { describeTarget, litMarkup, treeMarkup } from "./branchmap";
import { resolveChapters } from "./chapters";
import {
  CHAPTER,
  cutBands,
  hitTest,
  jumpFor,
  LINE_HIT_PX,
  layOutStrip,
  lineAt,
  litPath,
  type MapDecision,
  type MapModel,
  type MapReader,
  markMap,
  nodeBox,
  pillBox,
  promptText,
  tickPaths,
} from "./mapmodel";
import { BUNDLE, type Bundle, routeLines } from "./routelines";

const ONE_BAND = 1e7;

/** A route over `span` ("a0..a2", or one item), going on by default. */
const route = (
  id: string,
  span: string,
  when?: Route["when"],
  more: Partial<Route> = {},
): Route => {
  const [start, end = start] = span.split("..");
  return {
    id,
    label: id,
    start,
    end,
    result: "continue",
    ...(when === undefined ? {} : { when }),
    ...more,
  };
};

/** A decision whose last route is its continuing one. */
function decision(
  id: string,
  after: string,
  continueAt: string,
  routes: Route[],
  more: Partial<Branch> = {},
): Branch {
  return {
    id,
    after,
    prompt: `${id}?`,
    routes: routes.map(({ result, ...rest }, at) =>
      at === routes.length - 1 ? rest : { ...rest, result },
    ),
    continuingRoute: routes[routes.length - 1].id,
    continueAt,
    ...more,
  };
}

interface Told {
  items: Item[];
  branches: Branch[];
  chapters?: { id: string; label: string; start: string }[];
}

const story = (ids: string, branches: Branch[], more = {}): Told => ({
  items: ids.split(" ").map((id): Item => ({ id, type: "text", text: id })),
  branches,
  ...more,
});

function mapOf(told: Told, width = ONE_BAND, marked: number[] = []): MapModel {
  const chapters = resolveChapters({
    items: told.items,
    chapters: told.chapters ?? [],
  });
  return cutBands(
    layOutStrip(told.items, told.branches, marked, chapters),
    width,
  );
}

/** Each line as `choice:route`, which is how the tests name them. */
const names = (told: Told, model: MapModel, bundle?: Bundle | null) =>
  (bundle?.ids ?? []).map((id) => {
    const line = model.lines?.lines[id];
    const source = told.branches.find(
      (one) => model.decisionById.get(one.id) === line?.choice,
    );
    return `${source?.id}:${source?.routes[line?.route ?? -1].id}`;
  });

const nodeOf = (model: MapModel, id: string): MapDecision => {
  const node = model.decisionAt[model.decisionById.get(id) ?? -1];
  if (node === undefined) throw new Error(`no ${id}`);
  return node;
};

/** The lines through item `id`. */
const through = (told: Told, model: MapModel, id: string) =>
  names(
    told,
    model,
    model.lines?.at(told.items.findIndex((item) => item.id === id)),
  );

const routeKey = (model: MapModel, id: string, at: number) =>
  nodeOf(model, id).routes[at];

const reader = (
  told: Told,
  seen: string,
  more: Partial<MapReader> = {},
): MapReader => ({
  playedRoutes: [],
  visited: told.items.flatMap(({ id }, at) =>
    seen.split(" ").includes(id) ? [at] : [],
  ),
  cursor: 0,
  ...more,
});

/** `scarf`, tested at `gate` and at `ferry`. */
const TWICE = story("s0 r0 g0 b0 m0 x0 y0 m1 m2 x1 y1 z1 e0 e1", [
  decision("scarf", "s0", "m0", [
    route("red", "r0"),
    route("green", "g0"),
    route("blue", "b0"),
  ]),
  decision(
    "gate",
    "m0",
    "m1",
    [route("a", "x0", ["red"]), route("b", "y0", ["green", "blue"])],
    { follows: "scarf" },
  ),
  decision(
    "ferry",
    "m2",
    "e0",
    [
      route("a", "x1", ["red"]),
      route("b", "y1", ["green"]),
      route("c", "z1", ["blue"]),
    ],
    { follows: "scarf" },
  ),
]);

/** `road` made while `scarf` is in play, which ends first. */
const OVERLAP = story("s0 r0 b0 t0 c0 h0 m0 x0 y0 m1 x1 y1 e0", [
  decision("scarf", "s0", "t0", [route("red", "r0"), route("blue", "b0")]),
  decision("road", "t0", "m0", [route("coast", "c0"), route("hill", "h0")]),
  decision(
    "gate",
    "m0",
    "m1",
    [route("a", "x0", ["red"]), route("b", "y0", ["blue"])],
    { follows: "scarf" },
  ),
  decision(
    "bridge",
    "m1",
    "e0",
    [route("a", "x1", ["coast"]), route("b", "y1", ["hill"])],
    { follows: "road" },
  ),
]);

const SCARF = decision("scarf", "s0", "m0", [
  route("red", "r0"),
  route("blue", "b0"),
]);

describe("which lines run through each item", () => {
  it("one choice: a line a route, from the choice to the last test of it", () => {
    const model = mapOf(TWICE);
    const all = ["scarf:red", "scarf:green", "scarf:blue"];
    const at = (id: string) => through(TWICE, model, id);
    expect(at("s0")).toEqual([]);
    expect(at("r0")).toEqual(["scarf:red"]);
    expect(at("m0")).toEqual(all);
    expect(at("x0")).toEqual(["scarf:red"]);
    expect(at("y0")).toEqual(["scarf:green", "scarf:blue"]);
    expect(at("m2")).toEqual(all);
    expect(at("z1")).toEqual(["scarf:blue"]);
    expect(at("e0")).toEqual([]);
    expect(model.lines?.widest).toBe(3);
  });

  it("overlapping choices: the first choice's nearest the top, each to its own end", () => {
    const model = mapOf(OVERLAP);
    const at = (id: string) => through(OVERLAP, model, id);
    expect(at("c0")).toEqual(["scarf:red", "scarf:blue", "road:coast"]);
    expect(at("m0")).toEqual([
      "scarf:red",
      "scarf:blue",
      "road:coast",
      "road:hill",
    ]);
    expect(at("m1")).toEqual(["road:coast", "road:hill"]);
    expect(at("e0")).toEqual([]);
  });

  it("a pairing: a part of two choices has the lines of both", () => {
    const pair = story("s0 r0 b0 t0 c0 h0 k0 n0 m0 x0 y0 e0", [
      decision("scarf", "s0", "t0", [route("red", "r0"), route("blue", "b0")]),
      decision("road", "t0", "m0", [
        route("coast", "c0..n0"),
        route("hill", "h0"),
      ]),
      decision(
        "gate",
        "m0",
        "e0",
        [route("a", "x0", ["red"]), route("b", "y0", ["blue"])],
        { follows: "scarf" },
      ),
    ]);
    // `h0` before `k0`: the hill's item last, so `c0..n0` holds a test.
    pair.items = "s0 r0 b0 t0 c0 k0 l0 n0 h0 m0 x0 y0 e0"
      .split(" ")
      .map((id): Item => ({ id, type: "text", text: id }));
    pair.branches.push(
      decision(
        "door",
        "c0",
        "n0",
        [route("a", "k0", ["red"]), route("b", "l0", ["blue"])],
        { follows: "scarf" },
      ),
    );
    const model = mapOf(pair);
    // The road is tested nowhere, so it has no lines; the scarf's run on
    // both its routes, and part on the coast.
    expect(through(pair, model, "k0")).toEqual(["scarf:red"]);
    expect(through(pair, model, "h0")).toEqual(["scarf:red", "scarf:blue"]);
    // Tested later, the road's coast line is in both parts of the door.
    pair.branches[2] = decision(
      "gate",
      "m0",
      "e0",
      [route("a", "x0", ["coast"]), route("b", "y0", ["hill"])],
      { follows: "road" },
    );
    const both = mapOf(pair);
    expect(through(pair, both, "k0")).toEqual(["scarf:red", "road:coast"]);
    expect(through(pair, both, "l0")).toEqual(["scarf:blue", "road:coast"]);
  });

  it("a shared scene holding a test: the lines of the routes that lead in", () => {
    const scene = story("s0 a0 b0 c0 k0 x0 y0 k1 e0", [
      {
        id: "door",
        after: "s0",
        prompt: "door?",
        routes: [
          { id: "a", label: "a", start: "a0", end: "a0", then: "hall" },
          { id: "b", label: "b", start: "b0", end: "b0", then: "hall" },
          { id: "c", label: "c", start: "c0", end: "c0" },
        ],
        shared: [{ id: "hall", start: "k0", end: "k1", result: "continue" }],
        continuingRoute: "c",
        continueAt: "e0",
      },
      decision(
        "clock",
        "k0",
        "k1",
        [route("x", "x0", ["a"]), route("y", "y0", ["b", "c"])],
        { follows: "door" },
      ),
    ]);
    const model = mapOf(scene);
    if (model.lines === undefined) throw new Error("no lines");
    expect(through(scene, model, "k0")).toEqual(["door:a", "door:b"]);
    expect(through(scene, model, "x0")).toEqual(["door:a"]);
    expect(through(scene, model, "k1")).toEqual(["door:a", "door:b"]);
    expect(through(scene, model, "e0")).toEqual([]);
  });

  it("a route of a test that no route of its choice leads to has an ordinary line", () => {
    // Only the coast reader comes to `inner`, whose second route wants hill.
    const closed = story("s0 c0 k0 l0 n0 h0 m0 x0 y0 e0", [
      decision("road", "s0", "m0", [
        route("coast", "c0..n0"),
        route("hill", "h0"),
      ]),
      decision(
        "gate",
        "m0",
        "e0",
        [route("x", "x0", ["coast"]), route("y", "y0", ["hill"])],
        { follows: "road" },
      ),
    ]);
    const twice = story("s0 r0 b0 m0 x0 v0 w0 x9 y0 m1 e0", [
      decision("scarf", "s0", "m0", [route("red", "r0"), route("blue", "b0")]),
      decision(
        "gate",
        "m0",
        "m1",
        [route("x", "x0..x9", ["red"]), route("y", "y0", ["blue"])],
        { follows: "scarf" },
      ),
      decision(
        "again",
        "x0",
        "x9",
        [route("v", "v0", ["red"]), route("w", "w0", ["blue"])],
        { follows: "scarf" },
      ),
    ]);
    expect(through(closed, mapOf(closed), "x0")).toEqual(["road:coast"]);
    const model = mapOf(twice);
    expect(through(twice, model, "v0")).toEqual(["scarf:red"]);
    expect(through(twice, model, "w0")).toEqual([]);
    const key = routeKey(model, "again", 1);
    expect(model.routes[key].part).toBe(true);
    expect(model.routes[key].bundle).toBeUndefined();
    // Its own look, and its path the ordinary one.
    const marks = markMap(model, reader(twice, "s0 r0 m0 x0"));
    expect(describeTarget(model, marks, { kind: "route", key }).title).toBe(
      "w",
    );
    expect(litPath(model, { kind: "route", key })?.lines).toBeUndefined();
  });

  it("no lines at all where nothing tests a choice", () => {
    const plain = { ...TWICE, branches: [TWICE.branches[0]] };
    const model = mapOf(plain);
    expect("lines" in model).toBe(false);
    expect(
      JSON.stringify(
        treeMarkup(model, markMap(model, reader(plain, "s0")), null, "groups"),
      ),
    ).not.toContain("map-line");
  });
});

describe("the colours", () => {
  it("never two routes of one choice in one, up to eight, nor two neighbours", () => {
    for (let seed = 1; seed <= 400; seed += 1) {
      const { items, branches } = smallStory(seed, seed % 2 === 0);
      const lines = routeLines(resolveDecisions(items, branches));
      if (lines === null) continue;
      const colourOf = (id: number) => lines.lines[id].colour;
      const choices = new Set(lines.lines.map(({ choice }) => choice));
      for (const choice of choices) {
        const own = lines.linesOf(choice).map(colourOf);
        expect(new Set(own).size, `seed ${seed}`).toBe(own.length);
      }
      items.forEach((_, index) => {
        const ids = lines.at(index)?.ids ?? [];
        for (let k = 1; k < ids.length; k += 1)
          expect(colourOf(ids[k])).not.toBe(colourOf(ids[k - 1]));
      });
    }
  });

  it("repeated past eight routes, with neighbours apart", () => {
    const many = manyChoices(1, 11);
    const lines = routeLines(resolveDecisions(many.items, many.branches));
    const colours = (lines?.lines ?? []).map(({ colour }) => colour);
    expect(colours).toHaveLength(11);
    for (let k = 1; k < colours.length; k += 1)
      for (let back = 1; back < BUNDLE.colours && back <= k; back += 1)
        expect(colours[k]).not.toBe(colours[k - back]);
  });
});

/** `count` choices of `width` routes, all made before the first is tested. */
function manyChoices(count: number, width: number): Told {
  const ids: string[] = ["s0"];
  const branches: Branch[] = [];
  const places = Array.from({ length: width }, (_, at) => at);
  for (const kind of ["c", "t"])
    for (let n = 0; n < count; n += 1) {
      const after = ids[ids.length - 1];
      const own = places.map((at) => `${kind}${n}-${at}`);
      ids.push(...own, `${kind}${n}-j`);
      branches.push(
        decision(
          `${kind}${n}`,
          after,
          `${kind}${n}-j`,
          own.map((id, at) =>
            route(`r${at}`, id, kind === "t" ? [`r${at}`] : undefined),
          ),
          kind === "t" ? { follows: `c${n}` } : {},
        ),
      );
    }
  return story([...ids, "z0"].join(" "), branches);
}

/** One line's straight pieces and corners, as drawn, by its id. */
interface Drawn {
  readonly line: number;
  /** The ends of each stroke, `[x0, y0, x1, y1]`. */
  readonly strokes: number[][];
  /** Its level stretches, `[x0, x1, y]`, and its upright ones, `[x, y0, y1]`. */
  readonly level: number[][];
  readonly upright: number[][];
}

function drawnLines(model: MapModel): Map<number, Drawn> {
  const all = new Map<number, Drawn>();
  const of = (line: number) => {
    const known = all.get(line) ?? {
      line,
      strokes: [],
      level: [],
      upright: [],
    };
    all.set(line, known);
    return known;
  };
  const straight = (bundle: Bundle | undefined, y: number, xs: number[]) => {
    for (const [line, dy] of bundle?.off ?? []) {
      of(line).strokes.push([xs[0], y + dy, xs[1], y + dy]);
      of(line).level.push([xs[0], xs[1], y + dy]);
    }
  };
  for (const run of model.runs)
    for (const p of run.pieces) straight(run.bundle, p.y, [p.x0, p.x1]);
  // What a pill and a heading cover is no gap in a line.
  for (const pill of [...model.routes, ...model.spans])
    straight(pill.bundle, pill.y, [pill.x, pill.x + pillBox(pill).w]);
  for (const c of model.chapters)
    straight(c.bundle, c.y, [c.x, c.x + CHAPTER.w]);
  for (const link of model.links)
    for (const { line, d } of link.legs ?? []) {
      const at = d.match(/-?[\d.]+(?:e-?\d+)?|[A-Z]/g) ?? [];
      let x = 0;
      let y = 0;
      const start: number[] = [];
      for (let i = 0; i < at.length; ) {
        const op = at[i];
        const num = (k: number) => Number(at[i + k]);
        if (op === "M") {
          [x, y] = [num(1), num(2)];
          start.push(x, y);
          i += 3;
        } else if (op === "H") {
          if (num(1) !== x) of(line).level.push([x, num(1), y]);
          x = num(1);
          i += 2;
        } else if (op === "V") {
          of(line).upright.push([x, y, num(1)]);
          y = num(1);
          i += 2;
        } else {
          const size = op === "Q" ? 5 : 7;
          [x, y] = [num(size - 2), num(size - 1)];
          i += size;
        }
      }
      of(line).strokes.push([start[0], start[1], x, y]);
    }
  return all;
}

/**
 * What a line may change its place under: a choice's node, a shared scene's
 * box, and a bar across the lines, `[x0, y0, x1, y1]`.
 */
const covers = (model: MapModel): number[][] => [
  ...model.decisions
    .filter(({ test }) => test === undefined)
    .map((node) => {
      const { w, h } = nodeBox(node);
      return [node.x, node.y - h / 2, node.x + w, node.y + h / 2];
    }),
  ...model.spans.map((span) => {
    const { w, h } = pillBox(span);
    return [span.x, span.y - h / 2, span.x + w, span.y + h / 2];
  }),
  ...model.joins
    .filter(({ half }) => half !== undefined)
    .map(({ x, y, half = 0 }) => [x - 2, y - half, x + 2, y + half]),
];

/** How many separate pieces a line is drawn in, but for what covers it. */
function pieces({ strokes }: Drawn, over: number[][]): number {
  const parent = strokes.map((_, k) => k);
  const root = (k: number): number => {
    let at = k;
    while (parent[at] !== at) at = parent[at];
    return at;
  };
  const near = (a: number, b: number) => Math.abs(a - b) < 0.02;
  // An end on another stroke's end, or on its way along a level one.
  strokes.forEach(([ax, ay, bx, by], k) => {
    strokes.forEach(([cx, cy, dx, dy], j) => {
      const meets = (x: number, y: number) =>
        (near(x, cx) && near(y, cy)) ||
        (near(x, dx) && near(y, dy)) ||
        (near(cy, dy) &&
          near(y, cy) &&
          x >= Math.min(cx, dx) - 0.02 &&
          x <= Math.max(cx, dx) + 0.02);
      if (meets(ax, ay) || meets(bx, by)) parent[root(k)] = root(j);
    });
  });
  for (const [x0, y0, x1, y1] of over) {
    const under = strokes.flatMap(([ax, ay, bx, by], k) => {
      const inside = (x: number, y: number) =>
        x >= x0 - 0.02 && x <= x1 + 0.02 && y >= y0 && y <= y1;
      return inside(ax, ay) || inside(bx, by) ? [k] : [];
    });
    for (const k of under) parent[root(k)] = root(under[0]);
  }
  return new Set(strokes.map((_, k) => root(k))).size;
}

/** Whether two spans overlap by more than a hair. */
const overlap = (a0: number, a1: number, b0: number, b1: number) =>
  Math.min(Math.max(a0, a1), Math.max(b0, b1)) -
    Math.max(Math.min(a0, a1), Math.min(b0, b1)) >
  0.5;

/** Two lines drawn along each other, closer than their width. */
function clashes(drawn: Map<number, Drawn>): string[] {
  const found: string[] = [];
  const along = (way: "level" | "upright") => {
    // Each as [across, from, to, line], by where it lies across.
    const all = [...drawn.values()].flatMap((one) =>
      way === "level"
        ? one.level.map(([x0, x1, y]) => [y, x0, x1, one.line])
        : one.upright.map(([x, y0, y1]) => [x, y0, y1, one.line]),
    );
    all.sort((a, b) => a[0] - b[0]);
    all.forEach(([at, from, to, line], k) => {
      for (let j = k + 1; j < all.length; j += 1) {
        const [other, u0, u1, second] = all[j];
        if (other - at >= BUNDLE.stroke) break;
        if (line !== second && overlap(from, to, u0, u1))
          found.push(`${line} and ${second} ${way} at ${at} from ${from}`);
      }
    });
  };
  along("level");
  along("upright");
  return found;
}

describe("the layout", () => {
  it("draws a test as parts only: no node, no number, each route's line through the part it reads", () => {
    const model = mapOf(TWICE);
    const node = nodeOf(model, "gate");
    expect(node).toMatchObject({ test: true });
    expect(nodeBox(node).w).toBe(0);
    const [a, b] = [0, 1].map(
      (at) => model.routes[routeKey(model, "gate", at)],
    );
    expect(a.part && b.part).toBe(true);
    expect(names(TWICE, model, a.bundle)).toEqual(["scarf:red"]);
    expect(names(TWICE, model, b.bundle)).toEqual([
      "scarf:green",
      "scarf:blue",
    ]);
    const marks = markMap(
      model,
      reader(TWICE, "s0 r0 m0 x0", {
        playedRoutes: [{ decision: 1, routes: [0] }],
        lastPicks: [
          { decision: 0, route: 0 },
          { decision: 1, route: 0 },
        ],
      }),
    );
    for (const mode of ["groups", "merged"] as const) {
      const markup = treeMarkup(model, marks, null, mode).tree;
      expect(markup).toContain("map-part");
      expect(markup).not.toContain('data-d="1"');
    }
    // A pill has a number and the last pick's gold; a part has neither.
    const groups = treeMarkup(model, marks, null, "groups").tree;
    const own = groups.match(/<g class="map-node [^"]*map-part[^"]*"/g) ?? [];
    expect(own).toHaveLength(5);
    expect(own.join()).not.toContain("map-last");
  });

  it("colours end where a choice is tested last, with a bar across the lines", () => {
    const model = mapOf(OVERLAP);
    const runs = (id: string) => {
      const at = OVERLAP.items.findIndex((item) => item.id === id);
      return model.runs.find(({ start, end }) => start <= at && at <= end);
    };
    expect(names(OVERLAP, model, runs("m1")?.bundle)).toEqual([
      "road:coast",
      "road:hill",
    ]);
    expect(runs("e0")?.bundle).toBeUndefined();
    // The scarf's join, the road's, and each last test's.
    const bars = model.joins.filter(({ half }) => half !== undefined);
    expect(bars).toHaveLength(4);
    expect(bars.every(({ half = 0 }) => half > 5)).toBe(true);
    // The story's end is the ordinary mark.
    expect(model.ends[model.ends.length - 1].half).toBeUndefined();
  });

  it("brings the lines together again after a test that changes nothing, with no mark", () => {
    const model = mapOf(TWICE);
    const gate = nodeOf(model, "gate");
    const after = model.runs.find(({ start }) => start === gate.next);
    const [{ x0, y }] = after?.pieces ?? [{ x0: Number.NaN, y: 0 }];
    expect(model.joins.some((p) => p.x === x0 && p.y === y)).toBe(false);
  });

  it("gives a part that ends the story its own end mark, and the others go on", () => {
    const ending = story("s0 r0 b0 m0 x0 y0 e0", [
      SCARF,
      {
        ...decision(
          "gate",
          "m0",
          "e0",
          [
            route("a", "x0", ["red"], { result: "ending" }),
            route("b", "y0", ["blue"]),
          ],
          { follows: "scarf" },
        ),
      },
    ]);
    const model = mapOf(ending);
    const key = routeKey(model, "gate", 0);
    expect(model.routes[key].outcome).toBe("ends");
    const own = model.endOwners.findIndex(
      (of) => of?.kind === "route" && of.key === key,
    );
    const { x, y } = model.ends[own];
    const run = model.runs.find(({ start }) => start === 4);
    expect(y).toBe(run?.pieces[0].y);
    expect(x).toBeGreaterThan(run?.pieces[0].x1 ?? 1e9);
    // Lit, the red scarf's path ends there; the blue one's does not.
    const red = litPath(model, {
      kind: "route",
      key: routeKey(model, "scarf", 0),
    });
    expect(red?.ends.has(own)).toBe(true);
    const blue = litPath(model, {
      kind: "route",
      key: routeKey(model, "scarf", 1),
    });
    expect(blue?.ends.has(own)).toBe(false);
  });

  it("starts the way back of a part that goes back at a bar across its lines", () => {
    const back = story("s0 a0 a1 r0 b0 m0 x0 y0 a9 c0 e0", [
      decision("out", "s0", "e0", [route("p", "a0..a9"), route("q", "c0")]),
      decision("scarf", "a1", "m0", [route("red", "r0"), route("blue", "b0")]),
      decision(
        "gate",
        "m0",
        "a9",
        [
          route("a", "x0", ["red"], { result: "return", returnTo: "out" }),
          route("b", "y0", ["blue"]),
        ],
        { follows: "scarf" },
      ),
    ]);
    const model = mapOf(back);
    const key = routeKey(model, "gate", 0);
    expect(model.routes[key].outcome).toBe("returns");
    const way = model.returns.findIndex(
      ({ of }) => of.kind === "route" && of.key === key,
    );
    expect(way).toBeGreaterThanOrEqual(0);
    expect(
      litPath(model, { kind: "route", key: routeKey(model, "scarf", 0) })
        ?.returns,
    ).toEqual(new Set([way]));
  });

  it("the lines that pass a test by keep to its row, its parts under them", () => {
    const passes = story("s0 r0 g0 b0 m0 x0 y0 m1 e0", [
      TWICE.branches[0],
      decision(
        "gate",
        "m0",
        "m1",
        [route("a", "x0", ["red"]), route("b", "y0", ["green"])],
        { follows: "scarf" },
      ),
    ]);
    const model = mapOf(passes);
    const gate = nodeOf(model, "gate");
    for (const key of gate.routes)
      expect(model.routes[key].y).toBeGreaterThan(gate.y);
    const by = model.links.find(({ of }) => of?.kind === "test");
    expect(names(passes, model, by?.bundle)).toEqual(["scarf:blue"]);
    expect(by).toMatchObject({ kind: "join", x0: gate.x });
  });

  const stories: [string, Told][] = [
    ["one choice tested twice", TWICE],
    ["overlapping choices", OVERLAP],
    ["twenty choices in play", manyChoices(20, 3)],
    ...Array.from({ length: 500 }, (_, n): [string, Told] => [
      `seed ${n + 1}`,
      smallStory(n + 1, n % 2 === 0),
    ]),
  ];

  it("draws every line in one piece, from its choice to its last effect, and no two along each other", () => {
    let seen = 0;
    const wrong: string[] = [];
    let beside = 0;
    for (const [name, told] of stories) {
      const model = mapOf(told);
      if (model.lines === undefined) continue;
      const drawn = drawnLines(model);
      for (const clash of clashes(drawn))
        if (clash.includes("upright")) beside += 1;
        else wrong.push(`${name}: ${clash}`);
      const over = covers(model);
      for (const line of drawn.values()) {
        seen += 1;
        // One that leaves its scene for another is taken up again there.
        if (pieces(line, over) > 1 && !broken(model, line.line))
          wrong.push(`${name}: ${line.line} is in pieces`);
      }
    }
    expect(wrong).toEqual([]);
    // Lines down to one scene from the ends of routes in different rows go
    // straight down past those rows, and may fall beside each other: in 2
    // of these stories.
    expect(beside).toBeLessThanOrEqual(3);
    expect(seen).toBeGreaterThan(500);
  });

  /**
   * Whether a line may be in pieces: it runs into a pure choice, whose
   * routes all end or go back, and the story goes on past their marks; or
   * the story has a scene that no route leads into.
   */
  function broken(model: MapModel, line: number): boolean {
    if (model.spans.some(({ leads }) => leads.length === 0)) return true;
    return model.decisions.some((node) => {
      const ways = [
        ...node.routes.map((key) => model.routes[key]),
        ...node.spans.map((key) => model.spans[key]),
      ];
      return (
        ways.every(({ outcome }) => outcome !== "continues") &&
        ways.some(({ bundle, out }) => (out ?? bundle)?.off.has(line))
      );
    });
  }

  it("keeps everything inside its bounds and its bands, however wide the bundles", () => {
    for (const [name, told] of stories.slice(0, 200))
      for (const width of [700, 1900]) {
        const model = mapOf(told, width);
        if (model.lines === undefined) continue;
        const { x0, y0, x1, y1 } = model.bounds;
        for (const { strokes } of drawnLines(model).values())
          for (const [ax, ay, bx, by] of strokes) {
            const out =
              Math.min(ax, bx) < x0 - 0.01 ||
              Math.max(ax, bx) > x1 + 0.01 ||
              Math.min(ay, by) < y0 - 0.01 ||
              Math.max(ay, by) > y1 + 0.01;
            expect(out, `${name} at ${width}`).toBe(false);
          }
        // A line cut at the end of a band goes on at the start of the next.
        const ends = (side: string) =>
          model.ticks
            .filter((tick) => tick.side === side)
            .map((tick) => tickPaths(tick).legs?.length ?? 0)
            .sort((a, b) => a - b);
        expect(ends("in"), name).toEqual(ends("out"));
      }
  });

  it("draws no line of a pill's own over another row's lines", () => {
    for (const [name, told] of stories) {
      const model = mapOf(told);
      const rows = model.runs.flatMap((run) =>
        run.pieces.map((p) => ({ ...p, half: run.bundle?.half ?? 0 })),
      );
      rows.sort((a, b) => a.x0 - b.x0);
      rows.forEach((a, k) => {
        for (const b of rows.slice(k + 1)) {
          if (b.x0 >= a.x1) break;
          if (a.y === b.y) continue;
          expect(Math.abs(a.y - b.y), name).toBeGreaterThanOrEqual(
            a.half + b.half + 20,
          );
        }
      });
    }
  });
});

describe("pointing at a route", () => {
  const model = mapOf(TWICE);
  const red = { kind: "route", key: routeKey(model, "scarf", 0) } as const;
  const part = { kind: "route", key: routeKey(model, "gate", 1) } as const;

  it("lights its line alone, from the choice to its last effect", () => {
    const lit = litPath(model, red);
    expect([...(lit?.lines ?? [])]).toEqual([0]);
    expect([...(lit?.routes ?? [])].sort()).toEqual(
      [red.key, routeKey(model, "gate", 0), routeKey(model, "ferry", 0)].sort(),
    );
    // Not the story before the choice, nor after the last test.
    const at = (id: string) =>
      model.runs.findIndex(({ start }) => TWICE.items[start].id === id);
    expect(lit?.runs.has(at("s0"))).toBe(false);
    expect(lit?.runs.has(at("m1"))).toBe(true);
    expect(lit?.runs.has(at("e0"))).toBe(false);
    const marks = markMap(model, reader(TWICE, "s0"));
    const colour = model.lines?.lines[0].colour;
    const markup = litMarkup(model, marks, null, "groups", red)?.tree ?? "";
    const drawn = markup.match(/map-line-\d/g) ?? [];
    expect(new Set(drawn)).toEqual(new Set([`map-line-${colour}`]));
  });

  it("lights every route that reads a part, and all of a choice's from its node", () => {
    expect([...(litPath(model, part)?.lines ?? [])]).toEqual([1, 2]);
    const all = litPath(model, { kind: "decision", decision: 0 });
    expect([...(all?.lines ?? [])]).toEqual([0, 1, 2]);
  });

  it("finds a line under the pointer, and the part's small mark round it", () => {
    const run = model.runs.find(({ start }) => TWICE.items[start].id === "m1");
    if (run === undefined) throw new Error("no run");
    const [{ x0, y }] = run.pieces;
    const on = [...(run.bundle?.off ?? [])].map(([, dy]) =>
      lineAt(model, x0 + 10, y + dy, LINE_HIT_PX),
    );
    expect(on).toEqual([0, 1, 2].map((at) => [routeKey(model, "scarf", at)]));
    const { x, y: py } = model.routes[part.key];
    expect(hitTest(model, x - 3, py)).toEqual(part);
    const node = model.decisions[1];
    expect(hitTest(model, node.x, node.y)).toBeNull();
  });

  it("goes on through a test's parts from a choice that nothing tests", () => {
    // `tea` is asked before the gate: its path runs to the next real choice.
    const told = story("s0 r0 b0 m0 t0 u0 n0 x0 y0 e0 e1", [
      SCARF,
      decision("tea", "m0", "n0", [route("tea", "t0"), route("none", "u0")]),
      decision(
        "gate",
        "n0",
        "e0",
        [route("a", "x0", ["red"]), route("b", "y0", ["blue"])],
        { follows: "scarf" },
      ),
    ]);
    const map = mapOf(told);
    const lit = litPath(map, { kind: "route", key: routeKey(map, "tea", 0) });
    expect(lit?.lines).toBeUndefined();
    for (const at of [0, 1])
      expect(lit?.routes.has(routeKey(map, "gate", at))).toBe(true);
    const last = map.runs.findIndex(({ end }) => end === told.items.length - 1);
    expect(lit?.runs.has(last)).toBe(true);
  });
});

describe("the words", () => {
  const words = (told: Told) => ({
    prompt: (_: number, base: string) => ({ text: base, lang: "en" }),
    label: (_: number, _r: number, base: string) => ({
      text: base,
      lang: "en",
    }),
    opening: (start: number) => ({
      text: `Opening of ${told.items[start].id}`,
      lang: "en",
    }),
  });

  it("a route's tip lists where it differs, those not reached hidden until Spoilers", () => {
    const model = mapOf(TWICE);
    const target = { kind: "route", key: 0 } as const;
    const now = reader(TWICE, "s0 r0 m0 x0", { words: words(TWICE) });
    const tip = describeTarget(model, markMap(model, now), target);
    expect(tip.title).toBe("1. red");
    expect(tip.differs).toEqual({
      parts: [
        { text: "Opening of x0", lang: "en" },
        { text: "A part not reached yet" },
      ],
      more: 0,
    });
    const open = { ...now, spoilers: true };
    expect(
      describeTarget(model, markMap(model, open), target).differs?.parts,
    ).toContainEqual({ text: "Opening of x1", lang: "en" });
  });

  it("the first few and how many more, a chapter by its name, a part passed as such", () => {
    const ids = [0, 1, 2, 3, 4];
    const told = story(
      `s0 r0 g0 b0 m0 ${ids.map((n) => `x${n} y${n} j${n}`).join(" ")} e0`,
      [
        TWICE.branches[0],
        ...ids.map((n) => ({
          ...decision(
            `t${n}`,
            n === 0 ? "m0" : `j${n - 1}`,
            `j${n}`,
            [route("a", `x${n}`, ["red"]), route("b", `y${n}`, ["green"])],
            { follows: "scarf" },
          ),
        })),
      ],
      { chapters: [{ id: "c", label: "The gate", start: "x1" }] },
    );
    const model = mapOf(told);
    const seen = told.items.map(({ id }) => id).join(" ");
    const marks = markMap(model, reader(told, seen, { words: words(told) }));
    const tips = [0, 2].map(
      (key) => describeTarget(model, marks, { kind: "route", key }).differs,
    );
    expect(tips[0]).toEqual({
      parts: [
        { text: "Opening of x0", lang: "en" },
        { text: "The gate" },
        { text: "Opening of x2", lang: "en" },
      ],
      more: 2,
    });
    expect(tips[1]?.parts[0]).toEqual({
      text: "Goes on without a part others have",
    });
  });

  it("a part says whose it is, in the author's words", () => {
    const model = mapOf(TWICE);
    const marks = markMap(model, reader(TWICE, "s0 r0 m0"));
    const title = (at: number) =>
      describeTarget(model, marks, {
        kind: "route",
        key: routeKey(model, "gate", at),
      }).title;
    expect(title(0)).toBe("red: this part differs");
    expect(title(1)).toBe("green or blue: this part differs");
  });

  it("never the converter's stock question as the author's, in any language", () => {
    const stocks = [
      "Which fits your story so far?",
      "Was passt zu deiner bisherigen Geschichte?",
    ];
    for (const prompt of stocks) {
      const told = story("s0 r0 b0 m0", [{ ...SCARF, prompt }]);
      const model = mapOf(told);
      const marks = markMap(model, reader(told, "s0"));
      const text = promptText(model, marks, 0);
      if (prompt === stocks[0]) expect(text).toBe("An earlier choice");
      expect(text).not.toBe("");
    }
  });
});

describe("a click on a part", () => {
  const model = mapOf(TWICE);
  const target = (test: string, at: number) =>
    ({ kind: "route", key: routeKey(model, test, at) }) as const;

  it("goes there on a route that reads it: the reader's own if it does, else the first", () => {
    const now = (pick: number) =>
      markMap(
        model,
        reader(TWICE, "s0 r0 m0", {
          lastPicks: [{ decision: 0, route: pick }],
        }),
      );
    expect(jumpFor(model, now(2), target("gate", 1))).toEqual({
      kind: "route",
      decision: 1,
      route: 1,
      picks: [{ decision: 0, route: 2 }],
    });
    expect(jumpFor(model, now(0), target("gate", 1))).toMatchObject({
      picks: [{ decision: 0, route: 1 }],
    });
  });

  it("does nothing on a part not reached", () => {
    const marks = markMap(model, reader(TWICE, "s0 r0 m0"));
    expect(jumpFor(model, marks, target("ferry", 0))).toBeNull();
  });
});
